"""Pill domain models."""

from dataclasses import dataclass


@dataclass(slots=True)
class PillType:
    """Represents one pill type known to the system."""

    pill_type_id: int | None = None
    pill_type: str = ""
    description: str = ""
