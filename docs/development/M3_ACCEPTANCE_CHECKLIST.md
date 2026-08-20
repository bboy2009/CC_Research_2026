# Milestone 3 Acceptance Checklist

## Backend / workflow

- [x] A requested C-ID can start loading only when the device is READY and Station L is EMPTY.
- [x] The workflow waits for `FULLY_PRESENT` insertion evidence before verification.
- [x] Expected medication and quantity are displayed through the API/UI.
- [x] Simulated compartment identity verification is invoked at Station L.
- [x] Simulated medication verification is invoked at Station L.
- [x] Verification failure leaves placement/content state unchanged.
- [x] Successful verification atomically persists lifecycle, placement, contents and audit events.
- [x] Successful loading repositions an empty carrier position to Station L for the next insertion.

## Refill behavior

- [x] C-ID is independent of carrier position.
- [x] Initial C-1 through C-11 loading succeeds with 11 unique persisted placements.
- [x] C-1, C-2 and C-4 can be removed and refilled without changing unrelated placements.
- [x] Maximum 11 operational compartments remains enforced.

## UI / API

- [x] Guided refill UI identifies the requested C-ID.
- [x] Guided refill UI displays expected medication/quantity.
- [x] Guided refill UI displays Station-L readiness and insertion status.
- [x] Guided refill UI displays identity/medication verification status.
- [x] Guided refill UI displays completion and next-access repositioning.
- [x] UI uses the real FastAPI contract; no frontend-only mock API is introduced.

## Quality gate

- [x] `scripts/run_m3_checks.ps1` passes.
- [x] API docs are accessible.
- [x] M3 guided refill completes through the browser against the real simulator.
- [x] Git status contains only intended source/configuration/documentation changes.
- [x] GitHub CI passes on the M3 PR.
- [x] M3 PR is merged into `main`.
- [x] `m3-complete` tag is created on the merged `main` commit.

## Deferred UX work

The M3 loading/refill workflow is functionally complete and validated end-to-end.

Caregiver-facing usability improvements are intentionally deferred to a later
product UX refinement milestone. Known improvements include:

- step-by-step guided loading/refill presentation;
- reduction of developer/internal terminology;
- clearer success and recovery screens;
- medication names/strength rather than internal IDs;
- automatic active-workflow refresh;
- stronger separation between caregiver and simulator/development controls.

These items do not block M3 functional acceptance.