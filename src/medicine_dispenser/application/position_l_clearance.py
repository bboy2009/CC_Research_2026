"""Forced Base-Position-L clearance for an uncollected previously dispensed Container."""

from dataclasses import dataclass, replace
from datetime import datetime

from medicine_dispenser.application.container_storage_acceptance import (
    ContainerStorageAcceptanceWorkflow,
    StorageAcceptanceResult,
)
from medicine_dispenser.application.errors import ApplicationConflictError
from medicine_dispenser.application.service import UnitOfWorkFactory
from medicine_dispenser.domain.enums import (
    AlertSeverity,
    PickupEvidenceSource,
    PickupOutcome,
    ScheduledDoseState,
    StorageMatchMode,
)
from medicine_dispenser.domain.models import (
    MAX_OPERATIONAL_CONTAINERS,
    Alert,
    PickupEvent,
)
from medicine_dispenser.ports.clock_port import ClockPort
from medicine_dispenser.ports.unit_of_work import UnitOfWork


@dataclass(frozen=True, slots=True)
class PositionLClearanceResult:
    container_id: str
    outcome: str
    matched_event_key: str | None
    stored_slot: int | None
    inspection_decision: str
    reason: str | None


class PositionLClearanceWorkflow:
    """Record the prior pickup exception, then use common automatic storage acceptance."""

    def __init__(
        self,
        *,
        unit_of_work_factory: UnitOfWorkFactory,
        acceptance: ContainerStorageAcceptanceWorkflow,
        clock: ClockPort,
    ) -> None:
        self._uow_factory = unit_of_work_factory
        self._acceptance = acceptance
        self._clock = clock

    def clear_dispensed_container(self, *, container_id: str) -> PositionLClearanceResult:
        now = self._clock.now()
        with self._uow_factory() as uow:
            if len(tuple(uow.placements.list_all())) >= MAX_OPERATIONAL_CONTAINERS:
                self._save_capacity_alert(uow, now)
                uow.commit()
                raise ApplicationConflictError(
                    "Base Position L cannot be cleared: no legal Carrier Slot is available."
                )

            presentations = tuple(uow.events.list_presentations())
            prior = next(
                (item for item in reversed(presentations) if item.container_id == container_id),
                None,
            )
            if prior is not None:
                dose = uow.scheduled_doses.get(prior.scheduled_dose_id)
                if dose is not None and dose.state in {
                    ScheduledDoseState.DISPENSED,
                    ScheduledDoseState.READY_FOR_PICKUP,
                    ScheduledDoseState.AMBIGUOUS_PICKUP,
                }:
                    uow.scheduled_doses.save(replace(dose, state=ScheduledDoseState.NOT_COLLECTED))
                    uow.events.save_pickup(
                        PickupEvent(
                            pickup_event_id=uow.events.next_pickup_event_id(),
                            scheduled_dose_id=dose.scheduled_dose_id,
                            container_id=container_id,
                            outcome=PickupOutcome.NOT_COLLECTED,
                            occurred_at=now,
                            evidence_source=PickupEvidenceSource.PRESUMED,
                        )
                    )
                    uow.events.save_alert(
                        Alert(
                            alert_id=uow.events.next_alert_id(),
                            alert_type="PREVIOUS_DOSE_NOT_COLLECTED",
                            severity=AlertSeverity.WARNING,
                            message=(
                                f"Previous dose in {container_id} was not collected before "
                                "Base Position L was needed."
                            ),
                            created_at=now,
                            impact="The prior dose has an uncollected outcome.",
                            reason="POSITION_L_REQUIRED_FOR_NEXT_DISPENSE",
                            device_action="Container recovered for storage acceptance.",
                            user_action=(
                                "Review dose history; no physical action is required "
                                "if reuse succeeds."
                            ),
                            recovery_target=container_id,
                        )
                    )
            uow.commit()

        result: StorageAcceptanceResult = self._acceptance.accept(
            container_id=container_id,
            mode=StorageMatchMode.AUTOMATIC,
            force_storage=True,
            assignment_source="AUTOMATIC_RECOVERY",
        )
        return PositionLClearanceResult(
            container_id=result.container_id,
            outcome=result.outcome.value,
            matched_event_key=result.matched_event_key,
            stored_slot=result.carrier_slot,
            inspection_decision=result.verification_decision,
            reason=result.reason,
        )

    @staticmethod
    def _save_capacity_alert(uow: UnitOfWork, now: datetime) -> None:
        uow.events.save_alert(
            Alert(
                alert_id=uow.events.next_alert_id(),
                alert_type="MEDICATION_IMPACT_CAPACITY_BLOCK",
                severity=AlertSeverity.CRITICAL,
                message=(
                    "Scheduled dispensing is blocked because Base Position L cannot "
                    "be cleared safely."
                ),
                created_at=now,
                impact="A medication dose may be late or missed.",
                reason="NO_FREE_CARRIER_SLOT",
                device_action="Movement stopped fail-closed.",
                user_action="Resolve a stored Container and retry.",
                recovery_target="BASE_POSITION_L",
            )
        )
