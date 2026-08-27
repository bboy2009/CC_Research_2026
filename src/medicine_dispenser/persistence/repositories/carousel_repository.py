"""SQLite CarouselPose repository."""

import sqlite3
from datetime import UTC, datetime

from medicine_dispenser.domain.models import CarouselPose, CarrierSlot


class CarouselRepository:
    def __init__(self, connection: sqlite3.Connection) -> None:
        self._connection = connection

    def save(self, pose: CarouselPose) -> None:
        self._connection.execute(
            """
            INSERT INTO carousel_state(singleton_id, slot_at_position_a, updated_at)
            VALUES (1, ?, ?)
            ON CONFLICT(singleton_id) DO UPDATE SET
                slot_at_position_a = excluded.slot_at_position_a,
                updated_at = excluded.updated_at
            """,
            (pose.slot_at_position_a.index, datetime.now(UTC).isoformat()),
        )

    def get(self) -> CarouselPose | None:
        row = self._connection.execute(
            "SELECT slot_at_position_a FROM carousel_state WHERE singleton_id = 1"
        ).fetchone()
        if row is None:
            return None
        position_at_a = CarrierSlot(int(row["slot_at_position_a"]))
        return CarouselPose(position_at_a.shifted(-1))
