# Milestone 1B — SQLite Persistence Foundation

## Purpose

M1B introduces production persistence without adding HTTP/API behavior yet.

The implementation provides:

- connection-per-workflow SQLite access;
- `PRAGMA foreign_keys = ON` on every connection;
- deterministic ordered migrations executed at application startup;
- schema version history;
- concrete SQLite repositories;
- technology-independent repository and Unit-of-Work ports;
- an application-owned transaction boundary through `SqliteUnitOfWork`;
- database enforcement of one compartment per carrier position and at most 11 operational placements.

## Transaction Rule

Repositories never call `commit()` or `rollback()`.

The Unit of Work owns the transaction:

```python
with SqliteUnitOfWork(database) as uow:
    uow.compartments.save(compartment)
    uow.placements.save(placement)
    uow.events.save_system_event(event)
    uow.commit()
```

If the workflow raises before `commit()`, the entire transaction is rolled back.

## Database Initialization Rule

Schema creation and migration are application-startup responsibilities. `SqliteUnitOfWork`
does not call `Database.initialize()` and therefore does not acquire a migration/write lock on
every API request. The production FastAPI composition root runs migrations once through the
application lifespan before serving requests.

Tests that construct persistence infrastructure directly must initialize their temporary
database explicitly before opening a Unit of Work.

## Initial Schema

Version 1 creates:

- `schema_version`
- `patient`
- `medication`
- `schedule`
- `scheduled_dose`
- `dose_assignment`
- `removable_compartment`
- `compartment_medication`
- `compartment_placement`
- `carousel_state`
- `inspection_event`
- `presentation_event`
- `pickup_event`
- `alert`
- `system_event`

## Scope Boundary

M1B does not add FastAPI, frontend behavior, simulator state, vision, or serial hardware support.
Those remain later slices.
