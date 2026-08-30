"""Guided Base-Position-L loading workflow for one removable container."""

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
    BasePosition,
    ContainerContentValidity,
    ContainerLifecycle,
    InspectionOutcome,
    PositionLHandoffState,
    StorageAcceptanceOutcome,
)
from medicine_dispenser.domain.errors import DomainValidationError
from medicine_dispenser.domain.models import (
    MAX_OPERATIONAL_CONTAINERS,
    Container,
    ContainerMedication,
    ContainerPlacement,
    InspectionEvent,
    SystemEvent,
)
from medicine_dispenser.ports import DeviceOperationError, DevicePort, DeviceState, VisionPort
from medicine_dispenser.ports.vision_port import VerificationDecision


class LoadWorkflowPhase(StrEnum):
    """User-visible state of one Base-Position-L load/refill interaction."""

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
    container_id: str
    target_slot: int
    target_slot_code: str
    position_l_state: str
    requested_contents: tuple[RequestedContent, ...]
    identity_verification: str | None
    medication_verification: str | None
    completed_slot: int | None
    next_access_slot: int | None
    message: str


@dataclass(slots=True)
class _ActiveLoad:
    container_id: str
    target_slot: int
    contents: tuple[ContainerMedication, ...]
    requested_contents: tuple[RequestedContent, ...]
    phase: LoadWorkflowPhase = LoadWorkflowPhase.WAITING_FOR_INSERTION
    identity_verification: VerificationDecision | None = None
    medication_verification: VerificationDecision | None = None
    completed_slot: int | None = None
    next_access_slot: int | None = None
    message: str = "Insert the requested container at Base Position L."


