from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import Any

import pytest

from medicine_dispenser.adapters.clock import SimulatedClock
from medicine_dispenser.application.errors import ApplicationConflictError
from medicine_dispenser.application.pre_gate_confirmation import PreGateConfirmationService
from medicine_dispenser.domain.enums import PreGateConfirmationState
from medicine_dispenser.domain.models import ActorContext, Container
from medicine_dispenser.persistence import Database, SqliteUnitOfWork


class _Notification:
    def __init__(self) -> None:
        self.messages: list[dict[str, Any]] = []

    def notify(self, **kwargs: Any) -> None:
        self.messages.append(kwargs)


def _service(
    tmp_path: Path,
) -> tuple[Database, SimulatedClock, _Notification, PreGateConfirmationService]:
    db = Database(tmp_path / "db.sqlite")
    db.initialize()

    def uow() -> SqliteUnitOfWork:
        return SqliteUnitOfWork(db)

    with uow() as work:
        work.containers.save(Container("C-4"))
        work.commit()
    clock = SimulatedClock(datetime(2026, 8, 25, 8, 0, tzinfo=UTC))
    notification = _Notification()
    return (
        db,
        clock,
        notification,
        PreGateConfirmationService(
            unit_of_work_factory=uow,
            clock=clock,
            timeout_minutes=15,
            notification=notification,
        ),
    )


def test_confirmation_is_persisted_and_actor_decision_is_audited(tmp_path: Path) -> None:
    _db, _clock, notification, service = _service(tmp_path)
    pending = service.request(
        event_key="event-1",
        scheduled_dose_ids=(10, 11),
        container_id="C-4",
        evidence_reference="evidence/1.json",
    )
    assert pending.state is PreGateConfirmationState.PENDING
    assert len(notification.messages) == 1

    decided = service.decide(
        pending.confirmation_id,
        approved=True,
        actor=ActorContext(actor_id="caregiver-1", role="CAREGIVER"),
    )
    assert decided.state is PreGateConfirmationState.CONFIRMED
    assert decided.actor.actor_id == "caregiver-1"
    assert service.latest_for_event("event-1") == decided


def test_confirmation_timeout_is_bounded(tmp_path: Path) -> None:
    _db, clock, _notification, service = _service(tmp_path)
    pending = service.request(
        event_key="event-2",
        scheduled_dose_ids=(20,),
        container_id="C-4",
        evidence_reference=None,
    )
    clock.advance(timedelta(minutes=16))
    expired = service.expire_if_due("event-2")
    assert expired is not None
    assert expired.confirmation_id == pending.confirmation_id
    assert expired.state is PreGateConfirmationState.TIMED_OUT


def test_expired_confirmation_cannot_be_approved(tmp_path: Path) -> None:
    _db, clock, _notification, service = _service(tmp_path)
    pending = service.request(
        event_key="event-expired",
        scheduled_dose_ids=(30,),
        container_id="C-4",
        evidence_reference=None,
    )
    clock.advance(timedelta(minutes=16))

    with pytest.raises(ApplicationConflictError, match="expired"):
        service.decide(
            pending.confirmation_id,
            approved=True,
            actor=ActorContext(actor_id="caregiver-1", role="CAREGIVER"),
        )
    latest = service.latest_for_event("event-expired")
    assert latest is not None
    assert latest.state is PreGateConfirmationState.TIMED_OUT


def test_mismatch_requires_explicit_override_acknowledgement(tmp_path: Path) -> None:
    _db, _clock, _notification, service = _service(tmp_path)
    pending = service.request(
        event_key="event-mismatch",
        scheduled_dose_ids=(40,),
        container_id="C-4",
        evidence_reference="evidence/mismatch.json",
        advisory_decision="MISMATCH",
    )

    with pytest.raises(ApplicationConflictError, match="override acknowledgement"):
        service.decide(
            pending.confirmation_id,
            approved=True,
            actor=ActorContext(actor_id="caregiver-1", role="CAREGIVER"),
        )

    decided = service.decide(
        pending.confirmation_id,
        approved=True,
        actor=ActorContext(actor_id="caregiver-1", role="CAREGIVER"),
        override_mismatch_acknowledged=True,
    )
    assert decided.state is PreGateConfirmationState.CONFIRMED
    assert decided.override_acknowledged is True
