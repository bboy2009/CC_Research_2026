"""Atomic medication -> prescription -> schedule -> grouping workflow."""

from dataclasses import dataclass
from datetime import date, time
from typing import Any

from medicine_dispenser.application.errors import (
    ApplicationConflictError,
    ApplicationNotFoundError,
    ApplicationValidationError,
)
from medicine_dispenser.application.service import UnitOfWorkFactory
from medicine_dispenser.domain.enums import (
    ContainerContentValidity,
    DispenseGroupingMode,
    ScheduledDoseState,
    StorageAcceptanceOutcome,
)
from medicine_dispenser.domain.models import (
    Container,
    DispenseGroupingDecision,
    Medication,
    Prescription,
    Schedule,
    ScheduledDose,
)
from medicine_dispenser.ports import UnitOfWork

_FREQUENCY_TIME_COUNTS: dict[str, int] = {
    "ONCE_DAILY": 1,
    "TWICE_DAILY": 2,
    "THREE_TIMES_DAILY": 3,
    "EVERY_6_HOURS": 4,
    "EVERY_4_HOURS": 6,
    "AS_NEEDED": 0,
}
_NON_TERMINAL_STATES = {
    ScheduledDoseState.SCHEDULED,
    ScheduledDoseState.PREPARING,
    ScheduledDoseState.WAITING_FOR_ACCESS,
    ScheduledDoseState.POSITIONING_INSPECTION,
    ScheduledDoseState.INSPECTING,
    ScheduledDoseState.VERIFIED,
    ScheduledDoseState.POSITIONING_HANDOFF,
    ScheduledDoseState.READY_FOR_PICKUP,
    ScheduledDoseState.NEEDS_REVIEW,
}


@dataclass(frozen=True, slots=True)
class GroupingSelection:
    time_of_day: time
    existing_schedule_ids: tuple[int, ...]
    mode: DispenseGroupingMode


@dataclass(frozen=True, slots=True)
class MedicationPlanImpact:
    affected_future_dose_count: int
    affected_container_ids: tuple[str, ...]
    requires_repreparation: bool
    messages: tuple[str, ...] = ()


@dataclass(frozen=True, slots=True)
class MedicationPlanResult:
    medication_id: int
    prescription_id: int
    schedule_ids: tuple[int, ...]
    grouping_decision_ids: tuple[int, ...]
    impact: MedicationPlanImpact | None = None


