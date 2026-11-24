import struct
import sys
from types import SimpleNamespace

import pytest

from audio_backends import WhisperSTT
from voice import AdaptiveEnergyVAD


def audio(amplitude):
    return struct.pack('<h', amplitude) * 1280


def test_adaptive_vad():
    vad = AdaptiveEnergyVAD()
    for level in (300, 320, 2000, 310, 300, 330, 300):
        vad.observe_ambient(audio(level))
    assert vad.threshold == 900
    assert not vad(audio(750))
    assert vad(audio(1500))
    vad.reset()
    assert not vad(audio(0))
    assert vad(audio(750))


def test_whisper_path_and_mock_cpu_settings(tmp_path, monkeypatch):
    with pytest.raises(ValueError, match='model.bin'):
        WhisperSTT(tmp_path)
    for filename in ('model.bin', 'tokenizer.json', 'config.json'):
        (tmp_path / filename).touch()

    def model(path, **options):
        assert path == str(tmp_path)
        assert options == dict(device='cpu', compute_type='int8', cpu_threads=3, local_files_only=True)
        return object()

    monkeypatch.setitem(sys.modules, 'faster_whisper', SimpleNamespace(WhisperModel=model))
    assert WhisperSTT(tmp_path, 3).model is not None
