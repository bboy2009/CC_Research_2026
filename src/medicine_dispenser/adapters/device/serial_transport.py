"""Line-oriented serial transports for physical and firmware-simulator connections."""

from __future__ import annotations

import importlib
from collections import deque
from typing import TYPE_CHECKING, Any, Protocol, cast

if TYPE_CHECKING:
    from medicine_dispenser.adapters.device.firmware_simulator import FirmwareProtocolSimulator


class SerialTransportError(RuntimeError):
    """Base transport failure."""


class SerialTransportDisconnected(SerialTransportError):
    """Transport is not connected."""


class SerialTransportTimeout(SerialTransportError):
    """No complete response line arrived within the requested timeout."""


class SerialLineTransport(Protocol):
    @property
    def connected(self) -> bool: ...

    def write_line(self, line: str) -> None: ...

    def read_line(self, timeout_seconds: float) -> str: ...

    def reconnect(self) -> None: ...

    def close(self) -> None: ...


class PySerialTransport:
    """Physical line transport backed by pyserial."""

    def __init__(
        self,
        *,
        port: str,
        baud_rate: int = 115200,
        read_timeout_seconds: float = 2.0,
    ) -> None:
        self._port = port
        self._baud_rate = baud_rate
        self._read_timeout_seconds = read_timeout_seconds
        self._serial: Any | None = None
        self.reconnect()

    @property
    def connected(self) -> bool:
        serial_port = self._serial
        return bool(serial_port is not None and getattr(serial_port, "is_open", False))

    def reconnect(self) -> None:
        self.close()
        try:
            serial_module: Any = importlib.import_module("serial")
            self._serial = serial_module.Serial(
                port=self._port,
                baudrate=self._baud_rate,
                timeout=self._read_timeout_seconds,
                write_timeout=self._read_timeout_seconds,
            )
        except Exception as error:
            self._serial = None
            raise SerialTransportDisconnected(
                f"Unable to open serial port {self._port}: {error}"
            ) from error

    def write_line(self, line: str) -> None:
        serial_port = self._require_serial()
        try:
            serial_port.write((line + "\n").encode("utf-8"))
            serial_port.flush()
        except Exception as error:
            raise SerialTransportDisconnected("Serial write failed.") from error

    def read_line(self, timeout_seconds: float) -> str:
        serial_port = self._require_serial()
        previous_timeout = serial_port.timeout
        serial_port.timeout = timeout_seconds
        try:
            payload = cast(bytes, serial_port.readline())
        except Exception as error:
            raise SerialTransportDisconnected("Serial read failed.") from error
        finally:
            serial_port.timeout = previous_timeout
        if not payload:
            raise SerialTransportTimeout("Timed out waiting for firmware response.")
        try:
            return payload.decode("utf-8").strip()
        except UnicodeDecodeError as error:
            raise SerialTransportError("Firmware response is not valid UTF-8.") from error

    def close(self) -> None:
        serial_port = self._serial
        self._serial = None
        if serial_port is not None:
            try:
                serial_port.close()
            except Exception:
                pass

    def _require_serial(self) -> Any:
        if not self.connected or self._serial is None:
            raise SerialTransportDisconnected("Serial transport is disconnected.")
        return self._serial


class FirmwareSimulatorTransport:
    """Synchronous line transport that preserves the exact firmware wire contract."""

    def __init__(self, firmware: FirmwareProtocolSimulator) -> None:
        self._firmware = firmware
        self._connected = True
        self._responses: deque[str] = deque()
        self._drop_next_done = False
        self._corrupt_next_response_id = False

    @property
    def connected(self) -> bool:
        return self._connected

    def write_line(self, line: str) -> None:
        if not self._connected:
            raise SerialTransportDisconnected("Firmware simulator transport is disconnected.")
        responses = list(self._firmware.handle_line(line))
        if self._drop_next_done and len(responses) >= 2:
            responses = responses[:1]
            self._drop_next_done = False
        if self._corrupt_next_response_id and responses:
            responses[-1] = responses[-1].replace('"id":"', '"id":"wrong-', 1)
            self._corrupt_next_response_id = False
        self._responses.extend(responses)

    def read_line(self, timeout_seconds: float) -> str:
        del timeout_seconds
        if not self._connected:
            raise SerialTransportDisconnected("Firmware simulator transport is disconnected.")
        if not self._responses:
            raise SerialTransportTimeout("Timed out waiting for firmware simulator response.")
        return self._responses.popleft()

    def reconnect(self) -> None:
        self._responses.clear()
        self._connected = True

    def disconnect(self) -> None:
        self._responses.clear()
        self._connected = False

    def close(self) -> None:
        self.disconnect()

    def drop_next_done(self) -> None:
        self._drop_next_done = True

    def corrupt_next_response_id(self) -> None:
        self._corrupt_next_response_id = True