class MedicationPlanWorkflow:
    """Create and edit a medication plan behind one application transaction boundary."""

    def __init__(self, unit_of_work_factory: UnitOfWorkFactory) -> None:
        self._unit_of_work_factory = unit_of_work_factory

    @staticmethod
    def _validate_plan(
        *,
        strength_value: int | None,
        dose_quantity: int,
        frequency: str,
        times_of_day: tuple[time, ...],
        duration_type: str,
        course_quantity: int | None,
        end_date: date | None,
    ) -> tuple[str, str]:
        if strength_value is not None and (
            not isinstance(strength_value, int) or strength_value <= 0
        ):
            raise ApplicationValidationError("Strength must be a positive integer.")
        if not isinstance(dose_quantity, int) or dose_quantity <= 0:
            raise ApplicationValidationError("Dose quantity must be a positive integer.")

        normalized_frequency = frequency.strip().upper()
        expected_count = _FREQUENCY_TIME_COUNTS.get(normalized_frequency)
        if expected_count is None:
            raise ApplicationValidationError(f"Unsupported prescription frequency: {frequency}.")
        if len(times_of_day) != expected_count:
            if normalized_frequency == "AS_NEEDED":
                raise ApplicationValidationError(
                    "As-needed prescriptions must not define dispense times."
                )
            raise ApplicationValidationError(
                f"{normalized_frequency} requires exactly {expected_count} dispense time(s)."
            )
        if len(set(times_of_day)) != len(times_of_day):
            raise ApplicationValidationError(
                "Dispense times must be unique within the medication plan."
            )

        normalized_duration = duration_type.strip().upper()
        if normalized_duration not in {"LIMITED", "LIFETIME"}:
            raise ApplicationValidationError("duration_type must be LIMITED or LIFETIME.")
        if normalized_duration == "LIMITED":
            if (
                course_quantity is None
                or not isinstance(course_quantity, int)
                or course_quantity <= 0
            ):
                raise ApplicationValidationError(
                    "Limited prescriptions require a positive-integer course quantity."
                )
            if end_date is None:
                raise ApplicationValidationError(
                    "Limited prescriptions require a calculated end date."
                )
        elif course_quantity is not None or end_date is not None:
            raise ApplicationValidationError(
                "Lifetime prescriptions must not define course quantity or end date."
            )
        return normalized_frequency, normalized_duration

    @staticmethod
    def _build_medication(
        *,
        medication_id: int,
        name: str,
        strength: str | None,
        strength_value: int | None,
        strength_unit: str | None,
        form: str | None,
        manufacturer: str | None,
        description: str | None,
    ) -> Medication:
        if strength is None and strength_value is not None and strength_unit is not None:
            strength = f"{strength_value} {strength_unit}"
        return Medication(
            medication_id=medication_id,
            name=name,
            strength=strength,
            description=description,
            active=True,
            form=form,
            manufacturer=manufacturer,
            strength_value=strength_value,
            strength_unit=strength_unit,
        )

    @staticmethod
    def _schedule_impact_changed(
        prescription: Prescription,
        active_schedules: tuple[Schedule, ...],
        *,
        dose_quantity: int,
        frequency: str,
        meal_relationship: str,
        start_date: date,
        timezone: str,
        end_date: date | None,
        duration_type: str,
        course_quantity: int | None,
        times_of_day: tuple[time, ...],
    ) -> bool:
        old_times = tuple(sorted(item.time_of_day for item in active_schedules))
        return any(
            (
                prescription.dose_quantity != dose_quantity,
                prescription.frequency != frequency,
                prescription.meal_relationship != meal_relationship,
                prescription.start_date != start_date,
                prescription.timezone != timezone,
                prescription.end_date != end_date,
                prescription.duration_type != duration_type,
                prescription.course_quantity != course_quantity,
                old_times != tuple(sorted(times_of_day)),
            )
        )

    @staticmethod
    def _impact_for_schedules(
        uow: UnitOfWork,
        schedule_ids: set[int],
    ) -> MedicationPlanImpact:
        affected_doses = [
            dose
            for dose in uow.scheduled_doses.list_all()
            if (dose.schedule_id in schedule_ids and dose.state in _NON_TERMINAL_STATES)
        ]
        affected_container_ids: set[str] = set()
        for dose in affected_doses:
            assignment = uow.dose_assignments.get_for_dose(dose.scheduled_dose_id)
            if assignment is not None:
                affected_container_ids.add(assignment.container_id)
        container_ids = sorted(affected_container_ids)
        messages: list[str] = []
        if affected_doses:
            messages.append(
                f"{len(affected_doses)} existing future dose occurrence(s) "
                "will be cancelled and regenerated."
            )
        if container_ids:
            messages.append(
                f"{len(container_ids)} prepared Container(s) will require "
                "re-preparation because their accepted contents were based "
                "on the old prescription."
            )
        return MedicationPlanImpact(
            affected_future_dose_count=len(affected_doses),
            affected_container_ids=tuple(container_ids),
            requires_repreparation=bool(container_ids),
            messages=tuple(messages),
        )

    def create(
        self,
        *,
        patient_id: int,
        name: str,
        strength: str | None,
        form: str | None,
        description: str | None,
        dose_quantity: int,
        frequency: str,
        instructions: str | None,
        recurrence_rule: str,
        strength_value: int | None,
        strength_unit: str | None,
        manufacturer: str | None,
        meal_relationship: str,
        duration_type: str,
        course_quantity: int | None,
        times_of_day: tuple[time, ...],
        start_date: date,
        timezone: str,
        end_date: date | None,
        safety_policy: str | None,
        grouping: tuple[GroupingSelection, ...] = (),
    ) -> MedicationPlanResult:
        frequency, duration_type = self._validate_plan(
            strength_value=strength_value,
            dose_quantity=dose_quantity,
            frequency=frequency,
            times_of_day=times_of_day,
            duration_type=duration_type,
            course_quantity=course_quantity,
            end_date=end_date,
        )

        with self._unit_of_work_factory() as uow:
            if uow.patients.get(patient_id) is None:
                raise ApplicationNotFoundError(f"Patient {patient_id} was not found.")

            medication_id = uow.medications.next_id()
            prescription_id = uow.prescriptions.next_id()
            medication = self._build_medication(
                medication_id=medication_id,
                name=name,
                strength=strength,
                strength_value=strength_value,
                strength_unit=strength_unit,
                form=form,
                manufacturer=manufacturer,
                description=description,
            )
            prescription = Prescription(
                prescription_id=prescription_id,
                patient_id=patient_id,
                medication_id=medication_id,
                dose_quantity=dose_quantity,
                frequency=frequency,
                instructions=instructions,
                start_date=start_date,
                timezone=timezone,
                end_date=end_date,
                safety_policy=safety_policy,
                active=True,
                meal_relationship=meal_relationship,
                duration_type=duration_type,
                course_quantity=course_quantity,
            )
            uow.medications.save(medication)
            uow.prescriptions.save(prescription)

            schedule_ids, schedules_by_time = self._create_schedules(
                uow,
                prescription=prescription,
                recurrence_rule=recurrence_rule,
                times_of_day=times_of_day,
            )
            grouping_ids = self._create_grouping(
                uow,
                patient_id=patient_id,
                start_date=start_date,
                schedules_by_time=schedules_by_time,
                grouping=grouping,
            )
            uow.commit()

        return MedicationPlanResult(
            medication_id=medication_id,
            prescription_id=prescription_id,
            schedule_ids=schedule_ids,
            grouping_decision_ids=grouping_ids,
        )

    def preview_update(
        self,
        prescription_id: int,
        **payload: Any,
    ) -> MedicationPlanImpact:
        frequency, duration_type = self._validate_plan(
            strength_value=payload.get("strength_value"),
            dose_quantity=payload["dose_quantity"],
            frequency=payload["frequency"],
            times_of_day=payload["times_of_day"],
            duration_type=payload["duration_type"],
            course_quantity=payload.get("course_quantity"),
            end_date=payload.get("end_date"),
        )
        with self._unit_of_work_factory() as uow:
            prescription = uow.prescriptions.get(prescription_id)
            if prescription is None:
                raise ApplicationNotFoundError(f"Prescription {prescription_id} was not found.")
            active = tuple(
                schedule
                for schedule in uow.schedules.list_all()
                if schedule.prescription_id == prescription_id and schedule.active
            )
            changed = self._schedule_impact_changed(
                prescription,
                active,
                dose_quantity=payload["dose_quantity"],
                frequency=frequency,
                meal_relationship=payload.get("meal_relationship", "NONE").upper(),
                start_date=payload["start_date"],
                timezone=payload["timezone"],
                end_date=payload.get("end_date"),
                duration_type=duration_type,
                course_quantity=payload.get("course_quantity"),
                times_of_day=payload["times_of_day"],
            )
            if not changed:
                return MedicationPlanImpact(0, (), False, ())
            return self._impact_for_schedules(uow, {item.schedule_id for item in active})

    def update(
        self,
        prescription_id: int,
        **payload: Any,
    ) -> MedicationPlanResult:
        frequency, duration_type = self._validate_plan(
            strength_value=payload.get("strength_value"),
            dose_quantity=payload["dose_quantity"],
            frequency=payload["frequency"],
            times_of_day=payload["times_of_day"],
            duration_type=payload["duration_type"],
            course_quantity=payload.get("course_quantity"),
            end_date=payload.get("end_date"),
        )
        with self._unit_of_work_factory() as uow:
            prescription = uow.prescriptions.get(prescription_id)
            if prescription is None:
                raise ApplicationNotFoundError(f"Prescription {prescription_id} was not found.")
            medication = uow.medications.get(prescription.medication_id)
            if medication is None:
                raise ApplicationNotFoundError(
                    f"Medication {prescription.medication_id} was not found."
                )
            if payload["patient_id"] != prescription.patient_id:
                raise ApplicationValidationError(
                    "A prescription cannot be moved to another patient."
                )

            active_schedules = tuple(
                schedule
                for schedule in uow.schedules.list_all()
                if schedule.prescription_id == prescription_id and schedule.active
            )
            changed = self._schedule_impact_changed(
                prescription,
                active_schedules,
                dose_quantity=payload["dose_quantity"],
                frequency=frequency,
                meal_relationship=payload.get("meal_relationship", "NONE").upper(),
                start_date=payload["start_date"],
                timezone=payload["timezone"],
                end_date=payload.get("end_date"),
                duration_type=duration_type,
                course_quantity=payload.get("course_quantity"),
                times_of_day=payload["times_of_day"],
            )
            old_ids = {item.schedule_id for item in active_schedules}
            impact = (
                self._impact_for_schedules(uow, old_ids)
                if changed
                else MedicationPlanImpact(0, (), False, ())
            )

            uow.medications.save(
                self._build_medication(
                    medication_id=medication.medication_id,
                    name=payload["name"],
                    strength=payload.get("strength"),
                    strength_value=payload.get("strength_value"),
                    strength_unit=payload.get("strength_unit"),
                    form=payload.get("form"),
                    manufacturer=payload.get("manufacturer"),
                    description=payload.get("description"),
                )
            )
            updated_prescription = Prescription(
                prescription_id=prescription.prescription_id,
                patient_id=prescription.patient_id,
                medication_id=prescription.medication_id,
                dose_quantity=payload["dose_quantity"],
                frequency=frequency,
                instructions=payload.get("instructions"),
                start_date=payload["start_date"],
                timezone=payload["timezone"],
                end_date=payload.get("end_date"),
                safety_policy=payload.get("safety_policy"),
                active=True,
                meal_relationship=payload.get("meal_relationship", "NONE"),
                duration_type=duration_type,
                course_quantity=payload.get("course_quantity"),
            )
            uow.prescriptions.save(updated_prescription)

            schedule_ids = tuple(item.schedule_id for item in active_schedules)
            grouping_ids: tuple[int, ...] = ()
            if changed:
                for schedule in active_schedules:
                    uow.schedules.save(
                        Schedule(
                            schedule_id=schedule.schedule_id,
                            patient_id=schedule.patient_id,
                            medication_id=schedule.medication_id,
                            quantity=schedule.quantity,
                            time_of_day=schedule.time_of_day,
                            recurrence_rule=schedule.recurrence_rule,
                            start_date=schedule.start_date,
                            timezone=schedule.timezone,
                            end_date=schedule.end_date,
                            prescription_id=schedule.prescription_id,
                            active=False,
                        )
                    )

                for decision in uow.grouping_decisions.list_all():
                    if decision.active and old_ids.intersection(decision.schedule_ids):
                        uow.grouping_decisions.save(
                            DispenseGroupingDecision(
                                grouping_decision_id=decision.grouping_decision_id,
                                patient_id=decision.patient_id,
                                schedule_ids=decision.schedule_ids,
                                grouping_key=decision.grouping_key,
                                mode=decision.mode,
                                effective_from=decision.effective_from,
                                active=False,
                            )
                        )

                for dose in uow.scheduled_doses.list_all():
                    if dose.schedule_id not in old_ids or dose.state not in _NON_TERMINAL_STATES:
                        continue
                    assignment = uow.dose_assignments.get_for_dose(dose.scheduled_dose_id)
                    if assignment is not None:
                        uow.dose_assignments.delete_for_dose(dose.scheduled_dose_id)
                        container = uow.containers.get(assignment.container_id)
                        if container is not None:
                            uow.containers.save(
                                Container(
                                    container_id=container.container_id,
                                    lifecycle=container.lifecycle,
                                    active=container.active,
                                    content_validity=ContainerContentValidity.MISMATCHED,
                                    storage_outcome=StorageAcceptanceOutcome.ACCEPTED_UNASSIGNED,
                                    storage_reason="PRESCRIPTION_CHANGED_REPREPARE_REQUIRED",
                                )
                            )
                    uow.scheduled_doses.save(
                        ScheduledDose(
                            scheduled_dose_id=dose.scheduled_dose_id,
                            schedule_id=dose.schedule_id,
                            due_at=dose.due_at,
                            state=ScheduledDoseState.CANCELLED,
                        )
                    )

                schedule_ids, schedules_by_time = self._create_schedules(
                    uow,
                    prescription=updated_prescription,
                    recurrence_rule=payload["recurrence_rule"],
                    times_of_day=payload["times_of_day"],
                )
                grouping_ids = self._create_grouping(
                    uow,
                    patient_id=prescription.patient_id,
                    start_date=payload["start_date"],
                    schedules_by_time=schedules_by_time,
                    grouping=payload.get("grouping", ()),
                )

            uow.commit()

        return MedicationPlanResult(
            medication_id=medication.medication_id,
            prescription_id=prescription_id,
            schedule_ids=schedule_ids,
            grouping_decision_ids=grouping_ids,
            impact=impact,
        )

    @staticmethod
    def _create_schedules(
        uow: UnitOfWork,
        *,
        prescription: Prescription,
        recurrence_rule: str,
        times_of_day: tuple[time, ...],
    ) -> tuple[tuple[int, ...], dict[time, Schedule]]:
        schedule_ids: list[int] = []
        schedules_by_time: dict[time, Schedule] = {}
        for when in sorted(times_of_day):
            schedule_id = uow.schedules.next_id()
            schedule = Schedule(
                schedule_id=schedule_id,
                patient_id=prescription.patient_id,
                medication_id=prescription.medication_id,
                quantity=prescription.dose_quantity,
                time_of_day=when,
                recurrence_rule=recurrence_rule,
                start_date=prescription.start_date,
                timezone=prescription.timezone,
                end_date=prescription.end_date,
                prescription_id=prescription.prescription_id,
                active=True,
            )
            uow.schedules.save(schedule)
            schedule_ids.append(schedule_id)
            schedules_by_time[when] = schedule
        return tuple(schedule_ids), schedules_by_time

    @staticmethod
    def _create_grouping(
        uow: UnitOfWork,
        *,
        patient_id: int,
        start_date: date,
        schedules_by_time: dict[time, Schedule],
        grouping: tuple[GroupingSelection, ...],
    ) -> tuple[int, ...]:
        grouping_ids: list[int] = []
        for selection in grouping:
            new_schedule = schedules_by_time.get(selection.time_of_day)
            if new_schedule is None:
                raise ApplicationValidationError(
                    f"Grouping selection references unscheduled time {selection.time_of_day}."
                )
            members = {new_schedule.schedule_id}
            for existing_id in selection.existing_schedule_ids:
                existing = uow.schedules.get(existing_id)
                if existing is None:
                    raise ApplicationNotFoundError(f"Schedule {existing_id} was not found.")
                if existing.patient_id != patient_id:
                    raise ApplicationValidationError(
                        f"Schedule {existing_id} belongs to a different patient."
                    )
                if existing.time_of_day != selection.time_of_day:
                    raise ApplicationConflictError(
                        "Bundling requires schedules to have the same exact dispense time."
                    )
                members.add(existing_id)

            # A newer caregiver grouping choice supersedes any older active
            # decision that covers one or more of the same schedules. Older
            # M6.6 code did not deactivate these decisions, which could leave
            # two active decisions for one schedule and break preparation
            # materialization.
            for existing_decision in uow.grouping_decisions.list_all():
                if not existing_decision.active:
                    continue
                if not members.intersection(existing_decision.schedule_ids):
                    continue
                uow.grouping_decisions.save(
                    DispenseGroupingDecision(
                        grouping_decision_id=existing_decision.grouping_decision_id,
                        patient_id=existing_decision.patient_id,
                        schedule_ids=existing_decision.schedule_ids,
                        grouping_key=existing_decision.grouping_key,
                        mode=existing_decision.mode,
                        effective_from=existing_decision.effective_from,
                        active=False,
                    )
                )

            decision_id = uow.grouping_decisions.next_id()
            decision = DispenseGroupingDecision(
                grouping_decision_id=decision_id,
                patient_id=patient_id,
                schedule_ids=tuple(sorted(members)),
                grouping_key=(
                    f"patient-{patient_id}:{selection.time_of_day.isoformat(timespec='minutes')}:"
                    f"{decision_id}"
                ),
                mode=selection.mode,
                effective_from=start_date,
                active=True,
            )
            uow.grouping_decisions.save(decision)
            grouping_ids.append(decision_id)
        return tuple(grouping_ids)
