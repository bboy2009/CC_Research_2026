# M4-V4 Primary Landing Page Update

## Purpose

This update applies the approved landing-page layout and removes the separate Debug Mode requirement.

The user-approved interaction model intentionally overrides the earlier PrototypeDesignV4 proposal that hid P-position indicators and CW/CCW/Home controls behind Debug Mode.

## Primary desktop layout

```text
+----------------------+----------------------+----------------------+
|                      | NEXT SCHEDULED DOSE  |                      |
|       CAROUSEL       +----------------------+      CALENDAR        |
|                      | LATEST ALERT         |                      |
| Slot A-L + P1-P12    +----------------------+----------------------+
|                      | PRESCRIPTIONS        | LAST DISPENSED DOSE  |
+----------------------+----------------------+                      |
| EJECT        LOAD    |                      |                      |
|  CW    HOME    CCW   |                      |                      |
+----------------------+----------------------+----------------------+
```

## Device column

The device column always shows:

- fixed base Slots A-L;
- rotating positions P1-P12;
- compartment occupancy and V4 color semantics;
- Eject;
- Load;
- Rotate CW 30 degrees;
- Home;
- Rotate CCW 30 degrees.

There is no Debug Mode or Debug toggle.

Simulation-only controls such as fault injection are retained under a secondary collapsible **Simulation tools** section so the primary device controls remain simple.

## Summary column

The summary column shows:

1. Next scheduled dose;
2. Latest active alert;
3. Active prescriptions joined from the existing medication and schedule APIs.

The primary cards are intentionally concise. Existing detailed M3/M4 workflow panels remain available below the landing page under **Detailed workflows and simulation**.

## Calendar / dose-status column

PrototypeDesignV4b refines the right-hand landing-page column. The month calendar now communicates five distinct dose states:

- solid green: dose successfully dispensed;
- solid red: dose failed to be dispensed correctly;
- green outline: dose already loaded;
- red outline: dose not yet loaded;
- solid blue: today's simulated date.

Below the calendar the page shows:

1. **Last Dispensed Dose** - the latest successfully dispensed occurrence and its C-ID when recorded;
2. **Next Dose Not Yet Loaded** - the earliest projected device dispense event whose medication/quantity combination does not yet have a matching loaded compartment;
3. **Add New** - entry point into the detailed medication/schedule workflow;
4. the five-state calendar legend.

For same-time medication schedules, the landing-page projection groups the required medication quantities into one physical dispense event before evaluating whether a matching compartment is already loaded.

The application workflow and SQLite backend remain authoritative; the calendar and load-readiness calculations are presentation summaries rather than a new persistence model.

## Responsive behavior

- wide desktop: three columns;
- medium desktop/tablet: two columns with calendar spanning the next row;
- mobile/narrow: one column.

## Out of scope for this update

The following remain part of later V4 alignment slices:

- richer Prescription domain model;
- medication/prescription wizard;
- persisted grouped `DispenseEvent` model;
- schedule-generated compartment preparation plans;
- final mobile product navigation and visual polish.


## Light and dark appearance

The landing page supports both light and dark modes.

- The initial appearance follows the browser/operating-system color preference when no prior selection exists.
- The user can explicitly select **Light** or **Dark** from the landing-page header.
- The selected mode is persisted in browser `localStorage` under `medicine-dispenser-theme`.
- The selected appearance applies to the primary landing page and the expanded workflow/simulation area.
- Semantic carousel colors remain stable across themes:
  - green = normal/verified compartment;
  - yellow = current/active action;
  - red = fault/error;
  - unoccupied positions remain visually subdued.

The appearance toggle is a presentation preference only. It does not modify device, schedule, medication, simulator, or persistence state.

## PrototypeDesignV4b compatibility

The V4b document is compatible with the existing V4 corrective mechanics:

- Home remains P1 at Slot L.
- CW and CCW remain 30-degree increments.
- Load, Eject, CW, Home and CCW remain directly available without a separate Debug Mode.
- Light/Dark remains a first-class landing-page preference.
- Carousel green/yellow/red/empty semantics are unchanged.

The material V4b landing-page change is the richer calendar/right-column status model described above.
