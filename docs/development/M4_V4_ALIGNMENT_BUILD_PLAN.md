# M4-V4 Corrective Rebaseline — PrototypeDesignV4 Alignment

## 1. Purpose

PrototypeDesignV4 supersedes the earlier V3 behavioral assumptions for the simulated product. This corrective milestone realigns the M0-M4 software foundation to the V4 mechanical reference, V4 carousel behavior, V4 insert/eject semantics, V4 schedule-driven preparation concept, and the user-approved simplified landing-page interface model.

This is a rebaseline, not a restart. The modular architecture remains valid:

```text
React / TypeScript
      |
      v
FastAPI
      |
      v
Application workflows
      |
      +--> DevicePort --> simulated/physical device adapter
      +--> VisionPort --> simulated/production vision adapter
      +--> ClockPort  --> simulated/system clock
      |
      v
Unit of Work / repositories
      |
      v
SQLite
```

Historical `system_proto_*` packages remain isolated.

---

## 2. V4 behavioral authority

The implementation is re-aligned to the following PrototypeDesignV4 behaviors:

- the carrier has 12 indexed rotating positions P1-P12 and fixed base slots A-L;
- HOME is defined as P1 aligned with base Slot L;
- CW and CCW manual actuation moves exactly one 30-degree increment;
- Insert and Eject are explicit mechanical/user actions;
- rotating-position indicators and CW/CCW/Home controls are always visible on the primary device landing page;
- occupied/normal compartments are green, the currently acted-on compartment is yellow, failed/problem compartments are red, and empty regions/labels are grey or unfilled;
- failed compartments may remain installed while unrelated compartments continue to operate;
- medication/prescription definitions create medication schedules;
- medication schedules occurring at the same date/time are combined into one device dispensing event;
- the combined device schedule guides compartment preparation;
- actual compartment contents are verified against the expected scheduled contents.

### Important V4 interpretation used by this package

The V4 sequence tables show a successfully dispensed compartment's carrier position becoming empty after the "Consumed/Timed Out" step. This package therefore models successful dispense as an **ejection from the rotating carrier** at Slot L. The compartment placement is deleted immediately after successful ejection; later pickup/adherence state is tracked separately and never treated as proof of medication ingestion.

This interpretation should remain explicitly documented because PrototypeDesignV4 does not fully describe the geometry of the external post-ejection pickup area.

---

## 3. Corrective architecture decisions

### 3.1 Mechanical reference

Canonical pose becomes:

```text
position_at_slot_l
```

with:

```text
HOME = P1 at Slot L
```

The existing SQLite `carousel_state.position_at_station_a` column is retained for schema compatibility. `CarouselRepository` converts between the legacy stored A-alignment value and the new V4 in-memory Slot-L pose. No destructive migration is required.

### 3.2 Fixed terminology

The existing Python `Station` enum is retained temporarily to avoid unnecessary cross-cutting churn, but V4-facing UI/documentation uses **Slot A-L**. A future internal rename to `BaseSlot` may be done separately if desired.

### 3.3 Motion

Manual carousel motion supports:

```text
HOME
CW 30 degrees
CCW 30 degrees
```

Application workflows may still request "move Pxx to Slot A/L" through `DevicePort`; the simulator calculates the deterministic pose required to achieve it.

### 3.4 Insert versus eject

Insertion and ejection are separate physical actions:

```text
INSERT
  compartment enters the carrier position currently at Slot L

EJECT
  compartment leaves the carrier position currently at Slot L
  carrier placement becomes empty after successful ejection
```

`remove_compartment()` is retained only as a compatibility/maintenance alias for older M2/M3 test flows.

### 3.5 Dispensing and adherence

A successful scheduled dispense becomes:

```text
due occurrence(s)
   -> resolve one compartment containing all required medications
   -> move current Pxx to Slot A
   -> verify combined expected contents
   -> move same Pxx to Slot L
   -> eject compartment
   -> delete carrier placement
   -> dose state DISPENSED
   -> later resolve COLLECTED / NOT_COLLECTED / AMBIGUOUS_PICKUP
```

