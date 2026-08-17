"""Application service coordinating M2 simulator controls and SQLite state."""

from dataclasses import dataclass

from medicine_dispenser.application.errors import (
    ApplicationConflictError,
    ApplicationNotFoundError,
    ApplicationValidationError,
)
from medicine_dispenser.application.service import UnitOfWorkFactory
from medicine_dispenser.domain.enums import CompartmentLifecycle, Station, StationLHandoffState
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
    """Read model for the development dashboard and controls."""

    state: str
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
    ) -> None:
        self._unit_of_work_factory = unit_of_work_factory
        self._device = device
        self._controls = controls

    def initialize_from_persistence(self) -> SimulatorStatusView:
        """Load persisted pose and placements into the in-process simulator."""

        with self._unit_of_work_factory() as uow:
            pose = uow.carousel.get() or CarouselPose(CarrierPosition(1))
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

    def move(
        self,
        *,
        position: int,
        station: str,
    ) -> SimulatorStatusView:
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
        status = self._device.get_status()
        if status.state is not DeviceState.READY:
            raise ApplicationConflictError(
                "Device must be homed and READY before simulated insertion."
            )
        if status.handoff_state is not StationLHandoffState.EMPTY:
            raise ApplicationConflictError(
                "Station L must be EMPTY before inserting a compartment."
            )

        try:
            normalized_id = RemovableCompartment(compartment_id).c_id
        except DomainValidationError as error:
            raise ApplicationValidationError(str(error)) from error

        target_position = status.pose.position_at_station(Station.L)

        with self._unit_of_work_factory() as uow:
            placements = tuple(uow.placements.list_all())
            if len(placements) >= MAX_OPERATIONAL_COMPARTMENTS:
                raise ApplicationConflictError(
                    "Maximum 11 operational compartments are already installed."
                )
            if any(placement.carrier_position == target_position for placement in placements):
                raise ApplicationConflictError(
                    f"{target_position.code} at Station L is already occupied."
                )
            if uow.placements.get_for_compartment(normalized_id) is not None:
                raise ApplicationConflictError(f"Compartment {normalized_id} is already installed.")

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

        placements = self._placements()
        synchronized = self._controls.synchronize(status.pose, placements)
        return self._status_view(synchronized)

    def remove_compartment(self) -> SimulatorStatusView:
        status = self._device.get_status()
        if status.state is not DeviceState.READY:
            raise ApplicationConflictError(
                "Device must be homed and READY before simulated removal."
            )
        if status.handoff_state is not StationLHandoffState.FULLY_PRESENT:
            raise ApplicationConflictError(
                "No fully-present compartment is available at Station L."
            )

        target_position = status.pose.position_at_station(Station.L)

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
                raise ApplicationNotFoundError(
                    "No persisted compartment is aligned with Station L."
                )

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

        placements = self._placements()
        synchronized = self._controls.synchronize(status.pose, placements)
        return self._status_view(synchronized)

    def inject_fault(self, fault: str) -> SimulatorStatusView:
        try:
            fault_value = DeviceFault(fault.upper())
        except ValueError as error:
            raise ApplicationValidationError(f"Unknown simulator fault: {fault}") from error

        status = self._controls.inject_fault(fault_value)
        return self._status_view(status)

    def force_handoff_state(self, state: str) -> SimulatorStatusView:
        normalized = state.upper()
        if normalized == "AUTO":
            forced_state = None
        else:
            try:
                forced_state = StationLHandoffState(normalized)
            except ValueError as error:
                raise ApplicationValidationError(f"Unknown Station-L state: {state}") from error

        status = self._controls.force_handoff_state(forced_state)
        return self._status_view(status)

    def recover(self) -> SimulatorStatusView:
        return self._status_view(self._device.recover())
