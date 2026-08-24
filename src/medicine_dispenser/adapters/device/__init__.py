"""Device adapter implementations."""

from medicine_dispenser.adapters.device.firmware_simulator import (
    FirmwareProtocolSimulator,
    FirmwareSimulatorControls,
)
from medicine_dispenser.adapters.device.serial_device import SerialDeviceAdapter
from medicine_dispenser.adapters.device.serial_transport import (
    FirmwareSimulatorTransport,
    PySerialTransport,
    SerialLineTransport,
    SerialTransportDisconnected,
    SerialTransportError,
    SerialTransportTimeout,
)
from medicine_dispenser.adapters.device.simulated_device import SimulatedDeviceAdapter

__all__ = [
    "FirmwareProtocolSimulator",
    "FirmwareSimulatorControls",
    "FirmwareSimulatorTransport",
    "PySerialTransport",
    "SerialDeviceAdapter",
    "SerialLineTransport",
    "SerialTransportDisconnected",
    "SerialTransportError",
    "SerialTransportTimeout",
    "SimulatedDeviceAdapter",
]
