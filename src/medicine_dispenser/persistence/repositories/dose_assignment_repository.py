"""SQLite DoseAssignment repository."""

import sqlite3

from medicine_dispenser.domain.models import ActorContext, DoseAssignment


class DoseAssignmentRepository:
    def __init__(self, connection: sqlite3.Connection) -> None:
        self._connection = connection

    def save(self, assignment: DoseAssignment) -> None:
        self._connection.execute(
            """
            INSERT INTO dose_assignment(
                assignment_id, scheduled_dose_id, container_id,
                assignment_source, actor_id, actor_role
            ) VALUES (?, ?, ?, ?, ?, ?)
            ON CONFLICT(assignment_id) DO UPDATE SET
                scheduled_dose_id = excluded.scheduled_dose_id,
                container_id = excluded.container_id,
                assignment_source = excluded.assignment_source,
                actor_id = excluded.actor_id,
                actor_role = excluded.actor_role
            """,
            (
                assignment.assignment_id,
                assignment.scheduled_dose_id,
                assignment.container_id,
                assignment.assignment_source,
                assignment.actor.actor_id,
                assignment.actor.role,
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

    def delete_for_dose(self, scheduled_dose_id: int) -> None:
        self._connection.execute(
            "DELETE FROM dose_assignment WHERE scheduled_dose_id = ?",
            (scheduled_dose_id,),
        )

    def delete_for_container(self, container_id: str) -> None:
        self._connection.execute(
            "DELETE FROM dose_assignment WHERE container_id = ?",
            (container_id,),
        )

    def next_id(self) -> int:
        row = self._connection.execute(
            "SELECT COALESCE(MAX(assignment_id), 0) + 1 AS next_id FROM dose_assignment"
        ).fetchone()
        return int(row["next_id"])

    def list_all(self) -> tuple[DoseAssignment, ...]:
        rows = self._connection.execute(
            "SELECT * FROM dose_assignment ORDER BY assignment_id"
        ).fetchall()
        return tuple(self._from_row(row) for row in rows)

    @staticmethod
    def _from_row(row: sqlite3.Row) -> DoseAssignment:
        return DoseAssignment(
            assignment_id=int(row["assignment_id"]),
            scheduled_dose_id=int(row["scheduled_dose_id"]),
            container_id=str(row["container_id"]),
            assignment_source=str(row["assignment_source"]),
            actor=ActorContext(actor_id=str(row["actor_id"]), role=str(row["actor_role"])),
        )
