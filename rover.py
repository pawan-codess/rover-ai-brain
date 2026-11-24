"""Hardware-independent ROVER assistant prototype."""
import argparse
from config import Config
from interfaces import Event, UserRecognized
from providers import FallbackProvider, PROVIDER_ERRORS, read_json, speak_stream, system_prompt
import os
import re
import sqlite3
import urllib.request
import json
import time
from companion import Companion
from runtime import TEXT_HELP, LocalLLM, text_loop
from timeparse import AmbiguousTime, DURATION, Reminder, parse_reminder, parse_time, spoken_time
from smalltalk import SmallTalk
from audit_tools import normalize_command, validate_reply
from memory_language import memory_intent, normalize_key, relevant_facts, safe_fact


class Memory:
    def __init__(self, path):
        self.db = sqlite3.connect(path)
        self.db.execute('CREATE TABLE IF NOT EXISTS conversation ('
                        'id INTEGER PRIMARY KEY, user_id TEXT NOT NULL, ts REAL NOT NULL, '
                        'role TEXT NOT NULL, text TEXT NOT NULL)')
        self.db.execute('CREATE INDEX IF NOT EXISTS conversation_user ON conversation(user_id,id)')
        self.db.execute('CREATE TABLE IF NOT EXISTS memory (key TEXT PRIMARY KEY, value TEXT NOT NULL)')

        self.db.execute('CREATE TABLE IF NOT EXISTS user_memory (user_id TEXT, key TEXT, value TEXT NOT NULL, PRIMARY KEY (user_id,key))')
        with self.db:
            if not self.recall('_fact_migration'):
                for key, value in self.db.execute("SELECT key,value FROM memory WHERE substr(key,1,1) != '_'"):
                    self.db.execute('INSERT OR IGNORE INTO user_memory VALUES (?,?,?)', ('default', normalize_key(key), value))
                self.db.execute("INSERT OR IGNORE INTO memory VALUES ('_fact_migration','1')")

    def conversation(self, user_id, turns):
        return [(role, text) for _, role, text in self.recent_conversation(user_id, turns)]

    def recent_conversation(self, user_id, turns):
        rows = self.db.execute(
            'SELECT ts,role,text FROM conversation WHERE user_id=? ORDER BY id DESC LIMIT ?',
            (user_id, 2 * turns),
        ).fetchall()
        return reversed(rows)

    def append_turn(self, user_id, timestamp, text, answer, retention):
        with self.db:
            self.db.executemany(
                'INSERT INTO conversation (user_id,ts,role,text) VALUES (?,?,?,?)',
                ((user_id, timestamp, 'user', text), (user_id, timestamp, 'model', answer)),
            )
            self.db.execute(
                'DELETE FROM conversation WHERE user_id=? AND id <= ('
                'SELECT id FROM conversation WHERE user_id=? ORDER BY id DESC LIMIT 1 OFFSET ?)',
                (user_id, user_id, 2 * retention),
            )

            self.db.execute(
                'DELETE FROM conversation WHERE id <= ('
                'SELECT id FROM conversation ORDER BY id DESC LIMIT 1 OFFSET 20000)'
            )

    def clear_conversation(self, user_id):
        with self.db:
            self.db.execute('DELETE FROM conversation WHERE user_id=?', (user_id,))

    def remember(self, key, value, user_id='default'):
        with self.db:
            if key.startswith('_'):
                self.db.execute('INSERT OR REPLACE INTO memory VALUES (?, ?)', (key, value))
            else:
                self.db.execute('INSERT OR REPLACE INTO user_memory VALUES (?,?,?)', (user_id,key,value))
                self.db.execute(
                    'DELETE FROM user_memory WHERE user_id=? AND rowid IN ('
                    'SELECT rowid FROM user_memory WHERE user_id=? ORDER BY rowid DESC LIMIT -1 OFFSET 1000)',
                    (user_id, user_id),
                )

    def recall(self, key, user_id='default'):
        if key.startswith('_'):
            row = self.db.execute('SELECT value FROM memory WHERE key=?', (key,)).fetchone()
        else:
            row = self.db.execute('SELECT value FROM user_memory WHERE user_id=? AND key=?', (user_id,key)).fetchone()
        return row[0] if row else None

    def forget(self, key, user_id='default'):
        with self.db:
            self.db.execute('DELETE FROM user_memory WHERE user_id=? AND key=?', (user_id,key))

    def facts(self, user_id):
        return self.db.execute('SELECT key,value FROM user_memory WHERE user_id=? ORDER BY rowid DESC LIMIT 10', (user_id,)).fetchall()

    def close(self):
        self.db.close()


