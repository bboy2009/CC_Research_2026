# M6.6 Documentation Alignment Review

## Review basis

Implementation baseline:
- DeviceSubset(10)
- M6.6 Preparation Planning & Container Assignment implementation

Documentation baseline:
- Product Requirements v1.14
- System Requirements v1.10
- UI/UX Baseline v1.6
- Full Build Plan v2.7
- Terminology Migration Note v1.4
- requirements_registry.csv (202 active requirements)

## Summary

The existing documents remain directionally compatible with M6.6, especially around schedule-driven
preparation, canonical Container/assignment/placement separation, verification, and controlled
Position-L insertion. However, M6.6 makes several previously broad concepts explicit and resolves one
previously open product decision: adding another preparation time routes through the real
prescription/schedule workflow rather than creating an ad-hoc dispense event.

The recommended approach is to consolidate by document responsibility rather than copying the same
M6.6 rules into every document.

## Discrepancies and required clarification

### 1. Milestone sequencing is stale

**Current documentation**

Full Build Plan v2.7 describes M6.5 as the next/current gap-closure milestone and M7 as the next
milestone after M6.5.

**Implementation**

M6.5 is now the accepted baseline and M6.6 has been inserted before M7.

**Recommendation**

Create Full Build Plan v2.8:
- mark M6.5 complete;
- insert `M6.6 — Preparation Planning & Container Assignment`;
- keep M7 objectives unchanged;
- make M6.6 acceptance a prerequisite for M7.

### 2. Preparation UX is underspecified

**Current documentation**

UI/UX Baseline v1.6 calls for preparation/readiness detail but does not normatively define the
three-step flow.

**Implementation**

Preparation is explicitly:
1. Calendar
2. Time Slot
3. Confirm Preparation
then handoff to Insert into Device.

**Recommendation**

UI/UX Baseline v1.7 should be the authoritative home for the detailed interaction contract. PRD and
SRD should reference it rather than duplicate screen layout.

### 3. Date selection is now mandatory

**Current documentation**

The established Schedule/calendar is required, but the current documents do not clearly say that a
generic Preparation shortcut must not bypass date selection.

**Implementation**

A caregiver must select a calendar date before entering Preparation.

**Recommendation**

Add a product-level requirement that normal preparation begins from a selected date/event context.

### 4. Lifetime calendar projection is now explicit

**Current documentation**

Lifetime prescriptions/no-end-date scheduling exists, but there is no explicit UX requirement
prohibiting an arbitrary frontend projection cutoff.

**Implementation**

Preparation-calendar dates are requested by calendar month and projected from active schedules.
A lifetime prescription is not stopped merely because the UI previously looked only ~90 days ahead.

**Recommendation**

PRD: state the product behavior.
SRD: define bounded query/materialization horizons as implementation/performance details, while
requiring that navigation to a future month can project eligible lifetime schedules.

### 5. `Add another time slot` is resolved as scheduler handoff

**Current documentation**

There is no authoritative decision for an empty/ad-hoc preparation time.

**Implementation decision — Option 1**

Preparation does not create ad-hoc DeviceDispenseEvents. `Add another time slot` navigates to
medication/prescription scheduling:
- choose an existing prescription to edit its frequency/times; or
- create a new medication/prescription;
- save through normal scheduling validation;
- return to Preparation and recalculate the selected date.

**Important consequence**

Editing an existing recurring prescription can affect more dates than the currently selected
preparation date. The existing prescription-impact preview/re-preparation logic therefore remains
required.

**Recommendation**

Make this rule explicit in PRD, SRD, UI/UX and the requirements registry. Do not introduce a parallel
one-time preparation-event model in M6.6.

### 6. Container presentation states must remain derived

**Current documentation**

Canonical state is correctly represented as orthogonal assignment, placement, content validity,
storage outcome, lifecycle and trust facts.

**Implementation**

Preparation uses three normal presentation labels:
- Unassigned
- Assigned
- Assigned and Inserted

**Recommendation**

UI/UX should define these as derived labels only. SRD must retain the canonical axes. Do not add an
`ASSIGNED_INSERTED` persisted domain enum merely to mirror the UI.

### 7. Base Position semantics need one explicit UI rule

**Current documentation**

Container ID, Carrier Slot and Base Position are distinct, and Base Position represents physical
device location.

**Implementation**

The normal Preparation list does not show Base Position for an Unassigned Container. Base Position is
shown for inserted/placed Containers.

**Edge case**

The canonical model permits an installed-but-unassigned recovery state (`ACCEPTED_UNASSIGNED` etc.).
That remains a recovery condition rather than a fourth normal preparation-selection state.

**Recommendation**

UI/UX: define the normal-list rule and recovery exception.
SRD/Terminology Note: retain the existing canonical placement rules unchanged.

### 8. Event-specific preparation content overrides need normative wording

**Current documentation**

Expected contents are primarily described as derived from schedules/DeviceDispenseEvents.

**Implementation**

Before insertion, an authorized caregiver may adjust medicines/quantities for the selected
preparation. The persisted `ContainerPreparationPlan` becomes the expected-content requirement for
that specific event while leaving the prescription unchanged.

