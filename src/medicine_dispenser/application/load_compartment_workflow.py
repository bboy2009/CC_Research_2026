"""Guided Station-L loading workflow for one removable compartment."""

from collections.abc import Callable, Sequence
from dataclasses import dataclass
from datetime import UTC, datetime
from enum import StrEnum
from threading import RLock

from medicine_dispenser.application.errors import (
    ApplicationConflictError,
    ApplicationNotFoundError,
    ApplicationValidationError,
)
from medicine_dispenser.application.service import UnitOfWorkFactory
from medicine_dispenser.application.storage_planner import (
    execute_secure_storage,
    require_secure_storage_plan,
)
from medicine_dispenser.domain.enums import (
    CompartmentLifecycle,
    InspectionOutcome,
    Station,
    StationLHandoffState,
)
from medicine_dispenser.domain.errors import DomainValidationError
from medicine_dispenser.domain.models import (
    MAX_OPERATIONAL_COMPARTMENTS,
    CompartmentMedication,
    CompartmentPlacement,
    InspectionEvent,
    RemovableCompartment,
    SystemEvent,
)
from medicine_dispenser.ports import DeviceOperationError, DevicePort, DeviceState, VisionPort
from medicine_dispenser.ports.vision_port import VerificationDecision


class LoadWorkflowPhase(StrEnum):
    """User-visible state of one Station-L load/refill interaction."""

    WAITING_FOR_INSERTION = "WAITING_FOR_INSERTION"
    INSERTION_DETECTED = "INSERTION_DETECTED"
    VERIFICATION_FAILED = "VERIFICATION_FAILED"
    COMPLETED = "COMPLETED"
    COMPLETED_REPOSITION_FAILED = "COMPLETED_REPOSITION_FAILED"


@dataclass(frozen=True, slots=True)
class RequestedContent:
    medication_id: int
    medication_name: str
    quantity: int


@dataclass(frozen=True, slots=True)
class LoadWorkflowView:
    phase: LoadWorkflowPhase
    compartment_id: str
    target_position: int
    target_position_code: str
    station_l_state: str
    requested_contents: tuple[RequestedContent, ...]
    identity_verification: str | None
    medication_verification: str | None
    completed_position: int | None
    next_access_position: int | None
    message: str


@dataclass(slots=True)
class _ActiveLoad:
    compartment_id: str
    target_position: int
    contents: tuple[CompartmentMedication, ...]
    requested_contents: tuple[RequestedContent, ...]
    phase: LoadWorkflowPhase = LoadWorkflowPhase.WAITING_FOR_INSERTION
    identity_verification: VerificationDecision | None = None
    medication_verification: VerificationDecision | None = None
    completed_position: int | None = None
    next_access_position: int | None = None
    message: str = "Insert the requested compartment at Station L."


