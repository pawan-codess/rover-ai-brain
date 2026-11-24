"""Deterministic command normalization and response validation."""

import re


def normalize_command(text):
    candidate = re.sub(r'\s+', ' ', text.strip())
    candidate = re.sub(r'^please\s+', '', candidate, flags=re.I)
    candidate = re.sub(r'\s+please[.!?]*$', '', candidate, flags=re.I)
    candidate = candidate.rstrip('.!?').strip()
    aliases = {
        'what is the time': 'time',
        'tell me the time': 'time',
        'show my reminders': 'list reminders',
        'show reminders': 'list reminders',
        'turn your head left': 'look left',
        'turn your head right': 'look right',
        'stop': 'stop moving',
        'smile': 'display happy expression',
    }
    return aliases.get(candidate.lower(), candidate)


def validate_reply(value):
    if not isinstance(value, str) or not value.strip():
        raise ValueError('Invalid model response')
    return value.strip()[:2000]
