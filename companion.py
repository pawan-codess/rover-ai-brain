"""Deterministic companion commands; no direct motor access."""
import math
import re
import time
from config import Config
from interfaces import ACTIONS, Controller
from timeparse import parse_reminder


class Companion:
    def __init__(self, memory, controller: Controller | None = None, clock=time.time, config=None):
        self.memory = memory
        self.controller = controller
        self.clock = clock
        self.config = config if config is not None else Config.from_env()
        with memory.db:
            memory.db.execute('CREATE TABLE IF NOT EXISTS reminders (id INTEGER PRIMARY KEY, due REAL NOT NULL, label TEXT NOT NULL)')

            columns = {column[1] for column in memory.db.execute('PRAGMA table_info(reminders)')}
            if 'repeat' not in columns:
                memory.db.execute('ALTER TABLE reminders ADD COLUMN repeat TEXT')

    def save_reminder(self, reminder):
        with self.memory.db:
            cursor = self.memory.db.execute(
                'INSERT INTO reminders (due,label,repeat) VALUES (?,?,?)',
                (reminder.due, reminder.label, 'daily' if reminder.daily else None),
            )
        return f'Reminder {cursor.lastrowid} saved.'

    def command(self, text):
        lower = text.lower()
        try:
            reminder = parse_reminder(text, self.config.local_time(self.clock()))
        except ValueError as exc:
            return str(exc)
        if reminder is not None:
            return self.save_reminder(reminder)
        if lower == 'list reminders':
            rows = self.memory.db.execute('SELECT id,due,label,repeat FROM reminders ORDER BY due,id').fetchall()
            return '\n'.join(f'{i}: {label} ({self.config.format_time(due)})' + (' daily' if repeat == 'daily' else '') for i,due,label,repeat in rows) or 'No reminders.'
        match = re.fullmatch(r'cancel reminder (\d{1,9})', lower)
        if match:
            with self.memory.db:
                count = self.memory.db.execute('DELETE FROM reminders WHERE id=?', (int(match[1]),)).rowcount
            return 'Reminder cancelled.' if count else 'Reminder not found.'
        if lower.startswith('call yourself '):
            name = text[len('call yourself '):].strip()
            if not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9 '-]{0,29}", name):
                return 'Choose a robot name of 1 to 30 letters, digits, spaces, apostrophes, or hyphens.'
            self.memory.remember('_name', name)
            return f'You can call me {name}.'
        if lower.startswith('style '):
            style = text[len('style '):].strip()
            if len(style) > 160:
                return 'Choose a style of up to 160 characters.'
            self.memory.remember('_style', '' if style.lower() == 'reset' else style)
            return 'Model reply style updated.'
        match = re.fullmatch(r'personality (friendly|concise|playful)', lower)
        if match:
            self.memory.remember('_personality', match[1])
            return 'Personality updated.'
        commands = {'look left': 'look_left', 'look right': 'look_right', 'look center': 'look_center', 'stop moving': 'stop', 'display happy expression': 'happy'}
        if commands.get(lower) in ACTIONS:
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
        now = self.clock()
        with self.memory.db:
            row = self.memory.db.execute(
                'SELECT due,repeat FROM reminders WHERE id=? AND due<=?', (reminder_id, now)
            ).fetchone()
            if row is None:
                return
            due, repeat = row
            if repeat == 'daily':
                next_due = due + (math.floor((now - due) / 86400) + 1) * 86400
                self.memory.db.execute('UPDATE reminders SET due=? WHERE id=? AND due=?', (next_due, reminder_id, due))
            else:
                self.memory.db.execute('DELETE FROM reminders WHERE id=? AND due=?', (reminder_id, due))
