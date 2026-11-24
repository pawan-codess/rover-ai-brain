"""Deterministic companion commands; no direct motor access."""
import re
import time
from config import Config


class Companion:
    def __init__(self, memory, controller=None, clock=time.time, config=None):
        self.memory = memory
        self.controller = controller
        self.clock = clock
        self.config = config if config is not None else Config.from_env()
        with memory.db:
            memory.db.execute('CREATE TABLE IF NOT EXISTS reminders (id INTEGER PRIMARY KEY, due REAL NOT NULL, label TEXT NOT NULL)')

    def command(self, text):
        lower = text.lower()
        match = re.fullmatch(r'remind me in (\d{1,4}) minutes? to (.{1,200})', text, re.I)
        if match:
            minutes = int(match[1])
            if not 1 <= minutes <= 1440:
                return 'Choose between 1 and 1440 minutes.'
            with self.memory.db:
                cursor = self.memory.db.execute('INSERT INTO reminders (due,label) VALUES (?,?)', (self.clock()+60*minutes, match[2]))
            return f'Reminder {cursor.lastrowid} saved.'
        if lower == 'list reminders':
            rows = self.memory.db.execute('SELECT id,due,label FROM reminders ORDER BY due,id').fetchall()
            return '\n'.join(f'{i}: {label} ({self.config.format_time(due)})' for i,due,label in rows) or 'No reminders.'
        match = re.fullmatch(r'cancel reminder (\d{1,9})', lower)
        if match:
            with self.memory.db:
                count = self.memory.db.execute('DELETE FROM reminders WHERE id=?', (int(match[1]),)).rowcount
            return 'Reminder cancelled.' if count else 'Reminder not found.'
        match = re.fullmatch(r'personality (friendly|concise|playful)', lower)
        if match:
            self.memory.remember('_personality', match[1])
            return 'Personality updated.'
        commands = {'look left': 'look_left', 'look right': 'look_right', 'stop moving': 'stop', 'display happy expression': 'happy'}
        if lower in commands:
            if self.controller is None:
                return 'Hardware is not connected; no movement was requested.'
            try:
                # Controller must enforce safety atomically at execution time.
                accepted = self.controller.request(commands[lower])
            except Exception:
                return 'Controller unavailable; action not confirmed.'
            return 'Controller accepted the request.' if accepted is True else 'Controller rejected the request.'
        return None

    def due(self):
        return self.memory.db.execute('SELECT id,label FROM reminders WHERE due<=? ORDER BY due,id', (self.clock(),)).fetchall()

    def acknowledge(self, reminder_id):
        with self.memory.db:
            self.memory.db.execute('DELETE FROM reminders WHERE id=? AND due<=?', (reminder_id,self.clock()))
