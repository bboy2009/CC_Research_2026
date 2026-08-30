"""Application service coordinating V4b simulator controls and SQLite state."""

from collections.abc import Callable
from dataclasses import dataclass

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
    ContainerLifecycle,
    PositionLHandoffState,
    ScheduledDoseState,
)
from medicine_dispenser.domain.errors import DomainValidationError
from medicine_dispenser.domain.models import (
    MAX_OPERATIONAL_CONTAINERS,
    CarouselPose,
    CarrierSlot,
    Container,
    ContainerPlacement,
)
from medicine_dispenser.ports.device_port import (
    DeviceFault,
    DeviceOperationError,
    DevicePort,
    DeviceState,
    DeviceStatus,
    SimulationControlPort,
)


@dataclass(frozen=True, slots=True)
class SimulatorStatusView:
    """Read model for V4b development controls."""

    state: str
    slot_at_position_l: int
    slot_at_position_a: int
    position_l_slot: int
    position_l_state: str
    position_l_container_id: str | None
    lights_on: bool
    active_fault: str | None
    homed: bool
    last_action: str


class SimulatorDevelopmentService:
    """Development-only workflows around DevicePort and persisted carousel state."""

    def __init__(
        self,
        *,
        unit_of_work_factory: UnitOfWorkFactory,
        device: DevicePort,
        controls: SimulationControlPort,
        reset_persistent_state: Callable[[], None] | None = None,
    ) -> None:
        self._unit_of_work_factory = unit_of_work_factory
        self._device = device
        self._controls = controls
        self._reset_persistent_state = reset_persistent_state
        self._qa_active_container_id: str | None = None

    def initialize_from_persistence(self) -> SimulatorStatusView:
        with self._unit_of_work_factory() as uow:
            persisted_pose = uow.carousel.get()
            placements = tuple(uow.placements.list_all())

        if persisted_pose is None or persisted_pose == CarouselPose.home():
            # A brand-new/reset simulation, or a previous session that was
            # explicitly parked at HOME, should start with a trusted HOME
            # reference: Carrier Slot 1 aligned with Base Position L.
            homed = self._device.home()
            self._controls.synchronize(homed.pose, placements)
        else:
            # Normal restart from a non-HOME persisted pose: preserve the pose
            # but do not falsely claim that a HOME reference has been established.
            self._controls.synchronize(persisted_pose, placements)

        return self.status()

    def _placements(self) -> tuple[ContainerPlacement, ...]:
        with self._unit_of_work_factory() as uow:
            return tuple(uow.placements.list_all())

    def _status_view(self, status: DeviceStatus) -> SimulatorStatusView:
        placements = self._placements()
        position_at_l = status.pose.slot_at_base_position(BasePosition.L)
        container_id = next(
            (
                placement.container_id
                for placement in placements
                if placement.carrier_slot == position_at_l
            ),
            None,
        )
        return SimulatorStatusView(
            state=status.state.value,
            slot_at_position_l=status.pose.slot_at_position_l.index,
            slot_at_position_a=status.pose.slot_at_position_a.index,
            position_l_slot=position_at_l.index,
            position_l_state=status.handoff_state.value,
            position_l_container_id=container_id,
            lights_on=status.lights_on,
            active_fault=(None if status.active_fault is None else status.active_fault.value),
            homed=status.homed,
            last_action=status.last_action,
        )

    def status(self) -> SimulatorStatusView:
        return self._status_view(self._device.get_status())

    def _persist_pose(self, pose: CarouselPose) -> None:
        with self._unit_of_work_factory() as uow:
            uow.carousel.save(pose)
            uow.commit()

    def home(self) -> SimulatorStatusView:
        try:
            status = self._device.home()
        except DeviceOperationError as error:
            raise ApplicationConflictError(str(error)) from error
        self._persist_pose(status.pose)
        return self._status_view(status)

    def rotate_clockwise(self) -> SimulatorStatusView:
        try:
            status = self._device.rotate_clockwise()
        except DeviceOperationError as error:
            raise ApplicationConflictError(str(error)) from error
        self._persist_pose(status.pose)
        return self._status_view(status)

    def rotate_counter_clockwise(self) -> SimulatorStatusView:
        try:
            status = self._device.rotate_counter_clockwise()
        except DeviceOperationError as error:
            raise ApplicationConflictError(str(error)) from error
        self._persist_pose(status.pose)
        return self._status_view(status)

    def move(self, *, slot: int, base_position: str) -> SimulatorStatusView:
        try:
            target_slot = CarrierSlot(slot)
            target_base_position = BasePosition(base_position.upper())
            status = self._device.move_carrier_slot_to_base_position(
                target_slot,
                target_base_position,
            )
        except (DomainValidationError, ValueError) as error:
            raise ApplicationValidationError(str(error)) from error
        except DeviceOperationError as error:
            raise ApplicationConflictError(str(error)) from error
        self._persist_pose(status.pose)
        return self._status_view(status)

    def set_lighting(self, *, on: bool) -> SimulatorStatusView:
        status = self._device.light_on() if on else self._device.light_off()
        return self._status_view(status)

    def insert_container(self, container_id: str) -> SimulatorStatusView:
        """Insert at Base Position L, then park using the longest-empty-range Store rule."""

        status = self._device.get_status()
        if status.state is not DeviceState.READY:
            raise ApplicationConflictError("Device must be homed and READY before insertion.")
        if status.handoff_state in {
            PositionLHandoffState.UNSAFE_PARTIAL,
            PositionLHandoffState.UNKNOWN,
        }:
            raise ApplicationConflictError(
                f"Base Position L is not safe for insertion: {status.handoff_state.value}."
            )

        try:
            normalized_id = Container(container_id).c_id
        except DomainValidationError as error:
            raise ApplicationValidationError(str(error)) from error

        target_slot = status.pose.slot_at_base_position(BasePosition.L)
        with self._unit_of_work_factory() as uow:
            placements = tuple(uow.placements.list_all())
            unresolved_access = any(
                dose.state
                in {
                    ScheduledDoseState.DISPENSED,
                    ScheduledDoseState.READY_FOR_PICKUP,
                    ScheduledDoseState.NOT_COLLECTED,
                    ScheduledDoseState.AMBIGUOUS_PICKUP,
                }
                for dose in uow.scheduled_doses.list_all()
            )

            if len(placements) >= MAX_OPERATIONAL_CONTAINERS:
                raise ApplicationConflictError(
                    "Carousel is operationally full for secure storage. "
                    "Loading another Container would consume the empty "
                    "Slot-L storage reserve."
                )
            if any(item.carrier_slot == target_slot for item in placements):
                raise ApplicationConflictError(
                    f"{target_slot.code} at Base Position L is occupied."
                )
            if status.handoff_state is PositionLHandoffState.FULLY_PRESENT:
                if unresolved_access:
                    raise ApplicationConflictError(
                        "Base Position L/access state is occupied by an unresolved dispensed dose."
                    )
                # A FULLY_PRESENT state without carrier occupancy or an unresolved
                # dispense is stale simulator evidence. Reconcile it to automatic
                # occupancy before committing the new load.
                self._controls.force_handoff_state(None)
            if uow.placements.get_for_container(normalized_id) is not None:
                raise ApplicationConflictError(f"Container {normalized_id} is already installed.")

            proposed_placements = placements + (
                ContainerPlacement(
                    container_id=normalized_id,
                    carrier_slot=target_slot,
                ),
            )
            # Security invariant: accept the physical insertion only when a valid
            # stable Store pose remains possible with an empty Carrier Slot at Base Position L.
            require_secure_storage_plan(status.pose, proposed_placements)

            container = uow.containers.get(normalized_id)
            if container is None:
                container = Container(normalized_id)
            elif container.lifecycle is ContainerLifecycle.REMOVED:
                container = Container(
                    normalized_id,
                    lifecycle=ContainerLifecycle.RETURNED,
                    active=container.active,
                )

            uow.containers.save(container)
            uow.placements.save(
                ContainerPlacement(
                    container_id=normalized_id,
                    carrier_slot=target_slot,
                )
            )
            uow.carousel.save(status.pose)
            uow.commit()

        self._controls.synchronize(status.pose, self._placements())
        stored = execute_secure_storage(
            unit_of_work_factory=self._unit_of_work_factory,
            device=self._device,
        )
        return self._status_view(stored.status)

    def eject_container(self) -> SimulatorStatusView:
        """Eject/remove the Container at Base Position L and leave the carrier access empty."""

        status = self._device.get_status()
        if status.state is not DeviceState.READY:
            raise ApplicationConflictError("Device must be homed and READY before ejection.")
        target_slot = status.pose.slot_at_base_position(BasePosition.L)

        try:
            ejected = self._device.eject_carrier_slot_at_position_l(target_slot)
        except DeviceOperationError as error:
            raise ApplicationConflictError(str(error)) from error

        with self._unit_of_work_factory() as uow:
            placement = next(
                (item for item in uow.placements.list_all() if item.carrier_slot == target_slot),
                None,
            )
            if placement is None:
                raise ApplicationNotFoundError(
                    "No persisted Container is aligned with Base Position L."
                )
            container = uow.containers.get(placement.container_id)
            if container is None:
                raise ApplicationNotFoundError(f"Container {placement.container_id} was not found.")
            uow.placements.delete_for_container(placement.container_id)
            uow.containers.save(
                Container(
                    container.container_id,
                    lifecycle=ContainerLifecycle.REMOVED,
                    active=container.active,
                )
            )
            uow.commit()

        # Manual V4b EJECT means the Container has been removed from the rotating
        # carrier/user-access slot. Reconcile to persisted occupancy and explicitly
        # return the simulated Slot-L access state to EMPTY instead of leaving a stale
        # FULLY_PRESENT override behind.
        self._controls.synchronize(ejected.pose, self._placements())
        self._controls.force_handoff_state(PositionLHandoffState.EMPTY)
        stored = execute_secure_storage(
            unit_of_work_factory=self._unit_of_work_factory,
            device=self._device,
        )
        return self._status_view(stored.status)

    def remove_container(self) -> SimulatorStatusView:
        """Legacy maintenance removal used by M2/M3 tests and refill scenarios."""

        return self.eject_container()

    # Historical M0-M6 method aliases. New code uses Container terminology.
    def eject_compartment(self) -> SimulatorStatusView:
        return self.eject_container()

    def remove_compartment(self) -> SimulatorStatusView:
        return self.remove_container()

    def insert_compartment(self, container_id: str) -> SimulatorStatusView:
        return self.insert_container(container_id)

    def qa_insert_only(self, container_id: str) -> SimulatorStatusView:
        """QA-only transient Insert step without the automatic Store movement."""

        status = self._device.get_status()
        if not status.homed or status.state is not DeviceState.READY:
            raise ApplicationConflictError("Device must be homed and READY before QA insertion.")
        if status.handoff_state in {
            PositionLHandoffState.UNSAFE_PARTIAL,
            PositionLHandoffState.UNKNOWN,
        }:
            raise ApplicationConflictError(
                f"Base Position L is not safe for QA insertion: {status.handoff_state.value}."
            )

        try:
            normalized_id = Container(container_id).c_id
        except DomainValidationError as error:
            raise ApplicationValidationError(str(error)) from error

        target_slot = status.pose.slot_at_position_l
        with self._unit_of_work_factory() as uow:
            placements = tuple(uow.placements.list_all())
            if any(item.carrier_slot == target_slot for item in placements):
                raise ApplicationConflictError(
                    f"{target_slot.code} at Base Position L is occupied."
                )
            if uow.placements.get_for_container(normalized_id) is not None:
                raise ApplicationConflictError(f"Container {normalized_id} is already installed.")

            proposed = placements + (
                ContainerPlacement(
                    container_id=normalized_id,
                    carrier_slot=target_slot,
                ),
            )
            require_secure_storage_plan(status.pose, proposed)

            existing = uow.containers.get(normalized_id)
            active = True if existing is None else existing.active
            uow.containers.save(
                Container(
                    normalized_id,
                    lifecycle=ContainerLifecycle.DUE,
                    active=active,
                )
            )
            uow.placements.save(
                ContainerPlacement(
                    container_id=normalized_id,
                    carrier_slot=target_slot,
                )
            )
            uow.carousel.save(status.pose)
            uow.commit()

        self._qa_active_container_id = normalized_id
        synchronized = self._controls.synchronize(status.pose, self._placements())
        return self._status_view(synchronized)

    def qa_store(self) -> SimulatorStatusView:
        """QA-only explicit Store step using the production storage planner."""

        stored = execute_secure_storage(
            unit_of_work_factory=self._unit_of_work_factory,
            device=self._device,
        )
        active_id = self._qa_active_container_id
        if active_id is not None:
            with self._unit_of_work_factory() as uow:
                container = uow.containers.get(active_id)
                placement = uow.placements.get_for_container(active_id)
                if (
                    container is not None
                    and placement is not None
                    and container.lifecycle is ContainerLifecycle.DUE
                ):
                    uow.containers.save(
                        Container(
                            container.container_id,
                            lifecycle=ContainerLifecycle.VERIFIED,
                            active=container.active,
                        )
                    )
                    uow.commit()
        self._qa_active_container_id = None
        synchronized = self._controls.synchronize(stored.status.pose, self._placements())
        return self._status_view(synchronized)

    def qa_check_at_a(self, container_id: str) -> SimulatorStatusView:
        """QA-only Check step: move one installed Container to Base Position A."""

        placement, container = self._qa_installed_container(container_id)
        try:
            moved = self._device.move_carrier_slot_to_base_position(
                placement.carrier_slot,
                BasePosition.A,
            )
        except DeviceOperationError as error:
            raise ApplicationConflictError(str(error)) from error

        with self._unit_of_work_factory() as uow:
            uow.carousel.save(moved.pose)
            uow.containers.save(
                Container(
                    container.container_id,
                    lifecycle=ContainerLifecycle.DUE,
                    active=container.active,
                )
            )
            uow.commit()
        self._qa_active_container_id = container.container_id
        synchronized = self._controls.synchronize(moved.pose, self._placements())
        return self._status_view(synchronized)

    def qa_dispense_at_l(self, container_id: str) -> SimulatorStatusView:
        """QA-only Dispense step: move the checked Container to Base Position L."""

        placement, container = self._qa_installed_container(container_id)
        try:
            moved = self._device.move_carrier_slot_to_base_position(
                placement.carrier_slot,
                BasePosition.L,
            )
        except DeviceOperationError as error:
            raise ApplicationConflictError(str(error)) from error

        with self._unit_of_work_factory() as uow:
            uow.carousel.save(moved.pose)
            uow.containers.save(
                Container(
                    container.container_id,
                    lifecycle=ContainerLifecycle.DUE,
                    active=container.active,
                )
            )
            uow.commit()
        self._qa_active_container_id = container.container_id
        synchronized = self._controls.synchronize(moved.pose, self._placements())
        return self._status_view(synchronized)

    def qa_fail_check(self, container_id: str) -> SimulatorStatusView:
        """QA-only failed-dispense step; Container remains installed in ERROR."""

        placement, container = self._qa_installed_container(container_id)
        del placement
        status = self._device.get_status()
        with self._unit_of_work_factory() as uow:
            uow.containers.save(
                Container(
                    container.container_id,
                    lifecycle=ContainerLifecycle.ERROR,
                    active=container.active,
                )
            )
            uow.commit()
        self._qa_active_container_id = None
        synchronized = self._controls.synchronize(status.pose, self._placements())
        return self._status_view(synchronized)

    def qa_consume_or_timeout(self, container_id: str) -> SimulatorStatusView:
        """QA-only removal after a Dispense step; Store remains a separate QA step."""

        placement, _ = self._qa_installed_container(container_id)
        status = self._device.get_status()
        if status.pose.slot_at_position_l != placement.carrier_slot:
            raise ApplicationConflictError(
                f"Container {placement.container_id} must be at Base Position L before consumption."
            )
        return self._qa_remove_current_at_l(placement.container_id)

    def qa_remove(self, container_id: str) -> SimulatorStatusView:
        """QA-only manual Remove step: move a selected C-ID to L, then remove it."""

        placement, _ = self._qa_installed_container(container_id)
        try:
            moved = self._device.move_carrier_slot_to_base_position(
                placement.carrier_slot,
                BasePosition.L,
            )
        except DeviceOperationError as error:
            raise ApplicationConflictError(str(error)) from error
        self._persist_pose(moved.pose)
        self._controls.synchronize(moved.pose, self._placements())
        return self._qa_remove_current_at_l(placement.container_id)

    def _qa_installed_container(
        self,
        container_id: str,
    ) -> tuple[ContainerPlacement, Container]:
        try:
            normalized_id = Container(container_id).c_id
        except DomainValidationError as error:
            raise ApplicationValidationError(str(error)) from error

        with self._unit_of_work_factory() as uow:
            placement = uow.placements.get_for_container(normalized_id)
            container = uow.containers.get(normalized_id)
        if placement is None or container is None:
            raise ApplicationNotFoundError(f"Installed Container {normalized_id} was not found.")
        return placement, container

    def _qa_remove_current_at_l(self, container_id: str) -> SimulatorStatusView:
        placement, container = self._qa_installed_container(container_id)
        try:
            ejected = self._device.eject_carrier_slot_at_position_l(placement.carrier_slot)
        except DeviceOperationError as error:
            raise ApplicationConflictError(str(error)) from error

        with self._unit_of_work_factory() as uow:
            uow.placements.delete_for_container(container.container_id)
            uow.containers.save(
                Container(
                    container.container_id,
                    lifecycle=ContainerLifecycle.REMOVED,
                    active=container.active,
                )
            )
            uow.carousel.save(ejected.pose)
            uow.commit()

        self._qa_active_container_id = None
        self._controls.synchronize(ejected.pose, self._placements())
        cleared = self._controls.force_handoff_state(PositionLHandoffState.EMPTY)
        return self._status_view(cleared)

    def inject_fault(self, fault: str) -> SimulatorStatusView:
        try:
            fault_value = DeviceFault(fault.upper())
        except ValueError as error:
            raise ApplicationValidationError(f"Unknown simulator fault: {fault}") from error
        return self._status_view(self._controls.inject_fault(fault_value))

    def force_handoff_state(self, state: str) -> SimulatorStatusView:
        normalized = state.upper()
        if normalized == "AUTO":
            forced_state = None
        else:
            try:
                forced_state = PositionLHandoffState(normalized)
            except ValueError as error:
                raise ApplicationValidationError(f"Unknown Slot-L state: {state}") from error
        return self._status_view(self._controls.force_handoff_state(forced_state))

    def recover(self) -> SimulatorStatusView:
        return self._status_view(self._device.recover())

    def reset_all(self) -> SimulatorStatusView:
        """Reset development data and return an empty simulator to HOME/READY."""

        if self._reset_persistent_state is None:
            raise ApplicationConflictError(
                "Development data reset is not configured for this application."
            )

        self._reset_persistent_state()
        self._qa_active_container_id = None
        self._controls.force_handoff_state(None)
        self._device.recover()
        homed = self._device.home()
        synchronized = self._controls.synchronize(CarouselPose.home(), ())

        # ``home`` establishes the physical reference while ``synchronize`` clears
        # stale placement/presence state. Preserve the HOME/READY pose in memory but
        # intentionally do not persist carousel_state: the reset database remains
        # empty except for schema metadata.
        if synchronized.pose != homed.pose:
            raise ApplicationConflictError(
                "Simulator failed to reconcile to the HOME pose during reset."
            )
        return self._status_view(synchronized)
