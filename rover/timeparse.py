"""Deterministic reminder parsing using a supplied local clock."""

import re
from dataclasses import dataclass
from datetime import datetime, timedelta

NUMBERS = dict(
    zip('one two three four five six seven eight nine ten eleven twelve'.split(), range(1, 13))
)
NUMBERS.update(
    zip('thirteen fourteen fifteen sixteen seventeen eighteen nineteen'.split(), range(13, 20))
)
TENS = dict(
    zip('twenty thirty forty fifty sixty seventy eighty ninety'.split(), range(20, 100, 10))
)
NUMBERS.update(TENS)
NUMBERS.update({'a couple of': 2, 'a': 1, 'an': 1, 'half a': 0.5, 'half an': 0.5})
# "forty-five" or "forty five"
COMPOUND = rf'(?:{"|".join(TENS)})[- ](?:one|two|three|four|five|six|seven|eight|nine)'
DURATION = rf'(?:[+-]?\d+|{COMPOUND}|{"|".join(NUMBERS)}) (?:seconds?|minutes?|hours?|days?)'
CLOCK_TIME = r'\d{1,2}(?::\d{2})?(?: ?[ap]m)?'
WORD_CLOCK = r'(?:one|two|three|four|five|six|seven|eight|nine|ten|eleven|twelve)'
DAY_PART = r'(?: in the (?:morning|afternoon|evening)| at night)'
SPOKEN_CLOCK = rf"(?:{WORD_CLOCK}|\d{{1,2}})(?: o['’]clock)?(?: ?[ap]m|{DAY_PART})?"
TIMING = (
    rf'(?:in {DURATION}|(?:every day |tomorrow )?at (?:{CLOCK_TIME}{DAY_PART}?|{SPOKEN_CLOCK}))'
)


def normalize_meridiem(text: str) -> str:
    """Write "a.m." and "p.m." (as speech recognition often does) as "am" and "pm"."""
    return re.sub(
        rf"(\d|\b{WORD_CLOCK}|o['’]clock)( ?)([ap])\. ?m\b\.?",
        lambda m: f'{m[1]}{m[2]}{m[3].lower()}m',
        text,
        flags=re.I,
    )


def normalize_spoken_time(text: str) -> str:
    def clock(match):
        prefix, hour, suffix = match.groups()
        number = NUMBERS.get(hour, hour)
        period = {
            ' in the morning': ' am',
            ' in the afternoon': ' pm',
            ' in the evening': ' pm',
            ' at night': ' pm',
        }.get(suffix, suffix or '')
        return f'{prefix}{number}{period}'

    return re.sub(
        rf"(^at | at |^)(?:({WORD_CLOCK}|\d{{1,2}}))(?: o['’]clock)?( ?[ap]m|{DAY_PART})?$",
        clock,
        text,
    )


EXAMPLE = 'Choose a time such as in 10 minutes, at 5 pm, or tomorrow at 9 am.'


class AmbiguousTime(ValueError):
    def __init__(self, timing, label=None):
        super().__init__('AM or PM?')
        self.timing = timing
        self.label = label


def spoken_time(when: datetime) -> str:
    hour = when.hour % 12 or 12
    seconds = f':{when.second:02d}' if when.second else ''
    suffix = 'am' if when.hour < 12 else 'pm'
    return f'{hour}:{when.minute:02d}{seconds} {suffix}'


@dataclass(frozen=True)
class Reminder:
    label: str
    due: float
    daily: bool


def parse_time(value: str, now: datetime) -> tuple[float, bool]:
    text = normalize_spoken_time(normalize_meridiem(value.lower()))
    daily = text.startswith('every day ')
    tomorrow = text.startswith('tomorrow ')
    relative = re.fullmatch(rf'in ({DURATION})', text)
    if relative:
        number, unit = relative[1].rsplit(' ', 1)
        factor = {'second': 1, 'minute': 60, 'hour': 3600, 'day': 86400}[unit.rstrip('s')]
        tens, _, ones = number.replace('-', ' ').partition(' ')
        amount = NUMBERS.get(number)
        if amount is None and tens in TENS and ones in NUMBERS:
            amount = TENS[tens] + NUMBERS[ones]
        if amount is None:
            if len(number) > 10:
                raise ValueError(EXAMPLE)
            amount = int(number)
        seconds = amount * factor
        if not 0 < seconds <= 30 * 86400:
            raise ValueError('Choose a duration greater than zero and at most 30 days.')
        return now.timestamp() + seconds, False
    match = re.fullmatch(
        r'at (\d{1,2})(?::(\d{2}))?\s*([ap]m)?',
        text.removeprefix('every day ').removeprefix('tomorrow '),
    )
    if not match:
        raise ValueError(EXAMPLE)
    hour, minute = int(match[1]), int(match[2] or 0)
    if minute > 59 or hour > 23 or (match[3] and not 1 <= hour <= 12):
        raise ValueError('Choose a valid clock time, such as 5 pm or 17:30.')
    if not match[3] and 1 <= hour <= 12 and not match[1].startswith('0'):
        raise AmbiguousTime(text)
    if match[3]:
        hour = hour % 12 + (12 if match[3] == 'pm' else 0)
    due = now.replace(hour=hour, minute=minute, second=0, microsecond=0)
    if tomorrow or due <= now:
        due += timedelta(days=1)
    return due.timestamp(), daily


def parse_reminder(text: str, now: datetime) -> Reminder | None:
    text = normalize_meridiem(text).strip().rstrip('.!?')
    alarm = re.fullmatch(r'(set an alarm for|wake me up) (.+)', text, re.I)
    if alarm:
        timing = alarm[2]
        if not timing.lower().startswith(('at ', 'tomorrow ', 'in ', 'every day ')):
            timing = 'at ' + timing
        label = 'wake up' if alarm[1].lower() == 'wake me up' else 'check your alarm'
    else:
        if not re.search(r'\bremind me\b', text, re.I):
            return None
        before = re.fullmatch(
            rf'({TIMING}) remind me (to|that) (.+)|remind me ({TIMING}) (to|that) (.+)', text, re.I
        )
        after = re.fullmatch(rf'remind me (to|that) (.+?) ({TIMING})', text, re.I)
        if before:
            timing, connector, label = before.groups()[:3] if before[1] else before.groups()[3:]
        elif after:
            connector, label, timing = after.groups()
        else:
            raise ValueError(EXAMPLE)
        if connector.lower() == 'that':
            label = 'that ' + label
    if not 1 <= len(label) <= 200:
        raise ValueError('Choose a reminder description of 1 to 200 characters.')
    try:
        due, daily = parse_time(timing, now)
    except AmbiguousTime as exc:
        raise AmbiguousTime(exc.timing, label) from exc
    return Reminder(label, due, daily)
