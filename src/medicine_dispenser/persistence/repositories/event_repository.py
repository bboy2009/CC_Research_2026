"""SQLite repositories for auditable product events and alerts."""

import sqlite3

from medicine_dispenser.domain.enums import (
    AlertSeverity,
    AlertState,
    InspectionOutcome,
    PickupOutcome,
    Station,
)
from medicine_dispenser.domain.models import (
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

    def next_inspection_event_id(self) -> int:
        row = self._connection.execute(
            "SELECT COALESCE(MAX(inspection_event_id), 0) + 1 AS next_id FROM inspection_event"
        ).fetchone()
        return int(row["next_id"])

    def next_presentation_event_id(self) -> int:
        row = self._connection.execute(
            "SELECT COALESCE(MAX(presentation_event_id), 0) + 1 AS next_id FROM presentation_event"
        ).fetchone()
        return int(row["next_id"])

    def next_pickup_event_id(self) -> int:
        row = self._connection.execute(
            "SELECT COALESCE(MAX(pickup_event_id), 0) + 1 AS next_id FROM pickup_event"
        ).fetchone()
        return int(row["next_id"])

    def next_alert_id(self) -> int:
        row = self._connection.execute(
            "SELECT COALESCE(MAX(alert_id), 0) + 1 AS next_id FROM alert"
        ).fetchone()
        return int(row["next_id"])

    def next_system_event_id(self) -> int:
        row = self._connection.execute(
            "SELECT COALESCE(MAX(system_event_id), 0) + 1 AS next_id FROM system_event"
        ).fetchone()
        return int(row["next_id"])

    def save_inspection(self, event: InspectionEvent) -> None:
        self._connection.execute(
            """
            INSERT INTO inspection_event(
                inspection_event_id, compartment_id, station, outcome, occurred_at,
                scheduled_dose_id, evidence_reference
            ) VALUES (?, ?, ?, ?, ?, ?, ?)
            ON CONFLICT(inspection_event_id) DO UPDATE SET
                compartment_id = excluded.compartment_id,
                station = excluded.station,
                outcome = excluded.outcome,
                occurred_at = excluded.occurred_at,
                scheduled_dose_id = excluded.scheduled_dose_id,
                evidence_reference = excluded.evidence_reference
            """,
            (
                event.inspection_event_id,
                event.compartment_id,
                event.station.value,
                event.outcome.value,
                serialize_datetime(event.occurred_at),
                event.scheduled_dose_id,
                event.evidence_reference,
            ),
        )

    def save_presentation(self, event: PresentationEvent) -> None:
        self._connection.execute(
            """
            INSERT INTO presentation_event(
                presentation_event_id, scheduled_dose_id, compartment_id, occurred_at, station
            ) VALUES (?, ?, ?, ?, ?)
            ON CONFLICT(presentation_event_id) DO UPDATE SET
                scheduled_dose_id = excluded.scheduled_dose_id,
                compartment_id = excluded.compartment_id,
                occurred_at = excluded.occurred_at,
                station = excluded.station
            """,
            (
                event.presentation_event_id,
                event.scheduled_dose_id,
                event.compartment_id,
                serialize_datetime(event.occurred_at),
                event.station.value,
            ),
        )

    def save_pickup(self, event: PickupEvent) -> None:
        self._connection.execute(
            """
            INSERT INTO pickup_event(
                pickup_event_id, scheduled_dose_id, compartment_id, outcome, occurred_at
            ) VALUES (?, ?, ?, ?, ?)
            ON CONFLICT(pickup_event_id) DO UPDATE SET
                scheduled_dose_id = excluded.scheduled_dose_id,
                compartment_id = excluded.compartment_id,
                outcome = excluded.outcome,
                occurred_at = excluded.occurred_at
            """,
            (
                event.pickup_event_id,
                event.scheduled_dose_id,
                event.compartment_id,
                event.outcome.value,
                serialize_datetime(event.occurred_at),
            ),
        )

    def save_alert(self, alert: Alert) -> None:
        self._connection.execute(
            """
            INSERT INTO alert(alert_id, alert_type, severity, message, created_at, state)
            VALUES (?, ?, ?, ?, ?, ?)
            ON CONFLICT(alert_id) DO UPDATE SET
                alert_type = excluded.alert_type,
                severity = excluded.severity,
                message = excluded.message,
                created_at = excluded.created_at,
                state = excluded.state
            """,
            (
                alert.alert_id,
                alert.alert_type,
                alert.severity.value,
                alert.message,
                serialize_datetime(alert.created_at),
                alert.state.value,
            ),
        )

    def save_system_event(self, event: SystemEvent) -> None:
        self._connection.execute(
            """
            INSERT INTO system_event(system_event_id, event_type, occurred_at, details_json)
            VALUES (?, ?, ?, ?)
            ON CONFLICT(system_event_id) DO UPDATE SET
                event_type = excluded.event_type,
                occurred_at = excluded.occurred_at,
                details_json = excluded.details_json
            """,
            (
                event.system_event_id,
                event.event_type,
                serialize_datetime(event.occurred_at),
                serialize_details(event.details),
            ),
        )

    def list_inspections(self) -> tuple[InspectionEvent, ...]:
        rows = self._connection.execute(
            "SELECT * FROM inspection_event ORDER BY occurred_at, inspection_event_id"
        ).fetchall()
        return tuple(
            InspectionEvent(
                inspection_event_id=int(row["inspection_event_id"]),
                compartment_id=str(row["compartment_id"]),
                station=Station(str(row["station"])),
                outcome=InspectionOutcome(str(row["outcome"])),
                occurred_at=deserialize_datetime(str(row["occurred_at"])),
                scheduled_dose_id=(
                    None if row["scheduled_dose_id"] is None else int(row["scheduled_dose_id"])
                ),
                evidence_reference=(
                    None if row["evidence_reference"] is None else str(row["evidence_reference"])
                ),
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
                compartment_id=str(row["compartment_id"]),
                occurred_at=deserialize_datetime(str(row["occurred_at"])),
                station=Station(str(row["station"])),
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
                compartment_id=str(row["compartment_id"]),
                outcome=PickupOutcome(str(row["outcome"])),
                occurred_at=deserialize_datetime(str(row["occurred_at"])),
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
            )
            for row in rows
        )
