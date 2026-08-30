"""Grouped due event -> Base Position A verification -> Base Position L presentation."""

from collections import defaultdict
from collections.abc import Callable, Sequence
from dataclasses import replace

from medicine_dispenser.application.dispense_event_materializer import (
    OccurrenceWithSchedule,
    materialize_device_dispense_events,
)
from medicine_dispenser.application.errors import ApplicationConflictError
from medicine_dispenser.application.position_l_clearance import PositionLClearanceWorkflow
from medicine_dispenser.application.pre_gate_confirmation import PreGateConfirmationService
from medicine_dispenser.application.service import UnitOfWorkFactory
from medicine_dispenser.application.storage_planner import execute_secure_storage
from medicine_dispenser.domain.enums import (
    AlertSeverity,
    BasePosition,
    ContainerContentValidity,
    ContainerLifecycle,
    InspectionAuthorizationSource,
    InspectionOutcome,
    PositionLHandoffState,
    PreGateConfirmationState,
    ScheduledDoseState,
    StorageAcceptanceOutcome,
)
from medicine_dispenser.domain.models import (
    SYSTEM_ACTOR,
    Alert,
    CarouselPose,
    Container,
    ContainerMedication,
    DeviceDispenseEvent,
    InspectionEvent,
    PresentationEvent,
    Schedule,
    ScheduledDose,
    SystemEvent,
)
from medicine_dispenser.ports import UnitOfWork
from medicine_dispenser.ports.clock_port import ClockPort
from medicine_dispenser.ports.device_port import DeviceOperationError, DevicePort, DeviceState
from medicine_dispenser.ports.vision_port import VerificationDecision, VisionPort

_TERMINAL_STATES = {
    ScheduledDoseState.COLLECTED,
    ScheduledDoseState.NOT_COLLECTED,
    ScheduledDoseState.AMBIGUOUS_PICKUP,
    ScheduledDoseState.BLOCKED,
    ScheduledDoseState.FAILED,
}

_ELIGIBLE_COMPARTMENT_STATES = {
    ContainerLifecycle.LOADED,
    ContainerLifecycle.VERIFIED,
    ContainerLifecycle.DUE,
}


