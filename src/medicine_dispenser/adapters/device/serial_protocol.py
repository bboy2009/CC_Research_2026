"""Versioned line-delimited JSON contract for host/firmware communication."""

from __future__ import annotations

import json
from dataclasses import dataclass
from enum import StrEnum
from typing import Any

PROTOCOL_VERSION = 2


class ProtocolCommand(StrEnum):
    STATUS = "STATUS"
    HOME = "HOME"
    MOVE_CARRIER_SLOT_TO_BASE_POSITION = "MOVE_CARRIER_SLOT_TO_BASE_POSITION"
    MOVE_POSITION_TO_SLOT = "MOVE_CARRIER_SLOT_TO_BASE_POSITION"  # legacy alias
    ROTATE_CW_ONE_INDEX = "ROTATE_CW_ONE_INDEX"
    ROTATE_CCW_ONE_INDEX = "ROTATE_CCW_ONE_INDEX"
    LIGHT = "LIGHT"
    RECOVER = "RECOVER"
    EJECT_AT_POSITION_L = "EJECT_AT_POSITION_L"
    EJECT_AT_L = "EJECT_AT_POSITION_L"  # legacy alias


class ProtocolResponseType(StrEnum):
    ACK = "ACK"
    DONE = "DONE"
    ERROR = "ERROR"


class ProtocolErrorCode(StrEnum):
    MALFORMED_REQUEST = "MALFORMED_REQUEST"
    UNSUPPORTED_VERSION = "UNSUPPORTED_VERSION"
    UNKNOWN_COMMAND = "UNKNOWN_COMMAND"
    INVALID_ARGUMENT = "INVALID_ARGUMENT"
    DEVICE_OPERATION_REJECTED = "DEVICE_OPERATION_REJECTED"
    INTERNAL_ERROR = "INTERNAL_ERROR"


class ProtocolDecodeError(ValueError):
    """Raised when a protocol frame cannot be decoded or validated."""


class UnknownProtocolCommand(ProtocolDecodeError):
    """Raised when a syntactically valid request names an unsupported command."""

    def __init__(self, request_id: str, command: str) -> None:
        super().__init__(f"Unknown protocol command: {command}")
        self.request_id = request_id
        self.command = command


@dataclass(frozen=True, slots=True)
class ProtocolRequest:
    request_id: str
    command: ProtocolCommand
    arguments: dict[str, object]
    version: int = PROTOCOL_VERSION


@dataclass(frozen=True, slots=True)
class ProtocolResponse:
    request_id: str
    response_type: ProtocolResponseType
    status: dict[str, object] | None = None
    error_code: ProtocolErrorCode | None = None
    message: str | None = None
    version: int = PROTOCOL_VERSION


def encode_request(request: ProtocolRequest) -> str:
    payload = {
        "v": request.version,
        "id": request.request_id,
        "cmd": request.command.value,
        "args": request.arguments,
    }
    return json.dumps(payload, separators=(",", ":"), sort_keys=True)


def decode_request(line: str) -> ProtocolRequest:
    payload = _decode_json_object(line)
    version = _required_int(payload, "v")
    request_id = _required_string(payload, "id")
    command_raw = _required_string(payload, "cmd")
    arguments = payload.get("args", {})
    if not isinstance(arguments, dict):
        raise ProtocolDecodeError("Request field 'args' must be an object.")
    try:
        command = ProtocolCommand(command_raw)
    except ValueError as error:
        raise UnknownProtocolCommand(request_id, command_raw) from error
    return ProtocolRequest(
        request_id=request_id,
        command=command,
        arguments=dict(arguments),
        version=version,
    )


def encode_response(response: ProtocolResponse) -> str:
    payload: dict[str, object] = {
        "v": response.version,
        "id": response.request_id,
        "type": response.response_type.value,
    }
    if response.status is not None:
        payload["status"] = response.status
    if response.error_code is not None:
        payload["error"] = {
            "code": response.error_code.value,
            "message": response.message or "",
        }
    return json.dumps(payload, separators=(",", ":"), sort_keys=True)


def decode_response(line: str) -> ProtocolResponse:
    payload = _decode_json_object(line)
    version = _required_int(payload, "v")
    request_id = _required_string(payload, "id")
    response_type_raw = _required_string(payload, "type")
    try:
        response_type = ProtocolResponseType(response_type_raw)
    except ValueError as error:
        raise ProtocolDecodeError(f"Unknown protocol response type: {response_type_raw}") from error

    status_raw = payload.get("status")
    status: dict[str, object] | None
    if status_raw is None:
        status = None
    elif isinstance(status_raw, dict):
        status = dict(status_raw)
    else:
        raise ProtocolDecodeError("Response field 'status' must be an object.")

    error_code: ProtocolErrorCode | None = None
    message: str | None = None
    error_raw = payload.get("error")
    if error_raw is not None:
        if not isinstance(error_raw, dict):
            raise ProtocolDecodeError("Response field 'error' must be an object.")
        code_raw = _required_string(error_raw, "code")
        try:
            error_code = ProtocolErrorCode(code_raw)
        except ValueError as error:
            raise ProtocolDecodeError(f"Unknown protocol error code: {code_raw}") from error
        message_raw = error_raw.get("message")
        if message_raw is not None and not isinstance(message_raw, str):
            raise ProtocolDecodeError("Error message must be a string.")
        message = message_raw

    return ProtocolResponse(
        request_id=request_id,
        response_type=response_type,
        status=status,
        error_code=error_code,
        message=message,
        version=version,
    )


def _decode_json_object(line: str) -> dict[str, Any]:
    try:
        payload = json.loads(line)
    except json.JSONDecodeError as error:
        raise ProtocolDecodeError("Protocol frame is not valid JSON.") from error
    if not isinstance(payload, dict):
        raise ProtocolDecodeError("Protocol frame must be a JSON object.")
    return payload


def _required_string(payload: dict[str, Any], key: str) -> str:
    value = payload.get(key)
    if not isinstance(value, str) or not value:
        raise ProtocolDecodeError(f"Protocol field '{key}' must be a non-empty string.")
    return value


def _required_int(payload: dict[str, Any], key: str) -> int:
    value = payload.get(key)
    if not isinstance(value, int) or isinstance(value, bool):
        raise ProtocolDecodeError(f"Protocol field '{key}' must be an integer.")
    return value
