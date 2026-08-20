"""Deterministic simulated clock used by M4 tests and development controls."""

from datetime import UTC, datetime, timedelta
from threading import RLock


class SimulatedClock:
    """Mutable timezone-aware UTC clock."""

    def __init__(self, initial: datetime | None = None) -> None:
        value = initial or datetime.now(UTC)
        if value.tzinfo is None or value.utcoffset() is None:
            raise ValueError("SimulatedClock requires a timezone-aware datetime.")
        self._lock = RLock()
        self._now = value.astimezone(UTC)

    def now(self) -> datetime:
        with self._lock:
            return self._now

    def advance(self, delta: timedelta) -> datetime:
        if delta.total_seconds() < 0:
            raise ValueError("SimulatedClock cannot advance by a negative duration.")
        with self._lock:
            self._now += delta
            return self._now

    def set(self, value: datetime) -> datetime:
        if value.tzinfo is None or value.utcoffset() is None:
            raise ValueError("SimulatedClock requires a timezone-aware datetime.")
        with self._lock:
            self._now = value.astimezone(UTC)
            return self._now
