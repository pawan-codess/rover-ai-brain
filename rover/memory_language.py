"""Bounded personal fact recognition and lexical retrieval."""

import re


def normalize_key(key):
    key = ' '.join(key.lower().split())
    key = re.sub(r'\bfavourite\b', 'favorite', key)
    return 'color' if key in ('favorite colour', 'favorite color', 'colour') else key


# "My head is killing me", "My friend is coming over today" and "My laptop is really
# slow, can you help?" describe the moment or ask for help; they are not facts to keep.
_NOT_A_FACT = re.compile(
    r'^\w+ing (?:me|you|him|her|us|them|it|over|up|down|out|in|on|off|back|around|away|'
    r'home|today|tonight|tomorrow|now|soon|later)\b'
    r'|^(?:really|so|very|too|kind of|kinda|sort of|a bit|a little|super|not|being)\b'
    r'|\b(?:can|could|would|will) you\b|\bhelp\b',
    re.I,
)


def memory_intent(text):
    candidate = text.strip().rstrip('.?!').replace('’', "'")
    match = re.fullmatch(
        r'((?:please |can you )?remember (?:that )?)?my ([\w -]{1,40}?) is (.{1,200})',
        candidate,
        re.I,
    )
    if match and (match[1] or not _NOT_A_FACT.search(match[3])):
        return 'save', normalize_key(match[2]), match[3]
    if match:
        return None
    match = re.fullmatch(
        r'(?:remember that|can you remember(?: that)?) (.{1,200})', candidate, re.I
    )
    if match:
        words = re.findall(r'\w+', match[1].lower())
        return 'save', 'note ' + ' '.join(words[:5])[:35], match[1]
    if re.fullmatch(
        r'who am i|do you know (?:my name|who i am)|(?:tell me|say) my name', candidate, re.I
    ):
        return 'recall', 'name', None
    match = re.fullmatch(
        r"(what is|what's|do you remember|do you know|forget) my ([\w -]{1,40})", candidate, re.I
    )
    if match:
        return (
            ('forget' if match[1].lower() == 'forget' else 'recall'),
            normalize_key(match[2]),
            None,
        )
    return None


def safe_fact(key, value):
    return (
        0 < len(key) <= 40
        and 0 < len(value) <= 200
        and not key.startswith('_')
        and not re.search(
            r'password|passphrase|credential|secret|api[ _-]*key|'
            r'access[ _-]*token|credit card|private[ _-]*key',
            key + ' ' + value,
            re.I,
        )
    )


def relevant_facts(db, text, limit=3, user_id='default'):
    words = set(re.findall(r'\w+', text.lower().replace('favourite', 'favorite'))) - {
        'what',
        'is',
        'my',
        'the',
        'a',
        'i',
        'you',
        'do',
        'me',
    }
    ranked = []
    for key, value in db.execute(
        'SELECT key,value FROM user_memory WHERE user_id=? ORDER BY key LIMIT 1000', (user_id,)
    ):
        score = len(words & set(re.findall(r'\w+', key.lower())))
        if score:
            ranked.append((score, key, value))
    return [
        (key, value) for _, key, value in sorted(ranked, key=lambda row: (-row[0], row[1]))[:limit]
    ]