class LoadContainerWorkflow:
    """Coordinate one caregiver load/refill interaction at Base Position L.

    Transient step state is held in-process for M3. Authoritative container,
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
        container_id: str,
        contents: Sequence[tuple[int, int]],
    ) -> LoadWorkflowView:
        with self._lock:
            if self._active is not None:
                raise ApplicationConflictError(
                    "A loading/refill interaction is already active. Complete or cancel it first."
                )

            try:
                normalized_id = Container(container_id).c_id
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
            if status.handoff_state is not PositionLHandoffState.EMPTY:
                raise ApplicationConflictError(
                    "Base Position L must be EMPTY before loading can begin."
                )

            target_slot = status.pose.slot_at_base_position(BasePosition.L)

            with self._unit_of_work_factory() as uow:
                placements = tuple(uow.placements.list_all())
                if len(placements) >= MAX_OPERATIONAL_CONTAINERS:
                    raise ApplicationConflictError(
                        "Carousel is operationally full for secure storage. "
                        "Loading another container would consume the empty "
                        "Slot-L storage reserve."
                    )
                if uow.placements.get_for_container(normalized_id) is not None:
                    raise ApplicationConflictError(
                        f"Container {normalized_id} is already installed."
                    )
                if any(item.carrier_slot == target_slot for item in placements):
                    raise ApplicationConflictError(
                        f"{target_slot.code} at Base Position L is already occupied."
                    )

                proposed_placements = placements + (
                    ContainerPlacement(
                        container_id=normalized_id,
                        carrier_slot=target_slot,
                    ),
                )
                require_secure_storage_plan(status.pose, proposed_placements)

                existing = uow.containers.get(normalized_id)
                if existing is not None and existing.lifecycle not in {
                    ContainerLifecycle.AVAILABLE_EMPTY,
                    ContainerLifecycle.REMOVED,
                    ContainerLifecycle.RETURNED,
                    ContainerLifecycle.ERROR,
                }:
                    raise ApplicationConflictError(
                        f"Container {normalized_id} is in lifecycle "
                        f"{existing.lifecycle.value} and cannot be refilled."
                    )

                domain_contents: list[ContainerMedication] = []
                requested: list[RequestedContent] = []
                for medication_id, quantity in contents:
                    medication = uow.medications.get(medication_id)
                    if medication is None:
                        raise ApplicationNotFoundError(f"Medication {medication_id} was not found.")
                    if not medication.active:
                        raise ApplicationConflictError(f"Medication {medication_id} is inactive.")
                    try:
                        content = ContainerMedication(
                            container_id=normalized_id,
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
                container_id=normalized_id,
                target_slot=target_slot.index,
                contents=tuple(domain_contents),
                requested_contents=tuple(requested),
            )
            return self._view(self._active)

    def observe_insertion(self) -> LoadWorkflowView:
        with self._lock:
            active = self._require_active()
            status = self._device.get_status()
            current_position = status.pose.slot_at_base_position(BasePosition.L)
            if current_position.index != active.target_slot:
                raise ApplicationConflictError(
                    "Carousel moved after loading began; cancel and restart the "
                    "loading interaction."
                )

            if status.handoff_state is PositionLHandoffState.FULLY_PRESENT:
                active.phase = LoadWorkflowPhase.INSERTION_DETECTED
                active.message = "Container insertion detected. Ready for verification."
            elif status.handoff_state is PositionLHandoffState.EMPTY:
                active.phase = LoadWorkflowPhase.WAITING_FOR_INSERTION
                active.message = "Waiting for the requested container at Base Position L."
            else:
                raise ApplicationConflictError(
                    f"Base Position L is not safe for loading: {status.handoff_state.value}."
                )
            return self._view(active)

    def verify_and_complete(self) -> LoadWorkflowView:
        with self._lock:
            active = self._require_active()
            status = self._device.get_status()
            current_position = status.pose.slot_at_base_position(BasePosition.L)
            if current_position.index != active.target_slot:
                raise ApplicationConflictError(
                    "Carousel moved after loading began; cancel and restart the "
                    "loading interaction."
                )
            if status.handoff_state is not PositionLHandoffState.FULLY_PRESENT:
                raise ApplicationConflictError(
                    "A fully-present container must be detected at Base Position L "
                    "before verification."
                )

            identity = self._vision.verify_container_identity(
                expected_c_id=active.container_id,
                base_position=BasePosition.L,
            )
            medication = self._vision.verify_medication(
                expected_contents=active.contents,
                base_position=BasePosition.L,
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
                if uow.placements.get_for_container(active.container_id) is not None:
                    raise ApplicationConflictError(
                        f"Container {active.container_id} became installed while "
                        "loading was active."
                    )
                if any(
                    item.carrier_slot.index == active.target_slot
                    for item in uow.placements.list_all()
                ):
                    raise ApplicationConflictError(
                        "Target carrier position became occupied while loading was active."
                    )

                existing = uow.containers.get(active.container_id)
                active_flag = True if existing is None else existing.active
                linked_plan = uow.preparation_plans.get_by_container(active.container_id)
                plan_matches = False
                if linked_plan is not None and linked_plan.active:
                    expected = {
                        item.medication_id: item.quantity
                        for item in uow.preparation_plans.list_items(linked_plan.preparation_id)
                    }
                    requested = {item.medication_id: item.quantity for item in active.contents}
                    plan_matches = bool(expected) and expected == requested
                uow.containers.save(
                    Container(
                        active.container_id,
                        lifecycle=(
                            ContainerLifecycle.LOADED
                            if plan_matches
                            else ContainerLifecycle.VERIFIED
                        ),
                        active=active_flag,
                        content_validity=(
                            ContainerContentValidity.MATCHED
                            if plan_matches
                            else ContainerContentValidity.UNKNOWN
                        ),
                        storage_outcome=(
                            StorageAcceptanceOutcome.ACCEPTED_ASSIGNED if plan_matches else None
                        ),
                        storage_reason=None,
                    )
                )
                uow.placements.save(
                    ContainerPlacement(
                        container_id=active.container_id,
                        carrier_slot=current_position,
                    )
                )
                uow.container_medications.delete_for_container(active.container_id)
                for content in active.contents:
                    uow.container_medications.save(content)

                uow.events.save_inspection(
                    InspectionEvent(
                        inspection_event_id=uow.events.next_inspection_event_id(),
                        container_id=active.container_id,
                        base_position=BasePosition.L,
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
                            "container_id": active.container_id,
                            "carrier_slot": current_position.code,
                            "identity_verification": identity.decision.value,
                            "medication_verification": medication.decision.value,
                        },
                    )
                )
                uow.commit()

            active.completed_slot = current_position.index
            if self._on_persistence_changed is not None:
                self._on_persistence_changed()

            try:
                active.next_access_slot = self._store_after_loading()
                active.phase = LoadWorkflowPhase.COMPLETED
                active.message = (
                    f"{active.container_id} loaded and verified. Base Position L is ready "
                    "for the next insertion."
                )
            except (DeviceOperationError, ApplicationConflictError):
                active.phase = LoadWorkflowPhase.COMPLETED_REPOSITION_FAILED
                active.message = (
                    f"{active.container_id} was committed successfully, but automatic "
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
        return stored.status.pose.slot_at_position_l.index

    def _require_active(self) -> _ActiveLoad:
        if self._active is None:
            raise ApplicationConflictError("No loading/refill interaction is active.")
        return self._active

    def _view(self, active: _ActiveLoad) -> LoadWorkflowView:
        status = self._device.get_status()
        return LoadWorkflowView(
            phase=active.phase,
            container_id=active.container_id,
            target_slot=active.target_slot,
            target_slot_code=f"P{active.target_slot:02d}",
            position_l_state=status.handoff_state.value,
            requested_contents=active.requested_contents,
            identity_verification=(
                None if active.identity_verification is None else active.identity_verification.value
            ),
            medication_verification=(
                None
                if active.medication_verification is None
                else active.medication_verification.value
            ),
            completed_slot=active.completed_slot,
            next_access_slot=active.next_access_slot,
            message=active.message,
        )
