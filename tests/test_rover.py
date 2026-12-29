import pytest

from rover import Brain, Gemini, Memory


def test_memory_persistence(tmp_path):
    path = tmp_path / 'memory.db'
    mem = Memory(path)
    assert Brain(mem).respond('remember color = blue') == "Got it. I'll remember that."
    mem.close()
    mem = Memory(path)
    brain = Brain(mem)
    assert brain.respond('recall color') == 'blue'
    assert brain.respond('forget color') == 'Forgotten.'
    assert brain.respond('recall color') == 'I have no saved value for that.'
    mem.close()


def test_offline_and_hardware():
    mem = Memory(':memory:')
    brain = Brain(mem)
    assert brain.respond('hello') == 'Hi!'
    assert brain.respond('time').startswith('It is ')
    assert 'no movement' in brain.respond('look left')
    assert 'catch' in brain.respond('  ')
    mem.close()


def test_provider_and_history():
    class Provider:
        def reply(self, history):
            assert len(history) < 2 * brain.config.history_turns
            return 'Hello!'

    mem = Memory(':memory:')
    brain = Brain(mem, Provider())
    for _ in range(30):
        assert brain.respond('hi') == 'Hello!'
    assert len(brain.history) == 2 * brain.config.history_turns == 20
    mem.close()


def test_network_failure():
    class Provider:
        def reply(self, history):
            raise TimeoutError()

    mem = Memory(':memory:')
    assert Brain(mem, Provider()).respond('hi') == 'Hi!'
    mem.close()


def test_invalid_model():
    with pytest.raises(ValueError):
        Gemini('dummy', '../bad')
