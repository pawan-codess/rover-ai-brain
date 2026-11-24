import struct
import wave

from benchmark_pipeline import FixtureSTT, benchmark


def test_benchmark_labels_simulated_stages(tmp_path):
    path = tmp_path / 'input.wav'
    with wave.open(str(path), 'wb') as wav:
        wav.setparams((1, 2, 16000, 0, 'NONE', 'not compressed'))
        wav.writeframes(bytes(16000) + struct.pack('<h', 1800) * 4000)

    class FakeTTS:
        def synthesize(self, text):
            assert text.startswith('It is ')
            return b'fake wav'

    result = benchmark(path, lambda: FixtureSTT('time'), FakeTTS, fixture=True)
    assert result['evidence'] == 'simulated'
    assert result['audio_seconds'] == 0.75
    assert 'end_to_end_ms' in result['runs'][0]
    assert result['runs'][0]['synthesized_wav_bytes'] == 8
    assert result['peak_python_allocations_bytes'] > 0
