"""Common Base-Position-L -> storage acceptance policy and workflow.

Presentation colour is never persisted. The workflow persists semantic storage
outcomes, current inspection evidence, assignment, Container validity and placement.
"""

from collections import Counter
from collections.abc import Callable
from dataclasses import dataclass
from datetime import datetime, timedelta

from medicine_dispenser.application.dispense_event_materializer import (
    OccurrenceWithSchedule,
    materialize_device_dispense_events,
)
from medicine_dispenser.application.errors import ApplicationConflictError
from medicine_dispenser.application.preparation_planning import with_effective_event_items
from medicine_dispenser.application.service import UnitOfWorkFactory
from medicine_dispenser.application.storage_planner import execute_secure_storage
from medicine_dispenser.domain.enums import (
    BasePosition,
    ContainerContentValidity,
    ContainerLifecycle,
    InspectionAuthorizationSource,
    InspectionOutcome,
    StorageAcceptanceOutcome,
    StorageMatchMode,
)
from medicine_dispenser.domain.models import (
    MAX_OPERATIONAL_CONTAINERS,
    Container,
    ContainerMedication,
    ContainerPlacement,
    DeviceDispenseEvent,
    DispenseItem,
    DoseAssignment,
    InspectionEvent,
)
from medicine_dispenser.ports.clock_port import ClockPort
from medicine_dispenser.ports.device_port import DevicePort
from medicine_dispenser.ports.unit_of_work import UnitOfWork
from medicine_dispenser.ports.vision_port import (
    VerificationDecision,
    VerificationResult,
    VisionPort,
)


@dataclass(frozen=True, slots=True)
class StorageAcceptanceDecision:
    outcome: StorageAcceptanceOutcome
    match_mode: StorageMatchMode
    matched_event_key: str | None
    reason: str | None = None


@dataclass(frozen=True, slots=True)
class StorageAcceptanceResult:
    container_id: str
    outcome: StorageAcceptanceOutcome
    match_mode: StorageMatchMode
    matched_event_key: str | None
    carrier_slot: int | None
    verification_decision: str
    reason: str | None = None


def _canonical(items: tuple[DispenseItem, ...]) -> tuple[tuple[int, int], ...]:
    return tuple(sorted((item.medication_id, item.quantity) for item in items))


def _inspection_outcome(decision: VerificationDecision) -> InspectionOutcome:
    if decision is VerificationDecision.MATCH:
        return InspectionOutcome.MATCH
    if decision is VerificationDecision.MISMATCH:
        return InspectionOutcome.MISMATCH
    if decision is VerificationDecision.AMBIGUOUS:
        return InspectionOutcome.AMBIGUOUS
    return InspectionOutcome.UNKNOWN


def select_storage_target(
    *,
    inspected_at: datetime,
    observed_items: tuple[DispenseItem, ...],
    future_events: tuple[DeviceDispenseEvent, ...],
    fulfilled_event_keys: frozenset[str] = frozenset(),
    mode: StorageMatchMode,
    manual_event_key: str | None = None,
    horizon_hours: int = 48,
) -> StorageAcceptanceDecision:
    """Select the event that may authorize normal storage.

    MANUAL validates caregiver intent and never silently redirects. It shares the
    future/unfulfilled eligibility predicates but is not horizon-bounded.
    AUTOMATIC searches the inclusive horizon from inspection completion and picks
    the earliest exact match, using event_key as deterministic equal-time tie-break.
    """

    observed = _canonical(observed_items)
    eligible_auto = tuple(
        event
        for event in future_events
        if event.event_key not in fulfilled_event_keys
        and event.due_at >= inspected_at
        and event.due_at <= inspected_at + timedelta(hours=horizon_hours)
    )

    if mode is StorageMatchMode.MANUAL:
        if not manual_event_key:
            return StorageAcceptanceDecision(
                StorageAcceptanceOutcome.REJECTED, mode, None, "MANUAL_TARGET_REQUIRED"
            )
        selected = next((e for e in future_events if e.event_key == manual_event_key), None)
        if selected is None:
            return StorageAcceptanceDecision(
                StorageAcceptanceOutcome.REJECTED, mode, None, "TARGET_NOT_FOUND"
            )
        if selected.event_key in fulfilled_event_keys:
            return StorageAcceptanceDecision(
                StorageAcceptanceOutcome.REJECTED, mode, None, "TARGET_ALREADY_FULFILLED"
            )
        if selected.due_at < inspected_at:
            return StorageAcceptanceDecision(
                StorageAcceptanceOutcome.REJECTED, mode, None, "TARGET_NOT_FUTURE"
            )
        if observed and _canonical(selected.items) != observed:
            return StorageAcceptanceDecision(
                StorageAcceptanceOutcome.REJECTED, mode, None, "CONTENT_MISMATCH"
            )
        return StorageAcceptanceDecision(
            StorageAcceptanceOutcome.ACCEPTED_ASSIGNED, mode, selected.event_key
        )

    matches = sorted(
        (event for event in eligible_auto if _canonical(event.items) == observed),
        key=lambda event: (event.due_at, event.event_key),
    )
    if matches:
        return StorageAcceptanceDecision(
            StorageAcceptanceOutcome.ACCEPTED_ASSIGNED, mode, matches[0].event_key
        )
    return StorageAcceptanceDecision(
        StorageAcceptanceOutcome.ACCEPTED_UNASSIGNED,
        mode,
        None,
        "NO_ELIGIBLE_FUTURE_MATCH",
    )


