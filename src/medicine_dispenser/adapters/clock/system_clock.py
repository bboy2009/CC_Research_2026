"""System clock adapter."""

from datetime import UTC, datetime


class SystemClock:
    """ClockPort backed by the host system's UTC clock."""

    def now(self) -> datetime:
        return datetime.now(UTC)
