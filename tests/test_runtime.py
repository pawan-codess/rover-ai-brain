import io
import json

import pytest

from rover.providers import LocalLLM
from rover.runtime import deliver_due, text_loop


def test_local_request(monkeypatch):
    class Opener:
        def open(self, req, timeout):
            assert req.full_url == 'http://127.0.0.1:8080/v1/chat/completions'
            data = json.loads(req.data)
            assert data['messages'][-2]['role'] == 'assistant'
            assert data['max_tokens'] == 128
            return io.BytesIO(b'{"choices":[{"message":{"content":"Hello"}}]}')

    monkeypatch.setattr('urllib.request.build_opener', lambda *args: Opener())
    assert LocalLLM().reply([('model', 'Hi'), ('user', 'Hello')]) == 'Hello'


def test_reminder_delivery():
    class Companion:
        def __init__(self):
            self.acked = []

        def due(self):
            return [(1, 'study')]

        def acknowledge(self, key):
            self.acked.append(key)

    c = Companion()
    with pytest.raises(RuntimeError):
        deliver_due(c, lambda label: (_ for _ in ()).throw(RuntimeError()))
    assert c.acked == []
    output = []
    deliver_due(c, output.append)
    assert output == ['study'] and c.acked == [1]


def test_text_loop():
    class Companion:
        def due(self):
            return []

    class Brain:
        companion = Companion()

        def respond(self, text):
            return text.upper()

    inputs = iter(['hello', 'quit'])
    output = []
    text_loop(Brain(), lambda prompt: next(inputs), output.append)
    assert output == ['ROVER: HELLO']


def test_next_prompt_follows_reply_and_eof():
    from rover import Brain, Memory

    memory = Memory(':memory:')
    events = []

    def read(prompt):
        events.append(prompt)
        if len(events) == 1:
            return 'help'
        raise EOFError

    try:
        text_loop(Brain(memory), read, events.append)
        assert events[0] == events[2] == 'You: '
        assert 'Clear history' in events[1]
    finally:
        memory.close()
