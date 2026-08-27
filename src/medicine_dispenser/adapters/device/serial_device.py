"""DevicePort implementation over the versioned M6 serial protocol."""

from __future__ import annotations

from itertools import count

from medicine_dispenser.adapters.device.serial_protocol import (
    PROTOCOL_VERSION,
    ProtocolCommand,
    ProtocolDecodeError,
    ProtocolRequest,
    ProtocolResponse,
    ProtocolResponseType,
    decode_response,
    encode_request,
)
from medicine_dispenser.adapters.device.serial_transport import (
    SerialLineTransport,
    SerialTransportError,
)
from medicine_dispenser.domain.enums import BasePosition, PositionLHandoffState
from medicine_dispenser.domain.models import CarouselPose, CarrierSlot
from medicine_dispenser.ports.device_port import (
    DeviceFault,
    DeviceOperationError,
    DeviceState,
    DeviceStatus,
    PhysicalTrustState,
)


class SerialDeviceAdapter:
    """Translate DevicePort operations into request-correlated serial commands."""

    def __init__(
        self,
        *,
        transport: SerialLineTransport,
        response_timeout_seconds: float = 2.0,
    ) -> None:
        if response_timeout_seconds <= 0:
            raise ValueError("response_timeout_seconds must be greater than zero.")
        self._transport = transport
        self._response_timeout_seconds = response_timeout_seconds
        self._request_numbers = count(1)
        self._status_established = False

    @property
    def status_established(self) -> bool:
        return self._status_established

    def reconnect(self) -> DeviceStatus:
        try:
            self._transport.reconnect()
        except SerialTransportError as error:
            self._status_established = False
            raise DeviceOperationError(str(error)) from error
        self._status_established = False
        return self.get_status()

    def close(self) -> None:
        self._transport.close()
        self._status_established = False

    def home(self) -> DeviceStatus:
        status = self._execute(ProtocolCommand.HOME, require_status=False)
        self._status_established = True
        return status

    def get_status(self) -> DeviceStatus:
        status = self._execute(ProtocolCommand.STATUS, require_status=False)
        self._status_established = True
        return status

    def move_carrier_slot_to_base_position(
        self,
        carrier_slot: CarrierSlot,
        base_position: BasePosition,
    ) -> DeviceStatus:
        return self._execute(
            ProtocolCommand.MOVE_CARRIER_SLOT_TO_BASE_POSITION,
            {
                "carrier_slot": carrier_slot.index,
                "base_position": base_position.value,
            },
        )

    # Historical M0-M6 method aliases.
    def move_position_to_station(
        self,
        position: CarrierSlot,
        station: BasePosition,
    ) -> DeviceStatus:
        return self.move_carrier_slot_to_base_position(position, station)

    def rotate_clockwise(self) -> DeviceStatus:
        return self._execute(ProtocolCommand.ROTATE_CW_ONE_INDEX)

    def rotate_counter_clockwise(self) -> DeviceStatus:
        return self._execute(ProtocolCommand.ROTATE_CCW_ONE_INDEX)

    def eject_carrier_slot_at_position_l(self, carrier_slot: CarrierSlot) -> DeviceStatus:
        return self._execute(
            ProtocolCommand.EJECT_AT_POSITION_L,
            {"carrier_slot": carrier_slot.index},
        )

    def eject_position_at_l(self, position: CarrierSlot) -> DeviceStatus:
        return self.eject_carrier_slot_at_position_l(position)

    def light_on(self) -> DeviceStatus:
        return self._execute(ProtocolCommand.LIGHT, {"on": True})

    def light_off(self) -> DeviceStatus:
        return self._execute(ProtocolCommand.LIGHT, {"on": False})

    def get_position_l_handoff_state(self) -> PositionLHandoffState:
        return self.get_status().handoff_state

    def recover(self) -> DeviceStatus:
        status = self._execute(ProtocolCommand.RECOVER, require_status=False)
        self._status_established = True
        return status

    def _execute(
        self,
        command: ProtocolCommand,
        arguments: dict[str, object] | None = None,
        *,
        require_status: bool = True,
    ) -> DeviceStatus:
        if require_status and not self._status_established:
            raise DeviceOperationError(
                "Serial device status is not established. Call get_status(), home(), "
                "or recover() before issuing movement/control commands."
            )

        request = ProtocolRequest(
            request_id=f"host-{next(self._request_numbers):06d}",
            command=command,
            arguments=arguments or {},
        )
        try:
            self._transport.write_line(encode_request(request))
            ack = self._read_response(request.request_id)
            if ack.response_type is ProtocolResponseType.ERROR:
                raise self._device_error(ack)
            if ack.response_type is not ProtocolResponseType.ACK:
                raise DeviceOperationError(
                    f"Expected ACK for {request.request_id}; received {ack.response_type.value}."
                )

            completion = self._read_response(request.request_id)
        except SerialTransportError as error:
            self._status_established = False
            raise DeviceOperationError(f"Serial transport failure: {error}") from error
        except ProtocolDecodeError as error:
            self._status_established = False
            raise DeviceOperationError(f"Invalid firmware response: {error}") from error

        if completion.response_type is ProtocolResponseType.ERROR:
            raise self._device_error(completion)
        if completion.response_type is not ProtocolResponseType.DONE:
            self._status_established = False
            raise DeviceOperationError(
                f"Expected DONE for {request.request_id}; "
                f"received {completion.response_type.value}."
            )
        if completion.status is None:
            self._status_established = False
            raise DeviceOperationError("Firmware DONE response did not include status.")

        status = _decode_status(completion.status)
        self._status_established = True
        return status

    def _read_response(self, request_id: str) -> ProtocolResponse:
        line = self._transport.read_line(self._response_timeout_seconds)
        response = decode_response(line)
        if response.version != PROTOCOL_VERSION:
            raise ProtocolDecodeError(
                f"Firmware responded with protocol version {response.version}; "
                f"expected {PROTOCOL_VERSION}."
            )
        if response.request_id != request_id:
            raise ProtocolDecodeError(
                f"Response request ID {response.request_id!r} does not match {request_id!r}."
            )
        return response

    @staticmethod
    def _device_error(response: ProtocolResponse) -> DeviceOperationError:
        code = "UNKNOWN" if response.error_code is None else response.error_code.value
        message = response.message or "Firmware rejected the operation."
        return DeviceOperationError(f"Firmware error {code}: {message}")


