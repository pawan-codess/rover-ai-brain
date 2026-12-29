import re
import time
from collections.abc import Callable

from rover.identity import DEFAULT_NAME, identity_reply
from rover.interfaces import Event, UserRecognized
from rover.memory_language import memory_intent, normalize_key, relevant_facts, safe_fact
from rover.privacy import delete_profile, export_profile
from rover.providers import (
    PROVIDER_ERRORS,
    ChatCloud,
    FallbackProvider,
    Gemini,
    system_prompt,
    timed_stream,
)
from rover.reminder_dialogue import ReminderDialogue
from rover.reminders import MOTION_COMMANDS, Companion, describe_reminder
from rover.runtime import TEXT_HELP
from rover.sensitive import sensitive_reply
from rover.smalltalk import SmallTalk
from rover.text_normalize import normalize_command, validate_reply
from rover.timeparse import spoken_time


def _spelled_value(text: str) -> str | None:
    pieces = re.split(r'[ ,.-]+', text.strip().lower())
    if not pieces or any(
        piece != 'space' and not re.fullmatch(r'[a-z]', piece) for piece in pieces
    ):
        return None
    value = ''.join(' ' if piece == 'space' else piece for piece in pieces)
    value = ' '.join(value.split()).title()
    return value or None


class Brain:
    def __init__(self, memory, provider=None, controller=None, *, config=None, clock=time.time):
        self.memory, self.provider = memory, provider
        self.companion = Companion(memory, controller, clock, config)
        self.config = self.companion.config
        self.clock = clock
        self.greeted_at = {}
        self.smalltalk = SmallTalk()
        self.reminder_dialogue = ReminderDialogue(self.companion, clock)
        self.set_user('default')

    def set_user(self, user_id: str | None) -> None:
        if user_id is not None and (
            not isinstance(user_id, str) or not re.fullmatch(r'[A-Za-z0-9_.-]{1,80}', user_id)
        ):
            raise ValueError('Invalid user identifier.')
        if getattr(self, 'user_id', object()) != user_id:
            self.user_id = user_id
            self.companion.user_id = user_id
            self.reminder_dialogue.reset()
            self.pending_fact = None
            self.pending_delete = None
            self.history = (
                self.memory.conversation(
                    user_id, min(self.config.history_turns, self.config.history_retention)
                )
                if user_id and self.config.history_retention
                else []
            )

    def handle_event(self, event: Event) -> str | None:
        if isinstance(event, UserRecognized):
            if event.user_id == 'default':
                self.set_user(None)
                return None
            self.set_user(event.user_id)
            if event.user_id is None:
                return None
            now = self.clock()
            last = self.greeted_at.get(event.user_id)
            if last is not None and now - last < 60:
                return None
            self.greeted_at[event.user_id] = now
            if len(self.greeted_at) > 128:
                del self.greeted_at[next(iter(self.greeted_at))]
            name = self.memory.recall('name', event.user_id)
            return self._greeting(name)
        return None

    def respond_voice(self, text: str, speak: Callable[[str], None]) -> str:
        return self.respond(text, speak=speak)

    def respond(self, text: str, *, speak: Callable[[str], None] | None = None) -> str:
        self.last_response_backend = 'offline rules'
        self.private_fact_turn = False
        self.diagnostics = getattr(self, 'diagnostics', None)
        deletion, self.pending_delete = self.pending_delete, None
        text = text.strip()
        if len(text) > 2000 or not text:
            return self._answer(text)
        safety = sensitive_reply(text, self.config.emergency_text)
        if safety is not None:
            self.pending_fact = None
            self.reminder_dialogue.reset()
            return safety
        command = normalize_command(text).lower()
        privacy = self._privacy_answer(command, deletion)
        if privacy is not None:
            self.pending_fact = None
            self.reminder_dialogue.reset()
            return privacy
        if command == 'show history':
            if not self.config.history_retention or self.user_id is None:
                return 'No stored conversation is available for this session.'
            rows = self.memory.recent_conversation(self.user_id, min(3, self.config.history_turns))
            return (
                '\n'.join(
                    f'{self.config.format_time(timestamp)} '
                    f'{"You" if role == "user" else self.name}: {value[:180]}'
                    for timestamp, role, value in rows
                )
                or 'No stored conversation.'
            )
        if command in ('clear history', 'forget our conversation'):
            if self.user_id is not None:
                self.memory.clear_conversation(self.user_id)
            self.history.clear()
            self.reminder_dialogue.reset()
            self.pending_fact = None
            return 'Conversation history cleared.'
        confirmation = self._confirm_fact(text, command)
        if confirmation is not None:
            return confirmation
        answer = self._answer(text, speak=speak)
        if (
            not self.private_fact_turn
            and answer != 'Please choose a short fact without credentials or secrets.'
        ):
            self._record_turn(text, answer)
        return answer

    def _privacy_answer(self, command, deletion):
        if command == 'what do you store about me':
            if self.user_id is None:
                return 'I don’t save facts, conversation history, or reminders for guests.'
            return 'I store your saved facts, conversation history, and reminders on this device.'
        if command not in ('delete everything', 'confirm delete everything', 'export my data'):
            return None
        if self.user_id is None:
            return 'I need a recognized profile to access saved data.'
        if command == 'delete everything':
            self.pending_delete = (self.user_id, self.clock())
            return 'To delete this profile’s saved data, say confirm delete everything.'
        if command == 'confirm delete everything':
            if not deletion or deletion[0] != self.user_id or self.clock() - deletion[1] > 90:
                return 'Please ask to delete everything before confirming.'
            delete_profile(self.memory.db, self.user_id)
            self.history.clear()
            self.companion.last_reminder_id = None
            return 'I deleted this profile’s saved facts, history, and reminders.'
        try:
            path = export_profile(self.memory.db, self.user_id)
        except OSError:
            return 'I couldn’t write your data export, so please try again.'
        return f'I exported this profile’s data locally to {path}.'

    def _confirm_fact(self, text: str, command: str) -> str | None:
        pending, self.pending_fact = self.pending_fact, None
        if pending is None or self.clock() - pending[2] > 90:
            return None
        key, value, _ = pending
        if command in ('yes', 'yes, correct', 'correct', "that's right", 'that’s right'):
            self.memory.remember(key, value, self.user_id)
            return "Got it. I'll remember that."
        if command in ('cancel', 'never mind', 'cancel that'):
            return 'Okay, I left it unchanged.'
        if command == 'no':
            self.pending_fact = pending
            return 'Say “actually” and the correction, spell it, or say cancel.'
        proposal = re.fullmatch(r'(?:actually[, ]+|spell )(.{1,200})[.!?]?', text, re.I)
        if proposal:
            value = proposal[1].rstrip('.!?')
            if command.startswith('spell '):
                value = _spelled_value(value)
                if value is None:
                    self.pending_fact = pending
                    return 'Say each letter separately. Say “space” between words.'
            else:
                correction = memory_intent(value)
                if correction and correction[:2] == ('save', key):
                    value = correction[2]
                elif correction:
                    self.pending_fact = pending
                    return 'Please correct the same detail, or say cancel.'
            if safe_fact(key, value):
                self.pending_fact = (key, value, self.clock())
                return f'Did I get that right: {value}?'
            self.pending_fact = pending
            return 'Please give only the corrected detail, or say cancel.'
        return None

    def _record_turn(self, text, answer):
        answer = answer[:2000]
        if self.user_id is not None and self.config.history_retention:
            self.memory.append_turn(
                self.user_id, self.clock(), text, answer, self.config.history_retention
            )
        self.history.extend([('user', text), ('model', answer)])
        self.history = self.history[-2 * self.config.history_turns :]

    @staticmethod
    def _describe_facts(facts):
        return (
            'I remember: ' + ', '.join(f'{key}: {value}' for key, value in facts)
            if facts
            else 'I have no saved facts to share.'
        )

    def _answer(self, text, speak=None):
        if len(text) > 2000:
            return 'Please shorten your request.'
        normalized = normalize_command(text)
        if normalized.lower().startswith('can you remind me '):
            normalized = normalized[8:]
        lower = normalized.lower()
        if not text:
            return 'I did not catch that.'
        if lower == 'help':
            return TEXT_HELP
        if lower in ('end conversation', 'goodbye', 'bye', 'see you', 'stop moving'):
            self.reminder_dialogue.reset()
            if lower != 'stop moving':
                return 'See you later!'
        if lower in MOTION_COMMANDS:
            return self._companion_answer(normalized, lower)
        if lower in ('thanks buddy', 'thanks, buddy'):
            return 'Anytime.'
        if lower.replace('’', "'") == "i'm going to eat":
            return 'Enjoy your meal!'
        if lower in ('thank you', 'thanks', 'good morning'):
            return self._offline(text, [])
        if lower in (
            'are you a robot',
            'who made you',
            'what is your name',
            "what's your name",
            'what’s your name',
        ):
            return identity_reply(lower, self.name)
        followup = self.reminder_dialogue.followup(normalized)
        if followup is not None:
            return followup
        memory_answer = self._memory_answer(text, lower, voice=speak is not None)
        if memory_answer is not None:
            return memory_answer
        command = self._companion_answer(normalized, lower)
        if command is not None:
            return command
        return self._model_answer(text, speak)

    def _memory_answer(self, text: str, lower: str, *, voice=False) -> str | None:
        if lower in ('what do you know about me', 'what do you remember about me'):
            return self._describe_facts(self.memory.facts(self.user_id))
        intent = memory_intent(text)
        match = re.fullmatch(r'remember ([\w -]{1,40}) = (.{1,200})', text, re.I)
        if match:
            intent = 'save', normalize_key(match[1]), match[2]
        match = re.fullmatch(r'(recall|forget) ([\w -]{1,40})', text, re.I)
        if intent is None and match:
            intent = match[1].lower(), normalize_key(match[2]), None
        if intent:
            action, key, value = intent
            if key.startswith('_'):
                return 'That key is reserved for robot settings.'
            if action == 'save' and not safe_fact(key, value):
                return 'Please choose a short fact without credentials or secrets.'
            if self.user_id is None:
                return 'I need a recognized user to access personal memory.'
            if action == 'save':
                if voice:
                    self.pending_fact = (key, value, self.clock())
                    self.private_fact_turn = True
                    return f'Did I get that right: {value}?'
                self.memory.remember(key, value, self.user_id)
                return "Got it. I'll remember that."
            if action == 'forget':
                self.memory.forget(key, self.user_id)
                return 'Forgotten.'
            return self.memory.recall(key, self.user_id) or 'I have no saved value for that.'
        return None

    def _companion_answer(self, normalized: str, lower: str) -> str | None:
        command = self.companion.command(normalized)
        if command is not None:
            if self.companion.last_reminder_id is not None:
                self.reminder_dialogue.remember_saved(normalized)
            return command
        if lower in ('who are you', 'what are you'):
            return identity_reply(lower, self.name)
        if lower in ('time', 'what time is it', 'what time is it?'):
            when = self.config.local_time(self.clock()).replace(second=0)
            return f'It is {spoken_time(when)}.'
        return None

    def _model_answer(self, text, speak):
        facts = relevant_facts(self.memory.db, text, 10, self.user_id)
        if facts and not self.provider:
            return self._describe_facts(facts)
        if self.provider:
            history = self._provider_history(text)
            self._prepare_provider(facts)
            try:
                if speak is not None:
                    streamed = self._stream_reply(history, speak)
                    if streamed is not None:
                        return streamed
                answer = validate_reply(self.provider.reply(history))
                self.last_response_backend = getattr(
                    self.provider,
                    'last_backend',
                    {ChatCloud: 'groq', Gemini: 'gemini'}.get(
                        type(self.provider), 'custom provider'
                    ),
                )
                return answer
            except PROVIDER_ERRORS:
                if self.diagnostics:
                    self.diagnostics('fallback', 'Using offline replies.')
                return self._offline(text, facts, unavailable=True)
        return self._offline(text, facts)

    def _stream_reply(self, history, speak):
        if isinstance(self.provider, FallbackProvider):
            answer = self.provider.cloud_reply(history, speak)
            if answer is None:
                raise ValueError('No model response available.')
            self.last_response_backend = self.provider.last_backend
            return answer
        if isinstance(self.provider, (ChatCloud, Gemini)):
            name = 'Groq' if isinstance(self.provider, ChatCloud) else 'Gemini'
            answer = timed_stream(
                self.provider.reply_stream(history), speak, name, diagnostics=self.diagnostics
            )
            self.last_response_backend = name.lower()
            return answer
        return None

    def _provider_history(self, text):
        keep = 2 * (self.config.history_turns - 1)
        recent = self.history[-keep:] if keep else []
        return [(role, value[:600]) for role, value in recent] + [('user', text)]

    def _context_facts(self, facts):
        """The user's name and reminders, so the model answers from records, not guesses."""
        if self.user_id is None:
            return list(facts)
        extra = []
        name = self.memory.recall('name', self.user_id)
        if name and all(key != 'name' for key, _ in facts):
            extra.append(('name', name))
        now = self.config.local_time(self.clock())
        for due, label, repeat in self.memory.db.execute(
            'SELECT due,label,repeat FROM reminders WHERE user_id=? ORDER BY due,id LIMIT 6',
            (self.user_id,),
        ):
            when = self.config.local_time(due)
            extra.append(('reminder', describe_reminder(label, when, now, repeat == 'daily')))
        return extra + list(facts)

    def _prepare_provider(self, facts):
        if isinstance(self.provider, (Gemini, ChatCloud, FallbackProvider)):
            self.provider.prompt = system_prompt(
                self.name,
                self.personality,
                self.config.format_time(self.clock()),
                [(k, v) for k, v in self._context_facts(facts) if safe_fact(k, v)],
                self.memory.recall('_style') or '',
            )

    @property
    def name(self) -> str:
        return self.memory.recall('_name') or DEFAULT_NAME

    @property
    def personality(self) -> str:
        value = self.memory.recall('_personality')
        return value if value in ('concise', 'playful') else 'friendly'

    def _greeting(self, name=None):
        suffix = f', {name}' if name else ''
        return {
            'friendly': f'Hi{suffix}!',
            'concise': f'Hello{suffix}.',
            'playful': f'Hey{suffix}! Happy to see you.',
        }[self.personality]

    def _offline(self, text, facts, unavailable=False):
        if facts:
            return self._describe_facts(facts)
        name = self.memory.recall('name', self.user_id) if self.user_id else None
        return self.smalltalk.reply(
            normalize_command(text).lower(),
            self.personality,
            self.name,
            name,
            self._greeting(name),
            self.config.local_time(self.clock()),
            unavailable=unavailable,
        )
