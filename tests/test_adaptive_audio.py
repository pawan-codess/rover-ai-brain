import struct
import sys
from types import SimpleNamespace

import pytest

from rover.audio.stt import WhisperSTT
from rover.audio.vad import AdaptiveEnergyVAD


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
        assert options == dict(
            device='cpu', compute_type='int8', cpu_threads=3, local_files_only=True
        )
        return object()

    monkeypatch.setitem(sys.modules, 'faster_whisper', SimpleNamespace(WhisperModel=model))
    assert WhisperSTT(tmp_path, 3).model is not None


class DeviceError(Exception):
    pass


class OverflowStream:
    def __init__(self, **settings):
        self.closed = False
        self.starts = 0
        self.active = False

    def start(self):
        self.starts += 1
        self.active = True

    def read(self, count):
        return bytes(count * 2), True

    def abort(self):
        self.active = False

    def close(self):
        self.closed = True


def test_overflow_recovers_then_exits_bounded(monkeypatch):
    from rover import Brain, Memory
    from rover.audio.capture import run_microphone
    from rover.audio.pipeline import VoicePipeline

    stream = OverflowStream()
    monkeypatch.setitem(
        sys.modules,
        'sounddevice',
        SimpleNamespace(
            PortAudioError=DeviceError,
            RawInputStream=lambda **_: stream,
            check_input_settings=lambda **_: None,
            query_devices=lambda **_: None,
        ),
    )
    memory = Memory(':memory:')
    stt = object()
    try:
        pipeline = VoicePipeline(Brain(memory), stt, None, lambda _: False)
        with pytest.raises(RuntimeError, match='Repeated microphone overflow'):
            run_microphone(pipeline)
        assert stream.starts == 3
        assert stream.closed and pipeline.stt is stt
    finally:
        memory.close()


def test_numpy_and_pure_python_energy_agree(monkeypatch):
    from rover.audio import vad

    np = pytest.importorskip('numpy')
    samples = struct.pack('<hhhh', -32768, 32767, -1, 0) * 320
    accelerated = vad._square_sum(samples)
    assert accelerated > np.iinfo(np.int32).max
    monkeypatch.setattr(vad, '_numpy', lambda: None)
    assert vad._square_sum(samples) == accelerated
