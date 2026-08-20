"""Complete simulated due -> Station A -> verify -> Station L presentation workflow."""

from collections.abc import Callable
from dataclasses import replace
from datetime import datetime

from medicine_dispenser.application.service import UnitOfWorkFactory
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
    """Process due scheduled doses against simulated device and vision ports."""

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
        """Process due and waiting occurrences in due-time order."""

        now = self._clock.now()
        processed: list[int] = []

        with self._unit_of_work_factory() as uow:
            candidate_ids = tuple(
                dose.scheduled_dose_id
                for dose in uow.scheduled_doses.list_all()
                if dose.due_at <= now
                and dose.state
                in {
                    ScheduledDoseState.SCHEDULED,
                    ScheduledDoseState.PREPARING,
                    ScheduledDoseState.WAITING_FOR_ACCESS,
                }
            )

        for dose_id in candidate_ids:
            if self._process_one(dose_id):
                processed.append(dose_id)
        return tuple(processed)

    def _process_one(self, scheduled_dose_id: int) -> bool:
        now = self._clock.now()
        with self._unit_of_work_factory() as uow:
            dose = uow.scheduled_doses.get(scheduled_dose_id)
            if dose is None or dose.state in _TERMINAL_STATES:
                return False
            schedule = uow.schedules.get(dose.schedule_id)
            if schedule is None:
                return False

            presentation_blocker_exists = any(
                other.scheduled_dose_id != scheduled_dose_id
                and other.state
                in {
                    ScheduledDoseState.READY_FOR_PICKUP,
                    ScheduledDoseState.NOT_COLLECTED,
                    ScheduledDoseState.AMBIGUOUS_PICKUP,
                }
                for other in uow.scheduled_doses.list_all()
            )
            handoff = self._device.get_handoff_state()
            if presentation_blocker_exists or handoff in {
                StationLHandoffState.UNSAFE_PARTIAL,
                StationLHandoffState.UNKNOWN,
            }:
                uow.scheduled_doses.save(replace(dose, state=ScheduledDoseState.WAITING_FOR_ACCESS))
                uow.commit()
                return True

            assignment = uow.dose_assignments.get_for_dose(scheduled_dose_id)
            if assignment is None:
                compartment_id = self._select_eligible_compartment(
                    uow, schedule.medication_id, schedule.quantity
                )
                if compartment_id is None:
                    self._block_no_compartment(uow, dose, schedule.medication_id, now)
                    uow.commit()
                    return True
                assignment = DoseAssignment(
                    assignment_id=uow.dose_assignments.next_id(),
                    scheduled_dose_id=scheduled_dose_id,
                    compartment_id=compartment_id,
                )
                uow.dose_assignments.save(assignment)

            placement = uow.placements.get_for_compartment(assignment.compartment_id)
            if placement is None:
                self._block_no_compartment(uow, dose, schedule.medication_id, now)
                uow.commit()
                return True

            compartment = uow.compartments.get(assignment.compartment_id)
            if compartment is None:
                self._block_no_compartment(uow, dose, schedule.medication_id, now)
                uow.commit()
                return True

            uow.scheduled_doses.save(replace(dose, state=ScheduledDoseState.PREPARING))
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
            self._set_waiting(scheduled_dose_id)
            return True

        try:
            moved_a = self._device.move_position_to_station(placement.carrier_position, Station.A)
        except DeviceOperationError:
            self._set_waiting(scheduled_dose_id)
            return True
        self._persist_pose_and_state(
            scheduled_dose_id,
            moved_a.pose,
            ScheduledDoseState.INSPECTING,
        )

        expected = (
            CompartmentMedication(
                compartment_id=assignment.compartment_id,
                medication_id=schedule.medication_id,
                quantity=schedule.quantity,
            ),
        )
        self._device.light_on()
        verification = self._vision.verify_medication(
            expected_contents=expected,
            station=Station.A,
        )
        self._device.light_off()

        outcome = (
            InspectionOutcome.MATCH
            if verification.decision is VerificationDecision.MATCH
            else InspectionOutcome.MISMATCH
        )
        with self._unit_of_work_factory() as uow:
            current = uow.scheduled_doses.get(scheduled_dose_id)
            if current is None:
                return False
            uow.events.save_inspection(
                InspectionEvent(
                    inspection_event_id=uow.events.next_inspection_event_id(),
                    compartment_id=assignment.compartment_id,
                    station=Station.A,
                    outcome=outcome,
                    occurred_at=now,
                    scheduled_dose_id=scheduled_dose_id,
                    evidence_reference=verification.evidence_reference,
                )
            )
            if verification.decision is not VerificationDecision.MATCH:
                uow.scheduled_doses.save(replace(current, state=ScheduledDoseState.BLOCKED))
                compartment = uow.compartments.get(assignment.compartment_id)
                if compartment is not None:
                    uow.compartments.save(
                        RemovableCompartment(
                            compartment.c_id,
                            lifecycle=CompartmentLifecycle.ERROR,
                            active=compartment.active,
                        )
                    )
                uow.events.save_alert(
                    Alert(
                        alert_id=uow.events.next_alert_id(),
                        alert_type="DOSE_INSPECTION_FAILED",
                        severity=AlertSeverity.ERROR,
                        message=(
                            f"Scheduled dose {scheduled_dose_id} failed medication "
                            "verification at Station A."
                        ),
                        created_at=now,
                    )
                )
                uow.commit()
                if self._on_persistence_changed is not None:
                    self._on_persistence_changed()
                return True

            uow.scheduled_doses.save(replace(current, state=ScheduledDoseState.VERIFIED))
            uow.commit()

        try:
            moved_l = self._device.move_position_to_station(placement.carrier_position, Station.L)
        except DeviceOperationError:
            self._set_waiting(scheduled_dose_id)
            return True

        with self._unit_of_work_factory() as uow:
            current = uow.scheduled_doses.get(scheduled_dose_id)
            compartment = uow.compartments.get(assignment.compartment_id)
            if current is None or compartment is None:
                return False
            uow.carousel.save(moved_l.pose)
            uow.scheduled_doses.save(replace(current, state=ScheduledDoseState.READY_FOR_PICKUP))
            uow.compartments.save(
                RemovableCompartment(
                    compartment.c_id,
                    lifecycle=CompartmentLifecycle.PRESENTED,
                    active=compartment.active,
                )
            )
            uow.events.save_presentation(
                PresentationEvent(
                    presentation_event_id=uow.events.next_presentation_event_id(),
                    scheduled_dose_id=scheduled_dose_id,
                    compartment_id=assignment.compartment_id,
                    occurred_at=self._clock.now(),
                )
            )
            uow.events.save_system_event(
                SystemEvent(
                    system_event_id=uow.events.next_system_event_id(),
                    event_type="DOSE_READY_FOR_PICKUP",
                    occurred_at=self._clock.now(),
                    details={
                        "scheduled_dose_id": str(scheduled_dose_id),
                        "compartment_id": assignment.compartment_id,
                    },
                )
            )
            uow.commit()

        if self._on_persistence_changed is not None:
            self._on_persistence_changed()
        return True

    def _select_eligible_compartment(
        self,
        uow: UnitOfWork,
        medication_id: int,
        quantity: int,
    ) -> str | None:
        active_assignments = {
            assignment.compartment_id
            for assignment in uow.dose_assignments.list_all()
            if (dose := uow.scheduled_doses.get(assignment.scheduled_dose_id)) is not None
            and dose.state not in _TERMINAL_STATES
        }
        for compartment in sorted(uow.compartments.list_all(), key=lambda item: item.c_id):
            if not compartment.active or compartment.lifecycle not in _ELIGIBLE_COMPARTMENT_STATES:
                continue
            if compartment.c_id in active_assignments:
                continue
            if uow.placements.get_for_compartment(compartment.c_id) is None:
                continue
            contents = uow.compartment_medications.list_for_compartment(compartment.c_id)
            if any(
                item.medication_id == medication_id and item.quantity >= quantity
                for item in contents
            ):
                return compartment.c_id
        return None

    def _block_no_compartment(
        self,
        uow: UnitOfWork,
        dose: ScheduledDose,
        medication_id: int,
        now: datetime,
    ) -> None:
        uow.scheduled_doses.save(replace(dose, state=ScheduledDoseState.BLOCKED))
        uow.events.save_alert(
            Alert(
                alert_id=uow.events.next_alert_id(),
                alert_type="NO_ELIGIBLE_COMPARTMENT",
                severity=AlertSeverity.ERROR,
                message=(
                    f"No eligible compartment is available for medication {medication_id} "
                    f"for scheduled dose {dose.scheduled_dose_id}."
                ),
                created_at=now,
            )
        )

    def _set_waiting(self, scheduled_dose_id: int) -> None:
        with self._unit_of_work_factory() as uow:
            dose = uow.scheduled_doses.get(scheduled_dose_id)
            if dose is not None:
                uow.scheduled_doses.save(replace(dose, state=ScheduledDoseState.WAITING_FOR_ACCESS))
                uow.commit()

    def _persist_pose_and_state(
        self,
        scheduled_dose_id: int,
        pose: CarouselPose,
        state: ScheduledDoseState,
    ) -> None:
        with self._unit_of_work_factory() as uow:
            dose = uow.scheduled_doses.get(scheduled_dose_id)
            if dose is None:
                return
            uow.carousel.save(pose)
            uow.scheduled_doses.save(replace(dose, state=state))
            uow.commit()
        if self._on_persistence_changed is not None:
            self._on_persistence_changed()
