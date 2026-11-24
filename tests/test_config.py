from datetime import datetime, timezone

import pytest

from rover import Brain, Memory
from rover.config import Config


def test_nepal_date_boundary():
    utc = datetime(2026, 1, 1, 18, 20, tzinfo=timezone.utc)
    config = Config()
    assert config.format_time(utc.timestamp()) == '2026-01-02 00:05:00 +0545'
    assert config.local_time(utc.timestamp()).astimezone(timezone.utc) == utc
    memory = Memory(':memory:')
    try:
        brain = Brain(memory, config=config, clock=utc.timestamp)
        assert brain.respond('time') == 'It is 12:05 am.'
        brain.respond('Remind me in 1 minute to study')
        assert '2026-01-02 00:06:00 +0545' in brain.respond('List reminders')
    finally:
        memory.close()


def test_env_override(monkeypatch):
    monkeypatch.setenv('ROVER_UTC_OFFSET_MINUTES', '-60')
    assert Config.from_env().format_time(0) == '1969-12-31 23:00:00 -0100'
    monkeypatch.setenv('ROVER_UTC_OFFSET_MINUTES', '900')
    with pytest.raises(ValueError, match='ROVER_UTC_OFFSET_MINUTES'):
        Config.from_env()
