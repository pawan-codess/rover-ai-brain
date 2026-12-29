from contextlib import closing

from rover import Brain, Memory
from rover.audio.wake import default_wake_model, wake_phrase
from rover.identity import IDENTITY
from rover.providers import system_prompt


def test_system_prompt_states_fact_based_identity_and_limits():
    prompt = system_prompt('Milo', 'friendly', 'today', [])
    assert prompt.split('\n\n', 1)[0] == IDENTITY
    assert len(IDENTITY.split()) < 80
    for fact in (
        'spoken voice of ROVER',
        'remember facts',
        'set reminders',
        'tell the time',
        'exact user commands',
        'see, browse, play music',
        'weather',
        'unsupported',
    ):
        assert fact in IDENTITY
    assert 'Your name is Milo.' in prompt


def test_offline_punctuation_and_name_do_not_change_wake_word(monkeypatch):
    monkeypatch.delenv('ROVER_WAKE_MODEL', raising=False)
    before = default_wake_model()
    assert wake_phrase(before) == 'Hey Rover'
    with closing(Memory(':memory:')) as memory:
        brain = Brain(memory)
        assert brain.respond('Are you a robot?!') == (
            'Yes, I’m ROVER, a small tabletop companion robot.'
        )
        assert brain.respond('What is your name?') == 'I’m ROVER.'
        assert brain.respond('Who made you?') == (
            'I’m ROVER, built by fourth-year computer engineering students at '
            'Kathmandu Engineering College.'
        )
        brain.respond('Call yourself Milo.')
        assert brain.respond('What is your name?!') == 'I’m Milo.'
        assert brain.respond('Are you a robot?').startswith('Yes, I’m Milo,')
        assert brain.respond('Who made you!').startswith('I’m Milo,')
        assert default_wake_model() == before
        assert wake_phrase(default_wake_model()) == 'Hey Rover'
