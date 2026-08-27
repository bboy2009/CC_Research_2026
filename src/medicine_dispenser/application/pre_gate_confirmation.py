"""Bounded human confirmation for pre-gate Base-Position-A medication release."""

from dataclasses import replace
from datetime import timedelta

from medicine_dispenser.application.errors import ApplicationConflictError, ApplicationNotFoundError
from medicine_dispenser.application.service import UnitOfWorkFactory
from medicine_dispenser.domain.enums import AlertSeverity, PreGateConfirmationState
from medicine_dispenser.domain.models import (
    ActorContext,
    Alert,
    PreGateDispenseConfirmation,
    SystemEvent,
)
from medicine_dispenser.ports.clock_port import ClockPort
from medicine_dispenser.ports.notification_port import NotificationPort


class PreGateConfirmationService:
    def __init__(
        self,
        *,
        unit_of_work_factory: UnitOfWorkFactory,
        clock: ClockPort,
        timeout_minutes: int,
        notification: NotificationPort | None = None,
    ) -> None:
        self._uow_factory = unit_of_work_factory
        self._clock = clock
        self._timeout_minutes = timeout_minutes
        self._notification = notification

    def request(
        self,
        *,
        event_key: str,
        scheduled_dose_ids: tuple[int, ...],
        container_id: str,
        evidence_reference: str | None,
        advisory_decision: str | None = None,
    ) -> PreGateDispenseConfirmation:
        now = self._clock.now()
        with self._uow_factory() as uow:
            existing = uow.pre_gate_confirmations.get_pending_for_event(event_key)
            if existing is not None:
                return existing
            confirmation = PreGateDispenseConfirmation(
                confirmation_id=uow.pre_gate_confirmations.next_id(),
                event_key=event_key,
                scheduled_dose_ids=scheduled_dose_ids,
                container_id=container_id,
                requested_at=now,
                expires_at=now + timedelta(minutes=self._timeout_minutes),
                evidence_reference=evidence_reference,
                advisory_decision=advisory_decision,
            )
            uow.pre_gate_confirmations.save(confirmation)
            uow.events.save_alert(
                Alert(
                    alert_id=uow.events.next_alert_id(),
                    alert_type="PRE_GATE_CONFIRMATION_PENDING",
                    severity=AlertSeverity.WARNING,
                    message="Medication verification is waiting for caregiver confirmation.",
                    created_at=now,
                    related_event_key=event_key,
                    impact="The scheduled dose will not be physically released until confirmed.",
                    reason="HUMAN_CONFIRMATION_REQUIRED",
                    device_action="Container held at Base Position A.",
                    user_action="Review the inspection and confirm or reject it.",
                    recovery_target=str(confirmation.confirmation_id),
                )
            )
            uow.events.save_system_event(
                SystemEvent(
                    system_event_id=uow.events.next_system_event_id(),
                    event_type="PRE_GATE_CONFIRMATION_REQUESTED",
                    occurred_at=now,
                    details={
                        "confirmation_id": str(confirmation.confirmation_id),
                        "event_key": event_key,
                        "container_id": container_id,
                    },
                )
            )
            uow.commit()
        if self._notification is not None:
            self._notification.notify(
                notification_type="PRE_GATE_CONFIRMATION_PENDING",
                title="Confirm dose",
                message="A scheduled dose is waiting for medication confirmation.",
                severity="WARNING",
                metadata={
                    "confirmation_id": str(confirmation.confirmation_id),
                    "event_key": event_key,
                },
            )
        return confirmation

    def decide(
        self,
        confirmation_id: int,
        *,
        approved: bool,
        actor: ActorContext,
        override_mismatch_acknowledged: bool = False,
    ) -> PreGateDispenseConfirmation:
        now = self._clock.now()
        with self._uow_factory() as uow:
            current = uow.pre_gate_confirmations.get(confirmation_id)
            if current is None:
                raise ApplicationNotFoundError(f"Confirmation {confirmation_id} was not found.")
            if current.state is not PreGateConfirmationState.PENDING:
                raise ApplicationConflictError(
                    f"Confirmation {confirmation_id} is already {current.state.value}."
                )
            if now >= current.expires_at:
                updated = replace(
                    current,
                    state=PreGateConfirmationState.TIMED_OUT,
                    decided_at=now,
                )
                uow.pre_gate_confirmations.save(updated)
                uow.events.save_system_event(
                    SystemEvent(
                        system_event_id=uow.events.next_system_event_id(),
                        event_type="PRE_GATE_CONFIRMATION_EXPIRED_ON_DECISION",
                        occurred_at=now,
                        actor=actor,
                        details={
                            "confirmation_id": str(confirmation_id),
                            "event_key": current.event_key,
                        },
                    )
                )
                uow.commit()
                raise ApplicationConflictError(
                    f"Confirmation {confirmation_id} expired at {current.expires_at.isoformat()}."
                )
            if (
                approved
                and current.advisory_decision == "MISMATCH"
                and not override_mismatch_acknowledged
            ):
                raise ApplicationConflictError(
                    "Vision reported MISMATCH. Explicit override acknowledgement is required."
                )
            state = (
                PreGateConfirmationState.CONFIRMED
                if approved
                else PreGateConfirmationState.REJECTED
            )
            updated = replace(
                current,
                state=state,
                actor=actor,
                decided_at=now,
                override_acknowledged=override_mismatch_acknowledged,
            )
            uow.pre_gate_confirmations.save(updated)
            uow.events.save_system_event(
                SystemEvent(
                    system_event_id=uow.events.next_system_event_id(),
                    event_type="PRE_GATE_CONFIRMATION_DECIDED",
                    occurred_at=now,
                    actor=actor,
                    details={
                        "confirmation_id": str(confirmation_id),
                        "decision": state.value,
                        "event_key": current.event_key,
                    },
                )
            )
            uow.commit()
            return updated

    def pending(self) -> tuple[PreGateDispenseConfirmation, ...]:
        with self._uow_factory() as uow:
            return tuple(uow.pre_gate_confirmations.list_pending())

    def latest_for_event(self, event_key: str) -> PreGateDispenseConfirmation | None:
        with self._uow_factory() as uow:
            return uow.pre_gate_confirmations.get_latest_for_event(event_key)

    def get_for_event(self, event_key: str) -> PreGateDispenseConfirmation | None:
        with self._uow_factory() as uow:
            return uow.pre_gate_confirmations.get_pending_for_event(event_key)

    def expire_if_due(self, event_key: str) -> PreGateDispenseConfirmation | None:
        now = self._clock.now()
        with self._uow_factory() as uow:
            current = uow.pre_gate_confirmations.get_pending_for_event(event_key)
            if current is None or now < current.expires_at:
                return current
            updated = replace(
                current,
                state=PreGateConfirmationState.TIMED_OUT,
                decided_at=now,
            )
            uow.pre_gate_confirmations.save(updated)
            uow.events.save_alert(
                Alert(
                    alert_id=uow.events.next_alert_id(),
                    alert_type="PRE_GATE_CONFIRMATION_TIMEOUT",
                    severity=AlertSeverity.ERROR,
                    message="Medication confirmation timed out; physical release was aborted.",
                    created_at=now,
                    related_event_key=current.event_key,
                    impact="The scheduled dose is blocked or late.",
                    reason="CONFIRMATION_TIMEOUT",
                    device_action="Dispense aborted; Container will be returned to stable storage.",
                    user_action="Review the affected dose and resolve it.",
                    recovery_target=str(current.confirmation_id),
                )
            )
            uow.commit()
            return updated
