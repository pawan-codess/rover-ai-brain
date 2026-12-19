"""State for clarifying and confirming a reminder across turns."""

import re

from rover.timeparse import (
    CLOCK_TIME,
    DURATION,
    AmbiguousTime,
    Reminder,
    parse_reminder,
    parse_time,
)


class ReminderDialogue:
    def __init__(self, companion, clock):
        self.companion = companion
        self.config = companion.config
        self.clock = clock
        self.reset()

    def reset(self):
        self.reminder_context = self.ambiguous_time = self.reminder_draft = None

    def remember_saved(self, text):
        self.reminder_context = (text, self.companion.last_reminder_id, self.clock())

    def _draft_reminder(self, text, now):
        lower = text.lower()
        draft = self.reminder_draft
        if draft and now - draft[2] > 90:
            draft = self.reminder_draft = None
        if re.fullmatch(r'(?:can you )?remind me(?: of something)?', lower):
            self.reminder_draft = (None, None, now)
            return 'Sure, what should I remind you about?'
        timed = re.fullmatch(r'set a reminder (?:for|at) (.{1,60})', lower)
        if timed:
            timing = timed[1]
            if re.fullmatch(DURATION, timing):
                timing = 'in ' + timing
            elif not timing.startswith(('at ', 'in ', 'tomorrow ', 'every day ')):
                timing = 'at ' + timing
            self.reminder_draft = (None, None, now)
            return self._draft_time(None, timing, now)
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

    def followup(self, text):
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
