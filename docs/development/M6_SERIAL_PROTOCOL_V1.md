# Medicine Dispenser Host/Firmware Serial Protocol — Version 1

## Framing

Transport is UTF-8, one JSON object per line, terminated by `\n`.

Every valid request has:

```json
{"v":1,"id":"host-000001","cmd":"STATUS","args":{}}
```

A normal command produces two responses with the same ID:

```json
{"v":1,"id":"host-000001","type":"ACK"}
{"v":1,"id":"host-000001","type":"DONE","status":{...}}
```

A valid command that cannot be executed produces:

```json
{"v":1,"id":"host-000001","type":"ACK"}
{"v":1,"id":"host-000001","type":"ERROR","error":{"code":"DEVICE_OPERATION_REJECTED","message":"..."},"status":{...}}
```

Malformed/unsupported frames may return a single `ERROR` because execution was never
accepted.

## Commands

| Command | Arguments | Meaning |
|---|---|---|
| `STATUS` | `{}` | Return current embedded status. |
| `HOME` | `{}` | Establish P1 at Slot L. |
| `MOVE_POSITION_TO_SLOT` | `position: 1..12`, `slot: A..L` | Position one rotating P-position at a fixed Slot. |
| `ROTATE_CW_ONE_INDEX` | `{}` | Rotate exactly one 30-degree CW index. |
| `ROTATE_CCW_ONE_INDEX` | `{}` | Rotate exactly one 30-degree CCW index. |
| `LIGHT` | `on: true/false` | Control inspection lighting. |
| `RECOVER` | `{}` | Clear recoverable embedded fault/interlock state according to firmware policy. |
| `EJECT_AT_L` | `position: 1..12` | Actuate/represent ejection for the P-position aligned with L. |

The protocol deliberately does not contain C-ID or medication identifiers.

## Status payload

```json
{
  "state":"READY",
  "position_at_slot_l":1,
  "handoff_state":"EMPTY",
  "lights_on":false,
  "active_fault":null,
  "homed":true,
  "last_action":"Home/reference established at P01 -> Slot L"
}
```

`handoff_state` values:

- `EMPTY`
- `FULLY_PRESENT`
- `UNSAFE_PARTIAL`
- `UNKNOWN`

Movement must be locally rejected for `UNSAFE_PARTIAL` and `UNKNOWN`.

## Error codes

- `MALFORMED_REQUEST`
- `UNSUPPORTED_VERSION`
- `UNKNOWN_COMMAND`
- `INVALID_ARGUMENT`
- `DEVICE_OPERATION_REJECTED`
- `INTERNAL_ERROR`

## Host trust/reconnect rule

After a transport timeout, disconnect, corrupt response or response-ID mismatch, the host
marks physical status untrusted. New movement/control requests are blocked until one of:

- `STATUS`
- `HOME`
- `RECOVER`

successfully completes and re-establishes current device status.

## Timing

The host uses `SERIAL_RESPONSE_TIMEOUT_SECONDS` for both ACK and completion waits. M6
starts at 2 seconds. Physical command-specific timing can be refined in M7 after real
motor/ejection measurements without changing protocol framing.