def _decode_status(payload: dict[str, object]) -> DeviceStatus:
    try:
        state = DeviceState(_string(payload, "state"))
        slot_at_position_l = CarrierSlot(
            _integer(payload, "carrier_slot_at_position_l")
            if "carrier_slot_at_position_l" in payload
            else _integer(payload, "position_at_slot_l")
        )
        handoff_state = PositionLHandoffState(_string(payload, "handoff_state"))
        lights_on = _boolean(payload, "lights_on")
        homed = _boolean(payload, "homed")
        last_action = _string(payload, "last_action")
        active_fault_raw = payload.get("active_fault")
        active_fault = None if active_fault_raw is None else DeviceFault(str(active_fault_raw))
    except (ValueError, TypeError) as error:
        raise ProtocolDecodeError(f"Invalid firmware status payload: {error}") from error

    return DeviceStatus(
        state=state,
        pose=CarouselPose(slot_at_position_l),
        handoff_state=handoff_state,
        lights_on=lights_on,
        active_fault=active_fault,
        homed=homed,
        last_action=last_action,
        physical_trust=PhysicalTrustState.TRUSTED,
    )


def _string(payload: dict[str, object], key: str) -> str:
    value = payload.get(key)
    if not isinstance(value, str):
        raise TypeError(f"Status field {key!r} must be a string.")
    return value


def _integer(payload: dict[str, object], key: str) -> int:
    value = payload.get(key)
    if not isinstance(value, int) or isinstance(value, bool):
        raise TypeError(f"Status field {key!r} must be an integer.")
    return value


def _boolean(payload: dict[str, object], key: str) -> bool:
    value = payload.get(key)
    if not isinstance(value, bool):
        raise TypeError(f"Status field {key!r} must be a boolean.")
    return value
