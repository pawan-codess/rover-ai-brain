"""Mock timing and eviction tests for the voice resource profiler."""

from types import SimpleNamespace

from rover.audio.model_cache import CachedSTT
from rover.audio.pipeline import VoicePipeline
from tools.voice_profile import END_TO_END, VoiceReport


def test_mock_profile_records_offline_turn():
    report = VoiceReport()
    pipeline = VoicePipeline(
        SimpleNamespace(respond=lambda _: 'The moon is bright.'),
        SimpleNamespace(transcribe=lambda _: 'Tell me about the moon.'),
        SimpleNamespace(synthesize=lambda _: b'mock wav'),
        wake=lambda _: True,
        vad=any,
        silence_frames=1,
        diagnostics=report,
        playback=lambda wav, on_start: on_start(),
        followup_seconds=0,
    )

    pipeline.feed(bytes(2560))
    pipeline.feed(b'\x01' * 2560)
    pipeline.feed(bytes(2560))

    results = report.results()
    assert results['per_turn'][0]['reply backend'] == 'offline rules'
    assert results['stage_medians_ms'][END_TO_END] is not None
    assert results['stage_medians_ms']['VAD frame'] is not None
    assert results['stage_medians_ms']['Cloud first text'] is None


def test_mock_profile_matches_first_text_to_final_cloud_backend():
    report = VoiceReport()
    report('wake', '', frame_ms=2)
    report('frame timing', '', elapsed_ms=0.1)
    report('timing', 'Groq (test-model) first text delta: 200 ms')
    report('timing', 'Gemini (test-model) first text delta: 100 ms')
    report('timing', '', stage='Reply ready to speak', elapsed_ms=350)
    report('timing', '', stage=END_TO_END, elapsed_ms=600)
    report('provider', 'gemini')
    report('timing', '', stage='Last voiced frame to playback complete')
    assert report.turns[0]['Cloud first text'] == 100
    assert report.turns[0]['Cloud reply assembly and routing'] == 250


def test_mock_stt_cache_is_lazy_reused_and_reloaded_after_idle(monkeypatch):
    clock = [100]
    loads = []

    def factory():
        loads.append(True)
        return SimpleNamespace(transcribe=lambda _: 'hello')

    monkeypatch.setattr('rover.audio.model_cache.time.monotonic', lambda: clock[0])
    cache = CachedSTT(factory, 10)
    assert loads == []
    assert cache.transcribe(b'') == 'hello'
    clock[0] = 105
    assert cache.transcribe(b'') == 'hello'
    assert loads == [True]
    assert not cache.expire(114)
    assert cache.expire(115)
    assert cache.engine is None
    assert cache.transcribe(b'') == 'hello'
    assert loads == [True, True]


def test_mock_wake_warms_model_once_before_transcribing():
    from threading import Event

    started = Event()
    loads = []

    def factory():
        loads.append(True)
        started.set()
        return SimpleNamespace(transcribe=lambda _: 'hello')

    cache = CachedSTT(factory, 10)
    pipeline = VoicePipeline(
        SimpleNamespace(), cache, None, wake=lambda _: True, prepare_models=cache.prepare
    )
    assert not started.is_set()
    pipeline.feed(bytes(2560))
    assert started.wait(2)
    cache.prepare()
    assert cache.transcribe(b'') == 'hello'
    assert loads == [True]
