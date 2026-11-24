import re
import time
from collections.abc import Callable

from rover.interfaces import Event, UserRecognized
from rover.memory_language import memory_intent, normalize_key, relevant_facts, safe_fact
from rover.providers import (
    PROVIDER_ERRORS,
    FallbackProvider,
    Gemini,
    LocalLLM,
    system_prompt,
    timed_stream,
)
from rover.reminders import MOTION_COMMANDS, Companion
from rover.runtime import TEXT_HELP
from rover.smalltalk import SmallTalk
from rover.text_normalize import normalize_command, validate_reply
from rover.timeparse import (
    CLOCK_TIME,
    DURATION,
    AmbiguousTime,
    Reminder,
    parse_reminder,
    parse_time,
    spoken_time,
)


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
        self.set_user('default')

    def set_user(self, user_id: str | None) -> None:
        if user_id is not None and (
            not isinstance(user_id, str) or not re.fullmatch(r'[A-Za-z0-9_.-]{1,80}', user_id)
        ):
            raise ValueError('Invalid user identifier.')
        if getattr(self, 'user_id', object()) != user_id:
            self.user_id = user_id
            self.companion.user_id = user_id
            self.reminder_context = None
            self.ambiguous_time = None
            self.reminder_draft = None
            self.pending_fact = None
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
        text = text.strip()
        if len(text) > 2000 or not text:
            return self._answer(text)
        command = normalize_command(text).lower()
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
            self.reminder_context = None
            self.ambiguous_time = None
            self.reminder_draft = None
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
        self.history.extend([('user', text), ('model', answer)])
        self.history = self.history[-2 * self.config.history_turns :]
        if self.user_id is not None and self.config.history_retention:
            self.memory.append_turn(
                self.user_id, self.clock(), text, answer, self.config.history_retention
            )

    @staticmethod
    def _describe_facts(facts):
        return (
            'I remember: ' + ', '.join(f'{key}: {value}' for key, value in facts)
            if facts
            else 'I have no saved facts to share.'
        )

    def _draft_reminder(self, text, now):
        lower = text.lower()
        draft = self.reminder_draft
        if draft and now - draft[2] > 90:
            draft = self.reminder_draft = None
        if re.fullmatch(r'(?:can you )?remind me(?: of something)?', lower):
            self.reminder_draft = (None, None, now)
            return 'Sure, what should I remind you about?'
        if not draft:
            return None
        if lower in ('time', 'what time is it', 'who are you', 'what are you', 'list reminders'):
            return None
        if lower.startswith(('remember ', 'forget ', 'recall ', 'cancel reminder ')):
            return None
        if lower in ('cancel', 'cancel that', 'never mind', 'cancel reminder'):
            self.reminder_draft = None
            self.ambiguous_time = None
            return 'Okay, I dropped that reminder.'
        label, timing, _ = draft
        candidate = re.sub(r'^(?:actually[, ]+|make it |change it to )', '', text, flags=re.I)
        if re.fullmatch(DURATION, candidate, re.I):
            candidate = 'in ' + candidate
        elif re.fullmatch(CLOCK_TIME, candidate, re.I):
            candidate = 'at ' + candidate
        if candidate.lower().startswith(('at ', 'in ', 'tomorrow ', 'every day ')):
            return self._draft_time(label, candidate, now)
        corrected = re.fullmatch(r'change the task to (.{1,200})', text, re.I)
        if corrected:
            self.reminder_draft = (corrected[1], timing, now)
            if timing is not None:
                self.reminder_draft = None
                return self._save_followup(corrected[1], timing, now)
            return 'Okay. When should I remind you?'
        if label is not None or self.ambiguous_time:
            return 'When should I remind you? Give a time with AM or PM, or say cancel.'
        label = re.sub(r'^(?:about |to )', '', candidate, flags=re.I)
        label = re.sub(r'^going to ', 'go to ', label, flags=re.I)
        if not 0 < len(label) <= 200:
            return 'What should I remind you about?'
        if timing is not None:
            self.reminder_draft = None
            return self._save_followup(label, timing, now)
        self.reminder_draft = (label, None, now)
        return 'When should I remind you?'

    def _draft_time(self, label, timing, now):
        try:
            parse_time(timing, self.config.local_time(now))
        except AmbiguousTime as exc:
            self.ambiguous_time = (exc.timing, label, now)
            return str(exc)
        except ValueError:
            return 'I didn’t catch the time. Say it again, including AM or PM.'
        if label is None:
            self.reminder_draft = (None, timing, now)
            return 'What should I remind you about?'
        self.reminder_draft = None
        return self._save_followup(label, timing, now)

    def _reminder_followup(self, text):
        now = self.clock()
        pending, self.reminder_context = self.reminder_context, None
        if pending and now - pending[2] > 90:
            pending = None
        if self.ambiguous_time and text.lower() in ('cancel', 'cancel that', 'never mind'):
            self.ambiguous_time = self.reminder_draft = None
            return 'Okay, I dropped that reminder.'
        clarification = self._clarify_hour(text, now)
        if clarification is not None:
            return clarification
        try:
            complete = parse_reminder(text, self.config.local_time(now))
        except AmbiguousTime as exc:
            self.ambiguous_time = (exc.timing, exc.label, now)
            return str(exc)
        except ValueError:
            complete = None
        if complete is not None:
            self.reminder_draft = None
            return None
        drafted = self._draft_reminder(text, now)
        if drafted is not None:
            return drafted
        incomplete = re.fullmatch(r'remind me (to|that) (.{1,200})', text, re.I)
        if (
            incomplete
            and complete is None
            and not re.search(
                rf'\bin {DURATION}\b|\b(?:in|at) [0-9+-]|\btomorrow at ', incomplete[2], re.I
            )
        ):
            label = ('that ' if incomplete[1].lower() == 'that' else '') + incomplete[2]
            self.reminder_context = (label, None, now)
            return 'When should I remind you?'
        if pending and pending[1] is None:
            if text.lower() in ('cancel', 'cancel that', 'never mind', 'cancel reminder'):
                return 'Okay, I dropped that reminder.'
            scheduled = self._schedule_followup(pending[0], text, now)
            if scheduled is not None:
                return scheduled
            self.reminder_context = pending
        if re.fullmatch(r'\d{1,2}:\d{2}(?: ?[ap]m)?', text, re.I):
            return 'What would you like me to remind you about? Include AM or PM if needed.'
        if text.lower() == 'what about tomorrow':
            if pending and pending[1]:
                return (
                    'Should I add a new reminder for tomorrow or replace the existing one? '
                    'Give the task and time to add one.'
                )
            return 'What would you like me to remind you about tomorrow, and at what time?'
        return None

    def _schedule_followup(self, label: str, text: str, now: float) -> str | None:
        timing = re.sub(r'^make it ', '', text, flags=re.I)
        if re.fullmatch(DURATION, timing, re.I):
            timing = 'in ' + timing
        elif re.fullmatch(CLOCK_TIME, timing, re.I):
            timing = 'at ' + timing
        if timing.lower().startswith(('in ', 'at ', 'tomorrow ', 'every day ')):
            return self._save_followup(label, timing, now)
        return None

    def _clarify_hour(self, text: str, now: float) -> str | None:
        ambiguity, self.ambiguous_time = self.ambiguous_time, None
        if ambiguity and now - ambiguity[2] <= 90:
            timing, label, _ = ambiguity
            match = re.fullmatch(r'(?:(\d{1,2})(:\d{2})? ?)?([ap]m)', text, re.I)
            if match:
                prefix, _, hour = timing.rpartition('at ')
                old_hour, colon, minutes = hour.partition(':')
                clock = (match[1] or old_hour) + (match[2] or colon + minutes)
                timing = f'{prefix}at {clock} {match[3]}'
                if self.reminder_draft:
                    return self._draft_time(label, timing, now)
                return self._save_followup(label, timing, now)
            if self.reminder_draft:
                self.ambiguous_time = ambiguity
        return None

    def _save_followup(self, label, timing, now):
        try:
            due, daily = parse_time(timing, self.config.local_time(now))
        except AmbiguousTime as exc:
            self.ambiguous_time = (exc.timing, label, now)
            return str(exc)
        except ValueError as exc:
            self.reminder_context = (label, None, now)
            return str(exc)
        answer = self.companion.save_reminder(Reminder(label, due, daily))
        self.reminder_context = (label, self.companion.last_reminder_id, now)
        return answer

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
        if lower in ('end conversation', 'goodbye', 'bye', 'stop moving'):
            self.reminder_context = self.ambiguous_time = self.reminder_draft = None
        if lower == 'end conversation':
            self.reminder_context = None
            self.ambiguous_time = None
            self.reminder_draft = None
            return 'See you later!'
        if lower in MOTION_COMMANDS:
            return self._companion_answer(normalized, lower)
        if lower in ('goodbye', 'bye', 'see you'):
            self.reminder_context = self.ambiguous_time = self.reminder_draft = None
            return 'See you later!'
        if lower in ('thanks buddy', 'thanks, buddy'):
            return 'Anytime.'
        if lower.replace('’', "'") == "i'm going to eat":
            return 'Enjoy your meal!'
        if lower in ('thank you', 'thanks', 'good morning'):
            return self._offline(text, [])
        if lower in ('what is your name', "what's your name", 'what’s your name'):
            return f'I’m {self.name}.'
        followup = self._reminder_followup(normalized)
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
                self.reminder_context = (normalized, self.companion.last_reminder_id, self.clock())
            return command
        if lower in ('who are you', 'what are you'):
            return f'I’m {self.name}, your desk companion.'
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
                    {LocalLLM: 'llama.cpp', Gemini: 'gemini'}.get(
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
        local = self.provider
        if isinstance(self.provider, FallbackProvider):
            cloud_answer = self.provider.cloud_reply(history, speak)
            if cloud_answer:
                self.last_response_backend = self.provider.last_backend
                return cloud_answer
            local = self.provider.local
            if local is None:
                raise ValueError('No model response available.')
            local.prompt = self.provider.prompt
        elif isinstance(self.provider, Gemini):
            answer = timed_stream(
                self.provider.reply_stream(history), speak, 'Gemini', diagnostics=self.diagnostics
            )
        if isinstance(local, LocalLLM):
            if self.diagnostics:
                self.diagnostics('thinking', 'llama.cpp is preparing a reply.')
            answer = timed_stream(
                local.reply_stream(history), speak, 'llama.cpp', diagnostics=self.diagnostics
            )
            self.last_response_backend = 'llama.cpp'
            return answer
        if isinstance(self.provider, FallbackProvider):
            answer = validate_reply(local.reply(history))
            self.last_response_backend = 'llama.cpp'
            return answer
        return None

    def _provider_history(self, text):
        keep = 2 * (self.config.history_turns - 1)
        recent = self.history[-keep:] if keep else []
        return [(role, value[:600]) for role, value in recent] + [('user', text)]

    def _prepare_provider(self, facts):
        if isinstance(self.provider, (Gemini, LocalLLM, FallbackProvider)):
            self.provider.prompt = system_prompt(
                self.name,
                self.personality,
                self.config.format_time(self.clock()),
                [(k, v) for k, v in facts if safe_fact(k, v)],
                self.memory.recall('_style') or '',
            )

    @property
    def name(self) -> str:
        return self.memory.recall('_name') or 'Rover'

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
