import queue
import time
from enum import Enum
from typing import Protocol

from rover.audio.vad import AdaptiveEnergyVAD
from rover.interfaces import Event, GestureDetected, TouchDetected, UserRecognized
from rover.text_normalize import normalize_command


class State(str, Enum):
    IDLE = 'idle'
    LISTENING = 'listening'
    TRANSCRIBING = 'transcribing'
    THINKING = 'thinking'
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

    def set_state(self, state):
        if self.state != state:
            self.state = state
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
            self.set_state(State.LISTENING)

    def speak_idle(self, text):
        try:
            self.set_state(State.SPEAKING)
            self.tts.speak(text)
        finally:
            self.set_state(State.IDLE)

    def reset_capture(self, *, keep_ambient=False):
        self.frames.clear()
        self.quiet = 0
        self.heard = False
        self.followup_until = None
        if hasattr(self.vad, 'reset') and not (
            keep_ambient and isinstance(self.vad, AdaptiveEnergyVAD)
        ):
            self.vad.reset()
        if hasattr(self.wake, 'reset'):
            self.wake.reset()
        self.set_state(State.IDLE)

    def feed(self, frame: bytes) -> str | None:
        if len(frame) != 2560:
            raise ValueError('Expected 80 ms of 16 kHz mono PCM16')
        if self.state == State.IDLE:
            if self.wake(frame):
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
            self.reset_capture()
            return self.feed(frame)
        self.frames.append(frame)
        if self.vad(frame):
            self.heard = True
            self.quiet = 0
        else:
            self.quiet += 1
        if self.followup_until is not None and not self.heard:
            if len(self.frames) > 2:
                self.frames.pop(0)
            return None
        if self.quiet < self.silence_frames and len(self.frames) < self.max_frames:
            return None
        return self._finish_turn()

    def _finish_turn(self) -> str | None:
        reopen = False
        try:
            if not self.heard:
                return None
            self.set_state(State.TRANSCRIBING)
            text = self.stt.transcribe(b''.join(self.frames)).strip()
            if not text:
                return None
            self.set_state(State.THINKING)
            spoke = False

            def speak_chunk(chunk):
                nonlocal spoke
                self.set_state(State.SPEAKING)
                spoke = True
                self.tts.speak(chunk)

            if hasattr(self.brain, 'respond_voice'):
                answer = self.brain.respond_voice(text, speak_chunk)
            else:
                answer = self.brain.respond(text)
            if not spoke:
                speak_chunk(answer)
            reopen = normalize_command(text).lower() not in (
                'stop moving',
                'goodbye',
                'bye',
                'see you',
                'good night',
                'end conversation',
            )
            return answer
        finally:
            self.reset_capture(keep_ambient=bool(reopen and self.followup_seconds))
            if reopen and self.followup_seconds:
                self.followup_until = self.clock() + self.followup_seconds
                self.set_state(State.LISTENING)
