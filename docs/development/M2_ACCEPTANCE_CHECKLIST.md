# Milestone 2 Acceptance Checklist

## Simulator

- [x] 12 carrier positions and fixed Stations A-L are represented.
- [x] Home establishes a trusted reference.
- [x] A carrier position can be moved to a requested fixed station.
- [x] Station-L insertion/removal updates persisted placement state.
- [x] Partial-removal and unknown Station-L states inhibit motion.
- [x] Homing, motion, missing-compartment, and motor faults can be injected.
- [x] Recovery clears injected simulator faults.

## UI

- [x] Dashboard loads through the real FastAPI backend.
- [x] Carousel displays all 12 fixed stations and current moving C-ID mapping.
- [x] Stations A and L are visually distinct.
- [x] Compartment detail shows persisted lifecycle, carrier position, and contents.
- [x] Development controls can home, rotate, insert/remove, control lighting, and inject/recover faults.
- [x] Backend fault/state changes are reflected by UI refresh.
- [x] No frontend-only mock API exists.

## Quality gate

- [x] Existing Python validation passes.
- [x] M2 simulator/API tests pass.
- [x] `npm run typecheck` passes.
- [x] `npm run build` passes.
- [x] GitHub CI passes with Python and frontend validation.
