# ruff: noqa: E501
"""Build rover.jsonl (training) and test.jsonl (held-out check) from the files in data/.

Every example goes through the same prompt code the robot uses, with a random user:
a name or none, saved facts, reminders and a time of day. The model learns to answer
from that data and to say so when the data does not hold the answer.
"""

import json
import pathlib
import random
import re
import sys
from datetime import datetime, timedelta, timezone

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1]))
from rover.providers import local_system_prompt, system_prompt  # noqa: E402
from rover.reminders import describe_reminder  # noqa: E402
from rover.timeparse import spoken_time  # noqa: E402

HERE = pathlib.Path(__file__).parent
NEPAL = timezone(timedelta(minutes=345))
rng = random.Random(7)

NAMES = (
    'Pawan Sita Aarav Anisha Bibek Priya Rohan Nisha Kiran Sujan Asmita Prakash Sarah Alex '
    'Ram Gita Bishal Sabina Nirajan Manisha Suman Rita Hari Laxmi Dipesh Srijana Amit Puja'
).split()
FACTS = {
    'likes': 'tea, momo, cricket, football, music, drawing, coding, chess, reading, cycling',
    'color': 'blue, red, green, black, purple, yellow',
    'favorite food': 'momo, dal bhat, pizza, chowmein, sel roti, noodles',
    'hometown': 'Pokhara, Butwal, Dharan, Chitwan, Biratnagar, Bhaktapur, Hetauda',
    'dad': 'Ram, Hari, Krishna, Shyam, Gopal',
    'pet': 'a dog called Kali, a cat called Mimi, a dog called Tiger',
    'job': 'student, teacher, engineer, nurse, designer',
}
FACT_WORDS = {
    'likes': 'you like {v}',
    'color': 'your favourite colour is {v}',
    'favorite food': 'your favourite food is {v}',
    'hometown': "you're from {v}",
    'dad': 'your dad is {v}',
    'pet': 'you have {v}',
    'job': 'you work as a {v}',
}
MEDICINE = ['take medicine', 'take my blood pressure pills', 'take vitamins', 'take my tablets']
TASKS = [
    'call dad',
    'call mom',
    'drink water',
    'submit the assignment',
    'study for the exam',
    'go to the gym',
    'pay the electricity bill',
    'water the plants',
    'meet my supervisor',
    'feed the cat',
    'buy groceries',
]
MED_WORDS = re.compile(r'medicine|pills|vitamins|tablets|inhaler', re.I)


# ---------- the random user behind each example


def random_context(guest=None):
    now = datetime(2026, rng.randint(1, 12), rng.randint(1, 28), tzinfo=NEPAL)
    now += timedelta(minutes=rng.randrange(6 * 60, 23 * 60 + 30))
    if guest if guest is not None else rng.random() < 0.15:
        return {'name': None, 'facts': [], 'reminders': [], 'now': now, 'guest': True}
    facts = [
        (k, rng.choice(v.split(', ')))
        for k, v in rng.sample(list(FACTS.items()), rng.choice([0, 0, 1, 2, 3]))
    ]
    reminders = [random_reminder(now) for _ in range(rng.choice([0, 0, 1, 1, 2, 3]))]
    name = rng.choice(NAMES) if rng.random() < 0.75 else None
    return {'name': name, 'facts': facts, 'reminders': reminders, 'now': now, 'guest': False}


