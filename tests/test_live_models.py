"""Optional real inference smoke tests: explicit model paths, no cloud calls."""

import io
import os
import wave

import pytest

from rover.audio.stt import VoskSTT, WhisperSTT
from rover.audio.tts import PiperTTS
from rover.audio.vad import SileroVAD
from rover.audio.wake import OpenWake


@pytest.mark.skipif(not os.getenv('ROVER_PIPER_MODEL'), reason='No Piper model supplied')
def test_piper_model():
    wav_bytes = PiperTTS(os.environ['ROVER_PIPER_MODEL']).synthesize('Hello from Rover')
    with wave.open(io.BytesIO(wav_bytes)) as wav:
        assert wav.getnframes() > 0 and wav.getsampwidth() == 2


@pytest.mark.skipif(
    os.getenv('ROVER_TEST_SILERO') != '1', reason='Neural dependencies not requested'
)
def test_silero_silence():
    vad = SileroVAD()
    assert not any(vad(bytes(2560)) for _ in range(10))
    vad.reset()


def load_pcm(path):
    with wave.open(path, 'rb') as wav:
        assert (wav.getframerate(), wav.getnchannels(), wav.getsampwidth()) == (16000, 1, 2)
        return wav.readframes(wav.getnframes())


@pytest.mark.skipif(
    not all(os.getenv(k) for k in ('ROVER_VOSK_MODEL', 'ROVER_SPEECH_WAV', 'ROVER_EXPECTED_WORD')),
    reason='Speech fixture not supplied',
)
def test_vosk_model():
    result = VoskSTT(os.environ['ROVER_VOSK_MODEL']).transcribe(
        load_pcm(os.environ['ROVER_SPEECH_WAV'])
    )
    assert os.environ['ROVER_EXPECTED_WORD'].lower() in result.lower().split()


@pytest.mark.skipif(
    not all(os.getenv(k) for k in ('ROVER_WAKE_MODEL', 'ROVER_WAKE_WAV')),
    reason='Wake fixture not supplied',
)
def test_wake_model():
    wake = OpenWake(os.environ['ROVER_WAKE_MODEL'])
    pcm = load_pcm(os.environ['ROVER_WAKE_WAV'])
    assert any(wake(pcm[i : i + 2560]) for i in range(0, len(pcm) - 2559, 2560))


@pytest.mark.skipif(
    not all(
        os.getenv(k) for k in ('ROVER_WHISPER_MODEL', 'ROVER_SPEECH_WAV', 'ROVER_EXPECTED_WORD')
    ),
    reason='Whisper model and speech fixture not supplied',
)
def test_whisper_model():
    result = WhisperSTT(os.environ['ROVER_WHISPER_MODEL']).transcribe(
        load_pcm(os.environ['ROVER_SPEECH_WAV'])
    )
    assert os.environ['ROVER_EXPECTED_WORD'].lower() in result.lower().split()
