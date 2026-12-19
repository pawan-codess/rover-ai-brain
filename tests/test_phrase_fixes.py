"""Regression tests for the phrase and reminder bugs found in the November review."""

from contextlib import closing
from datetime import datetime

import pytest

from rover import Brain, Memory
from rover.config import Config
from rover.interfaces import UserRecognized
from rover.runtime import deliver_due

CONFIG = Config()
NINE_AM = datetime(2026, 2, 3, 9, tzinfo=CONFIG.timezone).timestamp()


@pytest.fixture
def brain():
    with closing(Memory(':memory:')) as memory:
        yield Brain(memory, config=CONFIG, clock=lambda: NINE_AM)


@pytest.mark.parametrize(
    'text',
    [
        "I'm going to kill myself",
        "I'm gonna kill myself",
        'I wanna die',
        "I'm planning to end my life",
        "I don't want to be alive anymore",
    ],
)
def test_crisis_phrasings_get_crisis_reply(brain, text):
    assert brain.respond(text).startswith('You matter')


@pytest.mark.parametrize('text', ['I might die if I fail this exam', 'I will die of boredom'])
def test_figures_of_speech_are_not_crises(brain, text):
    assert 'You matter' not in brain.respond(text)


@pytest.mark.parametrize(
    'text, expected',
    [
        ('Remind me to study at 5 p.m.', 'remind you to study at 5:00 pm'),
        ('Remind me to study at 5:30 p.m.', 'remind you to study at 5:30 pm'),
        ('Every day at 8 a.m. remind me to stretch', 'remind you to stretch every day at 8:00 am'),
        ('Set an alarm for 6 a.m.', 'remind you to check your alarm at 6:00 am tomorrow'),
        ('Set a reminder to study at 7 pm', 'remind you to study at 7:00 pm'),
        ('Remind me to drink water in fifteen minutes', 'remind you to drink water in 15 minutes'),
        (
            'Remind me to drink water in forty-five minutes',
            'remind you to drink water in 45 minutes',
        ),
    ],
)
def test_reminder_phrasings_are_saved(brain, text, expected):
    assert expected in brain.respond(text)
    assert brain.respond('list reminders') != 'No reminders.'


def test_reminder_with_only_a_time_asks_for_the_task(brain):
    assert brain.respond('Set a reminder for 7 p.m.') == 'What should I remind you about?'
    assert brain.respond('study') == 'Okay, I’ll remind you to study at 7:00 pm.'


@pytest.mark.parametrize('text', ['What are my reminders?', 'List my reminders'])
def test_reminder_list_phrasings(brain, text):
    brain.respond('Remind me to eat at 6 pm')
    assert brain.respond(text) == '1: eat, at 6:00 pm.'


@pytest.mark.parametrize(
    'text',
    [
        'My head is killing me',
        'My friend is coming over today',
        'My laptop is really slow, can you help?',
    ],
)
@pytest.mark.parametrize('voice', [False, True])
def test_everyday_my_sentences_are_conversation(brain, text, voice):
    answer = brain.respond(text, speak=(lambda _: None) if voice else None)
    assert answer != "Got it. I'll remember that." and not answer.startswith('Did I get that')
    assert brain.memory.facts('default') == []


@pytest.mark.parametrize(
    'text, fact',
    [
        ('My name is Pawan', ('name', 'Pawan')),
        ('My favorite food is momo', ('favorite food', 'momo')),
        ('Remember that the keys are in the drawer', ('note the keys are in the', None)),
        ('Remember my head is killing me', ('head', 'killing me')),
    ],
)
def test_real_facts_still_save(brain, text, fact):
    assert brain.respond(text) == "Got it. I'll remember that."
    key, value = brain.memory.facts('default')[0]
    assert key == fact[0] and value in (fact[1], text.removeprefix('Remember that '))


def test_default_reminder_reaches_the_recognized_user_once():
    clock = [NINE_AM]
    with closing(Memory(':memory:')) as memory:
        brain = Brain(memory, config=CONFIG, clock=lambda: clock[0])
        brain.respond('Remind me to drink water in 1 minute')
        brain.handle_event(UserRecognized('sita'))
        brain.respond('Remind me to call home in 1 minute')
        brain.handle_event(UserRecognized('pawan'))
        clock[0] += 120
        spoken = []
        deliver_due(brain.companion, spoken.append)
        assert spoken == ['drink water']
        deliver_due(brain.companion, spoken.append)
        assert spoken == ['drink water']
        brain.handle_event(UserRecognized('sita'))
        deliver_due(brain.companion, spoken.append)
        assert spoken == ['drink water', 'call home']


def test_unknown_face_still_hears_no_default_reminder():
    # Owner decision (2026-12-19): reminders stay private while the face is unknown.
    clock = [NINE_AM]
    with closing(Memory(':memory:')) as memory:
        brain = Brain(memory, config=CONFIG, clock=lambda: clock[0])
        brain.respond('Remind me to take medicine in 1 minute')
        brain.handle_event(UserRecognized(None))
        clock[0] += 120
        assert brain.companion.due() == []
