# M6.6 — Preparation Planning & Container Assignment

## Purpose

M6.6 implements the caregiver preparation workflow between the Schedule calendar and the
existing controlled Container insertion/refill workflow.

The normal user path is:

1. Calendar
2. Time Slot
3. Confirm Preparation
4. Insert into Device

Preparation never invents an unscheduled dispense occurrence. Every preparation time slot is
derived from an actual medication/prescription schedule.

## Step 1 — Calendar

- Schedule calendar is the required entry point.
- The caregiver selects a date before opening Preparation.
- Calendar preparation dates are derived by the backend from active schedules for the requested
  month.
- Lifetime prescriptions are not truncated by an arbitrary frontend end date. They continue to
  project according to the requested calendar month and the normal backend materialization rules.

## Step 2 — Time Slot

The selected date is shown with weekday and full date.

Each time slot shows:
- scheduled time;
- medication names;
- number of medicines;
- before/after-meal context when defined by the associated prescription;
- a disclosure arrow to continue to confirmation.

### Add another time slot — Option 1

The `Add another time slot` action does not create an ad-hoc preparation record.

Instead it opens the real medication/prescription scheduling workflow:

- the caregiver may select an existing prescription and edit its schedule;
- existing prescriptions enter the medication wizard directly at Step 3 — Schedule;
- the caregiver may create a new medication/prescription if needed;
- a new medication launched from Preparation defaults its start date to the selected preparation
  date;
- after save, the application refreshes authoritative schedule data and returns to Preparation;
- the time-slot list is recalculated from the saved schedule;
- cancellation returns to the schedule-selection handoff without creating anything.

This keeps Schedule/Prescription as the source of truth for when medication is due.

## Step 3 — Confirm Preparation

The page displays the selected date/time and the medicines required by the selected dispense event.

The caregiver may:
- review medicines;
- change positive-integer quantities for this preparation;
- remove a medicine;
- add an existing medication;
- navigate to Add Medication if the medicine does not exist;
- select an eligible Container;
- save the preparation for later;
- continue into the controlled insertion workflow.

A preparation-specific content adjustment is an event-level preparation override. It does not
silently rewrite the prescription.

## Container selector

The normal Preparation selector lists C1 through C12.

Presentation states are:

1. `Unassigned`
2. `Assigned`
3. `Assigned and Inserted`

These are UI/read-model projections, not replacements for the canonical orthogonal domain axes.

### Unassigned

- selectable for the current preparation;
- no preparation date;
- no medicines;
- no Base Position, because it is not represented as inserted in the normal Preparation selector.

### Assigned

- not selectable for another preparation;
- shows linked preparation date;
- shows medication names;
- provides `View preparation`;
- does not show Base Position unless physical placement is known.

### Assigned and Inserted

- not selectable for another preparation;
- shows linked preparation date;
- shows medication names;
- shows Base Position from authoritative placement state;
- provides `View preparation`.

An installed-but-unassigned Container remains a recovery/error condition represented by the
canonical backend axes; it is not introduced as a fourth normal Preparation-selection state.

## Persistence and backend ownership

M6.6 introduces/persists `ContainerPreparationPlan` and preparation-plan items while reusing the
existing schedule, DeviceDispenseEvent, DoseAssignment, Container, placement, inspection, storage
acceptance and refill/insertion workflows.

The backend owns:
- date/time-slot projection;
- expected contents;
- persisted event-level preparation overrides;
- Container availability;
- assignment;
- readiness;
- physical placement/Base Position;
- insertion eligibility;
- audit records.

The frontend presents these results and collects caregiver intent.

## Insertion handoff

`Insert into Device` saves the selected preparation and Container assignment, then starts the
existing Base-Position-L insertion/refill workflow.

Medication contents cannot be edited in place after the assigned Container is already inserted.
The recovery/eject/reprepare flow must be used instead.

## Database

M6.6 advances the database migration baseline to version 10.

## Verification performed in the implementation workspace

- `python -m pytest -q`: 106 passed.
- `python tools/lint_requirements.py`: 202 active requirements / 202 unique IDs; PASS.
- Python source/test line-length audit: zero lines over 100 characters.

The execution environment did not contain the repository's mypy/ruff tools or a complete frontend
`node_modules`, therefore the local/CI release gate must still run:

```powershell
python -m ruff format --check .
python -m ruff check .
python -m mypy src/medicine_dispenser tests

cd frontend
npm ci
npm run build
```
