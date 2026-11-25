"""Fault injection and a simulated offline soak. Audio hardware is mocked."""

import argparse
import sqlite3
import tracemalloc
from pathlib import Path
from types import SimpleNamespace
from urllib.error import HTTPError, URLError

import pytest

from rover import Brain, Memory
from rover.audio.capture import run_microphone
from rover.audio.pipeline import State, VoicePipeline
from rover.providers import FallbackProvider, Gemini, configured_provider

LOUD = bytes([100]) * 2560
QUIET = bytes(2560)
QUESTION = 'Explain orbital mechanics'


class Speaker:
    def __init__(self):
        self.spoken = []
        self.available = True

    def speak(self, text):
        if not self.available:
            raise OSError('mock speaker disconnected')
        self.spoken.append(text)


def voice(memory, text, provider=None):
    speaker = Speaker()
    events = []
    pipeline = VoicePipeline(
        Brain(memory, provider=provider, clock=lambda: 0),
        SimpleNamespace(transcribe=lambda _: text[0]),
        speaker,
        lambda frame: frame == LOUD,
        vad=lambda frame: frame == LOUD,
        recover=True,
        silence_frames=1,
        followup_seconds=0,
        diagnostics=lambda event, message, **_: events.append((event, message)),
    )
    return pipeline, speaker, events


def turn(pipeline):
    for frame in (LOUD, LOUD, QUIET):
        pipeline.feed(frame)
    assert pipeline.state == State.IDLE


@pytest.mark.parametrize(
    'failure',
    [
        'missing key',
        401,
        429,
        503,
        'timeout',
        'no internet',
        'malformed',
        'interrupted',
    ],
)
def test_mock_cloud_failure_matrix(monkeypatch, failure):
    memory = Memory(':memory:')
    try:
        now = [0.0]
        restored = [False]
        if failure == 'missing key':
            monkeypatch.setenv('ROVER_CLOUD_PROVIDER', 'gemini')
            monkeypatch.setenv('ROVER_CLOUD_SECONDARY', 'groq')
            monkeypatch.delenv('GEMINI_API_KEY', raising=False)
            monkeypatch.delenv('GROQ_API_KEY', raising=False)
            provider = configured_provider(
                argparse.ArgumentParser(), SimpleNamespace(online=True), allow_missing_keys=True
            )
        else:

            def stream(*args, **kwargs):
                if restored[0]:
                    yield 'I can answer again.'
                    return
                if failure == 'interrupted':
                    yield 'I can help with that. '
                if isinstance(failure, int):
                    raise HTTPError('https://example.invalid', failure, '', {}, None)
                if failure == 'timeout':
                    raise TimeoutError()
                if failure == 'no internet':
                    raise URLError('network unavailable')
                raise ValueError('malformed stream')

            models = [Gemini('mock', name) for name in ('primary', 'backup')]
            for model in models:
                monkeypatch.setattr(model, 'reply_stream', stream)
            provider = FallbackProvider(models[0], clock=lambda: now[0], secondary=models[1])

        text = [QUESTION]
        pipeline, speaker, _ = voice(memory, text, provider)
        turn(pipeline)
        expected = (
            'I can help with that.'
            if failure == 'interrupted'
            else ('I couldn’t get an answer to that right now.')
        )
        assert speaker.spoken == [expected]
        assert pipeline.brain.last_response_backend == (
            'gemini' if failure == 'interrupted' else 'offline rules'
        )
        now[0] = 600
        restored[0] = True
        if failure == 'missing key':
            text[0] = 'time'
        turn(pipeline)
        assert len(speaker.spoken) == 2
        assert speaker.spoken[-1] == (
            'It is 5:45 am.' if failure == 'missing key' else 'I can answer again.'
        )
    finally:
        memory.close()


@pytest.mark.parametrize('failure', ['', '!!!', None, 'a' * 2001, 'locked', 'speaker'])
def test_mock_local_failure_matrix(tmp_path, failure):
    path = tmp_path / 'rover.db'
    memory = Memory(path)
    locker = sqlite3.connect(path)
    try:
        pipeline, speaker, events = voice(memory, text := [failure])
        if failure in ('locked', 'speaker'):
            text[0] = 'time'
        if failure == 'locked':
            memory.db.execute('PRAGMA busy_timeout=0')
            locker.execute('BEGIN IMMEDIATE')
        if failure == 'speaker':
            speaker.available = False
        turn(pipeline)
        if failure == 'speaker':
            assert not speaker.spoken
            assert [msg for event, msg in events if event == 'recovery'] == [
                'I can’t reach my speaker right now, so please check the connection.'
            ]
        else:
            assert len(speaker.spoken) == 1
            if failure == 'locked':
                assert speaker.spoken == [
                    'My memory is busy right now, so please try again in a moment.'
                ]
                assert not pipeline.brain.history
        locker.rollback()
        speaker.available = True
        text[0] = 'time'
        turn(pipeline)
        assert speaker.spoken[-1].startswith('It is ')
    finally:
        locker.close()
        memory.close()


