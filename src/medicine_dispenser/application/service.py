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
    CarouselPositionView,
    CarouselView,
    CompartmentMedicationView,
    CompartmentView,
    DeviceView,
    HealthView,
    MedicationView,
    NextDoseView,
    PatientView,
    ScheduledDoseView,
    ScheduleView,
)
from medicine_dispenser.domain.enums import ScheduledDoseState
from medicine_dispenser.domain.errors import DomainValidationError
from medicine_dispenser.domain.models import (
    ALL_CARRIER_POSITIONS,
    CARRIER_POSITION_COUNT,
    MAX_OPERATIONAL_COMPARTMENTS,
    CarouselPose,
    CarrierPosition,
    Medication,
    Patient,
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
    )


def _schedule_view(schedule: Schedule) -> ScheduleView:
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
            installed_compartments=carousel.installed_count,
            carrier_positions=CARRIER_POSITION_COUNT,
            maximum_operational_compartments=MAX_OPERATIONAL_COMPARTMENTS,
            position_at_slot_l=carousel.position_at_slot_l,
            position_at_station_a=carousel.position_at_station_a,
        )

    def carousel(self) -> CarouselView:
        """Return all 12 carrier positions, including empty positions."""

        with self._unit_of_work_factory() as uow:
            pose = uow.carousel.get() or CarouselPose(CarrierPosition(1))
            placements = uow.placements.list_all()

        compartments_by_position = {
            placement.carrier_position.index: placement.compartment_id for placement in placements
        }
        positions = tuple(
            CarouselPositionView(
                position=position.index,
                position_code=position.code,
                station=pose.station_for_position(position).value,
                compartment_id=compartments_by_position.get(position.index),
            )
            for position in ALL_CARRIER_POSITIONS
        )
        return CarouselView(
            position_at_slot_l=pose.position_at_slot_l.index,
            position_at_station_a=pose.position_at_station_a.index,
            installed_count=len(placements),
            maximum_operational_compartments=MAX_OPERATIONAL_COMPARTMENTS,
            positions=positions,
        )

    def list_compartments(self) -> tuple[CompartmentView, ...]:
        """Return registered compartments and current physical placement/content."""

        with self._unit_of_work_factory() as uow:
            compartments = uow.compartments.list_all()
            placements = {
                placement.compartment_id: placement.carrier_position.index
                for placement in uow.placements.list_all()
            }
            return tuple(
                CompartmentView(
                    compartment_id=compartment.c_id,
                    lifecycle=compartment.lifecycle.value,
                    active=compartment.active,
                    carrier_position=placements.get(compartment.c_id),
                    contents=tuple(
                        CompartmentMedicationView(
                            medication_id=content.medication_id,
                            quantity=content.quantity,
                        )
                        for content in uow.compartment_medications.list_for_compartment(
                            compartment.c_id
                        )
                    ),
                )
                for compartment in compartments
            )

    def get_compartment(self, compartment_id: str) -> CompartmentView:
        """Return one compartment, including placement and expected contents."""

        try:
            with self._unit_of_work_factory() as uow:
                compartment = uow.compartments.get(compartment_id)
                if compartment is None:
                    raise ApplicationNotFoundError(f"Compartment {compartment_id!r} was not found.")
                placement = uow.placements.get_for_compartment(compartment.c_id)
                contents = uow.compartment_medications.list_for_compartment(compartment.c_id)
        except DomainValidationError as error:
            raise ApplicationValidationError(str(error)) from error

        return CompartmentView(
            compartment_id=compartment.c_id,
            lifecycle=compartment.lifecycle.value,
            active=compartment.active,
            carrier_position=None if placement is None else placement.carrier_position.index,
            contents=tuple(
                CompartmentMedicationView(
                    medication_id=content.medication_id,
                    quantity=content.quantity,
                )
                for content in contents
            ),
        )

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
    ) -> MedicationView:
        """Create one medication without silently replacing an existing identifier."""

        try:
            medication = Medication(
                medication_id=medication_id,
                name=name,
                strength=strength,
                description=description,
                active=active,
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
            return tuple(_schedule_view(schedule) for schedule in uow.schedules.list_all())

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
                active=active,
            )
        except DomainValidationError as error:
            raise ApplicationValidationError(str(error)) from error

        with self._unit_of_work_factory() as uow:
            if uow.schedules.get(schedule.schedule_id) is not None:
                raise ApplicationConflictError(f"Schedule {schedule.schedule_id} already exists.")
            if uow.patients.get(schedule.patient_id) is None:
                raise ApplicationNotFoundError(f"Patient {schedule.patient_id} was not found.")
            if uow.medications.get(schedule.medication_id) is None:
                raise ApplicationNotFoundError(
                    f"Medication {schedule.medication_id} was not found."
                )
            uow.schedules.save(schedule)
            uow.commit()
        return _schedule_view(schedule)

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
            compartment_id=None if assignment is None else assignment.compartment_id,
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
