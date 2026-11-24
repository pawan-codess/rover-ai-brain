"""Deterministic conversational replies, separate from command matching."""

import re

PATTERNS = [
    (r'hello|hi|hey|hi there|yo', '{greeting}'),
    (r'good (morning|afternoon|evening|night)', 'Good {0}{suffix}!'),
    (r'are you happy', 'I’m here to keep you company.'),
    (r'i[’\']m happy', 'That sounds like a good moment.'),
    (r'how are you(?: doing)?|what[’\']s up|how[’\']s it going', 'Doing well. How about you?'),
    (r'what can you do(?: for me)?', 'I can remember facts, set reminders, and tell you the time.'),
    (r'thank you|thanks(?: a lot)?', 'You are welcome.'),
    (r'goodbye|bye|see you', 'See you later!'),
    (r'tell me (?:a|another) joke', '{joke}'),
    (r'what is the date|what day is it', 'It is {date}.'),
    (r'i[’\']m sad', 'I’m sorry you’re feeling sad. I’m here if you want to talk.'),
    (r'i[’\']m tired', 'You’ve earned a breather. I’ll be here when you’re ready.'),
    (r'i[’\']m bored', 'Want to hear a joke or tell me about something you like?'),
]

JOKES = (
    'Why did the robot take a vacation? It needed to recharge.',
    'Why did the robot bring a ladder? It wanted to reach the cloud.',
    'Why did the teddy bear skip dessert? It was stuffed.',
    'Why was the calendar nervous? Its days were numbered.',
    'Why did the bicycle fall over? It was two-tired.',
    'Why did the mushroom get invited? It was a fungi.',
    'Why did the book join the police? It wanted to go undercover.',
)
ORDERS = {'friendly': (0, 2, 3, 4, 5), 'concise': (0, 3, 6, 4, 2), 'playful': (1, 5, 6, 2, 4)}
LIMITS = {
    'friendly': 'I can set reminders, remember things for you, or tell you the time.',
    'playful': 'I can keep track of reminders, remember things for you, or tell a joke.',
    'concise': 'I can help with reminders, saved facts, and the time.',
}


class SmallTalk:
    def __init__(self):
        self.indices = dict.fromkeys(ORDERS, 0)
        self.last_joke = None
        self.unavailable_count = 0

    def joke(self, personality: str) -> str:
        order = ORDERS[personality]
        index = self.indices[personality]
        if order[index] == self.last_joke:
            index = (index + 1) % len(order)
        self.last_joke = order[index]
        self.indices[personality] = (index + 1) % len(order)
        return JOKES[self.last_joke]

    def reply(self, text, personality, name, personal_name, greeting, today, *, unavailable=False):
        for pattern, template in PATTERNS:
            match = re.fullmatch(pattern, text)
            if match:
                self.unavailable_count = 0
                if template == '{joke}':
                    return self.joke(personality)
                return template.format(
                    *match.groups(),
                    greeting=greeting,
                    name=name,
                    suffix=f', {personal_name}' if personal_name else '',
                    date=today.strftime('%A, %B ') + str(today.day) + today.strftime(', %Y'),
                )
        if unavailable:
            replies = (
                'I couldn’t get an answer to that right now.',
                'I’m stuck on that one.',
                'I don’t have a reliable answer for you.',
            )
            reply = replies[self.unavailable_count % len(replies)]
            self.unavailable_count += 1
            return reply
        return LIMITS[personality]
