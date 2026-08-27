"""Secure V4 storage planning for the rotating carrier.

PrototypeDesignV4's Store rows park the carrier by finding the longest contiguous
range of empty *fixed base slots*. The carrier position currently aligned with the
start of that range is rotated to Base Position L. This keeps the Slot-L carrier position
empty in every stable stored state while preserving all C-ID-to-Carrier Slot
relationships.
"""

from collections.abc import Callable, Sequence
from dataclasses import dataclass
from enum import StrEnum

from medicine_dispenser.application.errors import ApplicationConflictError
from medicine_dispenser.application.service import UnitOfWorkFactory
from medicine_dispenser.domain.enums import BasePosition
from medicine_dispenser.domain.models import (
    CARRIER_SLOT_COUNT,
    CarouselPose,
    CarrierSlot,
    ContainerPlacement,
)
from medicine_dispenser.ports.device_port import DeviceOperationError, DevicePort, DeviceStatus


class StorageDirection(StrEnum):
    """Direction selected for a secure-storage parking movement."""

    NONE = "NONE"
    CLOCKWISE = "CW"
    COUNTER_CLOCKWISE = "CCW"


@dataclass(frozen=True, slots=True)
class EmptySlotRun:
    """One maximal circular run of empty fixed base slots."""

    start_slot: BasePosition
    slots: tuple[BasePosition, ...]
    target_slot: CarrierSlot

    @property
    def length(self) -> int:
        return len(self.slots)


@dataclass(frozen=True, slots=True)
class StoragePlan:
    """Deterministic plan that parks an empty carrier position at Base Position L."""

    run: EmptySlotRun
    direction: StorageDirection
    steps: int

    @property
    def target_slot_at_l(self) -> CarrierSlot:
        return self.run.target_slot

    @property
    def target_position_at_l(self) -> CarrierSlot:
        """Historical M0-M6 compatibility alias."""
        return self.target_slot_at_l


@dataclass(frozen=True, slots=True)
class StorageExecution:
    """Result of executing one secure-storage plan."""

    plan: StoragePlan
    status: DeviceStatus


PersistenceChangedCallback = Callable[[], None]


def _occupied_indices(placements: Sequence[ContainerPlacement]) -> frozenset[int]:
    return frozenset(item.carrier_slot.index for item in placements)


def slot_l_is_empty(
    pose: CarouselPose,
    placements: Sequence[ContainerPlacement],
) -> bool:
    """Return whether the rotating position aligned with Base Position L is unoccupied."""

    occupied = _occupied_indices(placements)
    return pose.slot_at_position_l.index not in occupied


def _empty_slots(
    pose: CarouselPose,
    placements: Sequence[ContainerPlacement],
) -> tuple[bool, ...]:
    occupied = _occupied_indices(placements)
    return tuple(
        pose.slot_at_base_position(position).index not in occupied for position in BasePosition
    )


def _maximal_empty_runs(
    pose: CarouselPose,
    placements: Sequence[ContainerPlacement],
) -> tuple[EmptySlotRun, ...]:
    empty = _empty_slots(pose, placements)
    count = len(empty)

    if not any(empty):
        return ()

    # An entirely empty carrier has no unique range boundary. The shortest-travel
    # interpretation is to keep the current empty Carrier Slot at L.
    if all(empty):
        return (
            EmptySlotRun(
                start_slot=BasePosition.L,
                slots=tuple(BasePosition),
                target_slot=pose.slot_at_position_l,
            ),
        )

    runs: list[EmptySlotRun] = []
    for index, is_empty in enumerate(empty):
        if not is_empty or empty[(index - 1) % count]:
            continue

        slot_indices: list[int] = []
        cursor = index
        while empty[cursor]:
            slot_indices.append(cursor)
            cursor = (cursor + 1) % count
            if cursor == index:
                break

        slots = tuple(BasePosition.from_index(slot_index) for slot_index in slot_indices)
        start_slot = slots[0]
        runs.append(
            EmptySlotRun(
                start_slot=start_slot,
                slots=slots,
                target_slot=pose.slot_at_base_position(start_slot),
            )
        )

    return tuple(runs)


