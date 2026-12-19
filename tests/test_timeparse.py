from datetime import datetime

import pytest

from rover import Memory
from rover.config import Config
from rover.reminders import Companion
from rover.timeparse import parse_reminder


@pytest.mark.parametrize(
    ('text', 'seconds', 'daily'),
    [
        ('Remind me in 30 seconds to stretch.', 30, False),
        ('Remind me in 2 hours to stretch.', 7200, False),
        ('Remind me in 2 days to stretch.', 172800, False),
        ('Remind me in an hour to stretch.', 3600, False),
        ('Remind me in half an hour to stretch.', 1800, False),
        ('Remind me at 5 pm to stretch.', 28800, False),
        ('Remind me at 17:30 to stretch.', 30600, False),
        ('Remind me tomorrow at 9 am to stretch.', 86400, False),
        ('Remind me to stretch in 10 minutes.', 600, False),
        ('Every day at 8 am remind me to stretch.', 82800, True),
    ],
)
def test_parse(text, seconds, daily):
    now = datetime(2026, 1, 1, 9, tzinfo=Config().timezone)
    reminder = parse_reminder(text, now)
    assert (reminder.label, reminder.due - now.timestamp(), reminder.daily) == (
        'stretch',
        seconds,
        daily,
    )


@pytest.mark.parametrize(
    'timing', ['at 99:20', 'at 8:77', 'at 13 pm', 'in 31 days', 'in -2 seconds']
)
def test_invalid(timing):
    with pytest.raises(ValueError, match='Choose'):
        parse_reminder(f'remind me {timing} to stretch', Config().local_time(0))


def test_legacy_and_overdue_daily(tmp_path):
    path = tmp_path / 'old.db'
    now = [datetime(2026, 1, 1, 9, tzinfo=Config().timezone).timestamp()]
    memory = Memory(path)
    with memory.db:
        memory.db.execute(
            'CREATE TABLE reminders ('
            'id INTEGER PRIMARY KEY, due REAL NOT NULL, label TEXT NOT NULL)'
        )
        memory.db.execute('INSERT INTO reminders VALUES (1, ?, ?)', (now[0], 'legacy'))
    companion = Companion(memory, clock=lambda: now[0])
    assert (
        companion.command('every day at 10 am remind me to stretch')
        == 'Okay, I’ll remind you to stretch every day at 10:00 am.'
    )
    memory.close()
    memory = Memory(path)
    try:
        companion = Companion(memory, clock=lambda: now[0])
        now[0] += 3 * 86400 + 7200
        assert companion.due() == [(1, 'legacy'), (2, 'stretch')]
        companion.acknowledge(1)
        companion.acknowledge(2)
        companion.acknowledge(2)
        assert companion.due() == []
        assert companion.command('list reminders') == '2: stretch, every day at 10:00 am.'
        assert companion.upcoming()[0]['when'] == '2026-01-05 10:00:00 +0545'
    finally:
        memory.close()
