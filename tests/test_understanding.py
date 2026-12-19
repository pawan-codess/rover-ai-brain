"""Offline understanding of everyday and misheard spoken wording."""

from contextlib import closing
from datetime import datetime

import pytest

from rover import Brain, Memory
from rover.config import Config
from rover.text_normalize import normalize_command
from rover.timeparse import as_timing, normalize_time_words

CONFIG = Config()
NINE_AM = datetime(2026, 2, 3, 9, tzinfo=CONFIG.timezone).timestamp()


@pytest.fixture
def brain():
    with closing(Memory(':memory:')) as memory:
        yield Brain(memory, config=CONFIG, clock=lambda: NINE_AM)


@pytest.mark.parametrize(
    'spoken, written',
    [
        ('at 5 p.m.', 'at 5 pm'),
        ('15 mins', '15 minutes'),
        ('15min', '15 minutes'),
        ('two hrs', 'two hours'),
        ('after 15 minutes', 'in 15 minutes'),
        ('20 minutes from now', 'in 20 minutes'),
        ('in an hour from now', 'in an hour'),
        ('half past seven', '7:30'),
        ('quarter past 7', '7:15'),
        ('quarter to one', '12:45'),
        ('at 7.30', 'at 7:30'),
        ('at 5 pm tomorrow', 'tomorrow at 5 pm'),
        ('take a min break', 'take a min break'),
        ('after dinner', 'after dinner'),
    ],
)
def test_time_words(spoken, written):
    assert normalize_time_words(spoken) == written


@pytest.mark.parametrize(
    'answer, timing',
    [
        ('Seven', 'at Seven'),
        ('10 minutes', 'in 10 minutes'),
        ('for 7 pm', 'at 7 pm'),
        ('7 tonight', 'at 7 tonight'),
        ('make it 10 minutes', 'in 10 minutes'),
        ('study', None),
    ],
)
def test_bare_answers_become_timings(answer, timing):
    assert as_timing(answer) == timing


@pytest.mark.parametrize(
    'spoken, command',
    [
        ('Hey Rover, what time is it?', 'time'),
        ("What's the time right now?", 'time'),
        ('Can you please tell me the time?', 'time'),
        ('Um, what is the time', 'time'),
        ('Well, what time is it now?', 'time'),
        ("What's today's date?", 'what is the date'),
        ('Could you show me my reminders please', 'list reminders'),
        ('Do I have any reminders?', 'list reminders'),
        ('Rover, list my reminders', 'list reminders'),
        ('So, set the reminder for 7pm.', 'set a reminder for 7pm'),
        ('I want to set a reminder', 'remind me'),
        ("Don't let me forget to take my pills at 9 pm", 'remind me to take my pills at 9 pm'),
        ('Delete reminder one.', 'cancel reminder 1'),
        ('remove the reminder number 3', 'cancel reminder 3'),
        ('Look to the left', 'look left'),
        ('Look straight ahead', 'look center'),
        ('Stop it', 'stop moving'),
        ('Smile for me', 'display happy expression'),
        ('Who built you?', 'who made you'),
        ('Hey Rover.', 'Hey'),
        ('Rover', 'hello'),
    ],
)
def test_spoken_variants_reach_one_command(spoken, command):
    assert normalize_command(spoken) == command


@pytest.mark.parametrize(
    'text',
    [
        'Robot vacuum is loud',
        'Well done',
        'I want to stop',
        'do not stop',
        "My dog's name is Rover",
        'Thanks, buddy',
    ],
)
def test_ordinary_sentences_are_left_alone(text):
    assert normalize_command(text) == text


def test_renamed_robot_is_also_an_address():
    assert normalize_command('Milo, what time is it', 'Milo') == 'time'


@pytest.mark.parametrize(
    'turns, last',
    [
        (['Remind me to drink water after 15 minutes.'], 'drink water in 15 minutes'),
        (['Set the reminder for 7pm.', 'study'], 'study at 7:00 pm'),
        (['Set a reminder.', 'study', 'Seven.', 'pm'], 'study at 7:00 pm'),
        (['Remind me to study', 'half past seven', 'pm'], 'study at 7:30 pm'),
        (['Remind me to call mom at 5 pm tomorrow'], 'call mom at 5:00 pm tomorrow'),
        (['Remind me to study at 7 tonight'], 'study at 7:00 pm'),
        (['Remind me about the meeting at 5 pm'], 'remind you about the meeting at 5:00 pm'),
        (['Set a reminder for tomorrow at 9 am', 'call mom'], 'call mom at 9:00 am tomorrow'),
        (['Hey Rover, remind me to stretch 20 mins from now'], 'stretch in 20 minutes'),
    ],
)
def test_reminders_from_the_voice_test(brain, turns, last):
    for text in turns:
        answer = brain.respond(text)
    assert last in answer


def test_clock_times_are_confirmed_as_clock_times(brain):
    assert (
        brain.respond('Remind me to eat at 9:30 am') == 'Okay, I’ll remind you to eat at 9:30 am.'
    )


def test_reminder_list_is_easy_to_hear(brain):
    brain.respond('Remind me to stretch in 10 minutes')
    brain.respond('Every day at 8 am remind me to take medicine')
    assert brain.respond('What are my reminders?') == (
        '1: stretch, at 9:10 am.\n2: take medicine, every day at 8:00 am.'
    )
    assert brain.respond('Delete reminder one') == 'Reminder cancelled.'


@pytest.mark.parametrize(
    'text',
    ['You remind me of my brother', 'Can you remind me what we talked about?'],
)
def test_remind_me_in_conversation_is_not_a_reminder(brain, text):
    assert 'Choose a time' not in brain.respond(text)
    assert brain.respond('list reminders') == 'No reminders.'


def test_unclear_reminder_offline_gets_a_hint(brain):
    assert brain.respond('Set an alarm').startswith('I didn’t understand that reminder.')


def test_names_and_identity_with_fillers(brain):
    assert brain.respond('Um, my name is Pawan.') == "Got it. I'll remember that."
    assert brain.respond('Who am I?') == 'Pawan'
    assert brain.respond('Do you know my name?') == 'Pawan'
    assert brain.respond('Hey Rover.') == 'Hi, Pawan!'
    assert brain.respond('Who built you?').endswith('built by the RoboCompanion project team.')


def test_offline_reads_facts_back_only_for_questions(brain):
    brain.respond('My favorite food is momo')
    assert brain.respond('What food do I like?') == 'I remember: favorite food: momo'
    assert 'momo' not in brain.respond('I love food')
