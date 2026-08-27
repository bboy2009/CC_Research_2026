"""Protocol-accurate embedded firmware simulator for Milestone 6."""

from __future__ import annotations

from collections.abc import Sequence

from medicine_dispenser.adapters.device.serial_protocol import (
    PROTOCOL_VERSION,
    ProtocolCommand,
    ProtocolDecodeError,
    ProtocolErrorCode,
    ProtocolRequest,
    ProtocolResponse,
    ProtocolResponseType,
    UnknownProtocolCommand,
    decode_request,
    encode_response,
)
from medicine_dispenser.domain.enums import BasePosition, PositionLHandoffState
from medicine_dispenser.domain.errors import DomainValidationError
from medicine_dispenser.domain.models import (
    CarouselPose,
    CarrierSlot,
    ContainerPlacement,
)
from medicine_dispenser.ports.device_port import DeviceFault, DeviceOperationError, DeviceStatus
from medicine_dispenser.simulator.carousel_simulator import CarouselSimulator


class FirmwareProtocolSimulator:
    """Embedded-controller behavior exposed only through the serial protocol."""

    def __init__(self, carousel: CarouselSimulator | None = None) -> None:
        self._carousel = carousel or CarouselSimulator()

    @property
    def carousel(self) -> CarouselSimulator:
        return self._carousel

    def handle_line(self, line: str) -> tuple[str, ...]:
        request_id = "unknown"
        try:
            request = decode_request(line)
            request_id = request.request_id
        except UnknownProtocolCommand as error:
            return (
                encode_response(
                    ProtocolResponse(
                        request_id=error.request_id,
                        response_type=ProtocolResponseType.ERROR,
                        error_code=ProtocolErrorCode.UNKNOWN_COMMAND,
                        message=str(error),
                    )
                ),
            )
        except ProtocolDecodeError as error:
            return (
                encode_response(
                    ProtocolResponse(
                        request_id=request_id,
                        response_type=ProtocolResponseType.ERROR,
                        error_code=ProtocolErrorCode.MALFORMED_REQUEST,
                        message=str(error),
                    )
                ),
            )

        if request.version != PROTOCOL_VERSION:
            return (
                encode_response(
                    ProtocolResponse(
                        request_id=request.request_id,
                        response_type=ProtocolResponseType.ERROR,
                        error_code=ProtocolErrorCode.UNSUPPORTED_VERSION,
                        message=(
                            f"Protocol version {request.version} is unsupported; "
                            f"expected {PROTOCOL_VERSION}."
                        ),
                    )
                ),
            )

        ack = encode_response(
            ProtocolResponse(
                request_id=request.request_id,
                response_type=ProtocolResponseType.ACK,
            )
        )
        try:
            status = self._execute(request)
        except (DomainValidationError, ValueError, KeyError, TypeError) as error:
            return (
                ack,
                self._error(
                    request.request_id,
                    ProtocolErrorCode.INVALID_ARGUMENT,
                    str(error),
                ),
            )
        except DeviceOperationError as error:
            return (
                ack,
                self._error(
                    request.request_id,
                    ProtocolErrorCode.DEVICE_OPERATION_REJECTED,
                    str(error),
                ),
            )
        except Exception as error:
            return (
                ack,
                self._error(
                    request.request_id,
                    ProtocolErrorCode.INTERNAL_ERROR,
                    f"Firmware simulator internal error: {error}",
                ),
            )

        done = encode_response(
            ProtocolResponse(
                request_id=request.request_id,
                response_type=ProtocolResponseType.DONE,
                status=_status_payload(status),
            )
        )
        return ack, done

    def _execute(self, request: ProtocolRequest) -> DeviceStatus:
        arguments = request.arguments
        match request.command:
            case ProtocolCommand.STATUS:
                return self._carousel.get_status()
            case ProtocolCommand.HOME:
                return self._carousel.home()
            case ProtocolCommand.MOVE_CARRIER_SLOT_TO_BASE_POSITION:
                carrier_slot = CarrierSlot(_required_int(arguments, "carrier_slot"))
                base_position = BasePosition(_required_string(arguments, "base_position").upper())
                return self._carousel.move_carrier_slot_to_base_position(
                    carrier_slot,
                    base_position,
                )
            case ProtocolCommand.ROTATE_CW_ONE_INDEX:
                return self._carousel.rotate_clockwise()
            case ProtocolCommand.ROTATE_CCW_ONE_INDEX:
                return self._carousel.rotate_counter_clockwise()
            case ProtocolCommand.LIGHT:
                on = _required_bool(arguments, "on")
                return self._carousel.light_on() if on else self._carousel.light_off()
            case ProtocolCommand.RECOVER:
                return self._carousel.recover()
            case ProtocolCommand.EJECT_AT_POSITION_L:
                carrier_slot = CarrierSlot(_required_int(arguments, "carrier_slot"))
                return self._carousel.eject_carrier_slot_at_position_l(carrier_slot)
        raise ValueError(f"Unsupported command: {request.command.value}")

    def _error(
        self,
        request_id: str,
        code: ProtocolErrorCode,
        message: str,
    ) -> str:
        return encode_response(
            ProtocolResponse(
                request_id=request_id,
                response_type=ProtocolResponseType.ERROR,
                status=_status_payload(self._carousel.get_status()),
                error_code=code,
                message=message,
            )
        )


class FirmwareSimulatorControls:
    """Development-only controls that are deliberately outside the firmware wire contract."""

    def __init__(self, firmware: FirmwareProtocolSimulator) -> None:
        self._firmware = firmware

    def synchronize(
        self,
        pose: CarouselPose,
        placements: Sequence[ContainerPlacement],
    ) -> DeviceStatus:
        return self._firmware.carousel.synchronize(pose, placements)

    def inject_fault(self, fault: DeviceFault) -> DeviceStatus:
        return self._firmware.carousel.inject_fault(fault)

    def force_handoff_state(
        self,
        state: PositionLHandoffState | None,
    ) -> DeviceStatus:
        return self._firmware.carousel.force_handoff_state(state)


def _status_payload(status: DeviceStatus) -> dict[str, object]:
    return {
        "state": status.state.value,
        "carrier_slot_at_position_l": status.pose.slot_at_position_l.index,
        "position_at_slot_l": status.pose.slot_at_position_l.index,  # legacy v1 field
        "handoff_state": status.handoff_state.value,
        "lights_on": status.lights_on,
        "active_fault": None if status.active_fault is None else status.active_fault.value,
        "homed": status.homed,
        "last_action": status.last_action,
    }


def _required_int(arguments: dict[str, object], key: str) -> int:
    value = arguments.get(key)
    if not isinstance(value, int) or isinstance(value, bool):
        raise ValueError(f"Argument '{key}' must be an integer.")
    return value


def _required_string(arguments: dict[str, object], key: str) -> str:
    value = arguments.get(key)
    if not isinstance(value, str) or not value:
        raise ValueError(f"Argument '{key}' must be a non-empty string.")
    return value


def _required_bool(arguments: dict[str, object], key: str) -> bool:
    value = arguments.get(key)
    if not isinstance(value, bool):
        raise ValueError(f"Argument '{key}' must be a boolean.")
    return value
