# Milestone 1 Acceptance Checklist

Milestone 1 establishes the Mechanical Design V3 domain, SQLite persistence foundation,
and initial FastAPI contracts.

## M1A — V3 domain model

- [x] `RemovableCompartment` identity is independent from carrier position and station.
- [x] Carrier positions are limited to P01-P12.
- [x] Fixed stations A-L are represented independently from carrier positions.
- [x] `CarouselPose` maps rotating positions to fixed stations.
- [x] At most 11 compartments may be installed operationally.
- [x] A C-ID may move to a different carrier position without changing identity.
- [x] Patient, Medication, Schedule, ScheduledDose, assignments, and event models exist.
- [x] Compartment lifecycle and ScheduledDose state remain separate state machines.

## M1B — SQLite persistence

- [x] Versioned SQLite migration framework exists.
- [x] Fresh database migrates deterministically from version 0 to version 1.
- [x] Re-running migrations is idempotent.
- [x] Foreign keys are enabled on every SQLite connection.
- [x] Repositories do not commit or rollback independently.
- [x] `SqliteUnitOfWork` owns one workflow transaction.
- [x] Failed workflows rollback without partial persisted state.
- [x] Database constraints enforce unique placement and the 11-compartment maximum.
- [x] Database migrations run at application startup, not on every Unit of Work.

## M1C — FastAPI skeleton

- [x] `GET /api/health` is available.
- [x] `GET /api/device` is available.
- [x] `GET /api/carousel` returns all 12 carrier positions.
- [x] Compartment list/detail routes are available.
- [x] Patient list/create routes are available.
- [x] Medication list/create routes are available.
- [x] Schedule list/create routes are available.
- [x] `GET /api/next-dose` is backed by SQLite.
- [x] `GET /api/alerts` is backed by SQLite.
- [x] API routes depend on the application service rather than `sqlite3` directly.
- [x] Production application startup initializes/migrates the database before serving requests.

## Quality gate

- [ ] `scripts/run_m0_checks.ps1` passes after the M1 finalization overlay is applied.
- [ ] FastAPI starts locally and `/docs` is reachable.
- [ ] Git status contains only intended source/configuration/documentation changes.
- [ ] M1 feature branch is pushed to GitHub.
- [ ] Medicine Dispenser CI passes on the M1 pull request.
- [ ] M1 pull request is merged into `main`.

When all quality-gate items are checked, Milestone 1 is closed and Milestone 2 may begin.
