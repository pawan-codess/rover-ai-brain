"""Hardware-independent ROVER assistant prototype."""
import argparse
import os
import re
import sqlite3
import urllib.request
import json
from datetime import datetime
from companion import Companion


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
    def __init__(self, memory, provider=None, controller=None):
        self.memory, self.provider = memory, provider
        self.history = []
        self.companion = Companion(memory, controller)

    def respond(self, text):
        text = text.strip()[:2000]
        lower = text.lower()
        if not text:
            return 'I did not catch that.'
        command = self.companion.command(text)
        if command is not None:
            return command
        if lower in ('time', 'what time is it', 'what time is it?'):
            return datetime.now().strftime('It is %H:%M.')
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
        self.history.append(('user', text))
        if self.provider:
            try:
                if isinstance(self.provider, Gemini):
                    style = self.memory.recall('_personality')
                    self.provider.personality = style if style in ('friendly', 'concise', 'playful') else 'friendly'
                answer = self.provider.reply(self.history[-11:])
            except (OSError, ValueError, KeyError, IndexError, TypeError):
                answer = 'My online service is unavailable. Offline memory and time commands still work.'
        else:
            answer = 'I am ROVER in offline mode. Try time, remember color = blue, or recall color.'
        self.history.append(('model', answer))
        self.history = self.history[-12:]
        return answer


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--db', default='rover.db')
    parser.add_argument('--online', action='store_true')
    args = parser.parse_args()
    provider = Gemini(os.environ['GEMINI_API_KEY'], os.environ['ROVER_MODEL']) if args.online else None
    memory = Memory(args.db)
    brain = Brain(memory, provider)
    try:
        while True:
            for reminder_id, label in brain.companion.due():
                print('ROVER reminder:', label)
                brain.companion.acknowledge(reminder_id)
            text = input('You: ')
            if text.strip().lower() in ('exit', 'quit'):
                break
            print('ROVER:', brain.respond(text))
    except (EOFError, KeyboardInterrupt):
        pass
    finally:
        memory.close()


if __name__ == '__main__':
    main()
