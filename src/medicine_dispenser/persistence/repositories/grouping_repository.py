"""SQLite repository for persisted dispense-grouping decisions."""

import sqlite3
from datetime import date

from medicine_dispenser.domain.enums import DispenseGroupingMode
from medicine_dispenser.domain.models import DispenseGroupingDecision


class DispenseGroupingDecisionRepository:
    def __init__(self, connection: sqlite3.Connection) -> None:
        self._connection = connection

    def save(self, decision: DispenseGroupingDecision) -> None:
        self._connection.execute(
            """
            INSERT INTO dispense_grouping_decision(
                grouping_decision_id, patient_id, grouping_key, mode, effective_from, active
            ) VALUES (?, ?, ?, ?, ?, ?)
            ON CONFLICT(grouping_decision_id) DO UPDATE SET
                patient_id=excluded.patient_id,
                grouping_key=excluded.grouping_key,
                mode=excluded.mode,
                effective_from=excluded.effective_from,
                active=excluded.active
            """,
            (
                decision.grouping_decision_id,
                decision.patient_id,
                decision.grouping_key,
                decision.mode.value,
                decision.effective_from.isoformat(),
                1 if decision.active else 0,
            ),
        )
        self._connection.execute(
            "DELETE FROM dispense_grouping_member WHERE grouping_decision_id = ?",
            (decision.grouping_decision_id,),
        )
        self._connection.executemany(
            "INSERT INTO dispense_grouping_member(grouping_decision_id, schedule_id) VALUES (?, ?)",
            ((decision.grouping_decision_id, schedule_id) for schedule_id in decision.schedule_ids),
        )

    def get(self, grouping_decision_id: int) -> DispenseGroupingDecision | None:
        row = self._connection.execute(
            "SELECT * FROM dispense_grouping_decision WHERE grouping_decision_id = ?",
            (grouping_decision_id,),
        ).fetchone()
        return None if row is None else self._from_row(row)

    def list_all(self) -> tuple[DispenseGroupingDecision, ...]:
        rows = self._connection.execute(
            "SELECT * FROM dispense_grouping_decision ORDER BY grouping_decision_id"
        ).fetchall()
        return tuple(self._from_row(row) for row in rows)

    def next_id(self) -> int:
        row = self._connection.execute(
            "SELECT COALESCE(MAX(grouping_decision_id), 0) + 1 AS next_id "
            "FROM dispense_grouping_decision"
        ).fetchone()
        return int(row["next_id"])

    def _from_row(self, row: sqlite3.Row) -> DispenseGroupingDecision:
        members = self._connection.execute(
            "SELECT schedule_id FROM dispense_grouping_member "
            "WHERE grouping_decision_id = ? ORDER BY schedule_id",
            (int(row["grouping_decision_id"]),),
        ).fetchall()
        return DispenseGroupingDecision(
            grouping_decision_id=int(row["grouping_decision_id"]),
            patient_id=int(row["patient_id"]),
            schedule_ids=tuple(int(member["schedule_id"]) for member in members),
            grouping_key=str(row["grouping_key"]),
            mode=DispenseGroupingMode(str(row["mode"])),
            effective_from=date.fromisoformat(str(row["effective_from"])),
            active=bool(row["active"]),
        )
