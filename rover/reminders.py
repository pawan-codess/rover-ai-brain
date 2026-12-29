"""Deterministic companion commands; no direct motor access."""

import math
import re
import time

from rover.config import Config
from rover.interfaces import ACTIONS, Controller
from rover.timeparse import parse_reminder, spoken_time

MOTION_COMMANDS = {
    'look left': 'look_left',
    'look right': 'look_right',
    'look center': 'look_center',
    'stop moving': 'stop',
    'display happy expression': 'happy',
}


class Companion:
    def __init__(self, memory, controller: Controller | None = None, clock=time.time, config=None):
        self.memory = memory
        self.controller = controller
        self.clock = clock
        self.last_reminder_id = None
        self.user_id = 'default'
        self.config = config if config is not None else Config.from_env()
        with memory.db:
            memory.db.execute('BEGIN IMMEDIATE')
            memory.db.execute(
                'CREATE TABLE IF NOT EXISTS reminders ('
                'id INTEGER PRIMARY KEY, due REAL NOT NULL, label TEXT NOT NULL)'
            )

            columns = {column[1] for column in memory.db.execute('PRAGMA table_info(reminders)')}
            if 'repeat' not in columns:
                memory.db.execute('ALTER TABLE reminders ADD COLUMN repeat TEXT')
            if 'user_id' not in columns:
                memory.db.execute(
                    "ALTER TABLE reminders ADD COLUMN user_id TEXT NOT NULL DEFAULT 'default'"
                )
            memory.db.execute(
                'CREATE INDEX IF NOT EXISTS reminders_user_due ON reminders(user_id,due,id)'
            )

    def save_reminder(self, reminder):
        self.last_reminder_id = None
        if self.user_id is None:
            return 'I need a recognized user to save a reminder.'
        with self.memory.db:
            cursor = self.memory.db.execute(
                'INSERT INTO reminders (due,label,repeat,user_id) VALUES (?,?,?,?)',
                (reminder.due, reminder.label, 'daily' if reminder.daily else None, self.user_id),
            )
        self.last_reminder_id = cursor.lastrowid
        schedule = self._schedule(reminder.due, reminder.daily, relative=reminder.relative)
        if reminder.label == 'wake up':
            action = 'wake you up'
        elif reminder.label.startswith(('that ', 'about ')):
            action = f'remind you {reminder.label}'
        else:
            action = f'remind you to {reminder.label}'
        return f'Okay, I’ll {action} {schedule}.'

    def _schedule(self, due, daily, *, relative=False):
        """When a reminder is due, worded to be spoken: "in 10 minutes", "at 5:00 pm"."""
        left = due - self.clock()
        if relative and not daily and 0 < left < 3600:
            amount, unit = (round(left), 'second') if left < 59.5 else (round(left / 60), 'minute')
            return f'in {amount} {unit}{"" if amount == 1 else "s"}'
        when = self.config.local_time(due)
        clock = spoken_time(when.replace(second=0))
        days = (when.date() - self.config.local_time(self.clock()).date()).days
        if daily:
            return f'every day at {clock}'
        if days == 0:
            return f'at {clock}'
        if days == 1:
            return f'at {clock} tomorrow'
        return f'at {clock} on {when:%B} {when.day}'

    def command(self, text):
        self.last_reminder_id = None
        lower = text.lower()
        try:
            reminder = parse_reminder(text, self.config.local_time(self.clock()))
        except ValueError as exc:
            return str(exc)
        if reminder is not None:
            return self.save_reminder(reminder)
        return self._manage(lower) or self._settings(text, lower) or self._motion(lower)

    def _manage(self, lower: str) -> str | None:
        if lower == 'list reminders':
            rows = self.memory.db.execute(
                'SELECT id,due,label,repeat FROM reminders WHERE user_id=? ORDER BY due,id',
                (self.user_id,),
            ).fetchall()
            return (
                '\n'.join(
                    f'{i}: {label}, {self._schedule(due, repeat == "daily")}.'
                    for i, due, label, repeat in rows
                )
                or 'No reminders.'
            )
        match = re.fullmatch(r'cancel reminder (\d{1,9})', lower)
        if match:
            with self.memory.db:
                count = self.memory.db.execute(
                    'DELETE FROM reminders WHERE id=? AND user_id=?', (int(match[1]), self.user_id)
                ).rowcount
            return 'Reminder cancelled.' if count else 'Reminder not found.'
        return None

    def _settings(self, text: str, lower: str) -> str | None:
        if lower.startswith('call yourself '):
            name = text[len('call yourself ') :].strip()
            if not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9 '-]{0,29}", name):
                return (
                    'Choose a robot name of 1 to 30 letters, digits, spaces, '
                    'apostrophes, or hyphens.'
                )
            self.memory.remember('_name', name)
            return f'You can call me {name}.'
        if lower.startswith('style '):
            style = text[len('style ') :].strip()
            if len(style) > 160:
                return 'Choose a style of up to 160 characters.'
            self.memory.remember('_style', '' if style.lower() == 'reset' else style)
            return 'Model reply style updated.'
        match = re.fullmatch(r'personality (friendly|concise|playful)', lower)
        if match:
            self.memory.remember('_personality', match[1])
            return {
                'friendly': "Sure. I'll keep things warm and easygoing.",
                'concise': "Sure. I'll keep it brief.",
                'playful': "Alright, I'll be a little more playful from now on.",
            }[match[1]]
        return None

    def _motion(self, lower: str) -> str | None:
        if MOTION_COMMANDS.get(lower) in ACTIONS:
            if self.controller is None:
                return 'Hardware is not connected; no movement was requested.'
            try:
                # Controller must enforce safety atomically at execution time.
                accepted = self.controller.request(MOTION_COMMANDS[lower])
            except Exception:
                return 'Controller unavailable; action not confirmed.'
            return (
                'Controller accepted the request.'
                if accepted is True
                else 'Controller rejected the request.'
            )
        return None

    def upcoming(self, limit=5):
        """The current user's next reminders, for the cloud model's context."""
        rows = self.memory.db.execute(
            'SELECT label,due,repeat FROM reminders WHERE user_id=? ORDER BY due,id LIMIT ?',
            (self.user_id, limit),
        )
        return [
            {'task': label, 'when': self.config.format_time(due), 'daily': repeat == 'daily'}
            for label, due, repeat in rows
        ]

    def _deliverable_users(self):
        # Reminders saved before anyone was recognized ('default') reach whoever is
        # recognized next. A named user's reminders never reach another named user.
        # An unknown face (None) hears none, for privacy (owner decision, 2026-12-19).
        return (self.user_id, 'default') if self.user_id is not None else (None, None)

    def due(self):
        return self.memory.db.execute(
            'SELECT id,label FROM reminders WHERE user_id IN (?,?) AND due<=? ORDER BY due,id',
            (*self._deliverable_users(), self.clock()),
        ).fetchall()

    def acknowledge(self, reminder_id):
        now = self.clock()
        with self.memory.db:
            row = self.memory.db.execute(
                'SELECT due,repeat,user_id FROM reminders WHERE id=? AND user_id IN (?,?) '
                'AND due<=?',
                (reminder_id, *self._deliverable_users(), now),
            ).fetchone()
            if row is None:
                return
            due, repeat, owner = row
            if repeat == 'daily':
                next_due = due + (math.floor((now - due) / 86400) + 1) * 86400
                self.memory.db.execute(
                    'UPDATE reminders SET due=? WHERE id=? AND user_id=? AND due=?',
                    (next_due, reminder_id, owner, due),
                )
            else:
                self.memory.db.execute(
                    'DELETE FROM reminders WHERE id=? AND user_id=? AND due=?',
                    (reminder_id, owner, due),
                )
