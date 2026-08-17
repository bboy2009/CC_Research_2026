# Milestone 2 Acceptance Checklist

## Simulator

- [ ] 12 carrier positions and fixed Stations A-L are represented.
- [ ] Home establishes a trusted reference.
- [ ] A carrier position can be moved to a requested fixed station.
- [ ] Station-L insertion/removal updates persisted placement state.
- [ ] Partial-removal and unknown Station-L states inhibit motion.
- [ ] Homing, motion, missing-compartment, and motor faults can be injected.
- [ ] Recovery clears injected simulator faults.

## UI

- [ ] Dashboard loads through the real FastAPI backend.
- [ ] Carousel displays all 12 fixed stations and current moving C-ID mapping.
- [ ] Stations A and L are visually distinct.
- [ ] Compartment detail shows persisted lifecycle, carrier position, and contents.
- [ ] Development controls can home, rotate, insert/remove, control lighting, and inject/recover faults.
- [ ] Backend fault/state changes are reflected by UI refresh.
- [ ] No frontend-only mock API exists.

## Quality gate

- [ ] Existing Python validation passes.
- [ ] M2 simulator/API tests pass.
- [ ] `npm run typecheck` passes.
- [ ] `npm run build` passes.
- [ ] GitHub CI passes with Python and frontend validation.
