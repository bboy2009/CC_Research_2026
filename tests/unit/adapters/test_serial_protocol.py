"""M6 serial protocol codec and firmware-simulator contract tests."""

import json

from medicine_dispenser.adapters.device.firmware_simulator import FirmwareProtocolSimulator
from medicine_dispenser.adapters.device.serial_protocol import (
    PROTOCOL_VERSION,
    ProtocolCommand,
    ProtocolErrorCode,
    ProtocolRequest,
    ProtocolResponseType,
    decode_request,
    decode_response,
    encode_request,
)


def test_protocol_request_round_trip() -> None:
    request = ProtocolRequest(
        request_id="host-000001",
        command=ProtocolCommand.MOVE_CARRIER_SLOT_TO_BASE_POSITION,
        arguments={"carrier_slot": 4, "base_position": "A"},
    )

    decoded = decode_request(encode_request(request))

    assert decoded == request


def test_firmware_returns_ack_then_done_with_status() -> None:
    firmware = FirmwareProtocolSimulator()
    request = ProtocolRequest(
        request_id="host-000001",
        command=ProtocolCommand.HOME,
        arguments={},
    )

    responses = tuple(
        decode_response(line) for line in firmware.handle_line(encode_request(request))
    )

    assert [response.response_type for response in responses] == [
        ProtocolResponseType.ACK,
        ProtocolResponseType.DONE,
    ]
    assert responses[1].status is not None
    assert responses[1].status["carrier_slot_at_position_l"] == 1
    assert responses[1].status["homed"] is True


def test_firmware_rejects_unknown_command_deterministically() -> None:
    firmware = FirmwareProtocolSimulator()
    line = json.dumps(
        {
            "v": PROTOCOL_VERSION,
            "id": "host-000099",
            "cmd": "SPIN_FOREVER",
            "args": {},
        }
    )

    responses = tuple(decode_response(item) for item in firmware.handle_line(line))

    assert len(responses) == 1
    assert responses[0].request_id == "host-000099"
    assert responses[0].response_type is ProtocolResponseType.ERROR
    assert responses[0].error_code is ProtocolErrorCode.UNKNOWN_COMMAND


def test_firmware_rejects_unsupported_protocol_version() -> None:
    firmware = FirmwareProtocolSimulator()
    line = json.dumps(
        {
            "v": PROTOCOL_VERSION + 1,
            "id": "host-000100",
            "cmd": "STATUS",
            "args": {},
        }
    )

    response = decode_response(firmware.handle_line(line)[0])

    assert response.response_type is ProtocolResponseType.ERROR
    assert response.error_code is ProtocolErrorCode.UNSUPPORTED_VERSION