**Recommendation**

PRD should specify that this is an authorized one-event override.
SRD should specify precedence, audit, verification and immutability rules:
- does not alter the prescription;
- does not alter unrelated future occurrences;
- records actor/time/change;
- becomes expected contents for storage acceptance and due-time verification for that event;
- cannot be edited in place after the Container is inserted.

### 9. `ContainerPreparationPlan` milestone ownership is ambiguous

**Current documentation**

Build Plan v2.7 already mentions a ContainerPreparationPlan-driven preparation/load/refill flow under
M6.5.

**Implementation**

The first-class persisted preparation-plan workflow is completed as part of M6.6.

**Recommendation**

Build Plan v2.8 should state that M6.5 established the preparation/readiness foundation and M6.6
completes the caregiver planning/assignment workflow. Avoid implying two separate plan models.

### 10. Insertion selection timing has changed

**Current documentation**

Some M6.5 wording describes event selection during the normal Position-L insertion workflow.

**Implementation**

M6.6 moves normal user intent earlier:
date -> event/time -> contents -> Container -> Insert into Device.
The existing Position-L workflow remains responsible for physical insertion, inspection and storage.

**Recommendation**

SRD should distinguish:
- preparation/assignment intent before insertion; from
- authoritative physical insertion/storage acceptance at Position L.

### 11. Requirements traceability does not yet identify M6.6

**Current registry**

Existing preparation IDs stop at:
- PRD-PREP-009
- SW-PREP-003
- UX-PREP-001

They are associated with M6.5.

**Recommendation**

After approving the M6.6 specification, add new active requirements rather than silently rewriting
the M6.5 requirements.

Suggested IDs:

- `PRD-PREP-010` — date-first preparation entry.
- `PRD-PREP-011` — preparation time slots derive only from real schedules; Add Another Time routes
  to scheduling.
- `PRD-PREP-012` — authorized event-specific preparation override semantics.
- `PRD-PREP-013` — normal Container selection states and assignment restrictions.
- `PRD-PREP-014` — save-for-later and insertion handoff.

- `SW-PREP-004` — month/date preparation projection including lifetime schedules.
- `SW-PREP-005` — persisted ContainerPreparationPlan override precedence and audit.
- `SW-PREP-006` — Container availability/linked-preparation read model.
- `SW-PREP-007` — scheduler handoff; no ad-hoc preparation occurrence.
- `SW-PREP-008` — atomic assignment and insertion handoff.

- `UX-PREP-002` — Calendar -> Time Slot -> Confirm Preparation flow.
- `UX-PREP-003` — time-slot medicine/meal-context presentation.
- `UX-PREP-004` — C1-C12 list and three derived presentation states.
- `UX-PREP-005` — Add Another Time scheduling handoff.

Exact wording should be finalized while producing the next authoritative document set.

## Recommended consolidation structure

### Product Requirements v1.15

Own only product behavior:
- date-first preparation;
- schedule-derived time slots;
- no ad-hoc preparation time in M6.6;
- event-specific caregiver preparation override;
- Container choice restrictions;
- Save for Later;
- Insert into Device;
- lifetime-calendar behavior.

Do not include API names, table names, React navigation or visual layout details.

### System Requirements v1.11

Own technical/canonical semantics:
- ContainerPreparationPlan and item persistence;
- schedule/event/preparation precedence;
- projection/read models;
- container state derivation;
- assignment/placement separation;
- transaction boundaries;
- audit;
- insertion handoff;
- verification/readiness behavior;
- impact of prescription edits.

Do not reproduce screen layouts.

### UI/UX Baseline v1.7

Own:
- the three preparation screens;
- progress/back navigation;
- selected date/weekday;
- time-slot medicine and meal context;
- Add Another Time scheduling handoff;
- preparation medicine editing;
- C1-C12 list;
- normal derived states;
- linked-preparation navigation;
- responsive/light/dark/accessibility behavior.

### Full Build Plan v2.8

Own:
- M6.5 complete status;
- M6.6 scope, implementation sequence and acceptance gate;
- M7 remains physical hardware integration.

Avoid redefining domain rules already in PRD/SRD.

### Terminology Migration Note v1.4

No new version is required solely for M6.6 if the current Container / Carrier Slot / Base Position
definitions remain unchanged.

If edited, add only the clarification that `Assigned and Inserted` is a UI projection and not a new
canonical domain state.

### Requirements registry

Add the approved M6.6 IDs and mapping to:
- implementation modules;
- tests;
- UI acceptance cases.

Use `supersedes` only where an older requirement is truly replaced. Do not duplicate unchanged M6.5
rules under new IDs.

## Recommended documentation release package

After wording approval, release these together:

- Product Requirements v1.15
- System Requirements v1.11
- UI/UX Baseline v1.7
- Full Build Plan v2.8
- requirements_registry.csv updated for M6.6
- requirements_history.csv updated where supersession occurs
- optional release note summarizing M6.6

This keeps one authority per concern and avoids the additive-document contradiction pattern identified
in earlier architecture reviews.
