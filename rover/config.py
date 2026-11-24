"""Validated, dependency-free application configuration."""

import os
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone


@dataclass(frozen=True)
class Config:
    utc_offset_minutes: int = 345
    db_path: str = 'rover.db'
    local_port: int = 8080
    history_turns: int = 6
    history_retention: int = 100
    followup_seconds: float = 8
    cloud_timeout: float = 4.8
    local_timeout: float = 8

    def __post_init__(self):
        if not -720 <= self.utc_offset_minutes <= 840:
            raise ValueError('ROVER_UTC_OFFSET_MINUTES must be between -720 and 840.')
        if not 1 <= self.local_port <= 65535:
            raise ValueError('ROVER_LOCAL_PORT must be between 1 and 65535.')
        if not 1 <= self.history_turns <= 20 or not 0 <= self.history_retention <= 500:
            raise ValueError('History context must be 1–20 turns and retention 0–500 turns.')
        if not 0 <= self.followup_seconds <= 30:
            raise ValueError('ROVER_FOLLOWUP_SECONDS must be between 0 and 30.')
        if not (0 < self.cloud_timeout <= 60 and 0 < self.local_timeout <= 60):
            raise ValueError('Provider timeouts must be greater than 0 and at most 60 seconds.')
        if not self.db_path.strip():
            raise ValueError('ROVER_DB must contain a database path.')

    @classmethod
    def from_env(cls):
        try:
            offset = int(os.getenv('ROVER_UTC_OFFSET_MINUTES', '345'))
            port = int(os.getenv('ROVER_LOCAL_PORT', '8080'))
            turns = int(os.getenv('ROVER_HISTORY_TURNS', '6'))
            retention = int(os.getenv('ROVER_HISTORY_RETENTION', '100'))
            followup = float(os.getenv('ROVER_FOLLOWUP_SECONDS', '8'))
            cloud_timeout = float(os.getenv('ROVER_CLOUD_TIMEOUT', '4.8'))
            local_timeout = float(os.getenv('ROVER_LOCAL_TIMEOUT', '8'))
        except ValueError as exc:
            raise ValueError(
                'Timezone, port and history require integers and durations require numbers.'
            ) from exc
        return cls(
            offset,
            os.getenv('ROVER_DB', 'rover.db'),
            port,
            turns,
            retention,
            followup,
            cloud_timeout,
            local_timeout,
        )

    @property
    def timezone(self):
        return timezone(timedelta(minutes=self.utc_offset_minutes))

    def local_time(self, timestamp: float) -> datetime:
        return datetime.fromtimestamp(timestamp, self.timezone)

    def format_time(self, timestamp: float) -> str:
        return self.local_time(timestamp).strftime('%Y-%m-%d %H:%M:%S %z')


def cloud_services(environ=None):
    environ = os.environ if environ is None else environ
    return (
        environ.get('ROVER_CLOUD_PROVIDER', 'gemini').lower(),
        environ.get('ROVER_CLOUD_SECONDARY', '').lower(),
    )
