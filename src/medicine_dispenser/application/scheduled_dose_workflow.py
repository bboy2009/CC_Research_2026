"""PrototypeDesignV4 grouped due -> check at Slot A -> eject at Slot L workflow."""

from collections import defaultdict
from collections.abc import Callable, Sequence
from dataclasses import replace
from datetime import datetime

from medicine_dispenser.application.service import UnitOfWorkFactory
from medicine_dispenser.application.storage_planner import execute_secure_storage
from medicine_dispenser.domain.enums import (
    AlertSeverity,
    CompartmentLifecycle,
    InspectionOutcome,
    ScheduledDoseState,
    Station,
    StationLHandoffState,
)
from medicine_dispenser.domain.models import (
    Alert,
    CarouselPose,
    CompartmentMedication,
    DoseAssignment,
    InspectionEvent,
    PresentationEvent,
    RemovableCompartment,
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
    CompartmentLifecycle.LOADED,
    CompartmentLifecycle.VERIFIED,
    CompartmentLifecycle.DUE,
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
        on_persistence_changed: Callable[[], None] | None = None,
    ) -> None:
        self._unit_of_work_factory = unit_of_work_factory
        self._device = device
        self._vision = vision
        self._clock = clock
        self._on_persistence_changed = on_persistence_changed

    def process_due(self) -> tuple[int, ...]:
        """Process due occurrences grouped by patient and exact UTC due instant."""

        now = self._clock.now()
        groups: dict[tuple[int, datetime], list[int]] = defaultdict(list)
        with self._unit_of_work_factory() as uow:
            for dose in uow.scheduled_doses.list_all():
                if dose.due_at > now or dose.state not in {
                    ScheduledDoseState.SCHEDULED,
                    ScheduledDoseState.PREPARING,
                    ScheduledDoseState.WAITING_FOR_ACCESS,
                }:
                    continue
                schedule = uow.schedules.get(dose.schedule_id)
                if schedule is not None:
                    groups[(schedule.patient_id, dose.due_at)].append(dose.scheduled_dose_id)

        processed: list[int] = []
        for _, dose_ids in sorted(groups.items(), key=lambda item: item[0][1]):
            if self._process_group(tuple(sorted(dose_ids))):
                processed.extend(dose_ids)
        return tuple(processed)

    def _process_group(self, scheduled_dose_ids: tuple[int, ...]) -> bool:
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

            # V4 permits the carrier to continue after a prior terminal timeout/failure,
            # but an unresolved ejected compartment is still one active handoff cycle.
            unresolved_presentation = any(
                other.scheduled_dose_id not in scheduled_dose_ids
                and other.state
                in {ScheduledDoseState.DISPENSED, ScheduledDoseState.READY_FOR_PICKUP}
                for other in uow.scheduled_doses.list_all()
            )
            handoff = self._device.get_handoff_state()
            if unresolved_presentation or handoff in {
                StationLHandoffState.UNSAFE_PARTIAL,
                StationLHandoffState.UNKNOWN,
            }:
                self._set_group_state(uow, doses, ScheduledDoseState.WAITING_FOR_ACCESS)
                uow.commit()
                return True

            expected = self._combined_expected_contents(schedules)
            assignments = tuple(
                assignment
                for dose in doses
                if (assignment := uow.dose_assignments.get_for_dose(dose.scheduled_dose_id))
                is not None
            )
            assigned_ids = {item.compartment_id for item in assignments}
            if len(assigned_ids) > 1:
                self._block_group(
                    uow,
                    doses,
                    "Grouped dose has conflicting compartment assignments.",
                )
                uow.commit()
                return True

            compartment_id = next(iter(assigned_ids), None)
            if compartment_id is None:
                compartment_id = self._select_eligible_compartment(uow, expected)
                if compartment_id is None:
                    self._block_group(
                        uow,
                        doses,
                        "No eligible compartment satisfies combined contents.",
                    )
                    uow.commit()
                    return True
                for dose in doses:
                    uow.dose_assignments.save(
                        DoseAssignment(
                            assignment_id=uow.dose_assignments.next_id(),
                            scheduled_dose_id=dose.scheduled_dose_id,
                            compartment_id=compartment_id,
                        )
                    )

            placement = uow.placements.get_for_compartment(compartment_id)
            compartment = uow.compartments.get(compartment_id)
            if placement is None or compartment is None:
                self._block_group(uow, doses, "Assigned compartment is not physically installed.")
                uow.commit()
                return True

            self._set_group_state(uow, doses, ScheduledDoseState.PREPARING)
            uow.compartments.save(
                RemovableCompartment(
                    compartment.c_id,
                    lifecycle=CompartmentLifecycle.DUE,
                    active=compartment.active,
                )
            )
            uow.commit()

        status = self._device.get_status()
        if not status.homed or status.state not in {DeviceState.READY, DeviceState.ACCESS_WAIT}:
            self._set_waiting(scheduled_dose_ids)
            return True

        try:
            moved_a = self._device.move_position_to_station(placement.carrier_position, Station.A)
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
                station=Station.A,
            )
        finally:
            self._device.light_off()
        outcome = _inspection_outcome(verification.decision)

        with self._unit_of_work_factory() as uow:
            current_doses = self._existing_doses(uow, scheduled_dose_ids)
            for dose in current_doses:
                uow.events.save_inspection(
                    InspectionEvent(
                        inspection_event_id=uow.events.next_inspection_event_id(),
                        compartment_id=compartment_id,
                        station=Station.A,
                        outcome=outcome,
                        occurred_at=now,
                        scheduled_dose_id=dose.scheduled_dose_id,
                        evidence_reference=verification.evidence_reference,
                    )
                )
            if verification.decision is not VerificationDecision.MATCH:
                self._set_group_state(uow, current_doses, ScheduledDoseState.BLOCKED)
                current_compartment = uow.compartments.get(compartment_id)
                if current_compartment is not None:
                    uow.compartments.save(
                        RemovableCompartment(
                            current_compartment.c_id,
                            lifecycle=CompartmentLifecycle.ERROR,
                            active=current_compartment.active,
                        )
                    )
                uow.events.save_alert(
                    Alert(
                        alert_id=uow.events.next_alert_id(),
                        alert_type="DISPENSE_INSPECTION_FAILED",
                        severity=AlertSeverity.ERROR,
                        message=(
                            f"Compartment {compartment_id} failed V4 Slot-A verification: "
                            f"{verification.decision.value}. "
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
            self._device.move_position_to_station(
                placement.carrier_position,
                Station.L,
            )
            ejected = self._device.eject_position_at_l(placement.carrier_position)
        except DeviceOperationError:
            self._set_waiting(scheduled_dose_ids)
            return True

        with self._unit_of_work_factory() as uow:
            current_doses = self._existing_doses(uow, scheduled_dose_ids)
            current_compartment = uow.compartments.get(compartment_id)
            if current_compartment is None:
                return False
            uow.carousel.save(ejected.pose)
            uow.placements.delete_for_compartment(compartment_id)
            uow.compartments.save(
                RemovableCompartment(
                    current_compartment.c_id,
                    lifecycle=CompartmentLifecycle.REMOVED,
                    active=current_compartment.active,
                )
            )
            for dose in current_doses:
                uow.scheduled_doses.save(replace(dose, state=ScheduledDoseState.DISPENSED))
                uow.events.save_presentation(
                    PresentationEvent(
                        presentation_event_id=uow.events.next_presentation_event_id(),
                        scheduled_dose_id=dose.scheduled_dose_id,
                        compartment_id=compartment_id,
                        occurred_at=self._clock.now(),
                    )
                )
            uow.events.save_system_event(
                SystemEvent(
                    system_event_id=uow.events.next_system_event_id(),
                    event_type="V4_COMPARTMENT_EJECTED",
                    occurred_at=self._clock.now(),
                    details={
                        "compartment_id": compartment_id,
                        "dose_ids": ",".join(str(item.scheduled_dose_id) for item in current_doses),
                        "position": placement.carrier_position.code,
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
    ) -> tuple[CompartmentMedication, ...]:
        quantities: dict[int, int] = defaultdict(int)
        for schedule in schedules:
            quantities[schedule.medication_id] += schedule.quantity
        return tuple(
            CompartmentMedication(
                compartment_id="C-1",  # comparison only; physical C-ID is replaced by caller
                medication_id=medication_id,
                quantity=quantity,
            )
            for medication_id, quantity in sorted(quantities.items())
        )

    def _select_eligible_compartment(
        self,
        uow: UnitOfWork,
        expected: Sequence[CompartmentMedication],
    ) -> str | None:
        active_assignments = {
            assignment.compartment_id
            for assignment in uow.dose_assignments.list_all()
            if (dose := uow.scheduled_doses.get(assignment.scheduled_dose_id)) is not None
            and dose.state not in _TERMINAL_STATES
        }
        requirements = {item.medication_id: item.quantity for item in expected}
        for compartment in sorted(uow.compartments.list_all(), key=lambda item: item.c_id):
            if not compartment.active or compartment.lifecycle not in _ELIGIBLE_COMPARTMENT_STATES:
                continue
            if compartment.c_id in active_assignments:
                continue
            if uow.placements.get_for_compartment(compartment.c_id) is None:
                continue
            contents = {
                item.medication_id: item.quantity
                for item in uow.compartment_medications.list_for_compartment(compartment.c_id)
            }
            if all(
                contents.get(medication_id, 0) >= quantity
                for medication_id, quantity in requirements.items()
            ):
                return compartment.c_id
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