class LoadCompartmentWorkflow:
    """Coordinate one caregiver load/refill interaction at Station L.

    Transient step state is held in-process for M3. Authoritative compartment,
    placement, content and audit state is committed only after successful
    verification. Startup/recovery of an interrupted interaction is deliberately
    deferred to the recovery milestone.
    """

    def __init__(
        self,
        *,
        unit_of_work_factory: UnitOfWorkFactory,
        device: DevicePort,
        vision: VisionPort,
        on_persistence_changed: Callable[[], None] | None = None,
    ) -> None:
        self._unit_of_work_factory = unit_of_work_factory
        self._device = device
        self._vision = vision
        self._on_persistence_changed = on_persistence_changed
        self._lock = RLock()
        self._active: _ActiveLoad | None = None

    def status(self) -> LoadWorkflowView | None:
        with self._lock:
            return None if self._active is None else self._view(self._active)

    def begin(
        self,
        *,
        compartment_id: str,
        contents: Sequence[tuple[int, int]],
    ) -> LoadWorkflowView:
        with self._lock:
            if self._active is not None:
                raise ApplicationConflictError(
                    "A loading/refill interaction is already active. Complete or cancel it first."
                )

            try:
                normalized_id = RemovableCompartment(compartment_id).c_id
            except DomainValidationError as error:
                raise ApplicationValidationError(str(error)) from error

            if not contents:
                raise ApplicationValidationError("At least one expected medication is required.")
            if len({medication_id for medication_id, _ in contents}) != len(contents):
                raise ApplicationValidationError(
                    "Medication IDs must be unique within one load request."
                )

            status = self._device.get_status()
            if not status.homed or status.state is not DeviceState.READY:
                raise ApplicationConflictError("Device must be homed and READY before loading.")
            if status.handoff_state is not StationLHandoffState.EMPTY:
                raise ApplicationConflictError("Station L must be EMPTY before loading can begin.")

            target_position = status.pose.position_at_station(Station.L)

            with self._unit_of_work_factory() as uow:
                placements = tuple(uow.placements.list_all())
                if len(placements) >= MAX_OPERATIONAL_COMPARTMENTS:
                    raise ApplicationConflictError(
                        "Carousel is operationally full for secure storage. "
                        "Loading another compartment would consume the empty "
                        "Slot-L storage reserve."
                    )
                if uow.placements.get_for_compartment(normalized_id) is not None:
                    raise ApplicationConflictError(
                        f"Compartment {normalized_id} is already installed."
                    )
                if any(item.carrier_position == target_position for item in placements):
                    raise ApplicationConflictError(
                        f"{target_position.code} at Station L is already occupied."
                    )

                proposed_placements = placements + (
                    CompartmentPlacement(
                        compartment_id=normalized_id,
                        carrier_position=target_position,
                    ),
                )
                require_secure_storage_plan(status.pose, proposed_placements)

                existing = uow.compartments.get(normalized_id)
                if existing is not None and existing.lifecycle not in {
                    CompartmentLifecycle.AVAILABLE_EMPTY,
                    CompartmentLifecycle.REMOVED,
                    CompartmentLifecycle.RETURNED,
                    CompartmentLifecycle.ERROR,
                }:
                    raise ApplicationConflictError(
                        f"Compartment {normalized_id} is in lifecycle "
                        f"{existing.lifecycle.value} and cannot be refilled."
                    )

                domain_contents: list[CompartmentMedication] = []
                requested: list[RequestedContent] = []
                for medication_id, quantity in contents:
                    medication = uow.medications.get(medication_id)
                    if medication is None:
                        raise ApplicationNotFoundError(f"Medication {medication_id} was not found.")
                    if not medication.active:
                        raise ApplicationConflictError(f"Medication {medication_id} is inactive.")
                    try:
                        content = CompartmentMedication(
                            compartment_id=normalized_id,
                            medication_id=medication_id,
                            quantity=quantity,
                        )
                    except DomainValidationError as error:
                        raise ApplicationValidationError(str(error)) from error
                    domain_contents.append(content)
                    requested.append(
                        RequestedContent(
                            medication_id=medication_id,
                            medication_name=medication.name,
                            quantity=quantity,
                        )
                    )

            self._active = _ActiveLoad(
                compartment_id=normalized_id,
                target_position=target_position.index,
                contents=tuple(domain_contents),
                requested_contents=tuple(requested),
            )
            return self._view(self._active)

    def observe_insertion(self) -> LoadWorkflowView:
        with self._lock:
            active = self._require_active()
            status = self._device.get_status()
            current_position = status.pose.position_at_station(Station.L)
            if current_position.index != active.target_position:
                raise ApplicationConflictError(
                    "Carousel moved after loading began; cancel and restart the "
                    "loading interaction."
                )

            if status.handoff_state is StationLHandoffState.FULLY_PRESENT:
                active.phase = LoadWorkflowPhase.INSERTION_DETECTED
                active.message = "Compartment insertion detected. Ready for verification."
            elif status.handoff_state is StationLHandoffState.EMPTY:
                active.phase = LoadWorkflowPhase.WAITING_FOR_INSERTION
                active.message = "Waiting for the requested compartment at Station L."
            else:
                raise ApplicationConflictError(
                    f"Station L is not safe for loading: {status.handoff_state.value}."
                )
            return self._view(active)

    def verify_and_complete(self) -> LoadWorkflowView:
        with self._lock:
            active = self._require_active()
            status = self._device.get_status()
            current_position = status.pose.position_at_station(Station.L)
            if current_position.index != active.target_position:
                raise ApplicationConflictError(
                    "Carousel moved after loading began; cancel and restart the "
                    "loading interaction."
                )
            if status.handoff_state is not StationLHandoffState.FULLY_PRESENT:
                raise ApplicationConflictError(
                    "A fully-present compartment must be detected at Station L before verification."
                )

            identity = self._vision.verify_compartment_identity(
                expected_c_id=active.compartment_id,
                station=Station.L,
            )
            medication = self._vision.verify_medication(
                expected_contents=active.contents,
                station=Station.L,
            )
            active.identity_verification = identity.decision
            active.medication_verification = medication.decision

            if (
                identity.decision is not VerificationDecision.MATCH
                or medication.decision is not VerificationDecision.MATCH
            ):
                active.phase = LoadWorkflowPhase.VERIFICATION_FAILED
                active.message = (
                    "Verification failed. Placement and loaded contents were not committed."
                )
                return self._view(active)

            now = datetime.now(UTC)
            with self._unit_of_work_factory() as uow:
                if uow.placements.get_for_compartment(active.compartment_id) is not None:
                    raise ApplicationConflictError(
                        f"Compartment {active.compartment_id} became installed while "
                        "loading was active."
                    )
                if any(
                    item.carrier_position.index == active.target_position
                    for item in uow.placements.list_all()
                ):
                    raise ApplicationConflictError(
                        "Target carrier position became occupied while loading was active."
                    )

                existing = uow.compartments.get(active.compartment_id)
                active_flag = True if existing is None else existing.active
                uow.compartments.save(
                    RemovableCompartment(
                        active.compartment_id,
                        lifecycle=CompartmentLifecycle.VERIFIED,
                        active=active_flag,
                    )
                )
                uow.placements.save(
                    CompartmentPlacement(
                        compartment_id=active.compartment_id,
                        carrier_position=current_position,
                    )
                )
                uow.compartment_medications.delete_for_compartment(active.compartment_id)
                for content in active.contents:
                    uow.compartment_medications.save(content)

                uow.events.save_inspection(
                    InspectionEvent(
                        inspection_event_id=uow.events.next_inspection_event_id(),
                        compartment_id=active.compartment_id,
                        station=Station.L,
                        outcome=InspectionOutcome.MATCH,
                        occurred_at=now,
                        evidence_reference=medication.evidence_reference,
                    )
                )
                uow.events.save_system_event(
                    SystemEvent(
                        system_event_id=uow.events.next_system_event_id(),
                        event_type="COMPARTMENT_LOAD_VERIFIED",
                        occurred_at=now,
                        details={
                            "compartment_id": active.compartment_id,
                            "carrier_position": current_position.code,
                            "identity_verification": identity.decision.value,
                            "medication_verification": medication.decision.value,
                        },
                    )
                )
                uow.commit()

            active.completed_position = current_position.index
            if self._on_persistence_changed is not None:
                self._on_persistence_changed()

            try:
                active.next_access_position = self._store_after_loading()
                active.phase = LoadWorkflowPhase.COMPLETED
                active.message = (
                    f"{active.compartment_id} loaded and verified. Station L is ready "
                    "for the next insertion."
                )
            except (DeviceOperationError, ApplicationConflictError):
                active.phase = LoadWorkflowPhase.COMPLETED_REPOSITION_FAILED
                active.message = (
                    f"{active.compartment_id} was committed successfully, but automatic "
                    "repositioning failed."
                )
            return self._view(active)

    def clear(self) -> None:
        with self._lock:
            self._active = None

    def _store_after_loading(self) -> int:
        stored = execute_secure_storage(
            unit_of_work_factory=self._unit_of_work_factory,
            device=self._device,
            on_persistence_changed=self._on_persistence_changed,
        )
        return stored.status.pose.position_at_slot_l.index

    def _require_active(self) -> _ActiveLoad:
        if self._active is None:
            raise ApplicationConflictError("No loading/refill interaction is active.")
        return self._active

    def _view(self, active: _ActiveLoad) -> LoadWorkflowView:
        status = self._device.get_status()
        return LoadWorkflowView(
            phase=active.phase,
            compartment_id=active.compartment_id,
            target_position=active.target_position,
            target_position_code=f"P{active.target_position:02d}",
            station_l_state=status.handoff_state.value,
            requested_contents=active.requested_contents,
            identity_verification=(
                None if active.identity_verification is None else active.identity_verification.value
            ),
            medication_verification=(
                None
                if active.medication_verification is None
                else active.medication_verification.value
            ),
            completed_position=active.completed_position,
            next_access_position=active.next_access_position,
            message=active.message,
        )
