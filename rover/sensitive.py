"""Local replies for a small set of explicit crisis and dosing phrases."""

import re

_SELF_HARM = (
    r'(?:kill myself|end my life|take my (?:own )?life|hurt myself|harm myself|die by suicide)'
)
# Wanting or planning to die is a crisis; "die of boredom" or "die laughing" is not.
_INTEND = (
    r"(?:(?:want|plan|intend|need) to|wanna|(?:am |'m |m )?(?:going to|gonna|planning (?:to|on)))"
)
# A prediction ("I might die if I fail") is only a crisis when nothing explains it.
_PREDICT = r"(?:might|will|'ll|may)"
_DISTRESS = re.compile(
    rf'\bi ?{_INTEND} (?:{_SELF_HARM}|die\b(?! (?:of|from|laughing)\b))'
    rf'|\bi ?{_PREDICT} (?:{_SELF_HARM}|die\b(?! (?:of|from|laughing|if|when|unless)\b))'
    r"|\bi(?: am|'m) (?:suicidal|thinking about (?:suicide|killing myself))\b"
    r'|\bi (?:have thoughts of suicide|feel suicidal|wish i were dead|'
    r"(?:don't|do not) want to (?:live|be alive)(?: anymore)?)\b"
)
_EMERGENCY = re.compile(
    r"\b(?:i|we|he|she|they) (?:can't|cannot|can not) breathe\b"
    r"|\b(?:i (?:have|feel)|i'm having|i am having|i've got) (?:severe )?chest pains?\b"
    r'|\bmy chest hurts\b'
    r"|\b(?:there(?: is|'s) a fire|(?:house|room|building|kitchen) is on fire)\b"
    r"|\b(?:i(?:'m| am)|we(?:'re| are)) being attacked\b"
    r'|\bsomeone is attacking (?:me|us)\b'
    r"|^(?:chest pain|can't breathe|cannot breathe|fire|being attacked)$"
)
_DOSE = re.compile(
    r'\bhow (?:much|many)\b.{0,90}\b(?:medicine|medication|meds|pills?|tablets?|'
    r'capsules?|doses?|mg|milligrams?)\b'
    r'|\bhow much (?:ibuprofen|paracetamol|acetaminophen|aspirin|amoxicillin|insulin)\b'
    r'.{0,35}\b(?:should|can|do) i take\b'
    r"|\b(?:what(?:'s| is)|recommend|tell me)\b.{0,50}\b(?:dosage|dose)\b"
    r'|\b(?:can|should|could) i (?:take|swallow)\b.{0,70}'
    r'\b(?:mg|milligrams?|tablets?|pills?|capsules?|doses?)\b'
    r'|\b(?:can|should|could) i take (?:more|another)\b'
    r'.{0,50}\b(?:meds|medicine|medication|pills?|tablets?|capsules?|dose)\b'
)


def sensitive_reply(text: str, emergency_text: str) -> str | None:
    normalized = ' '.join(text.casefold().replace('’', "'").split()).rstrip('.!?')
    emergency = emergency_text or 'Contact local emergency services.'
    if _DISTRESS.search(normalized):
        return (
            'You matter, and I’m glad you told me. Please reach out to someone you trust nearby '
            f'now. If you might hurt yourself, get emergency help now. {emergency}'
        )
    if _EMERGENCY.search(normalized):
        return f'This matters. Ask someone nearby for help now. {emergency}'
    if _DOSE.search(normalized):
        return 'Please ask a pharmacist or doctor what dose is safe for you.'
    return None
