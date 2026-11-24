"""Deterministic reminder parsing using a supplied local clock."""
import re
from dataclasses import dataclass
from datetime import datetime, timedelta

DURATION = r'(?:[+-]?\d+|an?|half an?) (?:seconds?|minutes?|hours?|days?)'
TIMING = rf'(?:in {DURATION}|(?:every day |tomorrow )?at \d{{1,2}}(?::\d{{1,2}})?(?: ?[ap]m)?)'
EXAMPLE = 'Choose a time such as in 10 minutes, at 5 pm, or tomorrow at 9 am.'


@dataclass(frozen=True)
class Reminder:
    label: str
    due: float
    daily: bool


def parse_time(value: str, now: datetime) -> tuple[float, bool]:
    text = value.lower()
    daily = text.startswith('every day ')
    tomorrow = text.startswith('tomorrow ')
    relative = re.fullmatch(rf'in ({DURATION})', text)
    if relative:
        number, unit = relative[1].rsplit(' ', 1)
        factor = {'second': 1, 'minute': 60, 'hour': 3600, 'day': 86400}[unit.rstrip('s')]
        amount = {'a': 1, 'an': 1, 'half a': 0.5, 'half an': 0.5}.get(number)
        if amount is None:
            if len(number) > 10:
                raise ValueError(EXAMPLE)
            amount = int(number)
        seconds = amount * factor
        if not 0 < seconds <= 30 * 86400:
            raise ValueError('Choose a duration greater than zero and at most 30 days.')
        return now.timestamp() + seconds, False
    match = re.fullmatch(r'at (\d{1,2})(?::(\d{2}))?\s*([ap]m)?', text.removeprefix('every day ').removeprefix('tomorrow '))
    if not match:
        raise ValueError(EXAMPLE)
    hour, minute = int(match[1]), int(match[2] or 0)
    if minute > 59 or hour > 23 or (match[3] and not 1 <= hour <= 12):
        raise ValueError('Choose a valid clock time, such as 5 pm or 17:30.')
    if match[3]:
        hour = hour % 12 + (12 if match[3] == 'pm' else 0)
    due = now.replace(hour=hour, minute=minute, second=0, microsecond=0)
    if tomorrow or due <= now:
        due += timedelta(days=1)
    return due.timestamp(), daily


def parse_reminder(text: str, now: datetime) -> Reminder | None:
    text = text.strip().rstrip('.!?')
    if not re.search(r'\bremind me\b', text, re.I):
        return None
    before = re.fullmatch(rf'({TIMING}) remind me to (.+)|remind me ({TIMING}) to (.+)', text, re.I)
    after = re.fullmatch(rf'remind me to (.+?) ({TIMING})', text, re.I)
    if before:
        timing, label = (before[1], before[2]) if before[1] else (before[3], before[4])
    elif after:
        label, timing = after.groups()
    else:
        raise ValueError(EXAMPLE)
    if not 1 <= len(label) <= 200:
        raise ValueError('Choose a reminder description of 1 to 200 characters.')
    due, daily = parse_time(timing, now)
    return Reminder(label, due, daily)