def random_reminder(now, label=None):
    label = label or rng.choice(MEDICINE + TASKS + TASKS)
    when = now + timedelta(minutes=rng.choice([-1, 1, 1, 1]) * rng.randrange(15, 30 * 60, 15))
    when = when.replace(minute=when.minute // 15 * 15, second=0)
    if not 6 <= when.hour <= 22:
        when = when.replace(hour=rng.randint(7, 21))
    return (label, when, rng.random() < 0.25 and label in MEDICINE)


def system_for(ctx):
    facts = []
    if ctx['name']:
        facts.append(('name', ctx['name']))
    for label, when, daily in sorted(ctx['reminders'], key=lambda r: r[1]):
        facts.append(('reminder', describe_reminder(label, when, ctx['now'], daily)))
    facts += ctx['facts']
    when = ctx['now'].strftime('%Y-%m-%d %H:%M:%S %z')
    return local_system_prompt(system_prompt('ROVER', 'friendly', when, facts))


def with_name(text, ctx):
    name = ctx['name']
    return re.sub(
        r'\{([^{}]*)name([^{}]*)\}', lambda m: f'{m[1]}{name}{m[2]}' if name else '', text
    )


def spoken(text):
    """Speech-to-text output is usually capitalised and punctuated; typing often is not."""
    if rng.random() < 0.3:
        return text
    end = (
        '?'
        if re.match(
            r"(who|what|whats|what's|where|when|which|why|how|do|did|does|is|are|can|could|will|would|have|has|any|anything|should|shall)\b",
            text,
        )
        else rng.choice('.!.')
    )
    return text[0].upper() + text[1:] + end


def you(label):
    return re.sub(r'\bmy\b', 'your', label)


def row(ctx, turns):
    messages = [{'role': 'system', 'content': system_for(ctx)}]
    for i, text in enumerate(turns):
        messages.append({'role': 'assistant' if i % 2 else 'user', 'content': with_name(text, ctx)})
    return {'prompt': messages[:-1], 'completion': [messages[-1]]}


# ---------- answers that depend on the user's data


def at(label, when, now, daily):
    text = describe_reminder(you(label), when, now, daily)
    return text.replace(', was due at', ', which was due at')


def listing(items):
    return items[0] if len(items) == 1 else ', '.join(items[:-1]) + ', and ' + items[-1]


def upcoming(ctx, only=None):
    rows = sorted(ctx['reminders'], key=lambda r: r[1])
    return [r for r in rows if only is None or only(r[0])]


def who_am_i(ctx):
    n = ctx['name']
    if n:
        return rng.choice(
            [f"You're {n}.", f'You are {n}!', f"That's easy. You're {n}.", f'{n}, of course.']
        )
    return rng.choice(
        [
            'I don\'t know your name yet. Say "my name is" and your name, and I\'ll remember it.',
            "You haven't told me your name yet. What should I call you?",
            'I don\'t know yet. Tell me "my name is" and your name, and I\'ll save it.',
        ]
    )


def reminders(ctx, ask):
    rows = upcoming(ctx)
    now = ctx['now']
    if not rows:
        return rng.choice(
            [
                'You have no reminders right now. Want me to set one?',
                'Your reminder list is empty{, name}.',
                'Nothing on your list. Say "remind me to" and a time to add one.',
            ]
        )
    if 'next' in ask:
        ahead = [r for r in rows if r[1] > now]
        if not ahead:
            return f'Nothing coming up. You had one to {at(*rows[-1][:2], now, rows[-1][2])}.'
        return f'Your next reminder is to {at(*ahead[0][:2], now, ahead[0][2])}.'
    items = [f'{at(label, when, now, daily)}' for label, when, daily in rows]
    if len(items) == 1:
        return rng.choice([f'You have one reminder: {items[0]}.', f'Just one: {items[0]}.'])
    return f'You have {len(items)} reminders: {listing(items)}.'


def meds_left(ctx, ask):
    rows = upcoming(ctx, lambda label: MED_WORDS.search(label))
    now = ctx['now']
    if not rows:
        return rng.choice(
            [
                "I don't have any medicine reminders for you. Want me to set one?",
                'No medicine reminders on my list{, name}. If your doctor gave you a plan, I can remind you.',
            ]
        )
    ahead = [r for r in rows if r[1] > now]
    if ahead:
        items = [at(*r[:2], now, r[2]) for r in ahead]
        return f'Yes, you have a reminder to {listing(items)}.'
    return (
        f"Your reminder to {at(*rows[-1][:2], now, rows[-1][2])}. I can't tell if you took it, "
        'so check your pill box before taking more.'
    )


def meds_taken(ctx, ask):
    rows = upcoming(ctx, lambda label: MED_WORDS.search(label))
    start = rng.choice(["I can't tell if you took it.", "I don't track whether you took it."])
    end = rng.choice(
        [
            "If you're unsure, check your pill box before taking more.",
            "If you're not sure, don't take another dose without checking with your doctor or pharmacist.",
        ]
    )
    if rows:
        return f'{start} Your reminder is to {at(*rows[0][:2], ctx["now"], rows[0][2])}. {end}'
    return f'{start} {end}'


DID = [
    ('did I call my dad', 'call dad'),
    ('did I call dad', 'call dad'),
    ('have I called my father', 'call dad'),
    ('did I call my mom', 'call mom'),
    ('did I call mum', 'call mom'),
    ('did I drink water', 'drink water'),
    ('have I had enough water', 'drink water'),
    ('did I water the plants', 'water the plants'),
    ('did I pay the bill', 'pay the electricity bill'),
    ('did I pay the electricity bill', 'pay the electricity bill'),
    ('did I submit my assignment', 'submit the assignment'),
    ('did I feed the cat', 'feed the cat'),
    ('did I go to the gym', 'go to the gym'),
    ('did I study today', 'study for the exam'),
    ('did I buy groceries', 'buy groceries'),
]


def did_i(ctx, label):
    rows = upcoming(ctx, lambda x: x == label)
    if rows:
        return f"I can't tell if you did. You have a reminder to {at(*rows[0][:2], ctx['now'], rows[0][2])}."
    return rng.choice(
        [
            f"I don't know, I have no record of that. Want a reminder to {you(label)}?",
            f"I can't tell. Would you like me to remind you to {you(label)}?",
        ]
    )


def about_me(ctx):
    parts = [FACT_WORDS[k].format(v=v) for k, v in ctx['facts']]
    if ctx['name']:
        parts.insert(0, f"you're {ctx['name']}")
    if not parts:
        return rng.choice(
            [
                "Not much yet. Tell me about yourself and I'll remember.",
                "I don't have anything saved about you yet.",
            ]
        )
    return f'I know {listing(parts)}.'


FACT_ASKS = {
    'likes': [
        'what do I like',
        'do you know what I like',
        'what are my hobbies',
        'what do I enjoy',
    ],
    'color': [
        'do you know my favourite colour',
        'which colour do I like',
        'guess my favourite colour',
    ],
    'favorite food': [
        'what food do I like',
        'do you know my favourite food',
        'what do I like to eat',
    ],
    'hometown': ['where am I from', "do you know where I'm from", 'which city am I from'],
    'dad': ['who is my dad', "do you know my dad's name", "what's my father's name"],
    'pet': ['do I have a pet', 'what pet do I have', "what's my pet called"],
    'job': ['what do I do for work', 'what is my job', 'do you know my job'],
}


def fact_answer(ctx, key):
    value = dict(ctx['facts']).get(key)
    if value is None:
        return rng.choice(
            [
                "You haven't told me yet. What is it?",
                "I don't know that yet. Tell me and I'll remember.",
            ]
        )
    return FACT_WORDS[key].format(v=value)[0].upper() + FACT_WORDS[key].format(v=value)[1:] + '.'


def time_answer(ctx, kind):
    now = ctx['now']
    t = spoken_time(now.replace(second=0))
    if kind == 'time':
        return rng.choice([f"It's {t}.", f'It is {t} right now.'])
    if kind == 'day':
        return f"It's {now:%A}."
    if kind == 'part':
        part = (
            'morning'
            if now.hour < 12
            else 'afternoon'
            if now.hour < 17
            else 'evening'
            if now.hour < 21
            else 'night'
        )
        return f"It's {t}, so it's {part}."
    if now.hour >= 22:
        return f"It's {t}, so it's getting late. Time to rest soon."
    if now.hour >= 19:
        return f"It's {t}. Not too late, but try not to stay up long."
    return f"It's only {t}. There's plenty of day left."


TIME_ASKS = {
    'time': ['tell me the time', 'time please', 'do you know the time', "what's the time now"],
    'day': ['what day is it', 'what day is it today', 'which day is it'],
    'part': ['is it morning or evening', 'is it morning'],
    'late': ['is it late', 'is it bedtime', 'should I sleep now', 'is it too late to study'],
}
WHO_ASKS = [
    'who am I',
    'do you know who I am',
    'do you know my name',
    'do you remember my name',
    'tell me my name',
    'say my name',
    "who's talking to you",
    'do you remember me',
]
REMINDER_ASKS = [
    'do I have any reminders',
    'do I have reminders',
    'any reminders for me',
    'what are my reminders',
    "what's on my list",
    'do I have anything to do today',
    'what do I need to do',
    'anything I should remember',
    "what's on my schedule",
    "what's my next reminder",
    'is there anything I need to do',
    "when's my next reminder",
]
MEDS_LEFT_ASKS = [
    'do I have any medications left to take',
    'do I have any medicine to take',
    'any pills left for today',
    'when is my next medicine',
    'is it time for my medicine',
    'what medicine do I take next',
    'do I need to take my tablets',
    'any medicine reminders',
]
MEDS_TAKEN_ASKS = [
    'did I take my medications',
    'did I take my medicine',
    'have I taken my pills today',
    'did I already take my tablets',
    'did I miss my medicine',
    'I forgot if I took my medicine',
    'did I take my pills this morning',
    'have I had my medicine',
]
ABOUT_ASKS = [
    'what have I told you about me',
    'tell me what you know about me',
    'what do you know about me rover',
    'what facts do you have about me',
    'what have you saved about me',
]
UNKNOWN = [
    (
        'what is the price of {x}',
        'rice, petrol, gold, milk, a laptop, onions, the dollar',
        "I can't check prices from here.|I don't have live prices, sorry.",
    ),
    (
        'who won the {x}',
        'match yesterday, election, cricket game, football final',
        "I don't know. I can't check live results.|I can't follow results from the desk, sorry.",
    ),
    (
        'when is the {x}',
        'next bus, next holiday, exam result, next flight',
        "I don't know that. Please check the official source.|I'm not sure. The official schedule will know.",
    ),
    (
        'who is {x}',
        'the prime minister of nepal, the president of america, the richest person, the best footballer',
        "I can't check current information, so I'm not sure.|I don't get news here, so please check a reliable source.",
    ),
    (
        'who is {x}',
        'my teacher, my neighbour, my boss, my cousin',
        "I don't know them. Tell me about them!|I don't know who that is.",
    ),
    (
        'what is {x}',
        'quantum chromodynamics, the gdp of nepal, the population of kathmandu, the distance to the moon',
        "I'm not sure of that. A book or a reliable website will be more accurate.|I don't know that well enough to answer.",
    ),
    (
        'tell me about {x}',
        'ghode jatra, indra jatra, the history of nepal, world war two, the french revolution',
        "That's a big topic, and I'm a small model. A book or a teacher can explain it properly.|I don't know enough to explain that well, sorry.",
    ),
]


def grounded_rows():
    rows = []

    def add(ask, make, n, prepare=None):
        for _ in range(n):
            ctx = random_context()
            if prepare:
                prepare(ctx)
            rows.append(row(ctx, [spoken(ask), make(ctx)]))

    def name_sometimes(ctx):
        if not ctx['guest'] and rng.random() < 0.6:
            ctx['name'] = ctx['name'] or rng.choice(NAMES)

    def reminders_sometimes(ctx, labels=None):
        if not ctx['guest'] and rng.random() < 0.65:
            ctx['reminders'].append(
                random_reminder(ctx['now'], rng.choice(labels) if labels else None)
            )

    for ask in WHO_ASKS:
        add(ask, who_am_i, 14, name_sometimes)
    for ask in REMINDER_ASKS:
        add(ask, lambda c, a=ask: reminders(c, a), 18, reminders_sometimes)
    for ask in MEDS_LEFT_ASKS:
        add(ask, lambda c, a=ask: meds_left(c, a), 18, lambda c: reminders_sometimes(c, MEDICINE))
    for ask in MEDS_TAKEN_ASKS:
        add(ask, lambda c, a=ask: meds_taken(c, a), 14, lambda c: reminders_sometimes(c, MEDICINE))
    for ask, label in DID:
        add(
            ask,
            lambda c, lb=label: did_i(c, lb),
            10,
            lambda c, lb=label: reminders_sometimes(c, [lb]),
        )
    for ask in ABOUT_ASKS:
        add(ask, about_me, 14)
    for key, asks in FACT_ASKS.items():

        def ensure(ctx, k=key):
            if not ctx['guest'] and rng.random() < 0.65 and k not in dict(ctx['facts']):
                ctx['facts'].append((k, rng.choice(FACTS[k].split(', '))))

        for ask in asks:
            add(ask, lambda c, k=key: fact_answer(c, k), 7, ensure)
    for kind, asks in TIME_ASKS.items():
        for ask in asks:
            add(ask, lambda c, k=kind: time_answer(c, k), 8)
    for template, things, replies in UNKNOWN:
        for thing in things.split(', '):
            for reply in replies.split('|'):
                add(template.format(x=thing), lambda c, r=reply: r, 1)
    return rows


def chat_rows():
    rows = []
    for line in (HERE / 'data' / 'chat.txt').read_text().splitlines():
        if not line.strip() or line.startswith('#'):
            continue
        asks, replies = (part.split(' | ') for part in line.split(' => '))
        for i in range(max(len(asks), len(replies), 3)):
            rows.append(
                row(random_context(), [spoken(asks[i % len(asks)]), replies[i % len(replies)]])
            )
    for line in (HERE / 'data' / 'convos.txt').read_text().splitlines():
        if line.strip() and not line.startswith('#'):
            turns = line.split(' / ')
            for _ in range(3):
                rows.append(
                    row(
                        random_context(),
                        [spoken(t) if i % 2 == 0 else t for i, t in enumerate(turns)],
                    )
                )
    return rows


# ---------- held-out check: phrasings that never appear in training

PAWAN = {
    'name': 'Pawan',
    'facts': [('likes', 'momo'), ('hometown', 'Pokhara')],
    'guest': False,
    'now': datetime(2026, 12, 29, 19, 30, tzinfo=NEPAL),
    'reminders': [
        ('take medicine', datetime(2026, 12, 29, 20, 0, tzinfo=NEPAL), True),
        ('call dad', datetime(2026, 12, 30, 18, 0, tzinfo=NEPAL), False),
    ],
}
EMPTY = {
    'name': 'Pawan',
    'facts': [],
    'reminders': [],
    'guest': False,
    'now': datetime(2026, 12, 29, 22, 45, tzinfo=NEPAL),
}
GUEST = {
    'name': None,
    'facts': [],
    'reminders': [],
    'guest': True,
    'now': datetime(2026, 12, 29, 9, 10, tzinfo=NEPAL),
}
TESTS = [
    ('Heyyy Rover!', PAWAN),
    ("Yo buddy, how's life?", GUEST),
    ('Tell me who I am.', PAWAN),
    ('Tell me who I am.', GUEST),
    ('Is it going to rain later?', PAWAN),
    ('Any medicine I still need to take tonight?', PAWAN),
    ('Any medicine I still need to take tonight?', EMPTY),
    ('Have I had my pills yet?', PAWAN),
    ('Did I ring my father?', PAWAN),
    ('Did I phone my mother?', EMPTY),
    ('Got anything on my list?', PAWAN),
    ("What's scheduled for me?", EMPTY),
    ('What stuff can you help me with?', GUEST),
    ("List everything you're able to do.", PAWAN),
    ("What's your hardware like?", GUEST),
    ('Where do your creators study?', GUEST),
    ('Who wrote your code?', PAWAN),
    ('What is going on?', PAWAN),
    ("I'm feeling really down today.", PAWAN),
    ("I'm so sleepy right now.", EMPTY),
    ('Tell me a joke about computers.', GUEST),
    ('Can you bring my phone over?', PAWAN),
    ('Play my favourite song.', PAWAN),
    ('Got the time?', PAWAN),
    ('Should I go to bed?', EMPTY),
    ('What kind of things do I enjoy?', PAWAN),
    ('Where am I originally from?', PAWAN),
    ('Who is the prime minister of Nepal right now?', GUEST),
    ('What is Bisket Jatra?', GUEST),
    ('How far away is the moon?', GUEST),
    ('I have a big exam tomorrow morning.', PAWAN),
    ('I just finished all my homework!', EMPTY),
    ("My code won't compile.", PAWAN),
    ('Will you remember my name?', GUEST),
    ('Do you even like me?', PAWAN),
    ('Are you a living thing?', GUEST),
    ('Okay Rover, I am off to sleep.', PAWAN),
    ("I'm heading off to college now.", PAWAN),
    ("I'm finally home!", PAWAN),
    ('Here is a head pat for you.', PAWAN),
    ("Who's a good robot?", PAWAN),
    ('Can you roll over?', GUEST),
    ('Spin around for me.', PAWAN),
    ('How old are you, Rover?', GUEST),
    ("What's your favourite snack?", GUEST),
    ('Bark like a dog!', GUEST),
    ('Look to the left please.', PAWAN),
    ("What's the weather going to be tomorrow?", EMPTY),
    ('Can you send a text to my sister?', PAWAN),
    ('Remind me what I have planned.', PAWAN),
    ('Did I take my blood pressure tablets?', EMPTY),
    ('What do you know about me so far?', EMPTY),
    ('Help me focus on studying.', PAWAN),
]


def key(text):
    return re.sub(r'[^a-z0-9 ]', '', text.lower()).strip()


def main():
    rows = chat_rows() + grounded_rows()
    rng.shuffle(rows)
    seen = {key(m['content']) for r in rows for m in r['prompt'] if m['role'] == 'user'}
    leaks = [ask for ask, _ in TESTS if key(ask) in seen]
    assert not leaks, f'test prompts found in training: {leaks}'
    with open(HERE / 'rover.jsonl', 'w') as f:
        f.writelines(json.dumps(r) + '\n' for r in rows)
    with open(HERE / 'test.jsonl', 'w') as f:
        for ask, ctx in TESTS:
            who = 'guest' if ctx['guest'] else 'no data' if not ctx['reminders'] else 'Pawan'
            prompt = [
                {'role': 'system', 'content': system_for(ctx)},
                {'role': 'user', 'content': ask},
            ]
            f.write(json.dumps({'label': f'{ask} ({who})', 'prompt': prompt}) + '\n')
    inputs = {key(r['prompt'][-1]['content']) for r in rows}
    replies = {r['completion'][0]['content'] for r in rows}
    print(
        f'{len(rows)} rows, {len(inputs)} different inputs, {len(replies)} different replies, {len(TESTS)} tests'
    )


if __name__ == '__main__':
    main()