class ScheduledDoseWorkflow:
    """Process grouped same-time medication occurrences as one physical dispense event."""

    def __init__(
        self,
        *,
        unit_of_work_factory: UnitOfWorkFactory,
        device: DevicePort,
        vision: VisionPort,
        clock: ClockPort,
        position_l_clearance: PositionLClearanceWorkflow | None = None,
        pre_gate_confirmation: PreGateConfirmationService | None = None,
        pre_gate_human_confirmation_required: bool,
        inspection_authorization_source: InspectionAuthorizationSource = (
            InspectionAuthorizationSource.SIMULATED
        ),
        on_persistence_changed: Callable[[], None] | None = None,
    ) -> None:
        self._unit_of_work_factory = unit_of_work_factory
        self._device = device
        self._vision = vision
        self._clock = clock
        self._position_l_clearance = position_l_clearance
        self._pre_gate_confirmation = pre_gate_confirmation
        self._pre_gate_human_confirmation_required = pre_gate_human_confirmation_required
        self._inspection_authorization_source = inspection_authorization_source
        self._on_persistence_changed = on_persistence_changed

    def process_due(self) -> tuple[int, ...]:
        """Process due occurrences using persisted dispense-grouping decisions."""

        now = self._clock.now()
        by_patient: dict[int, list[OccurrenceWithSchedule]] = {}
        with self._unit_of_work_factory() as uow:
            decisions = tuple(uow.grouping_decisions.list_all())
            for dose in uow.scheduled_doses.list_all():
                if dose.due_at > now or dose.state not in {
                    ScheduledDoseState.SCHEDULED,
                    ScheduledDoseState.PREPARING,
                    ScheduledDoseState.WAITING_FOR_ACCESS,
                    ScheduledDoseState.INSPECTING,
                }:
                    continue
                schedule = uow.schedules.get(dose.schedule_id)
                if schedule is None:
                    continue
                by_patient.setdefault(schedule.patient_id, []).append(
                    OccurrenceWithSchedule(dose=dose, schedule=schedule)
                )

        events: list[DeviceDispenseEvent] = []
        for patient_id, occurrences in by_patient.items():
            patient_decisions = tuple(
                decision for decision in decisions if decision.patient_id == patient_id
            )
            events.extend(materialize_device_dispense_events(tuple(occurrences), patient_decisions))

        processed: list[int] = []
        for event in sorted(events, key=lambda item: (item.due_at, item.event_key)):
            if self._process_group(event.scheduled_dose_ids, event.event_key):
                processed.extend(event.scheduled_dose_ids)
        return tuple(processed)

    def _process_group(self, scheduled_dose_ids: tuple[int, ...], event_key: str) -> bool:
        now = self._clock.now()
        with self._unit_of_work_factory() as uow:
            doses = tuple(
                dose
                for dose_id in scheduled_dose_ids
                if (dose := uow.scheduled_doses.get(dose_id)) is not None
                and dose.state not in _TERMINAL_STATES
            )
            if not doses:
                return False
            schedules = self._schedules_for_doses(uow, doses)
            if len(schedules) != len(doses):
                return False

            handoff = self._device.get_position_l_handoff_state()
            if handoff in {PositionLHandoffState.UNSAFE_PARTIAL, PositionLHandoffState.UNKNOWN}:
                self._set_group_state(uow, doses, ScheduledDoseState.WAITING_FOR_ACCESS)
                uow.commit()
                return True

            # A previously presented Container may still occupy the access handoff.
            # When a new event needs Base Position L, forced clearance is automatic.
            prior_container_id = None
            if handoff is PositionLHandoffState.FULLY_PRESENT:
                current_ids = set(scheduled_dose_ids)
                presentations = tuple(uow.events.list_presentations())
                for presentation in reversed(presentations):
                    if presentation.scheduled_dose_id in current_ids:
                        continue
                    prior_dose = uow.scheduled_doses.get(presentation.scheduled_dose_id)
                    if prior_dose is not None and prior_dose.state in {
                        ScheduledDoseState.DISPENSED,
                        ScheduledDoseState.READY_FOR_PICKUP,
                        ScheduledDoseState.AMBIGUOUS_PICKUP,
                        ScheduledDoseState.NOT_COLLECTED,
                    }:
                        prior_container_id = presentation.container_id
                        break
            if prior_container_id is not None:
                self._set_group_state(uow, doses, ScheduledDoseState.WAITING_FOR_ACCESS)
                uow.commit()
                if self._position_l_clearance is None:
                    return True
                try:
                    self._position_l_clearance.clear_dispensed_container(
                        container_id=prior_container_id
                    )
                except ApplicationConflictError:
                    return True
                # Re-open state below after the handoff has been safely cleared.
                return self._process_group(scheduled_dose_ids, event_key)

            plan = uow.preparation_plans.get_by_event_key(event_key)
            if plan is not None and plan.active:
                plan_items = tuple(uow.preparation_plans.list_items(plan.preparation_id))
                expected = tuple(
                    ContainerMedication(
                        container_id="C-1",
                        medication_id=item.medication_id,
                        quantity=item.quantity,
                    )
                    for item in plan_items
                )
                if not expected:
                    expected = self._combined_expected_contents(schedules)
            else:
                expected = self._combined_expected_contents(schedules)
            assignments = tuple(
                assignment
                for dose in doses
                if (assignment := uow.dose_assignments.get_for_dose(dose.scheduled_dose_id))
                is not None
            )
            assigned_ids = {item.container_id for item in assignments}
            if len(assigned_ids) > 1:
                self._block_group(
                    uow,
                    doses,
                    "Grouped dose has conflicting container assignments.",
                )
                uow.commit()
                return True

            container_id = next(iter(assigned_ids), None)
            if container_id is None:
                self._block_group(
                    uow,
                    doses,
                    "No accepted and assigned Container is prepared for this dispense event.",
                )
                uow.commit()
                return True

            placement = uow.placements.get_for_container(container_id)
            container = uow.containers.get(container_id)
            if placement is None or container is None:
                self._block_group(uow, doses, "Assigned Container is not physically installed.")
                uow.commit()
                return True
            if (
                container.content_validity is not ContainerContentValidity.MATCHED
                or container.storage_outcome is not StorageAcceptanceOutcome.ACCEPTED_ASSIGNED
            ):
                self._block_group(
                    uow,
                    doses,
                    "Assigned Container is not currently accepted-assigned with matched contents.",
                )
                uow.commit()
                return True

            self._set_group_state(uow, doses, ScheduledDoseState.PREPARING)
            uow.containers.save(
                Container(
                    container.c_id,
                    lifecycle=ContainerLifecycle.DUE,
                    active=container.active,
                    content_validity=container.content_validity,
                    storage_outcome=container.storage_outcome,
                    storage_reason=container.storage_reason,
                )
            )
            uow.commit()

        status = self._device.get_status()
        if not status.homed or status.state not in {DeviceState.READY, DeviceState.ACCESS_WAIT}:
            self._set_waiting(scheduled_dose_ids)
            return True

        try:
            moved_a = self._device.move_carrier_slot_to_base_position(
                placement.carrier_slot,
                BasePosition.A,
            )
        except DeviceOperationError:
            self._set_waiting(scheduled_dose_ids)
            return True
        self._persist_pose_and_group_state(
            scheduled_dose_ids,
            moved_a.pose,
            ScheduledDoseState.INSPECTING,
        )

        self._device.light_on()
        try:
            verification = self._vision.verify_medication(
                expected_contents=expected,
                base_position=BasePosition.A,
            )
        finally:
            self._device.light_off()
        effective_decision = verification.decision
        authorization_source = self._inspection_authorization_source
        authorization_actor = None
        if self._pre_gate_human_confirmation_required:
            if self._pre_gate_confirmation is None:
                raise ApplicationConflictError(
                    "Pre-gate human confirmation is required but no confirmation "
                    "service is configured."
                )
            confirmation = self._pre_gate_confirmation.latest_for_event(event_key)
            if confirmation is None:
                self._pre_gate_confirmation.request(
                    event_key=event_key,
                    scheduled_dose_ids=scheduled_dose_ids,
                    container_id=container_id,
                    evidence_reference=verification.evidence_reference,
                    advisory_decision=verification.decision.value,
                )
                return True
            if confirmation.state is PreGateConfirmationState.PENDING:
                confirmation = self._pre_gate_confirmation.expire_if_due(event_key) or confirmation
                if confirmation.state is PreGateConfirmationState.PENDING:
                    return True
            if confirmation.state is PreGateConfirmationState.CONFIRMED:
                effective_decision = VerificationDecision.MATCH
                authorization_source = InspectionAuthorizationSource.HUMAN_CONFIRMED
                authorization_actor = confirmation.actor
            else:
                # Physical release is aborted. Restore a safe parked pose before the
                # event becomes terminal so assignment release cannot strand a Container
                # mid-cycle at Base Position A.
                execute_secure_storage(
                    unit_of_work_factory=self._unit_of_work_factory,
                    device=self._device,
                    on_persistence_changed=self._on_persistence_changed,
                )
                with self._unit_of_work_factory() as uow:
                    current_doses = self._existing_doses(uow, scheduled_dose_ids)
                    self._block_group(
                        uow,
                        current_doses,
                        "Pre-gate human medication confirmation was rejected or timed out.",
                    )
                    uow.commit()
                return True

        outcome = _inspection_outcome(effective_decision)

        with self._unit_of_work_factory() as uow:
            current_doses = self._existing_doses(uow, scheduled_dose_ids)
            for dose in current_doses:
                uow.events.save_inspection(
                    InspectionEvent(
                        inspection_event_id=uow.events.next_inspection_event_id(),
                        container_id=container_id,
                        base_position=BasePosition.A,
                        outcome=outcome,
                        occurred_at=now,
                        scheduled_dose_id=dose.scheduled_dose_id,
                        evidence_reference=verification.evidence_reference,
                        advisory_outcome=_inspection_outcome(verification.decision),
                        authorization_source=authorization_source,
                        actor=(
                            authorization_actor if authorization_actor is not None else SYSTEM_ACTOR
                        ),
                    )
                )
            if effective_decision is not VerificationDecision.MATCH:
                self._set_group_state(uow, current_doses, ScheduledDoseState.BLOCKED)
                current_container = uow.containers.get(container_id)
                if current_container is not None:
                    uow.containers.save(
                        Container(
                            current_container.c_id,
                            lifecycle=ContainerLifecycle.ERROR,
                            active=current_container.active,
                            content_validity=ContainerContentValidity.MISMATCHED,
                            storage_outcome=current_container.storage_outcome,
                            storage_reason="BASE_POSITION_A_INSPECTION_FAILED",
                        )
                    )
                uow.events.save_alert(
                    Alert(
                        alert_id=uow.events.next_alert_id(),
                        alert_type="DISPENSE_INSPECTION_FAILED",
                        severity=AlertSeverity.ERROR,
                        message=(
                            f"Container {container_id} failed Base-Position-A verification: "
                            f"{effective_decision.value}. "
                            f"{verification.message or ''}"
                        ).strip(),
                        created_at=now,
                    )
                )
                uow.commit()
                if self._on_persistence_changed is not None:
                    self._on_persistence_changed()
                execute_secure_storage(
                    unit_of_work_factory=self._unit_of_work_factory,
                    device=self._device,
                    on_persistence_changed=self._on_persistence_changed,
                )
                return True
            self._set_group_state(uow, current_doses, ScheduledDoseState.VERIFIED)
            uow.commit()

        try:
            self._device.move_carrier_slot_to_base_position(
                placement.carrier_slot,
                BasePosition.L,
            )
            ejected = self._device.eject_carrier_slot_at_position_l(placement.carrier_slot)
        except DeviceOperationError:
            self._set_waiting(scheduled_dose_ids)
            return True

        with self._unit_of_work_factory() as uow:
            current_doses = self._existing_doses(uow, scheduled_dose_ids)
            current_container = uow.containers.get(container_id)
            if current_container is None:
                return False
            uow.carousel.save(ejected.pose)
            uow.placements.delete_for_container(container_id)
            uow.containers.save(
                Container(
                    current_container.c_id,
                    lifecycle=ContainerLifecycle.REMOVED,
                    active=current_container.active,
                    content_validity=current_container.content_validity,
                    storage_outcome=current_container.storage_outcome,
                    storage_reason=current_container.storage_reason,
                )
            )
            for dose in current_doses:
                uow.scheduled_doses.save(replace(dose, state=ScheduledDoseState.DISPENSED))
                uow.events.save_presentation(
                    PresentationEvent(
                        presentation_event_id=uow.events.next_presentation_event_id(),
                        scheduled_dose_id=dose.scheduled_dose_id,
                        container_id=container_id,
                        occurred_at=self._clock.now(),
                    )
                )
            uow.events.save_system_event(
                SystemEvent(
                    system_event_id=uow.events.next_system_event_id(),
                    event_type="CONTAINER_EJECTED",
                    occurred_at=self._clock.now(),
                    details={
                        "container_id": container_id,
                        "dose_ids": ",".join(str(item.scheduled_dose_id) for item in current_doses),
                        "position": placement.carrier_slot.code,
                    },
                )
            )
            uow.commit()

        if self._on_persistence_changed is not None:
            self._on_persistence_changed()
        return True

    @staticmethod
    def _schedules_for_doses(
        uow: UnitOfWork,
        doses: Sequence[ScheduledDose],
    ) -> tuple[Schedule, ...]:
        values: list[Schedule] = []
        for dose in doses:
            schedule = uow.schedules.get(dose.schedule_id)
            if schedule is not None:
                values.append(schedule)
        return tuple(values)

    @staticmethod
    def _combined_expected_contents(
        schedules: Sequence[Schedule],
    ) -> tuple[ContainerMedication, ...]:
        quantities: dict[int, int] = defaultdict(int)
        for schedule in schedules:
            quantities[schedule.medication_id] += schedule.quantity
        return tuple(
            ContainerMedication(
                container_id="C-1",  # comparison only; physical C-ID is replaced by caller
                medication_id=medication_id,
                quantity=quantity,
            )
            for medication_id, quantity in sorted(quantities.items())
        )

    def _select_eligible_container(
        self,
        uow: UnitOfWork,
        expected: Sequence[ContainerMedication],
    ) -> str | None:
        active_assignments = {
            assignment.container_id
            for assignment in uow.dose_assignments.list_all()
            if (dose := uow.scheduled_doses.get(assignment.scheduled_dose_id)) is not None
            and dose.state not in _TERMINAL_STATES
        }
        requirements = {item.medication_id: item.quantity for item in expected}
        for container in sorted(uow.containers.list_all(), key=lambda item: item.c_id):
            if (
                not container.active
                or container.lifecycle not in _ELIGIBLE_COMPARTMENT_STATES
                or container.content_validity is not ContainerContentValidity.MATCHED
            ):
                continue
            if container.c_id in active_assignments:
                continue
            if uow.placements.get_for_container(container.c_id) is None:
                continue
            contents = {
                item.medication_id: item.quantity
                for item in uow.container_medications.list_for_container(container.c_id)
            }
            if contents == requirements:
                return container.c_id
        return None

    @staticmethod
    def _existing_doses(uow: UnitOfWork, dose_ids: Sequence[int]) -> tuple[ScheduledDose, ...]:
        return tuple(
            dose for dose_id in dose_ids if (dose := uow.scheduled_doses.get(dose_id)) is not None
        )

    @staticmethod
    def _set_group_state(
        uow: UnitOfWork,
        doses: Sequence[ScheduledDose],
        state: ScheduledDoseState,
    ) -> None:
        for dose in doses:
            uow.scheduled_doses.save(replace(dose, state=state))

    def _block_group(self, uow: UnitOfWork, doses: Sequence[ScheduledDose], message: str) -> None:
        self._set_group_state(uow, doses, ScheduledDoseState.BLOCKED)
        uow.events.save_alert(
            Alert(
                alert_id=uow.events.next_alert_id(),
                alert_type="V4_DISPENSE_BLOCKED",
                severity=AlertSeverity.ERROR,
                message=message,
                created_at=self._clock.now(),
                impact="The scheduled medication event was not dispensed.",
                reason="PREPARATION_OR_SAFETY_GATE_BLOCKED",
                device_action="Dispensing stopped fail-closed.",
                user_action="Review preparation and device status, then resolve the event.",
                recovery_target=",".join(str(d.scheduled_dose_id) for d in doses),
            )
        )

    def _set_waiting(self, dose_ids: Sequence[int]) -> None:
        with self._unit_of_work_factory() as uow:
            doses = self._existing_doses(uow, dose_ids)
            self._set_group_state(uow, doses, ScheduledDoseState.WAITING_FOR_ACCESS)
            uow.commit()

    def _persist_pose_and_group_state(
        self,
        dose_ids: Sequence[int],
        pose: CarouselPose,
        state: ScheduledDoseState,
    ) -> None:
        with self._unit_of_work_factory() as uow:
            uow.carousel.save(pose)
            doses = self._existing_doses(uow, dose_ids)
            self._set_group_state(uow, doses, state)
            uow.commit()


def _inspection_outcome(decision: VerificationDecision) -> InspectionOutcome:
    if decision is VerificationDecision.MATCH:
        return InspectionOutcome.MATCH
    if decision is VerificationDecision.MISMATCH:
        return InspectionOutcome.MISMATCH
    if decision is VerificationDecision.AMBIGUOUS:
        return InspectionOutcome.AMBIGUOUS
    return InspectionOutcome.UNKNOWN
