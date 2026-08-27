"""Application service for the initial Medicine Dispenser API."""

from collections.abc import Callable
from datetime import date, time

from medicine_dispenser.application.errors import (
    ApplicationConflictError,
    ApplicationNotFoundError,
    ApplicationValidationError,
)
from medicine_dispenser.application.read_models import (
    AlertList,
    AlertView,
    CarouselSlotView,
    CarouselView,
    ContainerMedicationView,
    ContainerView,
    DeviceView,
    DispenseGroupingDecisionView,
    HealthView,
    MedicationView,
    NextDoseView,
    PatientView,
    PrescriptionView,
    ScheduledDoseView,
    ScheduleView,
)
from medicine_dispenser.domain.enums import DispenseGroupingMode, ScheduledDoseState
from medicine_dispenser.domain.errors import DomainValidationError
from medicine_dispenser.domain.models import (
    ALL_CARRIER_SLOTS,
    CARRIER_SLOT_COUNT,
    MAX_OPERATIONAL_CONTAINERS,
    CarouselPose,
    CarrierSlot,
    DispenseGroupingDecision,
    DoseAssignment,
    Medication,
    Patient,
    Prescription,
    Schedule,
)
from medicine_dispenser.ports import UnitOfWork

type UnitOfWorkFactory = Callable[[], UnitOfWork]

_TERMINAL_DOSE_STATES = frozenset(
    {
        ScheduledDoseState.COLLECTED,
        ScheduledDoseState.NOT_COLLECTED,
        ScheduledDoseState.AMBIGUOUS_PICKUP,
        ScheduledDoseState.FAILED,
    }
)


def _patient_view(patient: Patient) -> PatientView:
    return PatientView(
        patient_id=patient.patient_id,
        display_name=patient.display_name,
        timezone=patient.timezone,
        active=patient.active,
    )


def _medication_view(medication: Medication) -> MedicationView:
    return MedicationView(
        medication_id=medication.medication_id,
        name=medication.name,
        strength=medication.strength,
        description=medication.description,
        active=medication.active,
        form=medication.form,
        manufacturer=medication.manufacturer,
        strength_value=medication.strength_value,
        strength_unit=medication.strength_unit,
    )


def _schedule_view(schedule: Schedule, prescription: Prescription | None = None) -> ScheduleView:
    return ScheduleView(
        schedule_id=schedule.schedule_id,
        patient_id=schedule.patient_id,
        medication_id=schedule.medication_id,
        quantity=schedule.quantity,
        time_of_day=schedule.time_of_day,
        recurrence_rule=schedule.recurrence_rule,
        start_date=schedule.start_date,
        timezone=schedule.timezone,
        end_date=schedule.end_date,
        active=schedule.active,
        prescription_id=schedule.prescription_id,
        frequency=None if prescription is None else prescription.frequency,
        meal_relationship=None if prescription is None else prescription.meal_relationship,
        instructions=None if prescription is None else prescription.instructions,
        duration_type=None if prescription is None else prescription.duration_type,
        course_quantity=None if prescription is None else prescription.course_quantity,
    )


