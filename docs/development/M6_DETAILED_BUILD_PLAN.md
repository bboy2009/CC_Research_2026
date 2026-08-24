# Milestone 6 — Serial Protocol + Firmware Simulator

## Objective

Freeze the host/embedded-device boundary and prove the production `SerialDeviceAdapter`
against a protocol-accurate firmware simulator before any physical controller is connected.
The V4b application workflows must continue to call the existing `DevicePort`; application
code must not know whether the device is the direct simulator, firmware simulator, or a
physical serial controller.

## Source-of-truth constraints

- V4b HOME is **P1 aligned with fixed Slot L**.
- Each direct CW/CCW actuation is exactly one nominal 30-degree index.
- The embedded boundary uses mechanical identifiers: P-position and fixed Slot, not C-ID or
  medication semantics.
- Stable storage remains an application/product policy: Slot L must be empty when parked.
- The embedded controller owns deterministic low-level motion, local interlocks, lighting,
  homing/reference and implemented local sensing.
- M5 vision remains independent of M6 device transport.

## Architecture

```text
Application Workflows
        |
        v
     DevicePort
        |
        +--------------------------+
        |                          |
SimulatedDeviceAdapter      SerialDeviceAdapter
                                   |
                            SerialLineTransport
                              /           \
                             /             \
             FirmwareSimulatorTransport   PySerialTransport
                        |                         |
             FirmwareProtocolSimulator       COM / tty
                        |
                  CarouselSimulator
```

The firmware simulator is deliberately below the serial wire contract. This keeps the
M2 direct simulator available for fast tests while proving the exact command/response
boundary that M7 hardware will implement.

## M6 implementation slices

### M6-A — Protocol v1

Deliver a versioned, line-delimited JSON protocol with:

- protocol version;
- request correlation ID;
- command;
- command arguments;
- deterministic `ACK`, then `DONE` or `ERROR`;
- explicit error codes;
- complete status in successful `DONE` responses;
- UTF-8 newline framing.

Commands:

- `STATUS`
- `HOME`
- `MOVE_POSITION_TO_SLOT`
- `ROTATE_CW_ONE_INDEX`
- `ROTATE_CCW_ONE_INDEX`
- `LIGHT`
- `RECOVER`
- `EJECT_AT_L`

### M6-B — SerialDeviceAdapter

Implement the existing `DevicePort` through protocol v1.

Responsibilities:

- translate `CarrierPosition` and `Station` to protocol arguments;
- generate monotonically unique host request IDs;
- require ACK/DONE correlation;
- reject protocol-version or request-ID mismatches;
- convert firmware status into `DeviceStatus`;
- surface firmware `ERROR` as `DeviceOperationError`;
- invalidate trusted status after timeout/disconnect/protocol corruption;
- require `STATUS`, `HOME` or `RECOVER` to re-establish trusted status before later
  movement/control commands.

### M6-C — FirmwareProtocolSimulator

Implement the exact same protocol expected from the embedded controller.

The simulator must:

- execute HOME as P1@L;
- execute exactly one index for CW/CCW;
- position a P-position at a requested fixed Slot;
- report lighting and Slot-L state;
- reject movement for `UNSAFE_PARTIAL` or `UNKNOWN` Slot-L state;
- support recover;
- support ejection semantics already used by M4;
- return deterministic protocol error codes.

Development-only synchronization/fault controls remain outside the production wire
contract so test setup does not pollute the embedded protocol.

### M6-D — Transport implementations

`FirmwareSimulatorTransport` provides a deterministic in-process line transport while
preserving the exact encoded request/response frames.

`PySerialTransport` provides the future M7 physical transport using the same
`SerialDeviceAdapter`. M6 does not require a real serial device.

### M6-E — Runtime composition

Add `DEVICE_MODE` independently from `SIMULATION_MODE`:

```text
DEVICE_MODE=simulated
    direct M2-M5 CarouselSimulator path

DEVICE_MODE=firmware-simulator
    SerialDeviceAdapter -> protocol -> firmware simulator

DEVICE_MODE=serial
    SerialDeviceAdapter -> pyserial -> physical controller
```

For M6 qualification use:

```env
SIMULATION_MODE=true
DEVICE_MODE=firmware-simulator
VISION_MODE=simulated
```

This preserves simulated clock and browser QA while routing all normal device motion
through the serial contract.

### M6-F — Fault/reconnect qualification

Automated tests cover:

- disconnected transport;
- timeout / missing DONE;
- wrong request ID;
- unsupported protocol version;
- unknown command;
- invalid movement caused by Slot-L interlock;
- reconnect followed by mandatory status re-establishment.

## Deliverables

- `docs/development/M6_SERIAL_PROTOCOL_V1.md`
- `SerialDeviceAdapter`
- `PySerialTransport`
- `FirmwareSimulatorTransport`
- `FirmwareProtocolSimulator`
- `FirmwareSimulatorControls`
- M6 configuration and dependency updates
- M6 protocol/adapter/workflow tests
- `tools/m6_serial_smoke.py`
- `scripts/run_m6_checks.ps1`

## Acceptance gate

M6 is complete when:

1. M0-M5 regression gates pass unchanged using deterministic simulated adapters.
2. Protocol codec and firmware contract tests pass.
3. SerialDeviceAdapter timeout/reconnect/correlation tests pass.
4. A representative M4 V4b scheduled-dose workflow runs unchanged through
   `SerialDeviceAdapter -> FirmwareSimulatorTransport -> FirmwareProtocolSimulator`.
5. Unsafe/invalid movement is rejected deterministically.
6. Disconnect/reconnect does not permit new movement until status is re-established.
7. Application startup succeeds with `DEVICE_MODE=firmware-simulator`.
8. Ruff, Ruff format, mypy, pytest and frontend gates pass.
9. No application/domain code imports pyserial or firmware-protocol implementation details.
10. Physical serial hardware is **not** required for M6 completion; that belongs to M7.

## Deliberate M6 deferrals to M7/M8

- motor/driver electrical implementation;
- home-sensor wiring and calibration;
- real step-count/backlash tolerances;
- physical ejection actuator details;
- real Slot-L sensor topology;
- watchdog and power-loss recovery policy beyond the host reconnect contract;
- production serial-device discovery and installation UX;
- authenticated/secured remote maintenance.
