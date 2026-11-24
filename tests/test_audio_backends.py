import io
import shutil
import wave

import pytest

from rover.audio.stt import VoskSTT
from rover.audio.tts import EspeakTTS


def test_real_synthesis():
    if not shutil.which('espeak'):
        pytest.skip('eSpeak not installed')
    with wave.open(io.BytesIO(EspeakTTS().synthesize('Hello from Rover'))) as audio:
        assert audio.getnchannels() == 1
        assert audio.getsampwidth() == 2
        assert len(audio.readframes(100)) == 200


def test_vosk_segments():
    class Recognizer:
        def __init__(self, model, rate):
            assert rate == 16000

        def AcceptWaveform(self, data):
            return True

        def Result(self):
            return '{"text":"hello"}'

        def FinalResult(self):
            return '{"text":"rover"}'

    stt = VoskSTT.__new__(VoskSTT)
    stt.model = None
    stt.recognizer = Recognizer
    assert stt.transcribe(bytes(8000)) == 'hello rover'
