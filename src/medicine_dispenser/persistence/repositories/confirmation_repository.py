"""SQLite persistence for pre-gate human confirmation requests."""

import json
import sqlite3

from medicine_dispenser.domain.enums import PreGateConfirmationState
from medicine_dispenser.domain.models import ActorContext, PreGateDispenseConfirmation
from medicine_dispenser.persistence.repositories._serialization import (
    deserialize_datetime,
    serialize_datetime,
)


class PreGateConfirmationRepository:
    def __init__(self, connection: sqlite3.Connection) -> None:
        self._connection = connection

    def next_id(self) -> int:
        row = self._connection.execute(
            "SELECT COALESCE(MAX(confirmation_id), 0) + 1 AS next_id "
            "FROM pre_gate_dispense_confirmation"
        ).fetchone()
        return int(row["next_id"])

    def save(self, confirmation: PreGateDispenseConfirmation) -> None:
        self._connection.execute(
            """
            INSERT INTO pre_gate_dispense_confirmation(
                confirmation_id, event_key, scheduled_dose_ids, container_id,
                requested_at, expires_at, state, actor_id, actor_role,
                decided_at, evidence_reference, advisory_decision, override_acknowledged
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            ON CONFLICT(confirmation_id) DO UPDATE SET
                event_key=excluded.event_key,
                scheduled_dose_ids=excluded.scheduled_dose_ids,
                container_id=excluded.container_id,
                requested_at=excluded.requested_at,
                expires_at=excluded.expires_at,
                state=excluded.state,
                actor_id=excluded.actor_id,
                actor_role=excluded.actor_role,
                decided_at=excluded.decided_at,
                evidence_reference=excluded.evidence_reference,
                advisory_decision=excluded.advisory_decision,
                override_acknowledged=excluded.override_acknowledged
            """,
            (
                confirmation.confirmation_id,
                confirmation.event_key,
                json.dumps(list(confirmation.scheduled_dose_ids)),
                confirmation.container_id,
                serialize_datetime(confirmation.requested_at),
                serialize_datetime(confirmation.expires_at),
                confirmation.state.value,
                confirmation.actor.actor_id,
                confirmation.actor.role,
                (
                    None
                    if confirmation.decided_at is None
                    else serialize_datetime(confirmation.decided_at)
                ),
                confirmation.evidence_reference,
                confirmation.advisory_decision,
                1 if confirmation.override_acknowledged else 0,
            ),
        )

    def get(self, confirmation_id: int) -> PreGateDispenseConfirmation | None:
        row = self._connection.execute(
            "SELECT * FROM pre_gate_dispense_confirmation WHERE confirmation_id = ?",
            (confirmation_id,),
        ).fetchone()
        return None if row is None else self._from_row(row)

    def get_latest_for_event(self, event_key: str) -> PreGateDispenseConfirmation | None:
        row = self._connection.execute(
            """
            SELECT * FROM pre_gate_dispense_confirmation
            WHERE event_key = ? ORDER BY confirmation_id DESC LIMIT 1
            """,
            (event_key,),
        ).fetchone()
        return None if row is None else self._from_row(row)

    def get_pending_for_event(self, event_key: str) -> PreGateDispenseConfirmation | None:
        row = self._connection.execute(
            """
            SELECT * FROM pre_gate_dispense_confirmation
            WHERE event_key = ? AND state = 'PENDING'
            ORDER BY confirmation_id DESC LIMIT 1
            """,
            (event_key,),
        ).fetchone()
        return None if row is None else self._from_row(row)

    def list_pending(self) -> tuple[PreGateDispenseConfirmation, ...]:
        rows = self._connection.execute(
            "SELECT * FROM pre_gate_dispense_confirmation "
            "WHERE state = 'PENDING' ORDER BY requested_at"
        ).fetchall()
        return tuple(self._from_row(row) for row in rows)

    @staticmethod
    def _from_row(row: sqlite3.Row) -> PreGateDispenseConfirmation:
        return PreGateDispenseConfirmation(
            confirmation_id=int(row["confirmation_id"]),
            event_key=str(row["event_key"]),
            scheduled_dose_ids=tuple(int(x) for x in json.loads(str(row["scheduled_dose_ids"]))),
            container_id=str(row["container_id"]),
            requested_at=deserialize_datetime(str(row["requested_at"])),
            expires_at=deserialize_datetime(str(row["expires_at"])),
            state=PreGateConfirmationState(str(row["state"])),
            actor=ActorContext(actor_id=str(row["actor_id"]), role=str(row["actor_role"])),
            decided_at=(
                None if row["decided_at"] is None else deserialize_datetime(str(row["decided_at"]))
            ),
            evidence_reference=(
                None if row["evidence_reference"] is None else str(row["evidence_reference"])
            ),
            advisory_decision=(
                None if row["advisory_decision"] is None else str(row["advisory_decision"])
            ),
            override_acknowledged=bool(row["override_acknowledged"]),
        )
