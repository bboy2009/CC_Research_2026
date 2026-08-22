"""SQLite ScheduledDose repository."""

import sqlite3
from datetime import datetime

from medicine_dispenser.domain.enums import ScheduledDoseState
from medicine_dispenser.domain.models import ScheduledDose
from medicine_dispenser.persistence.repositories._serialization import (
    deserialize_datetime,
    serialize_datetime,
)


class ScheduledDoseRepository:
    def __init__(self, connection: sqlite3.Connection) -> None:
        self._connection = connection

    def save(self, dose: ScheduledDose) -> None:
        self._connection.execute(
            """
            INSERT INTO scheduled_dose(scheduled_dose_id, schedule_id, due_at, state)
            VALUES (?, ?, ?, ?)
            ON CONFLICT(scheduled_dose_id) DO UPDATE SET
                schedule_id = excluded.schedule_id,
                due_at = excluded.due_at,
                state = excluded.state
            """,
            (
                dose.scheduled_dose_id,
                dose.schedule_id,
                serialize_datetime(dose.due_at),
                dose.state.value,
            ),
        )

    def get(self, scheduled_dose_id: int) -> ScheduledDose | None:
        row = self._connection.execute(
            "SELECT * FROM scheduled_dose WHERE scheduled_dose_id = ?",
            (scheduled_dose_id,),
        ).fetchone()
        return None if row is None else self._from_row(row)

    def get_for_schedule_due_at(self, schedule_id: int, due_at: datetime) -> ScheduledDose | None:
        row = self._connection.execute(
            "SELECT * FROM scheduled_dose WHERE schedule_id = ? AND due_at = ?",
            (schedule_id, serialize_datetime(due_at)),
        ).fetchone()
        return None if row is None else self._from_row(row)

    def next_id(self) -> int:
        row = self._connection.execute(
            "SELECT COALESCE(MAX(scheduled_dose_id), 0) + 1 AS next_id FROM scheduled_dose"
        ).fetchone()
        return int(row["next_id"])

    def list_all(self) -> tuple[ScheduledDose, ...]:
        rows = self._connection.execute(
            "SELECT * FROM scheduled_dose ORDER BY due_at, scheduled_dose_id"
        ).fetchall()
        return tuple(self._from_row(row) for row in rows)

    @staticmethod
    def _from_row(row: sqlite3.Row) -> ScheduledDose:
        return ScheduledDose(
            scheduled_dose_id=int(row["scheduled_dose_id"]),
            schedule_id=int(row["schedule_id"]),
            due_at=deserialize_datetime(str(row["due_at"])),
            state=ScheduledDoseState(str(row["state"])),
        )
