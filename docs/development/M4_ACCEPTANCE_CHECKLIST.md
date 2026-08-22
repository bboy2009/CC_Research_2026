# Milestone 4 Acceptance Checklist

## Clock and scheduling

- [ ] `ClockPort` is used by M4 application scheduling/workflow logic.
- [ ] `SystemClock` exists for real wall-clock time.
- [ ] `SimulatedClock` supports deterministic test/development advancement.
- [ ] `ONCE`, `DAILY`, and `WEEKLY` schedules can generate concrete occurrences.
- [ ] Generated `ScheduledDose.due_at` is persisted as a timezone-aware UTC instant.
- [ ] Repeated scheduler evaluation does not duplicate an existing occurrence.
- [ ] Advancing the simulated clock through the API can create a due dose.

## Assignment and inspection

- [ ] `Schedule`, `ScheduledDose`, and `DoseAssignment` remain separate models.
- [ ] Assignment does not infer carrier position from C-ID.
- [ ] Removed, returned, empty, inactive, and error compartments are not eligible.
- [ ] The assigned C-ID is resolved to its current persisted carrier position.
- [ ] The target carrier position is moved to fixed Station A.
- [ ] Station-A medication verification runs through `VisionPort`.
- [ ] Inspection mismatch blocks only the affected dose and creates audit/alert evidence.

## Presentation and pickup

- [ ] Inspection MATCH is required before Station-L presentation.
- [ ] The same physical carrier position inspected at A is moved to L.
- [ ] Presentation creates a `PresentationEvent` and `READY_FOR_PICKUP` state.
- [ ] Simulated removal resolves the occurrence as `COLLECTED`.
- [ ] `COLLECTED` marks the compartment `REMOVED` and clears placement.
- [ ] Pickup does not claim or infer medication ingestion.
- [ ] Pickup timeout with the compartment still present resolves `NOT_COLLECTED`.
- [ ] Unsafe/unknown timeout evidence resolves `AMBIGUOUS_PICKUP`.

## Queue and safety

- [ ] A prior presented compartment prevents unsafe later presentation.
- [ ] Later due occurrences are preserved in `WAITING_FOR_ACCESS`.
- [ ] A later eligible dose remains serviceable after an unrelated inspection failure.

## API and UI

- [ ] `GET /api/dose-workflow` returns current simulated time and persisted occurrence states.
- [ ] `POST /api/dose-workflow/tick` runs the M4 orchestrator.
- [ ] `POST /api/development/clock/advance` advances simulated time and runs the orchestrator.
- [ ] React UI displays `READY_FOR_PICKUP`, `NOT_COLLECTED`, `AMBIGUOUS_PICKUP`, and `BLOCKED` states.
- [ ] React UI communicates only through real FastAPI routes.

## Validation and release

- [ ] `scripts/run_m4_checks.ps1` passes.
- [ ] Browser success flow passes end to end.
- [ ] Browser occupied-Station-L scenario is confirmed.
- [ ] Git status contains only intended source/configuration/documentation changes.
- [ ] GitHub CI passes on the M4 pull request.
- [ ] M4 pull request is merged into `main`.
- [ ] Merged commit is tagged `m4-complete`.
