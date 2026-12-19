import pytest

from rover import Brain, Memory
from rover.smalltalk import UNREACHABLE_REPLY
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
    assert 'in 10 minutes' in brain.respond('Make it ten minutes.')


@pytest.mark.parametrize('preset', ['friendly', 'concise', 'playful'])
def test_joke_rotation(brain, preset):
    brain.respond(f'Personality {preset}')
    jokes = [brain.respond('Tell me another joke') for _ in range(6)]
    assert len(set(jokes[:5])) == 5
    assert all(first != second for first, second in zip(jokes, jokes[1:]))


def test_laptop_reported_phrases(brain):
    assert (
        brain.respond('Can you remember person named Dina is goated?')
        == "Got it. I'll remember that."
    )
    assert 'Dina is goated' in brain.respond('What do you remember about me?')
    assert (
        brain.respond('Remember that my favourite food is momo.') == "Got it. I'll remember that."
    )
    assert brain.respond('What’s my favourite food?') == 'momo'
    assert 'keep you company' in brain.respond('Are you happy?')
    assert 'set reminders' in brain.respond('What can you do for me?')
    assert 'remind you that Dina is the goat' in brain.respond(
        'Remind me in 2 minutes that Dina is the goat'
    )


def test_clock_reply_needs_meridiem_and_preserves_minutes(brain):
    assert brain.respond('2:05').startswith('What would you like')
    assert brain.respond('Remind me to study') == 'When should I remind you?'
    assert brain.respond('2:05') == 'AM or PM?'
    assert '2:05 pm' in brain.respond('pm')
    assert '2:05 am' in brain.respond('Remind me at 02:05 to study')
    assert brain.respond('Remind me that Dina is the goat') == 'When should I remind you?'
    assert 'remind you that Dina is the goat' in brain.respond('in two minutes')


def test_cloud_unavailable_answers_basic_identity_without_stock_prefix(brain):
    from rover.providers import FallbackProvider

    class MockUnavailable:
        def reply(self, history):
            raise TimeoutError()

    brain.provider = FallbackProvider(MockUnavailable())
    assert brain.respond('What are you?') == 'I’m ROVER, your desk companion.'
    assert brain.respond('Who was Einstein?') == UNREACHABLE_REPLY


def test_reminder_draft_keeps_label_through_unrecognized_spoken_time(brain):
    assert 'what should I remind' in brain.respond('Can you remind me of something?')
    assert brain.respond('Going to the gym.') == 'When should I remind you?'
    assert 'catch the time' in brain.respond('At full clock in the evening.')
    assert 'go to the gym at 4:00 pm' in brain.respond("At four o'clock in the evening.")
    assert 'go to the gym' in brain.respond('List reminders')


def test_reminder_draft_time_first_can_be_corrected_or_cancelled(brain):
    brain.respond('Can you remind me of something?')
    assert brain.respond('At five.') == 'AM or PM?'
    assert 'What should I' in brain.respond('pm')
    assert 'What should I' in brain.respond('Actually at six in the evening.')
    assert 'study at 6:00 pm' in brain.respond('Study.').lower()
    brain.respond('Can you remind me of something?')
    brain.respond('At seven in the evening.')
    assert 'dropped' in brain.respond('Cancel that.')
    assert 'at 7:00' not in brain.respond('List reminders')


def test_one_turn_spoken_hour_requires_meridiem(brain):
    assert brain.respond('Remind me to go to the gym at five.') == 'AM or PM?'
    assert brain.respond('List reminders') == 'No reminders.'
    assert 'go to the gym at 5:00 pm' in brain.respond('Remind me to go to the gym at five pm.')


def test_voice_name_requires_confirmation_and_discards_unconfirmed_transcript(brain):
    brain.respond('My name is Existing Name')
    assert 'Bowen' in brain.respond_voice('My name is Bowen', lambda _: None)
    assert brain.memory.recall('name') == 'Existing Name'
    assert 'Bowen' not in str(brain.history)
    assert 'spell' in brain.respond_voice('No', lambda _: None)
    answer = brain.respond_voice('Spell P A W A N space D A H A L.', lambda _: None)
    assert 'Pawan Dahal' in answer
    assert brain.memory.recall('name') == 'Existing Name'
    assert 'remember' in brain.respond_voice('Yes.', lambda _: None)
    assert brain.memory.recall('name') == 'Pawan Dahal'


def test_voice_fact_cancel_and_text_edit(brain):
    brain.respond_voice('My name is Bowen', lambda _: None)
    assert 'unchanged' in brain.respond_voice('Cancel', lambda _: None)
    assert brain.memory.recall('name') is None
    brain.respond('Remember name = Pawan Dahal')
    assert brain.respond('What is my name?') == 'Pawan Dahal'


def test_simple_courtesy_does_not_call_cloud(brain):
    class Cloud:
        def reply(self, history):
            raise AssertionError('Local courtesy made a cloud request')

    brain.provider = Cloud()
    for text in ('Thank you', 'What is your name?', 'Good morning', "I'm going to eat"):
        assert brain.respond(text)