class Gemini:
    def __init__(self, key, model, timeout=6):
        if not re.fullmatch(r'[A-Za-z0-9._-]+', model):
            raise ValueError('Invalid model name')
        self.key, self.model = key, model
        self.timeout = timeout
        self.prompt = None

    def reply(self, history):
        url = f'https://generativelanguage.googleapis.com/v1beta/models/{self.model}:generateContent'
        prompt = self.prompt or system_prompt('ROVER', 'friendly', Config().format_time(time.time()), [])
        body = {
            'systemInstruction': {'parts': [{'text': prompt}]},
            'contents': [{'role': role, 'parts': [{'text': message}]} for role, message in history],
            'generationConfig': {'maxOutputTokens': 128},
        }
        request = urllib.request.Request(url, json.dumps(body).encode(), {'Content-Type': 'application/json', 'x-goog-api-key': self.key})
        with urllib.request.urlopen(request, timeout=self.timeout) as response:
            data = read_json(response)
        return data['candidates'][0]['content']['parts'][0]['text']


class Brain:
    def __init__(self, memory, provider=None, controller=None, *, config=None, clock=time.time):
        self.memory, self.provider = memory, provider
        self.companion = Companion(memory, controller, clock, config)
        self.config = self.companion.config
        self.clock = clock
        self.greeted_at = {}
        self.smalltalk = SmallTalk()
        self.set_user('default')

    def set_user(self, user_id):
        if user_id is not None and (not isinstance(user_id, str) or not re.fullmatch(r'[A-Za-z0-9_.-]{1,80}', user_id)):
            raise ValueError('Invalid user identifier.')
        if getattr(self, 'user_id', object()) != user_id:
            self.user_id = user_id
            self.companion.user_id = user_id
            self.reminder_context = None
            self.ambiguous_time = None
            self.history = self.memory.conversation(user_id, min(self.config.history_turns, self.config.history_retention)) if user_id and self.config.history_retention else []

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

    def respond_voice(self, text, speak):
        return self.respond(text, speak=speak)

    def respond(self, text, *, speak=None):
        self.last_response_backend = 'offline rules'
        text = text.strip()
        if len(text) > 2000 or not text:
            return self._answer(text)
        command = normalize_command(text).lower()
        if command == 'show history':
            if not self.config.history_retention or self.user_id is None:
                return 'No stored conversation is available for this session.'
            rows = self.memory.recent_conversation(self.user_id, min(3, self.config.history_turns))
            return '\n'.join(
                f'{self.config.format_time(timestamp)} {"You" if role == "user" else self.name}: {value[:180]}'
                for timestamp, role, value in rows
            ) or 'No stored conversation.'
        if command in ('clear history', 'forget our conversation'):
            if self.user_id is not None:
                self.memory.clear_conversation(self.user_id)
            self.history.clear()
            self.reminder_context = None
            self.ambiguous_time = None
            return 'Conversation history cleared.'
        answer = self._answer(text, speak=speak)
        if answer != 'Please choose a short fact without credentials or secrets.':
            self._record_turn(text, answer)
        return answer

    def _record_turn(self, text, answer):
        answer = answer[:2000]
        self.history.extend([('user', text), ('model', answer)])
        self.history = self.history[-2 * self.config.history_turns:]
        if self.user_id is not None and self.config.history_retention:
            self.memory.append_turn(self.user_id, self.clock(), text, answer, self.config.history_retention)

    @staticmethod
    def _describe_facts(facts):
        return 'I remember: ' + ', '.join(f'{key}: {value}' for key, value in facts) if facts else 'I have no saved facts to share.'

    def _reminder_followup(self, text):
        now = self.clock()
        pending, self.reminder_context = self.reminder_context, None
        if pending and now - pending[2] > 90:
            pending = None
        ambiguity, self.ambiguous_time = self.ambiguous_time, None
        if ambiguity and now - ambiguity[2] <= 90:
            timing, label, _ = ambiguity
            match = re.fullmatch(r'(?:([0-9]{1,2}) ?)?([ap]m)', text, re.I)
            if match:
                prefix, _, hour = timing.rpartition('at ')
                timing = f'{prefix}at {match[1] or hour} {match[2]}'
                return self._save_followup(label, timing, now)
        try:
            complete = parse_reminder(text, self.config.local_time(now))
        except AmbiguousTime as exc:
            self.ambiguous_time = (exc.timing, exc.label, now)
            return str(exc)
        except ValueError:
            complete = None
        incomplete = re.fullmatch(r'remind me to (.{1,200})', text, re.I)
        if incomplete and complete is None and not re.search(
            rf'\bin {DURATION}\b|\b(?:in|at) [0-9+-]|\btomorrow at ', incomplete[1], re.I
        ):
            self.reminder_context = (incomplete[1], None, now)
            return 'When should I remind you?'
        if pending and pending[1] is None:
            timing = re.sub(r'^make it ', '', text, flags=re.I)
            if re.fullmatch(DURATION, timing, re.I):
                timing = 'in ' + timing
            if timing.lower().startswith(('in ', 'at ', 'tomorrow ', 'every day ')):
                return self._save_followup(pending[0], timing, now)
        if text.lower() == 'what about tomorrow':
            if pending and pending[1]:
                return 'Should I add a new reminder for tomorrow or replace the existing one? Give the task and time to add one.'
            return 'What would you like me to remind you about tomorrow, and at what time?'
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
        lower = normalized.lower()
        if not text:
            return 'I did not catch that.'
        if lower == 'help':
            return TEXT_HELP
        if lower == 'end conversation':
            self.reminder_context = None
            self.ambiguous_time = None
            return 'See you later!'
        followup = self._reminder_followup(normalized)
        if followup is not None:
            return followup
        if lower == 'what do you know about me':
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
                self.memory.remember(key, value, self.user_id)
                return 'Remembered.'
            if action == 'forget':
                self.memory.forget(key, self.user_id)
                return 'Forgotten.'
            return self.memory.recall(key, self.user_id) or 'I have no saved value for that.'
        command = self.companion.command(normalized)
        if command is not None:
            if self.companion.last_reminder_id is not None:
                self.reminder_context = (normalized, self.companion.last_reminder_id, self.clock())
            return command
        if lower in ('time', 'what time is it', 'what time is it?'):
            return f'It is {spoken_time(self.config.local_time(self.clock()))}.'
        facts = relevant_facts(self.memory.db, text, 10, self.user_id)
        if facts and not self.provider:
            return self._describe_facts(facts)
        if self.provider:
            history = self._provider_history(text)
            self._prepare_provider(facts)
            local = self.provider if isinstance(self.provider, LocalLLM) else (
                self.provider.local if isinstance(self.provider, FallbackProvider) else None
            )
            try:
                if speak is not None and isinstance(local, LocalLLM):
                    if isinstance(self.provider, FallbackProvider):
                        cloud_answer = self.provider.cloud_reply(history)
                        if cloud_answer:
                            self.last_response_backend = 'gemini'
                            return cloud_answer
                        local.prompt = self.provider.prompt
                    answer = speak_stream(local.reply_stream(history), speak)
                    self.last_response_backend = 'llama.cpp'
                    return answer
                answer = validate_reply(self.provider.reply(history))
                self.last_response_backend = getattr(
                    self.provider, 'last_backend',
                    {LocalLLM: 'llama.cpp', Gemini: 'gemini'}.get(type(self.provider), 'custom provider'),
                )
                return answer
            except PROVIDER_ERRORS:
                return self._offline(text, facts, unavailable=True)
        return self._offline(text, facts)

    def _provider_history(self, text):
        keep = 2 * (self.config.history_turns - 1)
        recent = self.history[-keep:] if keep else []
        return [(role, value[:600]) for role, value in recent] + [('user', text)]

    def _prepare_provider(self, facts):
        if isinstance(self.provider, (Gemini, LocalLLM, FallbackProvider)):
            self.provider.prompt = system_prompt(
                self.name, self.personality,
                self.config.format_time(self.clock()), [(k, v) for k, v in facts if safe_fact(k, v)],
                self.memory.recall('_style') or '',
            )

    @property
    def name(self):
        return self.memory.recall('_name') or 'ROVER'

    @property
    def personality(self):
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
        reply = self.smalltalk.reply(
            normalize_command(text).lower(), self.personality, self.name, name,
            self._greeting(name), self.config.local_time(self.clock()),
        )
        return 'My language model is unavailable. ' + reply if unavailable else reply


