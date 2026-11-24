import io
import json

from rover import Brain, Memory
from runtime import LocalLLM
from providers import speak_stream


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
