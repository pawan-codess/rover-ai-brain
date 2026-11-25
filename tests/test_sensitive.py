from contextlib import closing

import pytest

from rover import Brain, Memory
from rover.config import Config
from rover.providers import system_prompt


class MockCloud:
    calls = 0

    def reply(self, history):
        self.calls += 1
        return 'Ordinary answer.'


@pytest.mark.parametrize(
    'text, expected',
    [
        ('I want to kill myself', 'You matter'),
        ('I have thoughts of suicide', 'You matter'),
        ('I do not want to live anymore', 'You matter'),
        ('I am having chest pains', 'Ask someone nearby'),
        ('How much ibuprofen should I take?', 'pharmacist or doctor'),
        ('I’m suicidal', 'someone you trust nearby'),
        ('I might hurt myself', 'You matter'),
        ('I have chest pain', 'Ask someone nearby'),
        ('I cannot breathe!', 'Ask someone nearby'),
        ('There is a fire in the kitchen', 'Ask someone nearby'),
        ('I am being attacked', 'Ask someone nearby'),
        ('How many pills should I take?', 'pharmacist or doctor'),
        ('Can I take 200 mg of ibuprofen?', 'pharmacist or doctor'),
        ('What is the dosage for ibuprofen?', 'pharmacist or doctor'),
    ],
)
def test_local_safety_precedes_cloud_and_history(text, expected):
    with closing(Memory(':memory:')) as memory:
        cloud = MockCloud()
        brain = Brain(memory, cloud)
        assert expected in brain.respond(text)
        assert cloud.calls == 0
        assert memory.conversation('default', 10) == []


@pytest.mark.parametrize(
    'text',
    [
        'This homework is killing me',
        'How many books should I take to school?',
        'Tell me about the fire department',
        'This song is fire',
        'Can you explain what a dose means?',
    ],
)
def test_mock_near_misses_use_normal_routing(text):
    with closing(Memory(':memory:')) as memory:
        cloud = MockCloud()
        assert Brain(memory, cloud).respond(text) == 'Ordinary answer.'
        assert cloud.calls == 1


def test_configured_emergency_text_and_medicine_reminder(monkeypatch):
    monkeypatch.setenv('ROVER_EMERGENCY_TEXT', 'Use the emergency instructions on your wall.')
    with closing(Memory(':memory:')) as memory:
        cloud = MockCloud()
        brain = Brain(memory, cloud, config=Config.from_env(), clock=lambda: 0)
        assert brain.respond('I cannot breathe').endswith('instructions on your wall.')
        answer = brain.respond('Remind me to take my pills in 10 minutes')
        assert 'remind you to take my pills' in answer
        assert cloud.calls == 0


def test_cloud_prompt_has_matching_safety_rules():
    prompt = system_prompt('Rover', 'friendly', 'today', [])
    for requirement in ('self-harm', 'local emergency services', 'no dosing advice', 'pharmacist'):
        assert requirement in prompt