def test_mock_microphone_disconnect_reopens(monkeypatch):
    import sys

    class Disconnected(Exception):
        pass

    class Stream:
        active = False

        def __init__(self, frames):
            self.frames = iter(frames)
            self.closed = False

        def start(self):
            self.active = True

        def abort(self):
            self.active = False

        def close(self):
            self.closed = True

        def read(self, count):
            frame = next(self.frames)
            if frame is None:
                raise Disconnected()
            return frame, False

    broken, fixed = Stream([LOUD, None]), Stream([LOUD, LOUD, QUIET])
    streams = iter([broken, fixed])
    monkeypatch.setitem(
        sys.modules,
        'sounddevice',
        SimpleNamespace(
            PortAudioError=Disconnected,
            check_input_settings=lambda **_: None,
            RawInputStream=lambda **_: next(streams),
        ),
    )
    monkeypatch.setattr('rover.audio.capture.time.sleep', lambda _: None)
    memory = Memory(':memory:')
    try:
        pipeline, speaker, _ = voice(memory, ['time'])
        run_microphone(pipeline, stop=lambda: len(speaker.spoken) == 2)
        assert speaker.spoken[0] == (
            'I can’t hear you right now, so please reconnect my microphone.'
        )
        assert speaker.spoken[1].startswith('It is ')
        assert broken.closed and fixed.closed
    finally:
        memory.close()


def test_simulated_1000_turn_soak(tmp_path):
    path = tmp_path / 'soak.db'
    memory = Memory(path)
    pipeline, speaker, _ = voice(memory, ['time'])
    pipeline.diagnostics = None

    def bytes_on_disk():
        return sum(p.stat().st_size for p in Path(tmp_path).glob('soak.db*'))

    try:
        # Warm the fixture and retention window before sampling steady-state growth.
        for _ in range(110):
            turn(pipeline)
            speaker.spoken.clear()
        memory.db.execute('PRAGMA wal_checkpoint(TRUNCATE)')
        disk_before = bytes_on_disk()
        tracemalloc.start()
        before = tracemalloc.get_traced_memory()[0]
        for _ in range(1000):
            turn(pipeline)
            assert speaker.spoken[-1].startswith('It is ')
            speaker.spoken.clear()
        current, peak = tracemalloc.get_traced_memory()
        tracemalloc.stop()
        disk_hot = bytes_on_disk()
        memory.db.execute('PRAGMA wal_checkpoint(TRUNCATE)')
        disk_after = bytes_on_disk()
        print(
            f'simulated 1000 turns: Python retained delta={current - before} bytes, '
            f'peak={peak} bytes, SQLite footprint growth={disk_after - disk_before} bytes '
            f'after checkpoint ({disk_hot - disk_before} bytes before checkpoint)'
        )
        assert len(memory.conversation('default', 1000)) == 200
        assert len(pipeline.brain.history) == 12
        assert current - before < 512_000
        assert disk_after - disk_before < 128_000
    finally:
        if tracemalloc.is_tracing():
            tracemalloc.stop()
        memory.close()


def test_mock_immediate_turn_stays_offline_until_both_providers_leave_cooldown(monkeypatch):
    clock = [0.0]
    calls = []
    models = [Gemini('mock', name) for name in ('primary', 'backup')]

    def stream(model):
        def attempt(*args, **kwargs):
            calls.append(model.model)
            if clock[0] < 30:
                raise HTTPError('https://example.invalid', 429, '', {}, None)
            yield 'I can answer again.'

        return attempt

    for model in models:
        monkeypatch.setattr(model, 'reply_stream', stream(model))
    provider = FallbackProvider(models[0], clock=lambda: clock[0], secondary=models[1])
    memory = Memory(':memory:')
    try:
        pipeline, speaker, _ = voice(memory, [QUESTION], provider)
        turn(pipeline)
        turn(pipeline)
        assert calls == ['primary', 'backup']
        assert speaker.spoken == [
            'I couldn’t get an answer to that right now.',
            'I’m stuck on that one.',
        ]
        clock[0] = 30
        turn(pipeline)
        assert calls == ['primary', 'backup', 'primary']
        assert speaker.spoken[-1] == 'I can answer again.'
    finally:
        memory.close()
