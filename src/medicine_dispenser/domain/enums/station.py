"""Backward-compatibility aliases for pre-terminology-migration code.

New production code must use BasePosition / INSPECTION_POSITION / HANDOFF_POSITION.
"""

from medicine_dispenser.domain.enums.base_position import (
    HANDOFF_POSITION,
    INSPECTION_POSITION,
    BasePosition,
)

Station = BasePosition
INSPECTION_STATION = INSPECTION_POSITION
HANDOFF_STATION = HANDOFF_POSITION

__all__ = ["Station", "INSPECTION_STATION", "HANDOFF_STATION"]
