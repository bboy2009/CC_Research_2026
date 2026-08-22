# Milestone 4 — Scheduling and Complete Simulated Scheduled-Dose Workflow

## Objective

Implement the first complete product behavior on top of the M0–M3 production stack:
a medication schedule becomes due from a clock-driven scheduler, an eligible compartment is
resolved independently of its carrier position, the compartment is inspected at fixed Station A,
the same physical compartment is presented at fixed Station L, and pickup evidence resolves the
dose as collected, not collected, or ambiguous.

M4 continues to use `SimulatedDeviceAdapter` and `SimulatedVisionAdapter`. Production vision
remains M5 and the serial/firmware boundary remains M6.

## Source-aligned requirements

M4 implements the approved build-plan requirements:

- generate concrete `ScheduledDose` occurrences from one-time and recurring schedules;
- use `ClockPort` rather than direct wall-clock calls in scheduling/application workflow logic;
- provide `SystemClock` and `SimulatedClock` adapters;
- keep `Schedule`, `ScheduledDose`, and physical `DoseAssignment` separate;
- never assign unavailable, removed, returned, inactive, or error compartments;
- resolve C-ID to its current `CarrierPosition` before movement;
- verify medication at fixed Station A;
- present the same physical compartment at fixed Station L only after verification succeeds;
- evaluate pickup evidence after presentation;
- persist `COLLECTED`, `NOT_COLLECTED`, or `AMBIGUOUS_PICKUP` without treating pickup as proof of ingestion;
- keep later due doses in `WAITING_FOR_ACCESS` while a prior presentation physically blocks Station L;
- preserve later-dose serviceability after an unrelated inspection failure.

## Vertical slices

### M4.1 — Clock abstraction

Files:

- `ports/clock_port.py`
- `adapters/clock/system_clock.py`
- `adapters/clock/simulated_clock.py`

`ClockPort.now()` is the only time source used by the M4 scheduling, presentation, and pickup
application logic. `SimulatedClock` can be advanced deterministically from tests and development
API controls.

### M4.2 — ScheduledDose generation

File:

- `application/scheduling_service.py`

Supported M4 recurrence rules:

- `ONCE`
- `DAILY`
- `WEEKLY`

Concrete due instants are calculated in the schedule's IANA timezone and persisted in UTC.
Generation is idempotent for an existing `(schedule_id, due_at)` pair. A bounded recent-backfill
window is included for recurring schedules; full prolonged-outage recovery policy remains part of
later resilience work.

### M4.3 — Assignment and eligibility

A due occurrence is associated with `DoseAssignment` only when an eligible compartment is
available. Eligibility requires:

- active compartment;
- lifecycle `LOADED`, `VERIFIED`, or `DUE`;
- persisted placement;
- expected medication present at sufficient quantity;
- no unresolved assignment already using that compartment.

C-ID order is never used to calculate position.

### M4.4 — ScheduledDoseWorkflow

File:

- `application/scheduled_dose_workflow.py`

Primary success path:

```text
ScheduledDose due
      |
      v
PREPARING / assignment
      |
      v
resolve C-ID -> CarrierPosition
      |
      v
move same carrier position to Station A
      |
      v
INSPECTING
      |
      v
VisionPort.verify_medication(..., Station.A)
      |
      +---- mismatch ----> BLOCKED + alert + InspectionEvent
      |
      v MATCH
VERIFIED
      |
      v
move same carrier position to Station L
      |
      v
READY_FOR_PICKUP
      |
      v
PresentationEvent
```

The workflow persists carousel pose changes and audit evidence through application-owned Units of
Work.

### M4.5 — PickupWorkflow

File:

- `application/pickup_workflow.py`

Pickup resolution uses Station-L evidence and the configured pickup window:

