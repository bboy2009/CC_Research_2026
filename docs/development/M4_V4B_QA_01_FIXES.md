# M4-V4b QA-01 Corrections

## Source observation

Manual browser inspection identified three development issues:

1. an empty rotating position at Slot L could still be reported as unavailable because the simulator retained a stale `FULLY_PRESENT` access-state override;
2. primary LOAD did not perform the V4b post-insert storage rotation, leaving the newly loaded compartment at the Slot-L access opening; and
3. repeated qualification testing required manual database-file deletion to return the application to a clean state.

## Correction 1 - carrier occupancy versus transient access evidence

Carrier occupancy is determined from persisted `CompartmentPlacement` state. A normal `FULLY_PRESENT` simulator value is not allowed to override an empty P-position indefinitely when there is no unresolved scheduled-dispense access state.

Manual EJECT now removes the persisted placement and returns the manual Slot-L simulation state to `EMPTY`. Scheduled-dispense pickup evidence remains separate and can still keep access state occupied until its workflow is resolved.

## Correction 2 - automatic secure storage after LOAD

Primary LOAD now implements the V4b two-step Insert/Store behavior:

1. insert/persist the C-ID in the P-position currently aligned with Slot L;
2. find the nearest empty P-position in clockwise order;
3. rotate that empty position to Slot L;
4. persist the new pose.

This moves the newly loaded compartment away from the external Slot-L opening and prepares the next empty carrier position for loading.

The guided M3/M4 refill workflow uses the same nearest-clockwise-empty policy after successful verification.

## Correction 3 - development RESET

A new simulation-only endpoint is available:

```text
POST /api/development/reset
```

The primary UI exposes RESET under **Simulation tools** with a destructive-action confirmation dialog.

The reset preserves database schema/migration metadata but removes all runtime/product rows, clears an active load/refill workflow, resets the simulated clock, clears simulator faults/access overrides, and returns an empty device to HOME (`P1` at Slot L).

## Regression coverage

Automated coverage includes:

- insert -> automatic secure store;
- sequential C1/C2/C3 storage progression;
- manual eject -> Slot L EMPTY;
- stale FULLY_PRESENT + empty carrier position -> LOAD succeeds and reconciles correctly;
- reset -> empty database + HOME/READY simulator;
- prior M0-M4/V4b tests remain passing.
