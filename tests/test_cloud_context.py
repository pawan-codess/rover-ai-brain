"""What the cloud model is told and given on every turn."""

import json
from contextlib import closing
from datetime import datetime

from rover import Brain, Memory
from rover.config import Config
from rover.providers import FallbackProvider

CONFIG = Config()
NINE_AM = datetime(2026, 2, 3, 9, tzinfo=CONFIG.timezone).timestamp()


class Recorder:
    def __init__(self):
        self.histories = []

    def reply(self, history):
        self.histories.append(history)
        return 'Sure.'


def prompt_data(prompt):
    return json.loads(prompt.rsplit('Data: ', 1)[1])


def ask(brain, text):
    provider = FallbackProvider(Recorder())
    brain.provider = provider
    assert brain.respond(text) == 'Sure.'
    return provider.prompt


def test_cloud_always_knows_name_facts_reminders_and_weekday():
    with closing(Memory(':memory:')) as memory:
        brain = Brain(memory, config=CONFIG, clock=lambda: NINE_AM)
        brain.respond('My name is Pawan')
        brain.respond('My favorite food is momo')
        brain.respond('Remind me to study at 7 pm')
        prompt = ask(brain, 'What should I do tonight?')
    data = prompt_data(prompt)
    assert ['name', 'Pawan'] in data['facts'] and ['favorite food', 'momo'] in data['facts']
    assert data['upcoming_reminders'] == [
        {'task': 'study', 'when': '2026-02-03 19:00:00 +0545', 'daily': False}
    ]
    assert 'Tuesday, 2026-02-03 09:00:00 +0545' in prompt


def test_cloud_is_told_about_speech_errors_speaking_and_what_it_cannot_do():
    with closing(Memory(':memory:')) as memory:
        prompt = ask(Brain(memory, config=CONFIG), 'hello there friend')
    for rule in (
        'speech recognition',
        'misheard',
        'without markdown, lists, emoji or links',
        'cannot set, change or cancel reminders',
        'was not done',
        'Remind me to drink water in 15 minutes',
    ):
        assert rule in prompt


def test_guests_send_no_personal_data_to_the_cloud():
    with closing(Memory(':memory:')) as memory:
        brain = Brain(memory, config=CONFIG, clock=lambda: NINE_AM)
        brain.respond('My name is Pawan')
        brain.respond('Remind me to study at 7 pm')
        brain.set_user(None)
        data = prompt_data(ask(brain, 'What should I do tonight?'))
    assert data['facts'] == [] and data['upcoming_reminders'] == []


def test_cloud_facts_are_bounded_and_skip_secrets():
    with closing(Memory(':memory:')) as memory:
        brain = Brain(memory, config=CONFIG)
        for index in range(30):
            memory.remember(f'pet {index}', f'cat {index}')
        memory.remember('wifi password', 'hunter2')
        data = prompt_data(ask(brain, 'Tell me about pet 3'))
    keys = [key for key, _ in data['facts']]
    assert len(keys) <= 15 and 'pet 3' in keys and 'wifi password' not in keys
