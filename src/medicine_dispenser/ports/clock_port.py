"""Application-facing clock abstractions for deterministic scheduling."""

from datetime import datetime, timedelta
from typing import Protocol


class ClockPort(Protocol):
    """Return the current timezone-aware instant."""

    def now(self) -> datetime: ...


class SimulatedClockControlPort(ClockPort, Protocol):
    """Development-only clock controls used by deterministic simulations."""

    def advance(self, delta: timedelta) -> datetime: ...

    def set(self, value: datetime) -> datetime: ...
