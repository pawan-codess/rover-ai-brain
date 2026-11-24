"""Events posted by teammates and consumed on the brain's owning thread."""

from dataclasses import dataclass
from typing import Protocol

ACTIONS = frozenset(
    {
        'look_left',
        'look_right',
        'look_center',
        'stop',
        'happy',
        'sad',
        'listening',
        'thinking',
        'speaking',
    }
)


@dataclass(frozen=True)
class UserRecognized:
    user_id: str | None


@dataclass(frozen=True)
class GestureDetected:
    name: str


@dataclass(frozen=True)
class TouchDetected:
    pass


Event = UserRecognized | GestureDetected | TouchDetected


class Controller(Protocol):
    def request(self, action: str) -> bool: ...
