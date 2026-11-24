"""In-memory controller simulator. It has no hardware dependencies."""

from dataclasses import dataclass, field

from rover.interfaces import ACTIONS


@dataclass
class SimController:
    safe: bool = False
    log: list[tuple[str, bool]] = field(default_factory=list)

    def request(self, action: str) -> bool:
        accepted = action in ACTIONS and self.safe
        self.log.append((action, accepted))
        return accepted
