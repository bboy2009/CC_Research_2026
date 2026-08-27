"""Durable approval gate for production medication-vision authorization."""

from dataclasses import dataclass
from datetime import datetime

from medicine_dispenser.application.service import UnitOfWorkFactory
from medicine_dispenser.domain.models import ActorContext, SystemEvent

_APPROVED = "VISION_GATE_APPROVED"
_REVOKED = "VISION_GATE_REVOKED"


@dataclass(frozen=True, slots=True)
class VisionGateApprovalStatus:
    approved: bool
    occurred_at: datetime | None
    actor: ActorContext | None
    validation_reference: str | None


class VisionGateApprovalService:
    """Treat empirical vision approval as an audited persisted fact."""

    def __init__(self, unit_of_work_factory: UnitOfWorkFactory) -> None:
        self._uow_factory = unit_of_work_factory

    def status(self) -> VisionGateApprovalStatus:
        with self._uow_factory() as uow:
            relevant = [
                event
                for event in uow.events.list_system_events()
                if event.event_type in {_APPROVED, _REVOKED}
            ]
        if not relevant:
            return VisionGateApprovalStatus(False, None, None, None)
        latest = max(relevant, key=lambda event: (event.occurred_at, event.system_event_id))
        return VisionGateApprovalStatus(
            approved=latest.event_type == _APPROVED,
            occurred_at=latest.occurred_at,
            actor=latest.actor,
            validation_reference=latest.details.get("validation_reference"),
        )

    def approve(
        self,
        *,
        actor: ActorContext,
        approved_at: datetime,
        validation_reference: str,
    ) -> VisionGateApprovalStatus:
        if not validation_reference.strip():
            raise ValueError("validation_reference is required for vision-gate approval")
        with self._uow_factory() as uow:
            uow.events.save_system_event(
                SystemEvent(
                    system_event_id=uow.events.next_system_event_id(),
                    event_type=_APPROVED,
                    occurred_at=approved_at,
                    actor=actor,
                    details={"validation_reference": validation_reference.strip()},
                )
            )
            uow.commit()
        return self.status()

    def revoke(
        self,
        *,
        actor: ActorContext,
        revoked_at: datetime,
        reason: str,
    ) -> VisionGateApprovalStatus:
        if not reason.strip():
            raise ValueError("reason is required for vision-gate revocation")
        with self._uow_factory() as uow:
            uow.events.save_system_event(
                SystemEvent(
                    system_event_id=uow.events.next_system_event_id(),
                    event_type=_REVOKED,
                    occurred_at=revoked_at,
                    actor=actor,
                    details={"reason": reason.strip()},
                )
            )
            uow.commit()
        return self.status()