The carousel is therefore free of the ejected compartment before adherence/pickup resolution.

---

## 4. Vertical slices

### V4.1 — Mechanical reference and pose math

**Implemented in the accompanying package.**

Files:

- `domain/models/carousel.py`
- `persistence/repositories/carousel_repository.py`
- simulator/domain tests

Acceptance:

- [x] HOME maps P1 -> Slot L.
- [x] At HOME, P2 -> Slot A.
- [x] CW one step changes P-at-L from P1 to P2.
- [x] CCW one step reverses the change.
- [x] every position/slot mapping round-trips deterministically.

### V4.2 — DevicePort and direct manual motion

**Implemented in the accompanying package.**

Add:

- `rotate_clockwise()`;
- `rotate_counter_clockwise()`;
- `eject_position_at_l()`;
- `EJECT_FAILURE` simulator fault;
- V4 development API routes backing the always-visible manual controls.

API additions:

```text
POST /api/development/rotate/cw
POST /api/development/rotate/ccw
POST /api/development/eject
```

Acceptance:

- [x] CW/CCW are exactly one 30-degree step.
- [x] Home returns P1 to Slot L.
- [x] ejection is only valid for the occupied Pxx aligned to Slot L.

### V4.3 — Medication and prescription setup

**Planned next corrective slice; not yet complete in this package.**

Target user flow:

```text
Medication Name
 -> Medication Details / prescription
 -> Medication Schedule
 -> Maximum Consumption / safety limit
 -> Confirmation
```

Recommended domain additions:

```text
Prescription
MedicationAdministrationRule
MedicationSafetyLimit
```

The existing `Medication` and `Schedule` models remain usable until this richer model is added.

Acceptance target:

- medication entry can define strength/instructions;
- prescription data automatically proposes a schedule;
- caregiver may edit the proposed schedule before confirmation;
- maximum-consumption information is stored separately from normal dosing schedule.

### V4.4 — Combined device dispensing schedule

**Partially implemented in this package at execution time.**

The existing scheduler continues to generate one `ScheduledDose` per medication schedule. `ScheduledDoseWorkflow` now groups due occurrences by:

```text
(patient_id, due_at)
```

and executes them as **one physical dispense event**.

Expected quantities are aggregated by medication ID, for example:

```text
08:00
  Medication A x1
  Medication B x2
        |
        v
one physical compartment must satisfy both requirements
```

All grouped `ScheduledDose` rows receive assignments to the same physical C-ID and transition together.

Future persistence refinement may introduce an explicit `DispenseEvent`/`DispenseItem` table, but that schema change is not required for the corrective baseline.

Acceptance:

- [x] same-time schedules are processed together physically;
- [x] one compartment must contain all aggregated required contents;
- [x] grouped dose rows point to the same C-ID;
- [x] one physical ejection services the grouped occurrence.

### V4.5 — Schedule-driven compartment preparation

**Planned next corrective slice.**

The UI should stop asking the caregiver to invent compartment contents manually. Instead:

```text
combined device schedule
      |
      v
required compartment content plan
      |
      v
caregiver prepares C-ID
      |
      v
insert at Slot L
      |
      v
verify actual contents against plan
```

Recommended application model:

```text
CompartmentPreparationPlan
  compartment_id
  due_at
  items[]
  verification_state
```

Acceptance target:

- upcoming dispensing schedule determines expected compartment contents;
- one plan may contain multiple medications;
- M3 loading workflow consumes the plan rather than raw medication/quantity form data.

### V4.6 — Check / dispense / eject workflow

**Implemented in the accompanying package.**

Success path:

