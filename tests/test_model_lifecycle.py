"""Mock constructors verify backend lifetime without downloading models."""

import sys
from types import SimpleNamespace

import pytest

from rover.audio.stt import VoskSTT, WhisperSTT
from rover.audio.tts import PiperTTS


def test_vosk_reuses_model_and_resets_recognizer(tmp_path, monkeypatch):
    loads, recognizes = [], []
    model = object()

    class Recognizer:
        def __init__(self, loaded, rate):
            recognizes.append((loaded, rate))

        def FinalResult(self):
            return '{"text":"hello"}'

    def load(path):
        loads.append(path)
        return model

    monkeypatch.setitem(
        sys.modules, 'vosk', SimpleNamespace(Model=load, KaldiRecognizer=Recognizer)
    )
    backend = VoskSTT(tmp_path)
    assert [backend.transcribe(b'') for _ in range(2)] == ['hello', 'hello']
    assert loads == [str(tmp_path)]
    assert recognizes == [(model, 16000)] * 2


def test_whisper_reuses_loaded_model(tmp_path, monkeypatch):
    pytest.importorskip('numpy')
    for name in ('model.bin', 'config.json', 'tokenizer.json'):
        (tmp_path / name).touch()
    loads = []
    model = SimpleNamespace(
        transcribe=lambda *_args, **_kwargs: ([SimpleNamespace(text='hi')], None)
    )

    def load(path, **_options):
        loads.append(path)
        return model

    monkeypatch.setitem(sys.modules, 'faster_whisper', SimpleNamespace(WhisperModel=load))
    backend = WhisperSTT(tmp_path)
    assert [backend.transcribe(bytes(16)) for _ in range(2)] == ['hi', 'hi']
    assert loads == [str(tmp_path)]


def test_piper_reuses_voice(tmp_path, monkeypatch):
    voice_path = tmp_path / 'voice.onnx'
    voice_path.touch()
    voice_path.with_suffix('.onnx.json').touch()
    loads, replies = [], []

    def synthesize(text, wav):
        replies.append(text)
        wav.setparams((1, 2, 16000, 0, 'NONE', 'not compressed'))
        wav.writeframes(bytes(16))

    def load(path):
        loads.append(path)
        return SimpleNamespace(synthesize_wav=synthesize)

    piper = SimpleNamespace(PiperVoice=SimpleNamespace(load=load))
    monkeypatch.setitem(sys.modules, 'piper', piper)
    backend = PiperTTS(voice_path)
    assert backend.synthesize('one').startswith(b'RIFF')
    assert backend.synthesize('two').startswith(b'RIFF')
    assert loads == [str(voice_path)]
    assert replies == ['one', 'two']