def _movement_to_target(
    pose: CarouselPose,
    target: CarrierSlot,
) -> tuple[int, StorageDirection]:
    current = pose.slot_at_position_l
    clockwise = (target.index - current.index) % CARRIER_SLOT_COUNT
    counter_clockwise = (current.index - target.index) % CARRIER_SLOT_COUNT

    if clockwise == 0:
        return 0, StorageDirection.NONE
    if clockwise <= counter_clockwise:
        return clockwise, StorageDirection.CLOCKWISE
    return counter_clockwise, StorageDirection.COUNTER_CLOCKWISE


def plan_secure_storage(
    pose: CarouselPose,
    placements: Sequence[ContainerPlacement],
) -> StoragePlan | None:
    """Plan the V4 Store operation from the current occupancy and pose.

    Selection policy:
    1. longest contiguous circular range of empty fixed base slots;
    2. if tied, fewest 30-degree movements to put the range start at Base Position L;
    3. if still tied, prefer clockwise movement;
    4. if still tied, lower fixed-slot order A..L.

    The selected target is always empty, therefore a completed plan always leaves
    Base Position L aligned with an empty rotating position.
    """

    runs = _maximal_empty_runs(pose, placements)
    if not runs:
        return None

    candidates: list[tuple[tuple[int, int, int, int], StoragePlan]] = []
    for run in runs:
        steps, direction = _movement_to_target(pose, run.target_slot)
        direction_rank = (
            0
            if direction
            in {
                StorageDirection.NONE,
                StorageDirection.CLOCKWISE,
            }
            else 1
        )
        rank = (-run.length, steps, direction_rank, run.start_slot.position_index)
        candidates.append(
            (
                rank,
                StoragePlan(
                    run=run,
                    direction=direction,
                    steps=steps,
                ),
            )
        )

    return min(candidates, key=lambda item: item[0])[1]


def require_secure_storage_plan(
    pose: CarouselPose,
    placements: Sequence[ContainerPlacement],
) -> StoragePlan:
    """Return a valid plan or raise the product-level operational-full error."""

    plan = plan_secure_storage(pose, placements)
    if plan is None:
        raise ApplicationConflictError(
            "Carousel is full for secure storage; loading another container "
            "would leave no empty rotating position for Base Position L."
        )
    return plan


def execute_secure_storage(
    *,
    unit_of_work_factory: UnitOfWorkFactory,
    device: DevicePort,
    on_persistence_changed: PersistenceChangedCallback | None = None,
) -> StorageExecution:
    """Execute the deterministic Store plan and persist the resulting pose."""

    if on_persistence_changed is not None:
        on_persistence_changed()

    status = device.get_status()
    with unit_of_work_factory() as uow:
        placements = tuple(uow.placements.list_all())

    plan = require_secure_storage_plan(status.pose, placements)

    try:
        for _ in range(plan.steps):
            if plan.direction is StorageDirection.CLOCKWISE:
                status = device.rotate_clockwise()
            elif plan.direction is StorageDirection.COUNTER_CLOCKWISE:
                status = device.rotate_counter_clockwise()
            else:
                break
    except DeviceOperationError as error:
        raise ApplicationConflictError(f"Secure storage movement failed: {error}") from error

    with unit_of_work_factory() as uow:
        placements_after = tuple(uow.placements.list_all())
        if not slot_l_is_empty(status.pose, placements_after):
            raise ApplicationConflictError(
                "Secure storage invariant failed: Base Position L is occupied after parking."
            )
        if status.pose.slot_at_position_l != plan.target_slot_at_l:
            raise ApplicationConflictError(
                "Secure storage movement ended at an unexpected carousel pose."
            )
        uow.carousel.save(status.pose)
        uow.commit()

    if on_persistence_changed is not None:
        on_persistence_changed()
        status = device.get_status()

    return StorageExecution(plan=plan, status=status)
