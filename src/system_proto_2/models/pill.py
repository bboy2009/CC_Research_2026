"""
Pill domain models.
"""


from __future__ import annotations
from dataclasses import dataclass


@dataclass(slots=True)
class PillType:
    """
    Represents a pill type stored in the master database.
    This model is shared throughout the application by the
    repositories, calibration manager, and prompt builder.
    """

    # Database primary key.
    # None indicates the object has not yet been persisted.
    pill_type_id: int | None = None

    # Unique pill identifier.
    code: str = ""

    # Human-readable description.
    description: str = ""