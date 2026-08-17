"""SQLite DoseAssignment repository."""

import sqlite3

from medicine_dispenser.domain.models import DoseAssignment


class DoseAssignmentRepository:
    def __init__(self, connection: sqlite3.Connection) -> None:
        self._connection = connection

    def save(self, assignment: DoseAssignment) -> None:
        self._connection.execute(
            """
            INSERT INTO dose_assignment(assignment_id, scheduled_dose_id, compartment_id)
            VALUES (?, ?, ?)
            ON CONFLICT(assignment_id) DO UPDATE SET
                scheduled_dose_id = excluded.scheduled_dose_id,
                compartment_id = excluded.compartment_id
            """,
            (
                assignment.assignment_id,
                assignment.scheduled_dose_id,
                assignment.compartment_id,
            ),
        )

    def get(self, assignment_id: int) -> DoseAssignment | None:
        row = self._connection.execute(
            "SELECT * FROM dose_assignment WHERE assignment_id = ?",
            (assignment_id,),
        ).fetchone()
        return None if row is None else self._from_row(row)

    def get_for_dose(self, scheduled_dose_id: int) -> DoseAssignment | None:
        row = self._connection.execute(
            "SELECT * FROM dose_assignment WHERE scheduled_dose_id = ?",
            (scheduled_dose_id,),
        ).fetchone()
        return None if row is None else self._from_row(row)

    @staticmethod
    def _from_row(row: sqlite3.Row) -> DoseAssignment:
        return DoseAssignment(
            assignment_id=int(row["assignment_id"]),
            scheduled_dose_id=int(row["scheduled_dose_id"]),
            compartment_id=str(row["compartment_id"]),
        )
