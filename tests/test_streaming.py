import io
import json

from rover import Brain, Memory
from rover.providers import LocalLLM, speak_stream


def test_mock_stream_interrupted_after_first_sentence(monkeypatch):
    class Opener:
        def open(self, request, timeout):
            assert json.loads(request.data)['stream'] is True
            return io.BytesIO(
                b'data: {"choices":[{"delta":{"content":"Hello. An"}}]}\n'
                b'data: {"choices":[{"delta":{"content":" unfinished"}}]}\n'
                b'data: invalid\n'
            )

    monkeypatch.setattr('urllib.request.build_opener', lambda *args: Opener())
    memory = Memory(':memory:')
    try:
        brain = Brain(memory, LocalLLM())
        spoken = []
        assert brain.respond_voice('Test', spoken.append) == 'Hello.'
        assert spoken == ['Hello.']
        assert memory.conversation('default', 1)[-1] == ('model', 'Hello.')
    finally:
        memory.close()


def test_mock_stream_speaks_before_reading_rest():
    spoken = []

    def stream():
        yield 'First sent'
        yield 'ence. Sec'
        assert spoken == ['First sentence.']
        yield 'ond sentence.'

    assert speak_stream(stream(), spoken.append) == 'First sentence. Second sentence.'


def test_mock_gemini_partial_stream_does_not_replay_or_fallback(monkeypatch):
    from rover.providers import FallbackProvider, Gemini

    def open_mock(request, timeout):
        assert request.full_url.endswith(':streamGenerateContent?alt=sse')
        return io.BytesIO(
            b'data: {"candidates":[{"content":{"parts":[{"text":"First sentence. And "}]}}]}\n'
            b'data: invalid\n'
        )

    monkeypatch.setattr('urllib.request.urlopen', open_mock)
    provider = FallbackProvider(Gemini('test-key', 'gemini-3.1-flash-lite'))
    diagnostics, spoken = [], []
    provider.diagnostics = lambda _, message: diagnostics.append(message)
    memory = Memory(':memory:')
    try:
        brain = Brain(memory, provider)
        assert brain.respond_voice('Tell me something', spoken.append) == 'First sentence.'
    finally:
        memory.close()
    assert spoken == ['First sentence.']
    assert provider.failures == 1
    assert any('stream interrupted' in message for message in diagnostics)


def test_mock_gemini_failure_before_audio_reports_offline_fallback(monkeypatch):
    from rover.providers import FallbackProvider, Gemini

    monkeypatch.setattr('urllib.request.urlopen', lambda *_a, **_kw: io.BytesIO(b'data: invalid\n'))
    provider = FallbackProvider(Gemini('test-key', 'gemini-3.1-flash-lite'))
    events = []
    memory = Memory(':memory:')
    try:
        brain = Brain(memory, provider)
        brain.diagnostics = provider.diagnostics = lambda event, message: events.append(
            (event, message)
        )
        brain.respond_voice('hello', lambda _: None)
        assert brain.last_response_backend == 'offline rules'
        assert ('fallback', 'Using offline replies.') in events
    finally:
        memory.close()


def test_mock_network_reads_while_playback_is_still_active():
    from threading import Event, get_ident

    from rover.providers import timed_stream

    playing = Event()
    second_read = Event()
    owner = get_ident()
    played = []

    def deltas():
        assert get_ident() != owner
        yield 'First sentence.'
        if not playing.wait(1):
            raise TimeoutError('Playback did not start.')
        second_read.set()
        yield ' Second sentence.'

    def speak(phrase):
        assert get_ident() == owner
        if not played:
            playing.set()
            assert second_read.wait(1), 'Network reads stalled during playback'
        played.append(phrase)

    assert timed_stream(deltas(), speak, 'mock') == 'First sentence. Second sentence.'
    assert played == ['First sentence.', 'Second sentence.']


def test_mock_first_phrase_deadline_does_not_wait_for_socket(monkeypatch):
    import time
    from threading import Event

    from rover.providers import FallbackProvider, Gemini

    opened = Event()
    release = Event()
    completed = Event()

    def open_mock(*args, **kwargs):
        opened.set()
        release.wait(2)
        completed.set()
        return io.BytesIO(b'data: invalid\n')

    monkeypatch.setattr('urllib.request.urlopen', open_mock)
    provider = FallbackProvider(Gemini('test-key', 'gemini-3.1-flash-lite', timeout=0.08))
    try:
        started = time.monotonic()
        assert provider.cloud_reply([('user', 'question')], lambda _: None) is None
        assert time.monotonic() - started < 1
        assert opened.wait(1)
        assert not completed.is_set()
        assert provider.retry_at > time.monotonic()
    finally:
        release.set()
    assert completed.wait(1)


def test_short_sentences_in_one_chunk_are_spoken_together():
    spoken = []
    reply = "I'm doing alright. How's your afternoon going?"
    assert speak_stream(iter([reply]), spoken.append) == reply
    assert spoken == [reply]


def test_mock_stream_worker_closes_iterator_after_playback_error():
    from threading import Event

    import pytest

    from rover.providers import StreamPlaybackError, timed_stream

    released = Event()
    closed = Event()

    def deltas():
        try:
            yield 'A complete sentence.'
            released.wait(1)
            yield 'Another sentence.'
        finally:
            closed.set()

    def broken_output(_):
        raise RuntimeError('output device failed')

    try:
        with pytest.raises(StreamPlaybackError):
            timed_stream(deltas(), broken_output, 'mock')
    finally:
        released.set()
    assert closed.wait(1)