```text
READY_FOR_PICKUP
      |
      +-- Station L EMPTY ----------------> COLLECTED
      |
      +-- timeout + FULLY_PRESENT --------> NOT_COLLECTED
      |
      +-- timeout + UNKNOWN/PARTIAL ------> AMBIGUOUS_PICKUP
```

On `COLLECTED`, the physical compartment is marked `REMOVED` and its placement is deleted.
Medication contents are not interpreted as consumed. Collection is an adherence/pickup event, not
proof of ingestion.

`NOT_COLLECTED` and `AMBIGUOUS_PICKUP` preserve the presented compartment/placement so a later due
dose cannot move the carrier unsafely.

### M4.6 — DoseOrchestrator

File:

- `application/dose_orchestrator.py`

A tick performs:

1. due-occurrence generation;
2. pickup resolution for any prior presentation;
3. processing of current due or waiting doses.

This ordering allows a simulated removal to free Station L before the next waiting dose is
processed.

### M4.7 — FastAPI and simulated-clock controls

New routes:

```text
GET  /api/dose-workflow
POST /api/dose-workflow/tick
POST /api/development/clock/advance
```

The clock-advance route exists only when the simulated M4 composition is available. Advancing the
clock automatically invokes the scheduler/orchestrator, so a due dose can appear without manually
inserting a `ScheduledDose` row.

### M4.8 — React scheduled-dose panel

The M4 UI adds:

- current simulated time;
- current active dose and state;
- recent dose history;
- scheduler/tick control;
- simulated-clock advancement controls;
- pickup simulation controls for collection, timeout/not-collected, and ambiguous evidence.

The UI continues to use the real FastAPI backend rather than frontend-only mock state.

## Acceptance scenarios

### Scenario A — clock-driven due dose

1. Configure patient, medication, schedule, verified compartment, contents, and placement.
2. Set simulated time before the schedule.
3. Advance the clock across the due instant.
4. Confirm the concrete occurrence is created exactly once.

### Scenario B — successful full flow

```text
clock advance
 -> ScheduledDose created
 -> assignment
 -> target C-ID resolved to current Pxx
 -> move Pxx to A
 -> inspection MATCH
 -> move same Pxx to L
 -> READY_FOR_PICKUP
 -> simulated removal
 -> COLLECTED
 -> PickupEvent / InspectionEvent / PresentationEvent persisted
```

### Scenario C — occupied Station L

1. Present dose A at Station L.
2. Let dose B become due while A remains physically presented.
3. Confirm B becomes/remains `WAITING_FOR_ACCESS` and no unsafe movement occurs.
4. Simulate collection of A.
5. Confirm B can then proceed.

### Scenario D — failed inspection

1. Force `SimulatedVisionAdapter` to return medication mismatch for dose A.
2. Confirm A becomes `BLOCKED` and its compartment becomes `ERROR`.
3. Restore simulated vision to MATCH.
4. Confirm a later dose with another eligible compartment can still proceed safely.

### Scenario E — not collected

1. Present a dose at Station L.
2. Leave the compartment physically present beyond the pickup window.
3. Confirm the dose becomes `NOT_COLLECTED`.
4. Confirm a later due dose remains `WAITING_FOR_ACCESS` while the prior compartment remains at L.

## Out of scope for M4

- production camera/provider integration;
- calibrated production vision acceptance thresholds;
- serial protocol and firmware simulator;
- physical motor/sensor integration;
- long-outage scheduling reconciliation policy;
- caregiver resolution of `NOT_COLLECTED` / `AMBIGUOUS_PICKUP` beyond preserving safe state;
- final caregiver UX polish deferred from M3.

## Completion gate

M4 is ready to close when:

- Python quality checks pass;
- frontend typecheck/build pass;
- M4 automated acceptance scenarios pass;
- a browser demo shows clock advance -> A -> verify -> L -> pickup resolution;
- Station-L occupied behavior is manually confirmed;
- GitHub CI passes;
- the PR is merged to `main`;
- the merged commit is tagged `m4-complete`.
