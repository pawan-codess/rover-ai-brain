import queue
import sqlite3
import subprocess
import time
import wave
from enum import Enum
from typing import Protocol

from rover.audio.vad import AdaptiveEnergyVAD
from rover.audio.wake import WAKE_FRAME_BYTES
from rover.interfaces import Event, GestureDetected, TouchDetected, UserRecognized
from rover.text_normalize import normalize_command, spoken_text

PRE_ROLL_FRAMES = 5


class State(str, Enum):
    IDLE = 'idle'
    LISTENING = 'listening'
    TRANSCRIBING = 'transcribing'
    THINKING = 'thinking'
    HAPPY = 'happy'
    SAD = 'sad'
    ENDING = 'ending'
    ERROR = 'error'
    SPEAKING = 'speaking'


class SpeechToText(Protocol):
    def transcribe(self, pcm: bytes) -> str: ...


class TextToSpeech(Protocol):
    def speak(self, text: str) -> None: ...


class VoicePipeline:
    def __init__(
        self,
        brain,
        stt,
        tts,
        wake,
        vad=None,
        silence_frames=10,
        max_frames=150,
        *,
        on_state=None,
        activation_gesture='wave',
        followup_seconds=8,
        clock=time.monotonic,
        diagnostics=None,
        onset_frames=None,
        recover=False,
        min_voiced_frames=1,
        acknowledge_wake=None,
        expire_models=None,
        prepare_models=None,
        playback=None,
    ):
        if not 0 < silence_frames <= max_frames:
            raise ValueError('Invalid frame limits')
        self.brain, self.stt, self.tts = brain, stt, tts
        self.wake = wake
        self.vad = vad if vad is not None else AdaptiveEnergyVAD()
        self.silence_frames, self.max_frames = silence_frames, max_frames
        if not 0 <= followup_seconds <= 30:
            raise ValueError('Invalid follow-up duration')
        self.followup_seconds = followup_seconds
        self.clock = clock
        self.followup_until = None
        self.on_state = on_state
        self.activation_gesture = activation_gesture
        self.events = queue.Queue(maxsize=64)
        self.state = State.IDLE
        self.frames = []
        self.quiet = 0
        self.heard = False
        self.diagnostics = diagnostics
        self.onset_frames = onset_frames or silence_frames
        self.min_voiced_frames = min_voiced_frames
        self.voiced_frames = 0
        self.empty_recovery_used = False
        self.recover = recover
        self.acknowledge_wake = acknowledge_wake
        self.expire_models = expire_models
        self.prepare_models = prepare_models
        self.playback = playback
        self.last_speech = None
        self.trim_silence = onset_frames is not None

    def emit(self, event: str, message: str, **details) -> None:
        if self.diagnostics is not None:
            self.diagnostics(event, message, **details)

    def set_state(self, state):
        if self.state != state:
            self.state = state
            messages = {
                State.IDLE: 'Waiting for wake word.',
                State.LISTENING: 'Speak now.',
                State.TRANSCRIBING: 'Processing audio.',
                State.THINKING: 'Preparing a reply.',
                State.SPEAKING: 'Preparing or playing speech.',
                State.HAPPY: 'Positive expression.',
                State.SAD: 'Supportive expression.',
                State.ENDING: 'Conversation ended.',
                State.ERROR: 'Could not complete the turn.',
            }
            self.emit(state.value, messages[state])
            if self.on_state is not None:
                self.on_state(state)

    def post_event(self, event: Event) -> bool:
        try:
            self.events.put_nowait(event)
        except queue.Full:
            return False
        return True

    def process_event(self, before_playback=None):
        """Consume on the owner thread and pause capture before any greeting."""
        try:
            event = self.events.get_nowait()
        except queue.Empty:
            return
        previous_user = self.brain.user_id if isinstance(event, UserRecognized) else None
        greeting = self.brain.handle_event(event)
        if isinstance(event, UserRecognized) and previous_user != self.brain.user_id:
            self.reset_capture()
        if greeting and self.state == State.IDLE:
            if before_playback is not None:
                before_playback()
            self.speak_idle(greeting)
        if self.state == State.IDLE and (
            isinstance(event, TouchDetected)
            or isinstance(event, GestureDetected)
            and event.name == self.activation_gesture
        ):
            if self.prepare_models is not None:
                self.prepare_models()
            self.set_state(State.LISTENING)

    def recovery_notice(self, text, *, speak=True):
        self.emit('recovery', text)
        if speak:
            try:
                self.tts.speak(text)
            except (RuntimeError, OSError, ValueError, subprocess.SubprocessError, wave.Error):
                # The same notice is already available to the console or display.
                pass

    def speak_idle(self, text):
        try:
            self.set_state(State.SPEAKING)
            self.tts.speak(text)
        finally:
            self.set_state(State.IDLE)

    def reset_capture(self, *, keep_ambient=False, to_idle=True):
        self.frames.clear()
        self.quiet = 0
        self.heard = False
        self.followup_until = None
        self.last_speech = None
        self.voiced_frames = 0
        if hasattr(self.vad, 'reset') and not (
            keep_ambient and isinstance(self.vad, AdaptiveEnergyVAD)
        ):
            self.vad.reset()
        if hasattr(self.wake, 'reset'):
            self.wake.reset()
        if to_idle:
            self.set_state(State.IDLE)

    def feed(self, frame: bytes) -> str | None:
        if len(frame) != WAKE_FRAME_BYTES:
            raise ValueError('Expected 80 ms of 16 kHz mono PCM16')
        if self.state == State.IDLE:
            if self.expire_models is not None:
                self.expire_models()
            started = self.clock()
            if self.wake(frame):
                self.empty_recovery_used = False
                self.emit(
                    'wake',
                    'Wake word detected.',
                    frame_ms=round((self.clock() - started) * 1000, 1),
                    confidence=getattr(self.wake, 'confidence', None),
                )
                if self.prepare_models is not None:
                    self.prepare_models()
                if self.acknowledge_wake is not None:
                    self.acknowledge_wake()
                self.set_state(State.LISTENING)
            elif hasattr(self.vad, 'observe_ambient'):
                self.vad.observe_ambient(frame)
            return None
        if self.state != State.LISTENING:
            return None
        if (
            self.followup_until is not None
            and not self.heard
            and self.clock() >= self.followup_until
        ):
            self.emit('follow-up', 'Time is up.')
            self.reset_capture()
            return self.feed(frame)
        self.frames.append(frame)
        started = self.clock()
        voiced = self.vad(frame)
        self._timing('VAD frame', started, quiet_event=True)
        if voiced:
            self.voiced_frames += 1
            self.last_speech = self.clock()
            if not self.heard:
                self.emit(
                    'speech', 'Speech detected.', threshold=getattr(self.vad, 'threshold', None)
                )
            self.heard = True
            self.quiet = 0
        else:
            self.quiet += 1
        # Keep 400 ms before detected speech: soft starts such as "Wh-" in "What"
        # are quieter than the detector's threshold and would otherwise be cut.
        if not self.heard and (self.followup_until is not None or self.trim_silence):
            del self.frames[:-PRE_ROLL_FRAMES]
        if self.followup_until is not None and not self.heard:
            return None
        limit = self.silence_frames if self.heard else self.onset_frames
        if self.quiet < limit and len(self.frames) < self.max_frames:
            return None
        return self._finish_turn()

    def _finish_turn(self) -> str | None:
        reopen = False
        self.failure_stage = None
        try:
            text = self._transcribe()
            if not text:
                if (
                    self.recover
                    and self.followup_seconds
                    and self.state == State.TRANSCRIBING
                    and not self.empty_recovery_used
                ):
                    self.empty_recovery_used = True
                    reopen = True
                if self.recover:
                    self.recovery_notice('I didn’t catch that, could you try again?')
                return None
            self.empty_recovery_used = False
            self.emit('you', text)
            normalized = normalize_command(text).lower().replace('’', "'")
            expression = {"i'm happy": State.HAPPY, "i'm sad": State.SAD}.get(normalized)
            if expression is not None:
                self.set_state(expression)
            answer = self._reply(text)
            reopen = normalized not in (
                'stop moving',
                'goodbye',
                'bye',
                'see you',
                'good night',
                'end conversation',
            )
            if not reopen:
                self.set_state(State.ENDING)
            return answer
        except (
            RuntimeError,
            OSError,
            ValueError,
            sqlite3.OperationalError,
            subprocess.SubprocessError,
            wave.Error,
        ) as exc:
            if not self.recover:
                raise
            stage = self.failure_stage or self.state.value.capitalize()
            self.emit('error', f'{stage} failed ({type(exc).__name__}). Try the wake word again.')
            already_spoke = self.state == State.SPEAKING and self.failure_stage is None
            self.set_state(State.ERROR)
            if isinstance(exc, sqlite3.OperationalError):
                notice = 'My memory is busy right now, so please try again in a moment.'
            elif stage == 'Speaker playback':
                notice = 'I can’t reach my speaker right now, so please check the connection.'
            else:
                notice = 'I couldn’t finish that just now, so please try again.'
            self.recovery_notice(notice, speak=not already_spoke and stage != 'Speaker playback')
            return None
        finally:
            self._after_turn(reopen)

    def _transcribe(self) -> str:
        if not self.heard:
            self.emit('no speech', 'No speech heard. Try the wake word again.')
            return ''
        if self.voiced_frames < self.min_voiced_frames:
            self.emit('no speech', 'Only a brief sound was detected. Try the wake word again.')
            return ''
        started = self.clock()
        if self.last_speech is not None:
            self._timing('Endpoint after last voiced frame', self.last_speech)
        self.set_state(State.TRANSCRIBING)
        frames = self.frames
        if self.trim_silence and self.quiet > 2:
            frames = frames[: 2 - self.quiet]
        raw = self.stt.transcribe(b''.join(frames))
        text = raw.strip() if isinstance(raw, str) else ''
        if self.recover:
            if not text or not any(char.isalnum() for char in text):
                text = ''
        self._timing('Transcription', started, audio_ms=len(frames) * 80)
        if not text:
            self.emit('no transcript', 'Speech could not be transcribed.')
        return text

    def _timing(self, stage: str, start: float, *, quiet_event=False, **details) -> None:
        elapsed = (self.clock() - start) * 1000
        event = 'frame timing' if quiet_event else 'timing'
        self.emit(event, f'{stage}: {elapsed:.0f} ms', stage=stage, elapsed_ms=elapsed, **details)

    def _reply(self, text: str) -> str:
        self.set_state(State.THINKING)
        started = self.clock()
        spoke = False

        def speak_chunk(chunk):
            nonlocal spoke
            self.emit('rover', chunk)
            chunk = spoken_text(chunk)
            if not chunk:
                return
            self.set_state(State.SPEAKING)
            speak_started = self.clock()
            if not spoke:
                self._timing('Reply ready to speak', started)
            if self.diagnostics is not None and hasattr(self.tts, 'synthesize'):
                from rover.audio.tts import play_wav

                self.failure_stage = 'Speech synthesis'
                wav = self.tts.synthesize(chunk)
                self._timing('Speech synthesis', speak_started)
                playback_start = self.clock()

                def submitted():
                    self._timing('Playback startup (before first device write)', playback_start)
                    if not spoke and self.last_speech is not None:
                        self._timing('Last voiced frame to first device write', self.last_speech)

                self.failure_stage = 'Speaker playback'
                playback = self.playback or play_wav
                playback(wav, on_start=submitted)
            else:
                self.failure_stage = 'Speaker playback'
                self.tts.speak(chunk)
            self.failure_stage = None
            spoke = True

        answer = (
            self.brain.respond_voice(text, speak_chunk)
            if hasattr(self.brain, 'respond_voice')
            else self.brain.respond(text)
        )
        if not spoke:
            speak_chunk(answer)
        self.emit('provider', getattr(self.brain, 'last_response_backend', 'offline rules'))
        if self.last_speech is not None:
            self._timing('Last voiced frame to playback complete', self.last_speech)
        return answer

    def _after_turn(self, reopen: bool) -> None:
        following = bool(reopen and self.followup_seconds)
        self.reset_capture(keep_ambient=following, to_idle=not following)
        if following:
            seconds = (
                min(4, self.followup_seconds) if self.empty_recovery_used else self.followup_seconds
            )
            self.followup_until = self.clock() + seconds
            self.emit('follow-up', f'Listening for {seconds:g} seconds.')
            self.set_state(State.LISTENING)
