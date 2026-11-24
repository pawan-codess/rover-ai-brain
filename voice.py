"""Bounded half-duplex voice orchestration, with injectable audio backends."""
import struct
import queue
from interfaces import Event, GestureDetected, TouchDetected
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


class VoicePipeline:
    def __init__(self, brain, stt, tts, wake, vad=energy_vad, silence_frames=10, max_frames=150, *, on_state=None, activation_gesture="wave"):
        if not 0 < silence_frames <= max_frames:
            raise ValueError('Invalid frame limits')
        self.brain, self.stt, self.tts = brain, stt, tts
        self.wake, self.vad = wake, vad
        self.silence_frames, self.max_frames = silence_frames, max_frames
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

    def process_event(self):
        """Consume on the owner thread with capture paused."""
        try:
            event = self.events.get_nowait()
        except queue.Empty:
            return
        greeting = self.brain.handle_event(event)
        if greeting and self.state == State.IDLE:
            try:
                self.set_state(State.SPEAKING)
                self.tts.speak(greeting)
            finally:
                self.set_state(State.IDLE)
        if self.state == State.IDLE and (
            isinstance(event, TouchDetected)
            or isinstance(event, GestureDetected) and event.name == self.activation_gesture
        ):
            self.set_state(State.LISTENING)

    def feed(self, frame: bytes):
        if len(frame) != 2560:
            raise ValueError('Expected 80 ms of 16 kHz mono PCM16')
        if self.state == State.IDLE:
            if self.wake(frame):
                self.set_state(State.LISTENING)
            return None
        if self.state != State.LISTENING:
            return None
        self.frames.append(frame)
        if self.vad(frame):
            self.heard = True
            self.quiet = 0
        else:
            self.quiet += 1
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
            return answer
        finally:
            self.set_state(State.IDLE)
            self.frames.clear()
            self.quiet = 0
            self.heard = False
            if hasattr(self.vad, 'reset'):
                self.vad.reset()
