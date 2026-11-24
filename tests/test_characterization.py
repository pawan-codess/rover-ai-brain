"""Golden offline conversation. The controller is a deterministic simulator."""

import json
from datetime import datetime
from pathlib import Path

from rover import Brain, Memory
from rover.config import Config
from rover.sim_controller import SimController

SCRIPT = """
hello
hey
hi there
yo
thanks
thanks a lot
bye
see you
good night
good evening
good afternoon
what's up
how's it going
how are you doing
tell me a joke
tell me another joke
what is the date
what day is it
I'm sad
I'm tired
I'm bored
time
My name is Alex.
My favourite food is momo.
What is my favourite food?
What do you know about me?
Forget my favourite food.
What is my favourite food?
Remember color = blue
Recall color
Remind me in 30 seconds to stretch.
Remind me in 10 minutes to drink water.
Remind me in 2 hours to study.
Remind me in 2 days to check my assignment.
Remind me in an hour to call home.
Remind me in half an hour to eat.
Remind me at 5 pm to study.
Remind me at 17:30 to exercise.
Remind me tomorrow at 9 am to attend class.
Remind me to drink water in 10 minutes.
Every day at 8 am remind me to take medicine.
List reminders.
Cancel reminder 2.
Remind me to write.
Make it 10 minutes.
What about tomorrow?
show history
clear history
show history
@sam
What is my name?
My name is Sam.
Hello.
@guest
What is my name?
@default
What is my name?
look left
@safe
look right
Do not look left.
stop
call yourself Milo
personality playful
who are you
tell me a joke
""".strip().splitlines()


def conversation(path):
    config = Config()
    stamp = datetime(2026, 2, 3, 9, tzinfo=config.timezone).timestamp()
    memory = Memory(path)
    controller = SimController()
    brain = Brain(memory, controller=controller, config=config, clock=lambda: stamp)
    replies = []
    try:
        for text in SCRIPT:
            if text == '@safe':
                controller.safe = True
            elif text.startswith('@'):
                brain.set_user(None if text == '@guest' else text[1:])
            else:
                replies.append(brain.respond(text))
        assert controller.log == [('look_left', False), ('look_right', True), ('stop', True)]
        return replies
    finally:
        memory.close()


def test_scripted_conversation(tmp_path):
    snapshot = Path(__file__).with_name('conversation_snapshot.json')
    assert conversation(tmp_path / 'conversation.db') == json.loads(snapshot.read_text('utf-8'))
