"""M6 SerialDeviceAdapter tests against the protocol-accurate firmware simulator."""

import pytest

from medicine_dispenser.adapters.device import (
    FirmwareProtocolSimulator,
    FirmwareSimulatorControls,
    FirmwareSimulatorTransport,
    SerialDeviceAdapter,
)
from medicine_dispenser.domain.enums import Station, StationLHandoffState
from medicine_dispenser.domain.models import CarouselPose, CarrierPosition
from medicine_dispenser.ports import DeviceOperationError, DeviceState


def _build() -> tuple[
    SerialDeviceAdapter,
    FirmwareSimulatorControls,
    FirmwareSimulatorTransport,
]:
    firmware = FirmwareProtocolSimulator()
    transport = FirmwareSimulatorTransport(firmware)
    device = SerialDeviceAdapter(transport=transport, response_timeout_seconds=0.1)
    controls = FirmwareSimulatorControls(firmware)
    controls.synchronize(CarouselPose.home(), ())
    return device, controls, transport


def test_serial_adapter_exercises_home_index_move_light_and_status() -> None:
    device, _, _ = _build()

    initial = device.get_status()
    assert initial.state is DeviceState.POWER_ON

    home = device.home()
    assert home.homed is True
    assert home.pose.position_at_slot_l == CarrierPosition(1)

    clockwise = device.rotate_clockwise()
    assert clockwise.pose.position_at_slot_l == CarrierPosition(2)

    moved = device.move_position_to_station(CarrierPosition(5), Station.A)
    assert moved.pose.position_at_station(Station.A) == CarrierPosition(5)

    lit = device.light_on()
    assert lit.lights_on is True
    assert device.light_off().lights_on is False


def test_firmware_rejects_motion_when_slot_l_is_unsafe_partial() -> None:
    device, controls, _ = _build()
    device.home()
    controls.force_handoff_state(StationLHandoffState.UNSAFE_PARTIAL)

    with pytest.raises(DeviceOperationError, match="partially occupied"):
        device.rotate_clockwise()


def test_disconnect_requires_status_reestablishment_before_new_motion() -> None:
    device, _, transport = _build()
    device.home()
    transport.disconnect()

    with pytest.raises(DeviceOperationError, match="Serial transport failure"):
        device.rotate_clockwise()

    transport.reconnect()
    with pytest.raises(DeviceOperationError, match="status is not established"):
        device.rotate_clockwise()

    status = device.get_status()
    assert status.homed is True
    assert device.rotate_clockwise().state is DeviceState.READY


def test_missing_done_response_invalidates_trusted_status() -> None:
    device, _, transport = _build()
    device.home()
    transport.drop_next_done()

    with pytest.raises(DeviceOperationError, match="Timed out"):
        device.rotate_clockwise()

    assert device.status_established is False


def test_wrong_request_id_invalidates_trusted_status() -> None:
    device, _, transport = _build()
    device.home()
    transport.corrupt_next_response_id()

    with pytest.raises(DeviceOperationError, match="does not match"):
        device.rotate_clockwise()

    assert device.status_established is False
