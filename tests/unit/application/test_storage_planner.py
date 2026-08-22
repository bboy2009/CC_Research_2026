"""PrototypeDesignV4 longest-empty-range secure storage algorithm tests."""

from medicine_dispenser.application.storage_planner import (
    StorageDirection,
    plan_secure_storage,
    slot_l_is_empty,
)
from medicine_dispenser.domain.enums import Station
from medicine_dispenser.domain.models import (
    CarouselPose,
    CarrierPosition,
    CompartmentPlacement,
)


def _placements(values: dict[str, int]) -> tuple[CompartmentPlacement, ...]:
    return tuple(
        CompartmentPlacement(
            compartment_id=compartment_id,
            carrier_position=CarrierPosition(position),
        )
        for compartment_id, position in sorted(values.items())
    )


def _move_position_to_slot(
    pose: CarouselPose,
    position: CarrierPosition,
    station: Station,
) -> CarouselPose:
    del pose  # Target pose is absolute for one P-position/fixed-slot alignment.
    offset_from_l = (station.station_index - Station.L.station_index) % 12
    return CarouselPose(position.shifted(-offset_from_l))


def _store(pose: CarouselPose, values: dict[str, int]) -> CarouselPose:
    placements = _placements(values)
    plan = plan_secure_storage(pose, placements)
    assert plan is not None
    stored = CarouselPose(plan.target_position_at_l)
    assert slot_l_is_empty(stored, placements)
    return stored


def test_tie_break_prefers_shortest_then_clockwise() -> None:
    pose = CarouselPose.home()
    # Empty ranges B-C and H-I both have length 2. From HOME, the start of B is
    # P3 (2 CW steps); the start of H is P9 (4 CCW steps), therefore B wins.
    occupied_positions = {1, 2, 5, 6, 7, 8, 11, 12}
    values = {
        f"C-{index}": position for index, position in enumerate(sorted(occupied_positions), start=1)
    }
    plan = plan_secure_storage(pose, _placements(values))
    assert plan is not None
    assert plan.run.start_slot is Station.B
    assert plan.steps == 2
    assert plan.direction is StorageDirection.CLOCKWISE


def test_v4_scenarios_01_through_26_end_in_expected_secure_storage_pose() -> None:
    """Replay the occupancy-changing V4 scenario families with the corrected C1 row."""

    pose = CarouselPose.home()
    values: dict[str, int] = {}
    assert pose.position_at_slot_l.index == 1
    assert slot_l_is_empty(pose, _placements(values))

    def insert(compartment_id: str, expected_store_position: int) -> None:
        nonlocal pose
        target = pose.position_at_slot_l.index
        values[compartment_id] = target
        pose = _store(pose, values)
        assert pose.position_at_slot_l.index == expected_store_position

    def check(compartment_id: str) -> None:
        nonlocal pose
        pose = _move_position_to_slot(
            pose,
            CarrierPosition(values[compartment_id]),
            Station.A,
        )

    def dispense_and_consume(compartment_id: str, expected_store_position: int) -> None:
        nonlocal pose
        position = CarrierPosition(values[compartment_id])
        pose = _move_position_to_slot(pose, position, Station.L)
        del values[compartment_id]
        pose = _store(pose, values)
        assert pose.position_at_slot_l.index == expected_store_position

    def failed_dispense(compartment_id: str, expected_store_position: int) -> None:
        nonlocal pose
        check(compartment_id)
        # Failed compartment remains physically installed. Store only changes pose.
        pose = _store(pose, values)
        assert pose.position_at_slot_l.index == expected_store_position

    def remove(compartment_id: str, expected_store_position: int) -> None:
        nonlocal pose
        position = CarrierPosition(values[compartment_id])
        pose = _move_position_to_slot(pose, position, Station.L)
        del values[compartment_id]
        pose = _store(pose, values)
        assert pose.position_at_slot_l.index == expected_store_position

    # 02-06: initial load/store progression.
    insert("C-1", 2)
    insert("C-2", 3)
    insert("C-3", 4)
    insert("C-4", 5)
    insert("C-5", 6)

    # 07-09: dispense/consume first three compartments. P6 remains the selected
    # boundary of the longest empty range after every Store.
    check("C-1")
    dispense_and_consume("C-1", 6)
    check("C-2")
    dispense_and_consume("C-2", 6)
    check("C-3")
    dispense_and_consume("C-3", 6)

    # 10-11: returned C1/C2 occupy new positions.
    insert("C-1", 7)
    insert("C-2", 8)

    # 12: C4 fails and remains installed; Store parks P8 at L.
    failed_dispense("C-4", 8)

    # 13: C5 succeeds and leaves the carrier.
    check("C-5")
    dispense_and_consume("C-5", 8)

    # 14-16: load C6-C8.
    insert("C-6", 9)
    insert("C-7", 10)
    insert("C-8", 11)

    # 17: returned C1 fails and remains installed.
    failed_dispense("C-1", 11)

    # 18-21: load C9, C5, C11, C3.
    insert("C-9", 12)
    insert("C-5", 1)
    insert("C-11", 2)
    insert("C-3", 3)

    # 22-23: manually remove failed C4/C1 and re-store.
    remove("C-4", 3)
    remove("C-1", 3)

    # 24-26: reinsert C4, corrected row 25 C1, then C10.
    insert("C-4", 4)
    insert("C-1", 5)
    insert("C-10", 6)

    assert len(values) == 11
    assert 6 not in values.values()
    assert pose.position_at_slot_l.index == 6
    assert slot_l_is_empty(pose, _placements(values))
    assert values == {
        "C-11": 1,
        "C-3": 2,
        "C-4": 3,
        "C-1": 4,
        "C-10": 5,
        "C-2": 7,
        "C-6": 8,
        "C-7": 9,
        "C-8": 10,
        "C-9": 11,
        "C-5": 12,
    }


def test_no_storage_plan_exists_when_all_twelve_positions_are_occupied() -> None:
    pose = CarouselPose.home()
    values = {f"C-{index}": index for index in range(1, 13)}
    assert plan_secure_storage(pose, _placements(values)) is None