def configured_provider(parser, args, config=None):
    config = config or Config.from_env()
    cloud = local = None
    if args.online:
        key, model = os.getenv('GEMINI_API_KEY'), os.getenv('ROVER_MODEL')
        if not key or not model:
            parser.error('--online requires GEMINI_API_KEY and ROVER_MODEL.')
        try:
            cloud = Gemini(key, model, config.cloud_timeout)
        except ValueError as exc:
            parser.error(str(exc))
    if args.local:
        try:
            local = LocalLLM(args.local_port, config.local_timeout)
        except ValueError as exc:
            parser.error(str(exc))
    return FallbackProvider(cloud, local) if cloud or local else None


def main():
    parser = argparse.ArgumentParser()
    try:
        config = Config.from_env()
    except ValueError as exc:
        parser.error(str(exc))
    parser.add_argument('--db', default=config.db_path)
    parser.add_argument('--online', action='store_true')
    parser.add_argument('--local', action='store_true')
    parser.add_argument('--local-port', type=int, default=config.local_port)
    args = parser.parse_args()
    provider = configured_provider(parser, args, config)
    memory = Memory(args.db)
    brain = Brain(memory, provider, config=config)
    try:
        text_loop(brain)
    except (EOFError, KeyboardInterrupt):
        pass
    finally:
        memory.close()


if __name__ == '__main__':
    main()
