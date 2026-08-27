"""SQLite Schedule repository."""

import sqlite3

from medicine_dispenser.domain.models import Schedule
from medicine_dispenser.persistence.repositories._serialization import (
    deserialize_bool,
    deserialize_date,
    deserialize_time,
    serialize_bool,
    serialize_date,
    serialize_time,
)


class ScheduleRepository:
    def __init__(self, connection: sqlite3.Connection) -> None:
        self._connection = connection

    def save(self, schedule: Schedule) -> None:
        self._connection.execute(
            """
            INSERT INTO schedule(
                schedule_id, patient_id, medication_id, quantity, time_of_day,
                recurrence_rule, start_date, timezone, end_date, prescription_id, active
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            ON CONFLICT(schedule_id) DO UPDATE SET
                patient_id = excluded.patient_id,
                medication_id = excluded.medication_id,
                quantity = excluded.quantity,
                time_of_day = excluded.time_of_day,
                recurrence_rule = excluded.recurrence_rule,
                start_date = excluded.start_date,
                timezone = excluded.timezone,
                end_date = excluded.end_date,
                prescription_id = excluded.prescription_id,
                active = excluded.active
            """,
            (
                schedule.schedule_id,
                schedule.patient_id,
                schedule.medication_id,
                schedule.quantity,
                serialize_time(schedule.time_of_day),
                schedule.recurrence_rule,
                serialize_date(schedule.start_date),
                schedule.timezone,
                None if schedule.end_date is None else serialize_date(schedule.end_date),
                schedule.prescription_id,
                serialize_bool(schedule.active),
            ),
        )

    def get(self, schedule_id: int) -> Schedule | None:
        row = self._connection.execute(
            "SELECT * FROM schedule WHERE schedule_id = ?",
            (schedule_id,),
        ).fetchone()
        return None if row is None else self._from_row(row)

    def next_id(self) -> int:
        row = self._connection.execute(
            "SELECT COALESCE(MAX(schedule_id), 0) + 1 AS next_id FROM schedule"
        ).fetchone()
        return int(row["next_id"])

    def list_all(self) -> tuple[Schedule, ...]:
        rows = self._connection.execute("SELECT * FROM schedule ORDER BY schedule_id").fetchall()
        return tuple(self._from_row(row) for row in rows)

    @staticmethod
    def _from_row(row: sqlite3.Row) -> Schedule:
        end_date = row["end_date"]
        return Schedule(
            schedule_id=int(row["schedule_id"]),
            patient_id=int(row["patient_id"]),
            medication_id=int(row["medication_id"]),
            quantity=int(row["quantity"]),
            time_of_day=deserialize_time(str(row["time_of_day"])),
            recurrence_rule=str(row["recurrence_rule"]),
            start_date=deserialize_date(str(row["start_date"])),
            timezone=str(row["timezone"]),
            end_date=None if end_date is None else deserialize_date(str(end_date)),
            prescription_id=None if row["prescription_id"] is None else int(row["prescription_id"]),
            active=deserialize_bool(int(row["active"])),
        )
