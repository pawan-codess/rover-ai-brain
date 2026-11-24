"""Bounded half-duplex voice orchestration, with injectable audio backends."""
import struct
import queue
import math
from collections import deque
import time
from audit_tools import normalize_command
from interfaces import Event, GestureDetected, TouchDetected, UserRecognized
from enum import Enum
from typing import Protocol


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


def energy_vad(frame: bytes, threshold: int = 500) -> bool:
    """Baseline amplitude detector, not a learned speech classifier."""
    if not frame or len(frame) % 2:
        return False
    return sum(x[0] ** 2 for x in struct.iter_unpack('<h', frame)) >= threshold ** 2 * (len(frame) // 2)


class AdaptiveEnergyVAD:
    """Estimate an ambient RMS floor from six quiet idle frames (~480 ms)."""

    def __init__(self, base_threshold=500):
        if not 100 <= base_threshold <= 3000:
            raise ValueError('Invalid energy threshold.')
        self.base = base_threshold
        self.samples = deque(maxlen=6)
        self.threshold = self.base

    def observe_ambient(self, frame):
        rms = math.sqrt(sum(x[0] ** 2 for x in struct.iter_unpack('<h', frame)) / (len(frame) // 2))
        # Exclude loud transients and use the quieter half of observed frames.
        if rms <= 1000:
            self.samples.append(rms)
        if len(self.samples) == self.samples.maxlen:
            levels = sorted(self.samples)
            self.threshold = max(self.base, min(3000, round(3 * levels[2])))

    def __call__(self, frame):
        return energy_vad(frame, self.threshold)

    def reset(self):
        self.samples.clear()
        self.threshold = self.base


class VoicePipeline:
    def __init__(self, brain, stt, tts, wake, vad=None, silence_frames=10, max_frames=150, *, on_state=None, activation_gesture="wave", followup_seconds=8, clock=time.monotonic):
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
            or isinstance(event, GestureDetected) and event.name == self.activation_gesture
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
        if hasattr(self.vad, 'reset') and not (keep_ambient and isinstance(self.vad, AdaptiveEnergyVAD)):
            self.vad.reset()
        if hasattr(self.wake, 'reset'):
            self.wake.reset()
        self.set_state(State.IDLE)

    def feed(self, frame: bytes):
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
        if self.followup_until is not None and not self.heard and self.clock() >= self.followup_until:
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
        reopen = False
        if self.quiet < self.silence_frames and len(self.frames) < self.max_frames:
            return None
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
            reopen = normalize_command(text).lower() not in ('stop moving', 'goodbye', 'bye', 'see you', 'good night', 'end conversation')
            return answer
        finally:
            self.reset_capture(keep_ambient=bool(reopen and self.followup_seconds))
            if reopen and self.followup_seconds:
                self.followup_until = self.clock() + self.followup_seconds
                self.set_state(State.LISTENING)