class ContainerStorageAcceptanceWorkflow:
    """One safety-critical acceptance path for all Base-Position-L storage actions."""

    def __init__(
        self,
        *,
        unit_of_work_factory: UnitOfWorkFactory,
        device: DevicePort,
        vision: VisionPort,
        clock: ClockPort,
        horizon_hours: int = 48,
        authorization_source: InspectionAuthorizationSource = (
            InspectionAuthorizationSource.SIMULATED
        ),
        on_persistence_changed: Callable[[], None] | None = None,
    ) -> None:
        self._uow_factory = unit_of_work_factory
        self._device = device
        self._vision = vision
        self._clock = clock
        self._horizon_hours = horizon_hours
        self._authorization_source = authorization_source
        self._on_persistence_changed = on_persistence_changed

    def accept(
        self,
        *,
        container_id: str,
        mode: StorageMatchMode,
        manual_event_key: str | None = None,
        force_storage: bool,
        observed_items: tuple[DispenseItem, ...] | None = None,
        assignment_source: str = "NORMAL_INSERTION",
    ) -> StorageAcceptanceResult:
        inspected_at = self._clock.now()
        status = self._device.get_status()
        if status.pose.slot_at_base_position(BasePosition.L) != status.pose.slot_at_position_l:
            raise ApplicationConflictError("Base Position L pose is inconsistent.")
        carrier_slot = status.pose.slot_at_position_l

        with self._uow_factory() as uow:
            placements = tuple(uow.placements.list_all())
            existing_placement = uow.placements.get_for_container(container_id)
            if existing_placement is None and len(placements) >= MAX_OPERATIONAL_CONTAINERS:
                raise ApplicationConflictError(
                    "No legal Carrier Slot is available for Base-Position-L storage acceptance."
                )
            known = tuple(uow.container_medications.list_for_container(container_id))
            reference_items = observed_items or tuple(
                DispenseItem(item.medication_id, item.quantity) for item in known
            )
            future_events = self._future_events(uow, inspected_at)
            fulfilled = self._fulfilled_event_keys(uow, future_events)

        # In MANUAL mode the caregiver-selected event is the inspection target even when
        # the Container has no prior recorded content. In AUTOMATIC mode current/observed
        # contents select the candidate first.
        if mode is StorageMatchMode.MANUAL:
            provisional = select_storage_target(
                inspected_at=inspected_at,
                observed_items=(),
                future_events=future_events,
                fulfilled_event_keys=fulfilled,
                mode=mode,
                manual_event_key=manual_event_key,
                horizon_hours=self._horizon_hours,
            )
        else:
            provisional = select_storage_target(
                inspected_at=inspected_at,
                observed_items=reference_items,
                future_events=future_events,
                fulfilled_event_keys=fulfilled,
                mode=mode,
                horizon_hours=self._horizon_hours,
            )

        target = next(
            (event for event in future_events if event.event_key == provisional.matched_event_key),
            None,
        )
        expected_items = tuple(target.items) if target is not None else tuple(reference_items)
        expected_contents = tuple(
            ContainerMedication(container_id, item.medication_id, item.quantity)
            for item in expected_items
        )

        self._device.light_on()
        try:
            verification = self._vision.verify_medication(
                expected_contents=expected_contents,
                base_position=BasePosition.L,
            )
        finally:
            self._device.light_off()

        detected_items = self._items_from_verification(verification)
        # Never derive an automatic assignment from historical/unverified contents.
        # Manual acceptance may use the selected event as the canonical accepted
        # contents only after the inspection explicitly returns MATCH.
        if detected_items:
            actual_items = detected_items
        elif (
            mode is StorageMatchMode.MANUAL
            and target is not None
            and verification.decision is VerificationDecision.MATCH
        ):
            actual_items = tuple(target.items)
        else:
            actual_items = ()
        if mode is StorageMatchMode.MANUAL and target is not None:
            final_decision = (
                StorageAcceptanceDecision(
                    StorageAcceptanceOutcome.ACCEPTED_ASSIGNED,
                    mode,
                    target.event_key,
                )
                if verification.decision is VerificationDecision.MATCH
                else StorageAcceptanceDecision(
                    StorageAcceptanceOutcome.REJECTED,
                    mode,
                    None,
                    f"INSPECTION_{verification.decision.value}",
                )
            )
        else:
            # Automatic matching is permitted only from content established by the
            # current inspection. Historical contents are never used as assignment
            # evidence.
            if verification.decision is VerificationDecision.MATCH and detected_items:
                final_decision = select_storage_target(
                    inspected_at=inspected_at,
                    observed_items=actual_items,
                    future_events=future_events,
                    fulfilled_event_keys=fulfilled,
                    mode=StorageMatchMode.AUTOMATIC,
                    horizon_hours=self._horizon_hours,
                )
            else:
                final_decision = StorageAcceptanceDecision(
                    StorageAcceptanceOutcome.ACCEPTED_UNASSIGNED,
                    mode,
                    None,
                    f"INSPECTION_{verification.decision.value}",
                )

        if final_decision.outcome is StorageAcceptanceOutcome.REJECTED and not force_storage:
            self._persist_inspection_only(container_id, inspected_at, verification, target)
            return StorageAcceptanceResult(
                container_id=container_id,
                outcome=StorageAcceptanceOutcome.REJECTED,
                match_mode=mode,
                matched_event_key=None,
                carrier_slot=None,
                verification_decision=verification.decision.value,
                reason=final_decision.reason,
            )

        # Forced storage converts any non-assignable result into accepted-unassigned.
        assigned = (
            final_decision.outcome is StorageAcceptanceOutcome.ACCEPTED_ASSIGNED
            and final_decision.matched_event_key is not None
            and verification.decision is VerificationDecision.MATCH
        )
        outcome = (
            StorageAcceptanceOutcome.ACCEPTED_ASSIGNED
            if assigned
            else StorageAcceptanceOutcome.ACCEPTED_UNASSIGNED
        )
        matched = (
            next(
                (
                    event
                    for event in future_events
                    if event.event_key == final_decision.matched_event_key
                ),
                None,
            )
            if assigned
            else None
        )

        # Re-read physical pose immediately before the persistence transaction.
        # Placement and capacity assumptions made before inspection must not be stale.
        final_status = self._device.get_status()
        final_carrier_slot = final_status.pose.slot_at_position_l
        if final_carrier_slot != carrier_slot:
            raise ApplicationConflictError(
                "Carrier pose changed during storage acceptance; retry acceptance."
            )

        with self._uow_factory() as uow:
            placements = tuple(uow.placements.list_all())
            existing_placement = uow.placements.get_for_container(container_id)
            if existing_placement is None and len(placements) >= MAX_OPERATIONAL_CONTAINERS:
                raise ApplicationConflictError(
                    "No legal Carrier Slot is available for storage acceptance."
                )
            conflicting = next(
                (
                    placement
                    for placement in placements
                    if placement.carrier_slot == final_carrier_slot
                    and placement.container_id != container_id
                ),
                None,
            )
            if conflicting is not None:
                raise ApplicationConflictError(
                    f"Carrier Slot {final_carrier_slot.index} is already occupied by "
                    f"Container {conflicting.container_id}."
                )

            container = uow.containers.get(container_id)
            if container is None:
                container = Container(container_id)
                uow.containers.save(container)

            uow.events.save_inspection(
                InspectionEvent(
                    inspection_event_id=uow.events.next_inspection_event_id(),
                    container_id=container_id,
                    base_position=BasePosition.L,
                    outcome=_inspection_outcome(verification.decision),
                    occurred_at=inspected_at,
                    scheduled_dose_id=(None if matched is None else matched.scheduled_dose_ids[0]),
                    evidence_reference=verification.evidence_reference,
                    authorization_source=self._authorization_source,
                )
            )
            uow.dose_assignments.delete_for_container(container_id)
            # Preserve the last declared/known contents when the current inspection
            # is unverifiable. UNKNOWN/AMBIGUOUS evidence must not erase the data
            # needed by the caregiver's Eject/Reprepare recovery flow. Only a
            # current inspection that establishes an observed/accepted multiset
            # replaces the recorded contents.
            if actual_items:
                uow.container_medications.delete_for_container(container_id)
                for item in actual_items:
                    uow.container_medications.save(
                        ContainerMedication(container_id, item.medication_id, item.quantity)
                    )
            if assigned and matched is not None:
                for dose_id in matched.scheduled_dose_ids:
                    uow.dose_assignments.save(
                        DoseAssignment(
                            assignment_id=uow.dose_assignments.next_id(),
                            scheduled_dose_id=dose_id,
                            container_id=container_id,
                            assignment_source=assignment_source,
                        )
                    )
                lifecycle = ContainerLifecycle.LOADED
                validity = ContainerContentValidity.MATCHED
            else:
                # Storage outcome, content validity and lifecycle are orthogonal.
                # A Container can be physically loaded but unassigned.
                lifecycle = ContainerLifecycle.LOADED
                if verification.decision is VerificationDecision.MATCH:
                    validity = ContainerContentValidity.MATCHED
                elif verification.decision is VerificationDecision.MISMATCH:
                    validity = ContainerContentValidity.MISMATCHED
                else:
                    validity = ContainerContentValidity.UNKNOWN
            uow.containers.save(
                Container(
                    container_id,
                    lifecycle=lifecycle,
                    active=container.active,
                    content_validity=validity,
                    storage_outcome=outcome,
                    storage_reason=(None if assigned else (final_decision.reason or "UNASSIGNED")),
                )
            )
            uow.placements.save(
                ContainerPlacement(container_id=container_id, carrier_slot=final_carrier_slot)
            )
            uow.commit()

        execute_secure_storage(
            unit_of_work_factory=self._uow_factory,
            device=self._device,
            on_persistence_changed=self._on_persistence_changed,
        )
        return StorageAcceptanceResult(
            container_id=container_id,
            outcome=outcome,
            match_mode=mode,
            matched_event_key=None if matched is None else matched.event_key,
            carrier_slot=final_carrier_slot.index,
            verification_decision=verification.decision.value,
            reason=final_decision.reason,
        )

    def _persist_inspection_only(
        self,
        container_id: str,
        inspected_at: datetime,
        verification: VerificationResult,
        target: DeviceDispenseEvent | None,
    ) -> None:
        with self._uow_factory() as uow:
            if uow.containers.get(container_id) is None:
                uow.containers.save(Container(container_id))
            uow.events.save_inspection(
                InspectionEvent(
                    inspection_event_id=uow.events.next_inspection_event_id(),
                    container_id=container_id,
                    base_position=BasePosition.L,
                    outcome=_inspection_outcome(verification.decision),
                    occurred_at=inspected_at,
                    scheduled_dose_id=None if target is None else target.scheduled_dose_ids[0],
                    evidence_reference=verification.evidence_reference,
                    authorization_source=self._authorization_source,
                )
            )
            uow.commit()

    @staticmethod
    def _items_from_verification(result: VerificationResult) -> tuple[DispenseItem, ...]:
        counts: Counter[int] = Counter(item.medication_id for item in result.detected_medications)
        return tuple(
            DispenseItem(medication_id=medication_id, quantity=quantity)
            for medication_id, quantity in sorted(counts.items())
        )

    @staticmethod
    def _future_events(
        uow: UnitOfWork,
        now: datetime,
    ) -> tuple[DeviceDispenseEvent, ...]:
        schedules = {schedule.schedule_id: schedule for schedule in uow.schedules.list_all()}
        occurrences = tuple(
            OccurrenceWithSchedule(dose=dose, schedule=schedules[dose.schedule_id])
            for dose in uow.scheduled_doses.list_all()
            if dose.due_at >= now and dose.schedule_id in schedules
        )
        return tuple(
            with_effective_event_items(uow, event)
            for event in materialize_device_dispense_events(
                occurrences, tuple(uow.grouping_decisions.list_all())
            )
        )

    @staticmethod
    def _fulfilled_event_keys(
        uow: UnitOfWork,
        events: tuple[DeviceDispenseEvent, ...],
    ) -> frozenset[str]:
        keys: set[str] = set()
        for event in events:
            assignments = [
                uow.dose_assignments.get_for_dose(dose_id) for dose_id in event.scheduled_dose_ids
            ]
            if assignments and all(a is not None for a in assignments):
                ids = {a.container_id for a in assignments if a is not None}
                if len(ids) == 1:
                    keys.add(event.event_key)
        return frozenset(keys)
