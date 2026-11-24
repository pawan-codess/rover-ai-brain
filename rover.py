"""Hardware-independent ROVER assistant prototype."""
import argparse
from config import Config
import os
import re
import sqlite3
import urllib.request
import json
import time
from companion import Companion
from runtime import LocalLLM, text_loop
from audit_tools import normalize_command, validate_reply
from memory_language import memory_intent, relevant_facts


class Memory:
    def __init__(self, path):
        self.db = sqlite3.connect(path)
        self.db.execute('CREATE TABLE IF NOT EXISTS memory (key TEXT PRIMARY KEY, value TEXT NOT NULL)')

    def remember(self, key, value):
        with self.db:
            self.db.execute('INSERT OR REPLACE INTO memory VALUES (?, ?)', (key, value))

    def recall(self, key):
        row = self.db.execute('SELECT value FROM memory WHERE key = ?', (key,)).fetchone()
        return row[0] if row else None

    def forget(self, key):
        with self.db:
            self.db.execute('DELETE FROM memory WHERE key = ?', (key,))

    def close(self):
        self.db.close()


class Gemini:
    def __init__(self, key, model):
        if not re.fullmatch(r'[A-Za-z0-9._-]+', model):
            raise ValueError('Invalid model name')
        self.key, self.model = key, model
        self.personality = 'friendly'

    def reply(self, history):
        url = f'https://generativelanguage.googleapis.com/v1beta/models/{self.model}:generateContent'
        body = {'systemInstruction': {'parts': [{'text': f'You are ROVER, a {self.personality} desktop companion. You cannot operate hardware. Never claim to have performed actions.'}]}, 'contents': [{'role': role, 'parts': [{'text': message}]} for role, message in history]}
        request = urllib.request.Request(url, json.dumps(body).encode(), {'Content-Type': 'application/json', 'x-goog-api-key': self.key})
        with urllib.request.urlopen(request, timeout=15) as response:
            data = json.load(response)
        return data['candidates'][0]['content']['parts'][0]['text']


class Brain:
    def __init__(self, memory, provider=None, controller=None, *, config=None, clock=time.time):
        self.memory, self.provider = memory, provider
        self.history = []
        self.companion = Companion(memory, controller, clock, config)

    def respond(self, text):
        text = text.strip()
        if len(text) > 2000:
            return 'Please shorten your request.'
        normalized = normalize_command(text)
        lower = normalized.lower()
        if not text:
            return 'I did not catch that.'
        intent = memory_intent(text)
        if intent:
            action, key, value = intent
            if action == 'save':
                self.memory.remember(key, value)
                return 'Remembered.'
            return self.memory.recall(key) or 'I have no saved value for that.'
        command = self.companion.command(normalized)
        if command is not None:
            return command
        if lower in ('time', 'what time is it', 'what time is it?'):
            return self.companion.config.local_time(self.companion.clock()).strftime('It is %H:%M.')
        match = re.fullmatch(r'remember ([\w -]{1,40}) = (.{1,200})', text, re.I)
        if match:
            self.memory.remember(match[1].lower(), match[2])
            return 'Remembered.'
        match = re.fullmatch(r'(recall|forget) ([\w -]{1,40})', text, re.I)
        if match:
            key = match[2].lower()
            if match[1].lower() == 'forget':
                self.memory.forget(key)
                return 'Forgotten.'
            return self.memory.recall(key) or 'I have no saved value for that.'
        facts = relevant_facts(self.memory.db, text)
        if facts and not self.provider:
            return 'I remember: ' + '; '.join(f'{key}: {value}' for key, value in facts)
        self.history.append(('user', text))
        if self.provider:
            try:
                if isinstance(self.provider, (Gemini, LocalLLM)):
                    style = self.memory.recall('_personality')
                    self.provider.personality = style if style in ('friendly', 'concise', 'playful') else 'friendly'
                answer = validate_reply(self.provider.reply(self.history[-11:]))
            except (OSError, ValueError, KeyError, IndexError, TypeError):
                answer = 'My language model is unavailable. Offline memory and time commands still work.'
        else:
            answer = 'I am ROVER in offline mode. Try time, remember color = blue, or recall color.'
        self.history.append(('model', answer))
        self.history = self.history[-12:]
        return answer


def main():
    parser = argparse.ArgumentParser()
    try:
        config = Config.from_env()
    except ValueError as exc:
        parser.error(str(exc))
    parser.add_argument('--db', default=config.db_path)
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument('--online', action='store_true')
    mode.add_argument('--local', action='store_true')
    parser.add_argument('--local-port', type=int, default=config.local_port)
    args = parser.parse_args()
    provider = Gemini(os.environ['GEMINI_API_KEY'], os.environ['ROVER_MODEL']) if args.online else LocalLLM(args.local_port) if args.local else None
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