```text
grouped due occurrence
      |
      v
resolve one eligible C-ID
      |
      v
resolve persisted C-ID -> current Pxx
      |
      v
move Pxx -> Slot A
      |
      v
VisionPort verifies combined contents
      |
      +-- mismatch --> BLOCKED + compartment ERROR/red; placement retained
      |
      v MATCH
move same Pxx -> Slot L
      |
      v
eject compartment
      |
      v
delete CompartmentPlacement
      |
      v
compartment lifecycle REMOVED
      |
      v
ScheduledDose state DISPENSED
      |
      v
COLLECTED / NOT_COLLECTED / AMBIGUOUS_PICKUP later
```

Acceptance:

- [x] failed compartment remains installed and becomes `ERROR`;
- [x] later unrelated compartments remain serviceable;
- [x] successful ejection empties the rotating carrier position before adherence resolution;
- [x] collection is not interpreted as medication ingestion.

### V4.7 — V4 primary landing page and always-visible controls

**First corrective implementation included in this package.**

Changes:

- wedge-style carousel representation with fixed base-slot labels A-L;
- rotating P1-P12 indicators are always visible;
- green = normal stored compartment;
- yellow = selected/current-action compartment;
- red = `ERROR` compartment;
- empty = unfilled/grey;
- Eject, Load, Rotate CW, Home and Rotate CCW are always visible directly below the carousel;
- there is no separate Debug Mode or Debug toggle;
- Home remains visually distinguishable when P1 is actually aligned with Slot L;
- fault injection and other simulator-only controls remain secondary under a collapsible **Simulation tools** section;
- the desktop landing page uses three information columns: **Device**, **Dose/Alert/Prescriptions**, and **Calendar/Upcoming Schedule**;
- the layout collapses responsively for smaller screens.

This user-approved simplification intentionally overrides PrototypeDesignV4's earlier debug-only visibility proposal. The underlying simulator/development API remains available, but normal mechanical controls no longer require a mode switch.

### V4.8 — Golden V4 sequence tests

**Started in this package; expand before final V4 sign-off.**

Convert PrototypeDesignV4 sequence tables into deterministic tests.

Minimum golden coverage:

1. Empty start -> Home P1 at L.
2. Insert C1 -> C1 at P1.
3. Store/rotate -> next Pxx at L.
4. Multiple sequential inserts preserve C-ID/Pxx identity.
5. Check selected C-ID at Slot A.
6. Successful dispense/eject empties that Pxx.
7. Failed dispense retains the compartment and marks it ERROR/red.
8. Later valid compartment still dispenses.
9. Removed compartments can later be inserted into a new empty Pxx without changing C-ID.

The accompanying package adds V4 home/rotation tests and a grouped same-time dispense acceptance test. The complete page-14/page-28/page-34 sequence should be encoded incrementally rather than as one brittle monolithic test.

---

## 5. UI information architecture target

PrototypeDesignV4 calls for a summary page and mobile-oriented behavior with additional desktop detail.

Target primary navigation:

```text
Summary
Medications
Schedule
Device
History
```

### Summary

- next dispensing event;
- medications included in that event;
- today's dispensing timeline;
- active alerts;
- device readiness.

### Medications

- medication catalog;
- prescription/details wizard;
- generated schedule;
- safety/max-consumption information.

### Schedule

- combined device dispensing events grouped by date/time;
- each event expands to show all medication items;
- planned compartment/preparation status.

### Device / primary landing page

The primary desktop landing page is now implemented as:

```text
Device column
  - V4 carousel with Slot A-L and P1-P12 visible
  - Eject / Load
  - Rotate CW / Home / Rotate CCW

Summary column
  - next scheduled dose
  - latest alert
  - prescriptions

Schedule column
  - monthly calendar with dispensed / failed / loaded / not-loaded / today states
  - last dispensed dose
  - next dose not yet loaded
  - calendar status legend
```

There is no separate Debug Mode. Simulation-only fault controls are visually secondary and collapsible.

The page is responsive: desktop shows all three columns, while narrower layouts collapse to two columns and then one.

---

## 6. Persistence strategy

This corrective package deliberately avoids a destructive database migration.