class MedicineDispenserService:
    """Coordinate initial M1 commands and queries through repository ports."""

    def __init__(self, unit_of_work_factory: UnitOfWorkFactory) -> None:
        self._unit_of_work_factory = unit_of_work_factory

    def health(self) -> HealthView:
        """Verify the persistence boundary can be opened successfully."""

        with self._unit_of_work_factory():
            return HealthView(status="ok")

    def device(self) -> DeviceView:
        """Return the current persisted M1 device-state summary."""

        carousel = self.carousel()
        return DeviceView(
            installed_containers=carousel.installed_count,
            carrier_slots=CARRIER_SLOT_COUNT,
            maximum_operational_containers=MAX_OPERATIONAL_CONTAINERS,
            slot_at_position_l=carousel.slot_at_position_l,
            slot_at_position_a=carousel.slot_at_position_a,
        )

    def carousel(self) -> CarouselView:
        """Return all 12 carrier positions, including empty positions."""

        with self._unit_of_work_factory() as uow:
            pose = uow.carousel.get() or CarouselPose(CarrierSlot(1))
            placements = uow.placements.list_all()

        containers_by_slot = {
            placement.carrier_slot.index: placement.container_id for placement in placements
        }
        slots = tuple(
            CarouselSlotView(
                slot=carrier_slot.index,
                slot_code=carrier_slot.code,
                base_position=pose.base_position_for_slot(carrier_slot).value,
                container_id=containers_by_slot.get(carrier_slot.index),
            )
            for carrier_slot in ALL_CARRIER_SLOTS
        )
        return CarouselView(
            slot_at_position_l=pose.slot_at_position_l.index,
            slot_at_position_a=pose.slot_at_position_a.index,
            installed_count=len(placements),
            maximum_operational_containers=MAX_OPERATIONAL_CONTAINERS,
            installable_headroom=max(0, MAX_OPERATIONAL_CONTAINERS - len(placements)),
            slots=slots,
        )

    def list_containers(self) -> tuple[ContainerView, ...]:
        """Return registered Containers and current placement/content state."""

        with self._unit_of_work_factory() as uow:
            containers = uow.containers.list_all()
            placement_objects = {
                placement.container_id: placement for placement in uow.placements.list_all()
            }
            assigned_ids = {
                assignment.container_id for assignment in uow.dose_assignments.list_all()
            }
            views: list[ContainerView] = []
            for container in containers:
                placement = placement_objects.get(container.container_id)
                views.append(
                    ContainerView(
                        container_id=container.container_id,
                        lifecycle=container.lifecycle.value,
                        active=container.active,
                        carrier_slot=(None if placement is None else placement.carrier_slot.index),
                        contents=tuple(
                            ContainerMedicationView(
                                medication_id=content.medication_id,
                                quantity=content.quantity,
                            )
                            for content in uow.container_medications.list_for_container(
                                container.container_id
                            )
                        ),
                        content_validity=container.content_validity.value,
                        assignment_state=(
                            "ASSIGNED" if container.container_id in assigned_ids else "UNASSIGNED"
                        ),
                        placement_trust=(
                            "UNTRUSTED" if placement is None else placement.trust.value
                        ),
                        storage_outcome=(
                            None
                            if container.storage_outcome is None
                            else container.storage_outcome.value
                        ),
                        storage_reason=container.storage_reason,
                        recovery_needed=(
                            placement is not None
                            and (
                                container.content_validity.value == "MISMATCHED"
                                or (
                                    container.storage_outcome is not None
                                    and container.storage_outcome.value == "ACCEPTED_UNASSIGNED"
                                )
                            )
                        ),
                        recovery_reason=(
                            container.storage_reason
                            if container.storage_reason is not None
                            else (
                                "CONTENT_MISMATCH"
                                if container.content_validity.value == "MISMATCHED"
                                else None
                            )
                        ),
                    )
                )
            return tuple(views)

    def get_container(self, container_id: str) -> ContainerView:
        """Return one Container, including placement and expected contents."""

        try:
            with self._unit_of_work_factory() as uow:
                container = uow.containers.get(container_id)
                if container is None:
                    raise ApplicationNotFoundError(f"Container {container_id!r} was not found.")
                placement = uow.placements.get_for_container(container.container_id)
                contents = uow.container_medications.list_for_container(container.container_id)
        except DomainValidationError as error:
            raise ApplicationValidationError(str(error)) from error

        return ContainerView(
            container_id=container.container_id,
            lifecycle=container.lifecycle.value,
            active=container.active,
            carrier_slot=None if placement is None else placement.carrier_slot.index,
            contents=tuple(
                ContainerMedicationView(
                    medication_id=content.medication_id,
                    quantity=content.quantity,
                )
                for content in contents
            ),
            content_validity=container.content_validity.value,
            assignment_state=(
                "ASSIGNED"
                if any(
                    assignment.container_id == container.container_id
                    for assignment in self._assignments_for_container(container.container_id)
                )
                else "UNASSIGNED"
            ),
            placement_trust="UNTRUSTED" if placement is None else placement.trust.value,
            storage_outcome=(
                None if container.storage_outcome is None else container.storage_outcome.value
            ),
            storage_reason=container.storage_reason,
            recovery_needed=(
                placement is not None
                and (
                    container.content_validity.value == "MISMATCHED"
                    or (
                        container.storage_outcome is not None
                        and container.storage_outcome.value == "ACCEPTED_UNASSIGNED"
                    )
                )
            ),
            recovery_reason=(
                container.storage_reason
                if container.storage_reason is not None
                else (
                    "CONTENT_MISMATCH" if container.content_validity.value == "MISMATCHED" else None
                )
            ),
        )

    def _assignments_for_container(self, container_id: str) -> tuple[DoseAssignment, ...]:
        with self._unit_of_work_factory() as uow:
            return tuple(
                assignment
                for assignment in uow.dose_assignments.list_all()
                if assignment.container_id == container_id
            )

    # Historical API/service aliases; production routes use /containers.
    def list_compartments(self) -> tuple[ContainerView, ...]:
        return self.list_containers()

    def get_compartment(self, container_id: str) -> ContainerView:
        return self.get_container(container_id)

    def list_patients(self) -> tuple[PatientView, ...]:
        """Return all registered patients."""

        with self._unit_of_work_factory() as uow:
            return tuple(_patient_view(patient) for patient in uow.patients.list_all())

    def create_patient(
        self,
        *,
        patient_id: int,
        display_name: str,
        timezone: str,
        active: bool,
    ) -> PatientView:
        """Create one patient without silently replacing an existing identifier."""

        try:
            patient = Patient(
                patient_id=patient_id,
                display_name=display_name,
                timezone=timezone,
                active=active,
            )
        except DomainValidationError as error:
            raise ApplicationValidationError(str(error)) from error

        with self._unit_of_work_factory() as uow:
            if uow.patients.get(patient.patient_id) is not None:
                raise ApplicationConflictError(f"Patient {patient.patient_id} already exists.")
            uow.patients.save(patient)
            uow.commit()
        return _patient_view(patient)

    def list_medications(self) -> tuple[MedicationView, ...]:
        """Return all medication catalog entries."""

        with self._unit_of_work_factory() as uow:
            return tuple(_medication_view(medication) for medication in uow.medications.list_all())

    def create_medication(
        self,
        *,
        medication_id: int,
        name: str,
        strength: str | None,
        description: str | None,
        active: bool,
        form: str | None = None,
        manufacturer: str | None = None,
        strength_value: int | None = None,
        strength_unit: str | None = None,
    ) -> MedicationView:
        """Create one medication without silently replacing an existing identifier."""

        try:
            medication = Medication(
                medication_id=medication_id,
                name=name,
                strength=strength,
                description=description,
                active=active,
                form=form,
                manufacturer=manufacturer,
                strength_value=strength_value,
                strength_unit=strength_unit,
            )
        except DomainValidationError as error:
            raise ApplicationValidationError(str(error)) from error

        with self._unit_of_work_factory() as uow:
            if uow.medications.get(medication.medication_id) is not None:
                raise ApplicationConflictError(
                    f"Medication {medication.medication_id} already exists."
                )
            uow.medications.save(medication)
            uow.commit()
        return _medication_view(medication)

    def list_schedules(self) -> tuple[ScheduleView, ...]:
        """Return all persisted medication schedules."""

        with self._unit_of_work_factory() as uow:
            return tuple(
                _schedule_view(
                    schedule,
                    None
                    if schedule.prescription_id is None
                    else uow.prescriptions.get(schedule.prescription_id),
                )
                for schedule in uow.schedules.list_all()
            )

    def create_schedule(
        self,
        *,
        schedule_id: int,
        patient_id: int,
        medication_id: int,
        quantity: int,
        time_of_day: time,
        recurrence_rule: str,
        start_date: date,
        timezone: str,
        end_date: date | None,
        active: bool,
        prescription_id: int | None = None,
    ) -> ScheduleView:
        """Create a schedule after validating referenced patient and medication."""

        try:
            schedule = Schedule(
                schedule_id=schedule_id,
                patient_id=patient_id,
                medication_id=medication_id,
                quantity=quantity,
                time_of_day=time_of_day,
                recurrence_rule=recurrence_rule,
                start_date=start_date,
                timezone=timezone,
                end_date=end_date,
                prescription_id=prescription_id,
                active=active,
            )
        except DomainValidationError as error:
            raise ApplicationValidationError(str(error)) from error

        with self._unit_of_work_factory() as uow:
            if uow.schedules.get(schedule.schedule_id) is not None:
                raise ApplicationConflictError(f"Schedule {schedule.schedule_id} already exists.")
            if uow.patients.get(schedule.patient_id) is None:
                raise ApplicationNotFoundError(f"Patient {schedule.patient_id} was not found.")
            if (
                schedule.prescription_id is not None
                and uow.prescriptions.get(schedule.prescription_id) is None
            ):
                raise ApplicationNotFoundError(
                    f"Prescription {schedule.prescription_id} was not found."
                )
            if uow.medications.get(schedule.medication_id) is None:
                raise ApplicationNotFoundError(
                    f"Medication {schedule.medication_id} was not found."
                )
            uow.schedules.save(schedule)
            uow.commit()
        return _schedule_view(schedule)

    def list_prescriptions(self) -> tuple[PrescriptionView, ...]:
        with self._unit_of_work_factory() as uow:
            return tuple(
                PrescriptionView(
                    prescription_id=item.prescription_id,
                    patient_id=item.patient_id,
                    medication_id=item.medication_id,
                    dose_quantity=item.dose_quantity,
                    frequency=item.frequency,
                    instructions=item.instructions,
                    start_date=item.start_date,
                    timezone=item.timezone,
                    end_date=item.end_date,
                    safety_policy=item.safety_policy,
                    active=item.active,
                    meal_relationship=item.meal_relationship,
                    duration_type=item.duration_type,
                    course_quantity=item.course_quantity,
                )
                for item in uow.prescriptions.list_all()
            )

    def create_prescription(
        self,
        *,
        patient_id: int,
        medication_id: int,
        dose_quantity: int,
        frequency: str,
        instructions: str | None,
        start_date: date,
        timezone: str,
        end_date: date | None,
        safety_policy: str | None,
        active: bool = True,
    ) -> PrescriptionView:
        with self._unit_of_work_factory() as uow:
            if uow.patients.get(patient_id) is None:
                raise ApplicationNotFoundError(f"Patient {patient_id} was not found.")
            if uow.medications.get(medication_id) is None:
                raise ApplicationNotFoundError(f"Medication {medication_id} was not found.")
            prescription = Prescription(
                prescription_id=uow.prescriptions.next_id(),
                patient_id=patient_id,
                medication_id=medication_id,
                dose_quantity=dose_quantity,
                frequency=frequency,
                instructions=instructions,
                start_date=start_date,
                timezone=timezone,
                end_date=end_date,
                safety_policy=safety_policy,
                active=active,
                duration_type="LIMITED" if end_date is not None else "LIFETIME",
                course_quantity=dose_quantity if end_date is not None else None,
            )
            uow.prescriptions.save(prescription)
            uow.commit()
        return PrescriptionView(
            prescription_id=prescription.prescription_id,
            patient_id=prescription.patient_id,
            medication_id=prescription.medication_id,
            dose_quantity=prescription.dose_quantity,
            frequency=prescription.frequency,
            instructions=prescription.instructions,
            start_date=prescription.start_date,
            timezone=prescription.timezone,
            end_date=prescription.end_date,
            safety_policy=prescription.safety_policy,
            active=prescription.active,
            meal_relationship=prescription.meal_relationship,
            duration_type=prescription.duration_type,
            course_quantity=prescription.course_quantity,
        )

    def list_grouping_decisions(self) -> tuple[DispenseGroupingDecisionView, ...]:
        with self._unit_of_work_factory() as uow:
            return tuple(
                DispenseGroupingDecisionView(
                    grouping_decision_id=item.grouping_decision_id,
                    patient_id=item.patient_id,
                    schedule_ids=item.schedule_ids,
                    grouping_key=item.grouping_key,
                    mode=item.mode.value,
                    effective_from=item.effective_from,
                    active=item.active,
                )
                for item in uow.grouping_decisions.list_all()
            )

    def create_grouping_decision(
        self,
        *,
        grouping_decision_id: int,
        patient_id: int,
        schedule_ids: tuple[int, ...],
        grouping_key: str,
        mode: str,
        effective_from: date,
        active: bool = True,
    ) -> DispenseGroupingDecisionView:
        try:
            decision = DispenseGroupingDecision(
                grouping_decision_id=grouping_decision_id,
                patient_id=patient_id,
                schedule_ids=schedule_ids,
                grouping_key=grouping_key,
                mode=DispenseGroupingMode(mode.upper()),
                effective_from=effective_from,
                active=active,
            )
        except (DomainValidationError, ValueError) as error:
            raise ApplicationValidationError(str(error)) from error

        with self._unit_of_work_factory() as uow:
            if uow.grouping_decisions.get(grouping_decision_id) is not None:
                raise ApplicationConflictError(
                    f"Grouping decision {grouping_decision_id} already exists."
                )
            if uow.patients.get(patient_id) is None:
                raise ApplicationNotFoundError(f"Patient {patient_id} was not found.")
            for schedule_id in decision.schedule_ids:
                schedule = uow.schedules.get(schedule_id)
                if schedule is None:
                    raise ApplicationNotFoundError(f"Schedule {schedule_id} was not found.")
                if schedule.patient_id != patient_id:
                    raise ApplicationValidationError(
                        f"Schedule {schedule_id} does not belong to patient {patient_id}."
                    )
            if decision.active:
                overlapping = tuple(
                    existing
                    for existing in uow.grouping_decisions.list_all()
                    if existing.active
                    and set(existing.schedule_ids).intersection(decision.schedule_ids)
                )
                if overlapping:
                    ids = ", ".join(str(existing.grouping_decision_id) for existing in overlapping)
                    raise ApplicationConflictError(
                        "An active grouping decision already covers one or more "
                        f"selected schedules: {ids}. Deactivate it before creating "
                        "a replacement."
                    )
            uow.grouping_decisions.save(decision)
            uow.commit()

        return DispenseGroupingDecisionView(
            grouping_decision_id=decision.grouping_decision_id,
            patient_id=decision.patient_id,
            schedule_ids=decision.schedule_ids,
            grouping_key=decision.grouping_key,
            mode=decision.mode.value,
            effective_from=decision.effective_from,
            active=decision.active,
        )

    def next_dose(self) -> NextDoseView | None:
        """Return the earliest non-terminal ScheduledDose occurrence."""

        with self._unit_of_work_factory() as uow:
            doses = uow.scheduled_doses.list_all()
            dose = next(
                (item for item in doses if item.state not in _TERMINAL_DOSE_STATES),
                None,
            )
            if dose is None:
                return None

            schedule = uow.schedules.get(dose.schedule_id)
            if schedule is None:
                raise ApplicationNotFoundError(
                    f"Schedule {dose.schedule_id} referenced by dose was not found."
                )
            medication = uow.medications.get(schedule.medication_id)
            if medication is None:
                raise ApplicationNotFoundError(
                    f"Medication {schedule.medication_id} referenced by schedule was not found."
                )
            assignment = uow.dose_assignments.get_for_dose(dose.scheduled_dose_id)

        return NextDoseView(
            dose=ScheduledDoseView(
                scheduled_dose_id=dose.scheduled_dose_id,
                schedule_id=dose.schedule_id,
                due_at=dose.due_at,
                state=dose.state.value,
            ),
            schedule=_schedule_view(schedule),
            medication=_medication_view(medication),
            container_id=None if assignment is None else assignment.container_id,
        )

    def list_alerts(self) -> AlertList:
        """Return persisted product alerts."""

        with self._unit_of_work_factory() as uow:
            return tuple(
                AlertView(
                    alert_id=alert.alert_id,
                    alert_type=alert.alert_type,
                    severity=alert.severity.value,
                    message=alert.message,
                    created_at=alert.created_at,
                    state=alert.state.value,
                )
                for alert in uow.events.list_alerts()
            )
