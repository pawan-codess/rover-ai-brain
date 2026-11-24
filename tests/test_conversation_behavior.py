import pytest

from rover import Brain, Memory
from rover.timeparse import NUMBERS, parse_time


@pytest.fixture
def brain(tmp_path):
    memory = Memory(tmp_path / 'state.db')
    try:
        yield Brain(memory, clock=lambda: 0)
    finally:
        memory.close()


@pytest.mark.parametrize('amount', list(NUMBERS))
def test_duration_words(brain, amount):
    when, daily = parse_time(f'in {amount} minutes', brain.config.local_time(0))
    assert (when, daily) == (NUMBERS[amount] * 60, False)


@pytest.mark.parametrize(
    ('request_text', 'answer', 'expected'),
    [
        ('Remind me at 5 to eat.', 'pm', 'remind you to eat at 5:00 pm'),
        ('Remind me at 5 to eat.', '5 pm', 'remind you to eat at 5:00 pm'),
        ('Every day at 9 remind me to eat.', 'am', 'remind you to eat every day at 9:00 am'),
        ('Wake me up at 6.', 'am', 'wake you up at 6:00 am'),
    ],
)
def test_ambiguous_hour_requires_reply(brain, request_text, answer, expected):
    assert brain.respond(request_text) == 'AM or PM?'
    assert brain.respond('List reminders.') == 'No reminders.'
    assert brain.respond(request_text) == 'AM or PM?'
    assert expected in brain.respond(answer)
    assert brain.respond('Cancel reminder 1.') == 'Reminder cancelled.'


def test_alarm_and_reminder_word_followup(brain):
    assert '8:00 pm' in brain.respond('Set an alarm for 8 pm.')
    assert brain.respond('Remind me to stretch.') == 'When should I remind you?'
    assert '5:55 am' in brain.respond('Make it ten minutes.')


@pytest.mark.parametrize('preset', ['friendly', 'concise', 'playful'])
def test_joke_rotation(brain, preset):
    brain.respond(f'Personality {preset}')
    jokes = [brain.respond('Tell me another joke') for _ in range(6)]
    assert len(set(jokes[:5])) == 5
    assert all(first != second for first, second in zip(jokes, jokes[1:]))