- `carousel_state.position_at_station_a` is retained as a compatibility storage field.
- V4 `CarouselPose` uses `position_at_slot_l` in memory.
- `CarouselRepository` translates between them.
- `ScheduledDose` remains one row per underlying medication schedule.
- same-time rows are grouped by the application workflow for one physical dispense.

A future explicit `dispense_event` schema is recommended when the prescription/device-schedule model is introduced.

---

## 7. Upgrade procedure

Because the mechanical home reference changed, treat the first startup after applying this package as requiring a re-home.

Recommended development procedure:

```text
apply overlay
 -> run format/lint/type/tests
 -> start backend
 -> Home device
 -> verify P1 at Slot L
 -> verify CW/CCW one-step behavior
 -> verify carousel display
 -> run grouped dispense scenario
```

For clean simulator qualification, use a disposable test database or delete the existing simulation database before the run. Existing historical pose rows may represent the prior V3 convention until the device is homed again.

---

## 8. Corrective acceptance gate

Do **not** tag `m4-complete` until all V4 alignment slices required for the intended product demo are complete.

### Gate A — implemented by this package

- [ ] Python quality gate passes.
- [ ] frontend TypeScript/build passes.
- [ ] V4 HOME = P1 at Slot L.
- [ ] CW/CCW each move 30 degrees.
- [ ] P1-P12, Eject, Load, CW, CCW and Home are directly available on the landing page without a Debug Mode.
- [ ] Insert/Eject behavior works in simulator.
- [ ] failed verification retains ERROR compartment in carrier.
- [ ] successful dispense ejects compartment and empties Pxx.
- [ ] same-time medication schedules use one physical compartment/ejection.
- [ ] automated V4 tests pass.

### Gate B — remaining before final product-aligned M4 close

- [ ] prescription/medication wizard is implemented.
- [ ] prescription generates editable medication schedule.
- [ ] device schedule groups medications by exact date/time for caregiver review.
- [ ] compartment preparation is generated from device schedule.
- [ ] M3 insert/refill UI verifies against generated preparation plan.
- [ ] mobile-first summary page exists.
- [ ] core page-14/page-28/page-34 sequence transitions are encoded as golden tests.
- [ ] browser acceptance matches agreed V4 workflow.
- [ ] GitHub CI passes and PR is merged.

---

## 9. Milestone sequencing after rebaseline

Recommended sequence:

```text
M4-V4A  Mechanical + ejection + primary landing page controls
M4-V4B  Prescription + combined schedule
M4-V4C  Schedule-driven compartment preparation
M4-V4D  Golden-sequence validation + mobile-first product summary
        |
        v
M4-V4 complete
        |
        v
M5 production vision integration
```

This avoids building M5 on top of an incorrect mechanical/product workflow while preserving the substantial software foundation already completed in M0-M4.


### Appearance requirement

The V4 landing page supports user-selectable **Light** and **Dark** appearance modes.
The initial mode follows the browser/OS preference unless the user has already
saved a preference. The choice is presentation-only and is persisted locally in
the browser. Both modes must preserve the same mechanical, schedule, alert and
carousel semantics.

### PrototypeDesignV4b landing-page refinement

V4b keeps the V4 corrective mechanical model but makes the landing-page schedule semantics more explicit. The implementation shall show:

- solid green calendar day for a successfully dispensed dose;
- solid red calendar day for a failed dispense;
- green outlined day for a future scheduled dispense whose required contents are already loaded;
- red outlined day for a future scheduled dispense not yet loaded;
- solid blue indicator for today's simulated date;
- latest successfully dispensed dose below the calendar;
- earliest projected dose that is not yet loaded;
- a five-state legend matching those calendar semantics.

Same-time medication schedules are evaluated as one physical dispense-content requirement when determining whether a dose is already loaded.

---

## 10. QA correction: access-state reconciliation and post-load secure storage

Manual V4b inspection identified two implementation defects after the initial landing-page alignment:

1. the rotating position at Slot L could be empty in persisted carousel state while a stale simulator `FULLY_PRESENT` override caused LOAD to be rejected; and
2. primary LOAD persisted the new compartment but did not execute the V4b `Insert -> Store` rotation, leaving the newly loaded compartment accessible through Slot L.

The corrected behavior is:

```text
LOAD C-ID at current Pxx / Slot L
        |
        v
persist C-ID -> Pxx
        |
        v
find nearest empty P-position clockwise
        |
        v
rotate that empty P-position to Slot L
        |
        v
newly loaded C-ID is stored away from access opening
        |
        v
Slot L = EMPTY and ready for next load
```

For an initially empty HOME carousel this yields the V4b progression:

```text
HOME: P1 at L
LOAD C1 -> C1 stored at P1, P2 at L
LOAD C2 -> C2 stored at P2, P3 at L
LOAD C3 -> C3 stored at P3, P4 at L
...
```

Simulator occupancy must distinguish persisted carrier occupancy from transient access/pickup evidence. A stale normal `FULLY_PRESENT` override with no carrier placement and no unresolved scheduled-dispense access state may be reconciled to automatic occupancy. `UNSAFE_PARTIAL`, `UNKNOWN`, and an unresolved scheduled-dispense access state remain blocking conditions.

### Development RESET

Simulation mode exposes a destructive `POST /api/development/reset` action and a confirmation-gated RESET button under Simulation tools. RESET:

- deletes all application/runtime rows while retaining database schema/migration metadata;
- clears active load/refill state;
- resets simulated time to current wall time;
- clears simulator fault/access overrides;
- homes the empty carousel to `P1` at Slot L;
- leaves no patients, medications, schedules, doses, compartments, placements, alerts, or event history.

RESET is strictly a development/simulation capability and must not be exposed in production mode.

---

## V4b QA-02 — Longest-empty-range Store algorithm and secure Slot-L invariant

The Store operation is now defined by the `Storing Algorithm.xlsx` interpretation of
PrototypeDesignV4:

1. project P1-P12 occupancy onto the current fixed Base Slots A-L;
2. identify every maximal circular run of empty Slots;
3. select the longest run;
4. if several runs tie, select the run whose start requires the fewest 30-degree
   movements to reach Slot L;
5. if still tied, prefer clockwise movement;
6. if still tied, use fixed Slot order A through L;
7. rotate the P-position currently aligned with the selected range start to Slot L.

Stable storage invariant:

```text
READY / STORED / PARKED
    -> the P-position aligned with Slot L MUST be empty

MOVING / CHECKING / DISPENSING / LOADING
    -> temporary occupied alignment at Slot L is permitted
```

Insertion is rejected before persistence when the proposed occupancy cannot produce a
secure stored state. Therefore the carousel is operationally full at eleven installed
compartments even though the twelfth physical P-position is empty: that final empty
P-position is the mandatory Slot-L storage reserve.

The Store planner is shared by:

- primary manual LOAD;
- guided load/refill completion;
- manual EJECT/removal;
- failed scheduled verification parking;
- post-dispense pickup/timed-out resolution.

### Automated V4 scenario QA

Simulation mode now includes a built-in **V4 automated QA - 26 scenarios** runner.
It replays PrototypeDesignV4 scenarios 01-26, including the user-confirmed correction
that scenario 25 inserts **C1**, not C4. The runner validates transient Insert/Check/
Dispense/Remove states and every final Store state.

Every Store checkpoint asserts:

- the expected P-position is aligned with Slot L;
- Slot L is empty;
- installed-compartment count is correct;
- failed compartments remain ERROR/red until removed;
- the final scenario has 11 compartments with P6 empty at Slot L;
- an attempted twelfth insertion is rejected without changing persistence.

An optional external Playwright driver is included under `tools/v4_ui_qa.py`; it clicks
the built-in QA runner through the real React UI and captures a final screenshot.
