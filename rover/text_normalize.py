"""Deterministic command normalization and response validation.

Speech recognition rarely produces the exact command wording, so this turns
common spoken variants into one canonical phrase per command. It only rewrites
text; deciding what to do stays with the exact matchers in the brain.
"""

import re

from rover.timeparse import NUMBERS, normalize_time_words

# Hesitations are dropped anywhere at the start; words like "well" or "so" only
# when a comma shows they are fillers ("Well, ..." but not "Well done").
_FILLER = r'(?:(?:um+|uh+|erm|er|hmm+|ah+|please)\b[,.!?]*|(?:so|okay|ok|well|oh|alright),)'
_ASKING = (
    r"(?:(?:can|could|would|will) you|i (?:want|need|would like|'d like) you to)(?: please)?"
    r"|i (?:want|need|would like|'d like) to(?= (?:set|create|add|make|list|cancel|delete)\b)"
)
_COMMAND_VERB = (
    r'(?:remind|set|create|add|make|list|show|tell|read|cancel|delete|remove|look|turn|'
    r'face|stop|remember|forget|recall|clear|wake)\b'
)
# Rewrites of how a request begins; the rest of the sentence is kept.
_PREFIXES = (
    (
        r'^(?:set|create|add|make|put|schedule|start)(?: up)? '
        r'(?:a|an|the|my|one|another|new|a new) reminder\b',
        'set a reminder',
    ),
    (r'^set a reminder(?= (?:to|that) |$)', 'remind me'),
    (r'^(?:set|create|add|make|put)(?: up)? (?:a|an|the|my|one) alarm\b', 'set an alarm'),
    (r"^(?:don't|do not) let me forget (?:to )?", 'remind me to '),
    (r'^(?:alert|notify|ping) me (?=to |that )', 'remind me '),
)
# Whole requests that mean the same command.
_ALIASES = (
    (
        r"what(?: is|'s) the (?:current )?time|what time is it|(?:tell|give) me the time|"
        r'do you know (?:the time|what time it is)|(?:the )?(?:current )?time',
        'time',
    ),
    (
        r"what(?: is|'s) (?:the date|today's date|the day)(?: today)?|"
        r"what day is (?:it|today)(?: today)?|what(?: is|'s) today|(?:today's )?date",
        'what is the date',
    ),
    (
        r'(?:(?:list|show|tell|read|give|say)(?: me)?(?: all)?|what are) '
        r'(?:my|the|all my|all the) reminders|what reminders do i have|'
        r'do i have any reminders|(?:my |show |list )?reminders',
        'list reminders',
    ),
    (r'(?:look|turn|face)(?: your head)?(?: to(?: the| your)?| at the)? (left|right)', r'look \1'),
    (
        r'look (?:straight(?: ahead)?|forward|ahead|at me|(?:to the )?cent(?:er|re)|front)|'
        r'face (?:me|forward)',
        'look center',
    ),
    (r"stop|halt|freeze|stop it|stop that|stay still|don't move", 'stop moving'),
    (r'smile|show (?:me )?(?:a|your) happy face', 'display happy expression'),
    (r'what can i say|what are your commands|commands', 'help'),
    (r'who (?:built|created|made) you', 'who made you'),
    (r"what(?: is|'s) your name|tell me your name", 'what is your name'),
)
_CANCEL = re.compile(r'(?:cancel|delete|remove|clear|drop)(?: the)? reminder (?:number )?(\w+)')


def normalize_command(text, name=None):
    """Return the canonical command for text, or the cleaned-up text itself."""
    robot = '|'.join(['rover', 'robot'] + ([re.escape(name.lower())] if name else []))
    candidate = ' '.join(normalize_time_words(text).replace('’', "'").split())
    candidate = candidate.strip(' .!?,')
    greeted = None
    for _ in range(3):
        before = candidate
        address = re.match(
            rf'(?:((?:hey|hi|hello|ok(?:ay)?|yo) )(?:{robot})\b|(?:{robot})(?=[,.!?]|$))[,.!?]*\s*',
            candidate,
            re.I,
        )
        if address:
            greeted = greeted or address[1]
            candidate = candidate[address.end() :]
        candidate = re.sub(rf'^{_FILLER}\s+(?=\S)', '', candidate, flags=re.I)
        candidate = re.sub(
            rf',\s*(?:{robot})[.!?]*$|\s+(?:please|right now|for me)[.!?]*$',
            '',
            candidate,
            flags=re.I,
        )
        candidate = re.sub(rf'^(?:{_ASKING}) (?={_COMMAND_VERB})', '', candidate, flags=re.I)
        candidate = candidate.strip(' .!?,')
        if candidate == before:
            break
    if not candidate:
        return (greeted or 'hello').strip()
    for pattern, replacement in _PREFIXES:
        candidate = re.sub(pattern, replacement, candidate, flags=re.I)
    lower = candidate.lower()
    for pattern, replacement in _ALIASES:
        match = re.fullmatch(rf'(?:{pattern})(?: now)?', lower)
        if match:
            return match.expand(replacement)
    cancel = _CANCEL.fullmatch(lower)
    if cancel:
        number = NUMBERS.get(cancel[1], cancel[1])
        return f'cancel reminder {number}' if str(number).isdigit() else candidate
    return candidate


def spoken_text(text):
    """Drop markdown a model may still send, so the voice does not read symbols aloud."""
    text = re.sub(r'\[([^\]]+)\]\([^)]*\)', r'\1', text)
    text = re.sub(r'`+|\*{1,3}(?=\S)|(?<=\S)\*{1,3}|_{2,}', '', text)
    lines = [
        re.sub(r'^\s*(?:#{1,6}|[-*•]|\d+[.)])\s+', '', line).strip() for line in text.splitlines()
    ]
    lines = [line for line in lines if line]
    # Separate list items with a pause instead of running them together.
    ended = [line if line[-1] in '.!?:;,' else line + '.' for line in lines[:-1]]
    return ' '.join(' '.join(ended + lines[-1:]).split())


def validate_reply(value):
    if not isinstance(value, str) or not value.strip():
        raise ValueError('Invalid model response')
    return value.strip()[:2000]
