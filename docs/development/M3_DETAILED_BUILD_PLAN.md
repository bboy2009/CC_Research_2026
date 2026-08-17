# Milestone 3 — Loading and Refill Workflows

## Objective

Implement the Station-L caregiver loading/refill process on top of the real FastAPI,
SQLite persistence, V3 simulator and React UI delivered in M0–M2.

The milestone must support both initial loading and return/refill in arbitrary C-ID
order. C-ID identity must never be inferred from carrier position.

## Source-aligned scope

The approved detailed build plan defines M3 as:

- request a specific C-ID and confirm Station L is available;
- wait for insertion and acquire presence evidence;
- optionally verify C-ID and display expected contents;
- invoke Station-L medication verification;
- transactionally persist placement plus load/verification audit evidence;
- rotate the carrier to expose an empty position for the next insertion;
- allow removed compartments to return in arbitrary C-ID order;
- persist the resulting C-ID-to-carrier-position mapping after each successful refill;
- provide a guided React loading/refill interface.

## Vertical slices

### M3.1 — Verification boundary and workflow model

Files:

- `ports/vision_port.py`
- `adapters/vision/simulated_vision.py`
- `application/load_compartment_workflow.py`
- `application/refill_workflow.py`

Behavior:

1. Validate C-ID and requested medication contents.
2. Require a homed/READY device and an EMPTY Station L.
3. Bind the interaction to the carrier position currently aligned with L.
4. Wait until the physical/simulated handoff evidence is `FULLY_PRESENT`.
5. Run identity and medication verification through `VisionPort`.
6. Keep failed verification from mutating placement/content state.

M3 uses a deterministic simulated Vision adapter. Production camera/provider integration
remains deferred to M5.

### M3.2 — Atomic persistence

On successful verification, one application-owned Unit of Work persists:

- `RemovableCompartment.lifecycle = VERIFIED`;
- the current `CompartmentPlacement`;
- replacement `CompartmentMedication` rows;
- a Station-L `InspectionEvent`;
- a `COMPARTMENT_LOAD_VERIFIED` `SystemEvent`.

No placement/content is committed before verification passes.

### M3.3 — Prepare next Station-L access

After a successful commit:

1. synchronize the simulator with authoritative persisted placement state;
2. find an unoccupied carrier position;
3. rotate that position to fixed Station L;
4. persist the updated `CarouselPose`;
5. report the next access position to the UI.

Because V3 has 12 indexed carrier positions and at most 11 installed operational
compartments, at least one empty carrier position is available in a valid operational
state.

### M3.4 — Refill in arbitrary C-ID order

`RefillWorkflow` exposes compartments in states that require loading/return handling,
including `REMOVED`, `RETURNED`, `AVAILABLE_EMPTY`, and `ERROR`.

The workflow does not calculate carrier position from the numeric part of C-ID.
Each successful return is mapped to whichever empty rotating carrier position is
currently presented at Station L.

Required scenario:

1. establish an installed set;
2. remove C-1, C-2 and C-4 while leaving other C-IDs in place;
3. return/load C-1, C-2 and C-4;
4. confirm unrelated placements are unchanged;
5. confirm all final placements remain unique and within the 11-compartment limit.

### M3.5 — FastAPI contract

New product endpoints:

- `GET /api/refill`
- `POST /api/refill/start`
- `POST /api/refill/observe-insertion`
- `POST /api/refill/verify`
- `POST /api/refill/clear`

The existing development handoff control remains available in simulation mode to
simulate physical insertion evidence.

### M3.6 — Guided React workflow

The M2 dashboard gains a caregiver-oriented `Load / refill compartment` panel that:

- identifies C-ID;
- selects expected medication and quantity;
- displays Station-L target/readiness;
- displays insertion state;
- displays identity and medication verification results;
- displays completion/reposition state;
- lists persisted compartments needing return/refill;
- provides a simulation-only insertion action while preserving the same real API flow.

The lower-level M2 development controls remain available but secondary.

## Transaction boundary

Successful load:

```text
presence detected at Station L
        ↓
identity verification MATCH
        ↓
medication verification MATCH
        ↓
BEGIN SQLite transaction
        ↓
compartment VERIFIED
placement saved
contents replaced
inspection event saved
system event saved
        ↓
COMMIT
        ↓
simulator sync
        ↓
move next empty carrier position to Station L
```

Failed verification:

```text
verification MISMATCH/UNKNOWN/AMBIGUOUS
        ↓
NO placement write
NO contents write
NO VERIFIED lifecycle transition
        ↓
UI shows verification failure
```

## Automated acceptance scenarios

1. Successful single-compartment load persists VERIFIED state, placement, contents and audit evidence.
2. Verification mismatch persists no placement/content state.
3. Initial loading of C-1 through C-11 produces exactly 11 unique placements.
4. Out-of-order refill of C-1, C-2 and C-4 succeeds without changing unrelated installed C-IDs.
5. FastAPI guided flow completes using the stateful M2 simulator.
6. Existing M0–M2 tests continue to pass.
7. Frontend TypeScript and production build continue to pass.

## Deliberate deferrals

M3 does not implement:

- real camera capture;
- production vision/provider calls;
- scheduled due-dose generation;
- Station-A scheduled inspection;
- pickup timing/adherence;
- role/authorization enforcement;
- durable recovery of an interrupted in-progress UI interaction.

Those belong to later milestones in the approved build sequence.
