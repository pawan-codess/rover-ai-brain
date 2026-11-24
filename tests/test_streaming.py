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
