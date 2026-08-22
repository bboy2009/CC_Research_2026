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
    CompartmentLifecycle,
    ScheduledDoseState,
    Station,
    StationLHandoffState,
)
from medicine_dispenser.domain.errors import DomainValidationError
from medicine_dispenser.domain.models import (
    MAX_OPERATIONAL_COMPARTMENTS,
    CarouselPose,
    CarrierPosition,
    CompartmentPlacement,
    RemovableCompartment,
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
    position_at_slot_l: int
    position_at_station_a: int
    station_l_position: int
    station_l_state: str
    station_l_compartment_id: str | None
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
        self._qa_active_compartment_id: str | None = None

    def initialize_from_persistence(self) -> SimulatorStatusView:
        with self._unit_of_work_factory() as uow:
            pose = uow.carousel.get() or CarouselPose.home()
            placements = tuple(uow.placements.list_all())
        self._controls.synchronize(pose, placements)
        return self.status()

    def _placements(self) -> tuple[CompartmentPlacement, ...]:
        with self._unit_of_work_factory() as uow:
            return tuple(uow.placements.list_all())

    def _status_view(self, status: DeviceStatus) -> SimulatorStatusView:
        placements = self._placements()
        position_at_l = status.pose.position_at_station(Station.L)
        compartment_id = next(
            (
                placement.compartment_id
                for placement in placements
                if placement.carrier_position == position_at_l
            ),
            None,
        )
        return SimulatorStatusView(
            state=status.state.value,
            position_at_slot_l=status.pose.position_at_slot_l.index,
            position_at_station_a=status.pose.position_at_station_a.index,
            station_l_position=position_at_l.index,
            station_l_state=status.handoff_state.value,
            station_l_compartment_id=compartment_id,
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

    def move(self, *, position: int, station: str) -> SimulatorStatusView:
        try:
            target_position = CarrierPosition(position)
            target_station = Station(station.upper())
            status = self._device.move_position_to_station(
                target_position,
                target_station,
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

    def insert_compartment(self, compartment_id: str) -> SimulatorStatusView:
        """Insert at Slot L, then park using the longest-empty-range Store rule."""

        status = self._device.get_status()
        if status.state is not DeviceState.READY:
            raise ApplicationConflictError("Device must be homed and READY before insertion.")
        if status.handoff_state in {
            StationLHandoffState.UNSAFE_PARTIAL,
            StationLHandoffState.UNKNOWN,
        }:
            raise ApplicationConflictError(
                f"Slot L is not safe for insertion: {status.handoff_state.value}."
            )

        try:
            normalized_id = RemovableCompartment(compartment_id).c_id
        except DomainValidationError as error:
            raise ApplicationValidationError(str(error)) from error

        target_position = status.pose.position_at_station(Station.L)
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

            if len(placements) >= MAX_OPERATIONAL_COMPARTMENTS:
                raise ApplicationConflictError(
                    "Carousel is operationally full for secure storage. "
                    "Loading another compartment would consume the empty "
                    "Slot-L storage reserve."
                )
            if any(item.carrier_position == target_position for item in placements):
                raise ApplicationConflictError(f"{target_position.code} at Slot L is occupied.")
            if status.handoff_state is StationLHandoffState.FULLY_PRESENT:
                if unresolved_access:
                    raise ApplicationConflictError(
                        "Slot L/access state is occupied by an unresolved dispensed dose."
                    )
                # A FULLY_PRESENT state without carrier occupancy or an unresolved
                # dispense is stale simulator evidence. Reconcile it to automatic
                # occupancy before committing the new load.
                self._controls.force_handoff_state(None)
            if uow.placements.get_for_compartment(normalized_id) is not None:
                raise ApplicationConflictError(f"Compartment {normalized_id} is already installed.")

            proposed_placements = placements + (
                CompartmentPlacement(
                    compartment_id=normalized_id,
                    carrier_position=target_position,
                ),
            )
            # Security invariant: accept the physical insertion only when a valid
            # stable Store pose remains possible with an empty P-position at Slot L.
            require_secure_storage_plan(status.pose, proposed_placements)

            compartment = uow.compartments.get(normalized_id)
            if compartment is None:
                compartment = RemovableCompartment(normalized_id)
            elif compartment.lifecycle is CompartmentLifecycle.REMOVED:
                compartment = RemovableCompartment(
                    normalized_id,
                    lifecycle=CompartmentLifecycle.RETURNED,
                    active=compartment.active,
                )

            uow.compartments.save(compartment)
            uow.placements.save(
                CompartmentPlacement(
                    compartment_id=normalized_id,
                    carrier_position=target_position,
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

    def eject_compartment(self) -> SimulatorStatusView:
        """Eject/remove the compartment at Slot L and leave the carrier access empty."""

        status = self._device.get_status()
        if status.state is not DeviceState.READY:
            raise ApplicationConflictError("Device must be homed and READY before ejection.")
        target_position = status.pose.position_at_station(Station.L)

        try:
            ejected = self._device.eject_position_at_l(target_position)
        except DeviceOperationError as error:
            raise ApplicationConflictError(str(error)) from error

        with self._unit_of_work_factory() as uow:
            placement = next(
                (
                    item
                    for item in uow.placements.list_all()
                    if item.carrier_position == target_position
                ),
                None,
            )
            if placement is None:
                raise ApplicationNotFoundError("No persisted compartment is aligned with Slot L.")
            compartment = uow.compartments.get(placement.compartment_id)
            if compartment is None:
                raise ApplicationNotFoundError(
                    f"Compartment {placement.compartment_id} was not found."
                )
            uow.placements.delete_for_compartment(placement.compartment_id)
            uow.compartments.save(
                RemovableCompartment(
                    compartment.c_id,
                    lifecycle=CompartmentLifecycle.REMOVED,
                    active=compartment.active,
                )
            )
            uow.commit()

        # Manual V4b EJECT means the compartment has been removed from the rotating
        # carrier/user-access slot. Reconcile to persisted occupancy and explicitly
        # return the simulated Slot-L access state to EMPTY instead of leaving a stale
        # FULLY_PRESENT override behind.
        self._controls.synchronize(ejected.pose, self._placements())
        self._controls.force_handoff_state(StationLHandoffState.EMPTY)
        stored = execute_secure_storage(
            unit_of_work_factory=self._unit_of_work_factory,
            device=self._device,
        )
        return self._status_view(stored.status)

    def remove_compartment(self) -> SimulatorStatusView:
        """Legacy maintenance removal used by M2/M3 tests and refill scenarios."""

        return self.eject_compartment()

    def qa_insert_only(self, compartment_id: str) -> SimulatorStatusView:
        """QA-only transient Insert step without the automatic Store movement."""

        status = self._device.get_status()
        if not status.homed or status.state is not DeviceState.READY:
            raise ApplicationConflictError("Device must be homed and READY before QA insertion.")
        if status.handoff_state in {
            StationLHandoffState.UNSAFE_PARTIAL,
            StationLHandoffState.UNKNOWN,
        }:
            raise ApplicationConflictError(
                f"Slot L is not safe for QA insertion: {status.handoff_state.value}."
            )

        try:
            normalized_id = RemovableCompartment(compartment_id).c_id
        except DomainValidationError as error:
            raise ApplicationValidationError(str(error)) from error

        target_position = status.pose.position_at_slot_l
        with self._unit_of_work_factory() as uow:
            placements = tuple(uow.placements.list_all())
            if any(item.carrier_position == target_position for item in placements):
                raise ApplicationConflictError(f"{target_position.code} at Slot L is occupied.")
            if uow.placements.get_for_compartment(normalized_id) is not None:
                raise ApplicationConflictError(f"Compartment {normalized_id} is already installed.")

            proposed = placements + (
                CompartmentPlacement(
                    compartment_id=normalized_id,
                    carrier_position=target_position,
                ),
            )
            require_secure_storage_plan(status.pose, proposed)

            existing = uow.compartments.get(normalized_id)
            active = True if existing is None else existing.active
            uow.compartments.save(
                RemovableCompartment(
                    normalized_id,
                    lifecycle=CompartmentLifecycle.DUE,
                    active=active,
                )
            )
            uow.placements.save(
                CompartmentPlacement(
                    compartment_id=normalized_id,
                    carrier_position=target_position,
                )
            )
            uow.carousel.save(status.pose)
            uow.commit()

        self._qa_active_compartment_id = normalized_id
        synchronized = self._controls.synchronize(status.pose, self._placements())
        return self._status_view(synchronized)

    def qa_store(self) -> SimulatorStatusView:
        """QA-only explicit Store step using the production storage planner."""

        stored = execute_secure_storage(
            unit_of_work_factory=self._unit_of_work_factory,
            device=self._device,
        )
        active_id = self._qa_active_compartment_id
        if active_id is not None:
            with self._unit_of_work_factory() as uow:
                compartment = uow.compartments.get(active_id)
                placement = uow.placements.get_for_compartment(active_id)
                if (
                    compartment is not None
                    and placement is not None
                    and compartment.lifecycle is CompartmentLifecycle.DUE
                ):
                    uow.compartments.save(
                        RemovableCompartment(
                            compartment.c_id,
                            lifecycle=CompartmentLifecycle.VERIFIED,
                            active=compartment.active,
                        )
                    )
                    uow.commit()
        self._qa_active_compartment_id = None
        synchronized = self._controls.synchronize(stored.status.pose, self._placements())
        return self._status_view(synchronized)

    def qa_check_at_a(self, compartment_id: str) -> SimulatorStatusView:
        """QA-only Check step: move one installed C-ID to Slot A and highlight it."""

        placement, compartment = self._qa_installed_compartment(compartment_id)
        try:
            moved = self._device.move_position_to_station(
                placement.carrier_position,
                Station.A,
            )
        except DeviceOperationError as error:
            raise ApplicationConflictError(str(error)) from error

        with self._unit_of_work_factory() as uow:
            uow.carousel.save(moved.pose)
            uow.compartments.save(
                RemovableCompartment(
                    compartment.c_id,
                    lifecycle=CompartmentLifecycle.DUE,
                    active=compartment.active,
                )
            )
            uow.commit()
        self._qa_active_compartment_id = compartment.c_id
        synchronized = self._controls.synchronize(moved.pose, self._placements())
        return self._status_view(synchronized)

    def qa_dispense_at_l(self, compartment_id: str) -> SimulatorStatusView:
        """QA-only Dispense step: move the checked compartment to Slot L."""

        placement, compartment = self._qa_installed_compartment(compartment_id)
        try:
            moved = self._device.move_position_to_station(
                placement.carrier_position,
                Station.L,
            )
        except DeviceOperationError as error:
            raise ApplicationConflictError(str(error)) from error

        with self._unit_of_work_factory() as uow:
            uow.carousel.save(moved.pose)
            uow.compartments.save(
                RemovableCompartment(
                    compartment.c_id,
                    lifecycle=CompartmentLifecycle.DUE,
                    active=compartment.active,
                )
            )
            uow.commit()
        self._qa_active_compartment_id = compartment.c_id
        synchronized = self._controls.synchronize(moved.pose, self._placements())
        return self._status_view(synchronized)

    def qa_fail_check(self, compartment_id: str) -> SimulatorStatusView:
        """QA-only failed-dispense step; compartment remains installed in ERROR."""

        placement, compartment = self._qa_installed_compartment(compartment_id)
        del placement
        status = self._device.get_status()
        with self._unit_of_work_factory() as uow:
            uow.compartments.save(
                RemovableCompartment(
                    compartment.c_id,
                    lifecycle=CompartmentLifecycle.ERROR,
                    active=compartment.active,
                )
            )
            uow.commit()
        self._qa_active_compartment_id = None
        synchronized = self._controls.synchronize(status.pose, self._placements())
        return self._status_view(synchronized)

    def qa_consume_or_timeout(self, compartment_id: str) -> SimulatorStatusView:
        """QA-only removal after a Dispense step; Store remains a separate QA step."""

        placement, _ = self._qa_installed_compartment(compartment_id)
        status = self._device.get_status()
        if status.pose.position_at_slot_l != placement.carrier_position:
            raise ApplicationConflictError(
                f"Compartment {placement.compartment_id} must be at Slot L before consumption."
            )
        return self._qa_remove_current_at_l(placement.compartment_id)

    def qa_remove(self, compartment_id: str) -> SimulatorStatusView:
        """QA-only manual Remove step: move a selected C-ID to L, then remove it."""

        placement, _ = self._qa_installed_compartment(compartment_id)
        try:
            moved = self._device.move_position_to_station(
                placement.carrier_position,
                Station.L,
            )
        except DeviceOperationError as error:
            raise ApplicationConflictError(str(error)) from error
        self._persist_pose(moved.pose)
        self._controls.synchronize(moved.pose, self._placements())
        return self._qa_remove_current_at_l(placement.compartment_id)

    def _qa_installed_compartment(
        self,
        compartment_id: str,
    ) -> tuple[CompartmentPlacement, RemovableCompartment]:
        try:
            normalized_id = RemovableCompartment(compartment_id).c_id
        except DomainValidationError as error:
            raise ApplicationValidationError(str(error)) from error

        with self._unit_of_work_factory() as uow:
            placement = uow.placements.get_for_compartment(normalized_id)
            compartment = uow.compartments.get(normalized_id)
        if placement is None or compartment is None:
            raise ApplicationNotFoundError(f"Installed compartment {normalized_id} was not found.")
        return placement, compartment

    def _qa_remove_current_at_l(self, compartment_id: str) -> SimulatorStatusView:
        placement, compartment = self._qa_installed_compartment(compartment_id)
        try:
            ejected = self._device.eject_position_at_l(placement.carrier_position)
        except DeviceOperationError as error:
            raise ApplicationConflictError(str(error)) from error

        with self._unit_of_work_factory() as uow:
            uow.placements.delete_for_compartment(compartment.c_id)
            uow.compartments.save(
                RemovableCompartment(
                    compartment.c_id,
                    lifecycle=CompartmentLifecycle.REMOVED,
                    active=compartment.active,
                )
            )
            uow.carousel.save(ejected.pose)
            uow.commit()

        self._qa_active_compartment_id = None
        self._controls.synchronize(ejected.pose, self._placements())
        cleared = self._controls.force_handoff_state(StationLHandoffState.EMPTY)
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
                forced_state = StationLHandoffState(normalized)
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
        self._qa_active_compartment_id = None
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
