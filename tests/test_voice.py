import struct
import pytest
from voice import VoicePipeline, State, energy_vad

LOUD = struct.pack('<h', 2000) * 1280
QUIET = bytes(2560)


class Brain:
    def respond(self, text):
        return 'reply: ' + text


class STT:
    def transcribe(self, pcm):
        assert pcm.startswith(LOUD)
        return 'hello'


class TTS:
    def __init__(self):
        self.spoken = []

    def speak(self, text):
        self.spoken.append(text)


def make(stt=None):
    return VoicePipeline(Brain(), stt or STT(), TTS(), lambda f: f == LOUD, silence_frames=2, max_frames=4)


def test_turn():
    p = make()
    assert p.feed(QUIET) is None
    p.feed(LOUD)
    assert p.state == State.LISTENING
    p.feed(LOUD)
    p.feed(QUIET)
    assert p.feed(QUIET) == 'reply: hello'
    assert p.tts.spoken == ['reply: hello']
    assert p.state == State.IDLE


def test_no_speech():
    p = make()
    p.feed(LOUD)
    p.feed(QUIET)
    assert p.feed(QUIET) is None
    assert p.state == State.IDLE
    assert not p.tts.spoken


def test_max_duration():
    p = make()
    p.feed(LOUD)
    for _ in range(3):
        assert p.feed(LOUD) is None
    assert p.feed(LOUD) == 'reply: hello'


def test_error_reset():
    class Broken:
        def transcribe(self, pcm):
            raise RuntimeError('failed')
    p = make(Broken())
    p.feed(LOUD)
    p.feed(LOUD)
    p.feed(QUIET)
    with pytest.raises(RuntimeError):
        p.feed(QUIET)
    assert p.state == State.IDLE
    assert not p.frames


def test_vad():
    assert energy_vad(LOUD)
    assert not energy_vad(QUIET)
    assert not energy_vad(b'x')
    with pytest.raises(ValueError):
        make().feed(b'x')
