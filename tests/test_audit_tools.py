import pytest

from rover import Brain, Memory
from rover.text_normalize import normalize_command, validate_reply


def test_natural_commands():
    assert normalize_command(' Please tell me the time! ') == 'time'
    assert normalize_command('turn your head left please') == 'look left'
    assert normalize_command('do not stop') == 'do not stop'


def test_invalid_response():
    for value in (None, [], '', '  '):
        with pytest.raises(ValueError):
            validate_reply(value)
    assert validate_reply('x' * 3000) == 'x' * 2000


def test_long_input_no_action():
    memory = Memory(':memory:')
    try:
        brain = Brain(memory)
        assert 'shorten' in brain.respond('look left' + ' ' * 2001 + 'no')
        assert brain.respond('Please tell me the time!').startswith('It is ')
    finally:
        memory.close()
