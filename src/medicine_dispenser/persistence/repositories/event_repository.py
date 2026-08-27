"""SQLite repositories for auditable product events and alerts."""

import sqlite3

from medicine_dispenser.domain.enums import (
    AlertSeverity,
    AlertState,
    BasePosition,
    IdentityProvenance,
    InspectionAuthorizationSource,
    InspectionOutcome,
    PickupEvidenceSource,
    PickupOutcome,
)
from medicine_dispenser.domain.models import (
    ActorContext,
    Alert,
    InspectionEvent,
    PickupEvent,
    PresentationEvent,
    SystemEvent,
)
from medicine_dispenser.persistence.repositories._serialization import (
    deserialize_datetime,
    deserialize_details,
    serialize_datetime,
    serialize_details,
)


class EventRepository:
    def __init__(self, connection: sqlite3.Connection) -> None:
        self._connection = connection

    def _next_id(self, table: str, column: str) -> int:
        row = self._connection.execute(
            f"SELECT COALESCE(MAX({column}), 0) + 1 AS next_id FROM {table}"
        ).fetchone()
        return int(row["next_id"])

    def next_inspection_event_id(self) -> int:
        return self._next_id("inspection_event", "inspection_event_id")

    def next_presentation_event_id(self) -> int:
        return self._next_id("presentation_event", "presentation_event_id")

    def next_pickup_event_id(self) -> int:
        return self._next_id("pickup_event", "pickup_event_id")

    def next_alert_id(self) -> int:
        return self._next_id("alert", "alert_id")

    def next_system_event_id(self) -> int:
        return self._next_id("system_event", "system_event_id")

    def save_inspection(self, event: InspectionEvent) -> None:
        self._connection.execute(
            """
            INSERT INTO inspection_event(
                inspection_event_id, container_id, base_position, outcome, occurred_at,
                scheduled_dose_id, evidence_reference, advisory_outcome, authorization_source,
                identity_provenance, actor_id, actor_role
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            ON CONFLICT(inspection_event_id) DO UPDATE SET
                container_id=excluded.container_id,
                base_position=excluded.base_position,
                outcome=excluded.outcome,
                occurred_at=excluded.occurred_at,
                scheduled_dose_id=excluded.scheduled_dose_id,
                evidence_reference=excluded.evidence_reference,
                advisory_outcome=excluded.advisory_outcome,
                authorization_source=excluded.authorization_source,
                identity_provenance=excluded.identity_provenance,
                actor_id=excluded.actor_id,
                actor_role=excluded.actor_role
            """,
            (
                event.inspection_event_id,
                event.container_id,
                event.base_position.value,
                event.outcome.value,
                serialize_datetime(event.occurred_at),
                event.scheduled_dose_id,
                event.evidence_reference,
                None if event.advisory_outcome is None else event.advisory_outcome.value,
                event.authorization_source.value,
                event.identity_provenance.value,
                event.actor.actor_id,
                event.actor.role,
            ),
        )

    def save_presentation(self, event: PresentationEvent) -> None:
        self._connection.execute(
            """
            INSERT INTO presentation_event(
                presentation_event_id, scheduled_dose_id, container_id, occurred_at, base_position
            ) VALUES (?, ?, ?, ?, ?)
            ON CONFLICT(presentation_event_id) DO UPDATE SET
                scheduled_dose_id=excluded.scheduled_dose_id,
                container_id=excluded.container_id,
                occurred_at=excluded.occurred_at,
                base_position=excluded.base_position
            """,
            (
                event.presentation_event_id,
                event.scheduled_dose_id,
                event.container_id,
                serialize_datetime(event.occurred_at),
                event.base_position.value,
            ),
        )

    def save_pickup(self, event: PickupEvent) -> None:
        self._connection.execute(
            """
            INSERT INTO pickup_event(
                pickup_event_id, scheduled_dose_id, container_id, outcome, occurred_at,
                evidence_source, actor_id, actor_role
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?)
            ON CONFLICT(pickup_event_id) DO UPDATE SET
                scheduled_dose_id=excluded.scheduled_dose_id,
                container_id=excluded.container_id,
                outcome=excluded.outcome,
                occurred_at=excluded.occurred_at,
                evidence_source=excluded.evidence_source,
                actor_id=excluded.actor_id,
                actor_role=excluded.actor_role
            """,
            (
                event.pickup_event_id,
                event.scheduled_dose_id,
                event.container_id,
                event.outcome.value,
                serialize_datetime(event.occurred_at),
                event.evidence_source.value,
                event.actor.actor_id,
                event.actor.role,
            ),
        )

    def save_alert(self, alert: Alert) -> None:
        self._connection.execute(
            """
            INSERT INTO alert(
                alert_id, alert_type, severity, message, created_at, state, actor_id, actor_role,
                related_event_key, impact, reason, device_action, user_action, recovery_target
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            ON CONFLICT(alert_id) DO UPDATE SET
                alert_type=excluded.alert_type,
                severity=excluded.severity,
                message=excluded.message,
                created_at=excluded.created_at,
                state=excluded.state,
                actor_id=excluded.actor_id,
                actor_role=excluded.actor_role,
                related_event_key=excluded.related_event_key,
                impact=excluded.impact,
                reason=excluded.reason,
                device_action=excluded.device_action,
                user_action=excluded.user_action,
                recovery_target=excluded.recovery_target
            """,
            (
                alert.alert_id,
                alert.alert_type,
                alert.severity.value,
                alert.message,
                serialize_datetime(alert.created_at),
                alert.state.value,
                alert.actor.actor_id,
                alert.actor.role,
                alert.related_event_key,
                alert.impact,
                alert.reason,
                alert.device_action,
                alert.user_action,
                alert.recovery_target,
            ),
        )

    def save_system_event(self, event: SystemEvent) -> None:
        self._connection.execute(
            """
            INSERT INTO system_event(
                system_event_id, event_type, occurred_at, details_json, actor_id, actor_role
            ) VALUES (?, ?, ?, ?, ?, ?)
            ON CONFLICT(system_event_id) DO UPDATE SET
                event_type=excluded.event_type,
                occurred_at=excluded.occurred_at,
                details_json=excluded.details_json,
                actor_id=excluded.actor_id,
                actor_role=excluded.actor_role
            """,
            (
                event.system_event_id,
                event.event_type,
                serialize_datetime(event.occurred_at),
                serialize_details(event.details),
                event.actor.actor_id,
                event.actor.role,
            ),
        )

    def list_inspections(self) -> tuple[InspectionEvent, ...]:
        rows = self._connection.execute(
            "SELECT * FROM inspection_event ORDER BY occurred_at, inspection_event_id"
        ).fetchall()
        return tuple(
            InspectionEvent(
                inspection_event_id=int(row["inspection_event_id"]),
                container_id=str(row["container_id"]),
                base_position=BasePosition(str(row["base_position"])),
                outcome=InspectionOutcome(str(row["outcome"])),
                occurred_at=deserialize_datetime(str(row["occurred_at"])),
                scheduled_dose_id=(
                    None if row["scheduled_dose_id"] is None else int(row["scheduled_dose_id"])
                ),
                evidence_reference=(
                    None if row["evidence_reference"] is None else str(row["evidence_reference"])
                ),
                advisory_outcome=(
                    None
                    if row["advisory_outcome"] is None
                    else InspectionOutcome(str(row["advisory_outcome"]))
                ),
                authorization_source=InspectionAuthorizationSource(
                    str(row["authorization_source"])
                ),
                identity_provenance=IdentityProvenance(str(row["identity_provenance"])),
                actor=ActorContext(actor_id=str(row["actor_id"]), role=str(row["actor_role"])),
            )
            for row in rows
        )

    def list_presentations(self) -> tuple[PresentationEvent, ...]:
        rows = self._connection.execute(
            "SELECT * FROM presentation_event ORDER BY occurred_at, presentation_event_id"
        ).fetchall()
        return tuple(
            PresentationEvent(
                presentation_event_id=int(row["presentation_event_id"]),
                scheduled_dose_id=int(row["scheduled_dose_id"]),
                container_id=str(row["container_id"]),
                occurred_at=deserialize_datetime(str(row["occurred_at"])),
                base_position=BasePosition(str(row["base_position"])),
            )
            for row in rows
        )

    def list_pickups(self) -> tuple[PickupEvent, ...]:
        rows = self._connection.execute(
            "SELECT * FROM pickup_event ORDER BY occurred_at, pickup_event_id"
        ).fetchall()
        return tuple(
            PickupEvent(
                pickup_event_id=int(row["pickup_event_id"]),
                scheduled_dose_id=int(row["scheduled_dose_id"]),
                container_id=str(row["container_id"]),
                outcome=PickupOutcome(str(row["outcome"])),
                occurred_at=deserialize_datetime(str(row["occurred_at"])),
                evidence_source=PickupEvidenceSource(str(row["evidence_source"])),
                actor=ActorContext(actor_id=str(row["actor_id"]), role=str(row["actor_role"])),
            )
            for row in rows
        )

    def list_alerts(self) -> tuple[Alert, ...]:
        rows = self._connection.execute(
            "SELECT * FROM alert ORDER BY created_at, alert_id"
        ).fetchall()
        return tuple(
            Alert(
                alert_id=int(row["alert_id"]),
                alert_type=str(row["alert_type"]),
                severity=AlertSeverity(str(row["severity"])),
                message=str(row["message"]),
                created_at=deserialize_datetime(str(row["created_at"])),
                state=AlertState(str(row["state"])),
                actor=ActorContext(actor_id=str(row["actor_id"]), role=str(row["actor_role"])),
                related_event_key=(
                    None if row["related_event_key"] is None else str(row["related_event_key"])
                ),
                impact=None if row["impact"] is None else str(row["impact"]),
                reason=None if row["reason"] is None else str(row["reason"]),
                device_action=None if row["device_action"] is None else str(row["device_action"]),
                user_action=None if row["user_action"] is None else str(row["user_action"]),
                recovery_target=(
                    None if row["recovery_target"] is None else str(row["recovery_target"])
                ),
            )
            for row in rows
        )

    def list_system_events(self) -> tuple[SystemEvent, ...]:
        rows = self._connection.execute(
            "SELECT * FROM system_event ORDER BY occurred_at, system_event_id"
        ).fetchall()
        return tuple(
            SystemEvent(
                system_event_id=int(row["system_event_id"]),
                event_type=str(row["event_type"]),
                occurred_at=deserialize_datetime(str(row["occurred_at"])),
                details=deserialize_details(str(row["details_json"])),
                actor=ActorContext(actor_id=str(row["actor_id"]), role=str(row["actor_role"])),
            )
            for row in rows
        )
