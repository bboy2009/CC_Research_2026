# Milestone 1A — Mechanical Design V3 Domain Model

Milestone 1 is being implemented in three controlled slices:

1. **M1A — Pure domain model and invariants**
2. **M1B — SQLite migrations, repositories, and Unit of Work**
3. **M1C — FastAPI application and initial API contracts**

M1A establishes the product concepts that persistence, APIs, simulation, and workflows will use.

## Mechanical separation

The domain intentionally separates:

- `RemovableCompartment` — physical C-ID;
- `CarrierPosition` — one of twelve rotating positions;
- `Station` — one of twelve fixed base stations A-L;
- `CarouselPose` — the rotational alignment between carrier and base;
- `CompartmentPlacement` — the current C-ID-to-carrier-position mapping.

A C-ID can therefore move to a new station as the carrier rotates without its identity changing.

## Central invariants

M1A enforces:

- exactly twelve valid carrier position identifiers, P01-P12;
- fixed stations A-L;
- Station A as the scheduled medication inspection station;
- Station L as the load/refill/handoff/pickup station;
- no more than eleven simultaneously installed operational compartments;
- no duplicated C-ID in the placement map;
- no two installed compartments in the same carrier position;
- registered C-IDs are not artificially limited to twelve;
- schedule end date cannot precede start date;
- schedule timezone must be a valid IANA timezone;
- concrete ScheduledDose timestamps must be timezone-aware;
- compartment lifecycle and ScheduledDose state remain separate state machines.

## Deliberate deferrals

M1A does not yet implement:

- SQLite schema or repositories;
- Unit of Work;
- FastAPI;
- DevicePort or simulator;
- loading/refill workflows;
- scheduling occurrence generation;
- vision integration;
- serial/hardware control;
- React UI.

Those are introduced in the subsequent milestone slices according to the build plan.
