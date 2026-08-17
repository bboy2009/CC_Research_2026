# Milestone 2 — Stateful V3 Simulator and First Interactive UI

## Objective

Deliver the first externally demonstrable product slice using the real FastAPI, domain model, SQLite persistence, and a stateful simulated device.

## Backend additions

- `DevicePort` and `SimulationControlPort` contracts.
- Stateful `CarouselSimulator` and `SimulatedDeviceAdapter`.
- Device states: `POWER_ON`, `HOMING`, `READY`, `MOVING`, `ACCESS_WAIT`, `FAULT`.
- Fault injection: homing failure, motion timeout, partial removal, unknown Station-L state, missing compartment, and motor failure.
- Development-mode API controls for home, movement, lighting, insertion/removal, Station-L state, fault injection, and recovery.
- Simulator pose/placement changes are synchronized with SQLite.

## Frontend additions

The React/TypeScript application is under `frontend/` and uses the real `/api` endpoints through the Vite development proxy.

Primary surfaces:

- Dashboard status cards.
- 12-station V3 carousel visualization.
- Compartment detail.
- Development controls.
- Fault and Station-L safety visualization.

## Development endpoints

- `GET /api/development/status`
- `POST /api/development/home`
- `POST /api/development/move`
- `POST /api/development/light`
- `POST /api/development/insert`
- `POST /api/development/remove`
- `POST /api/development/fault`
- `POST /api/development/handoff`
- `POST /api/development/recover`

These endpoints are registered only when `SIMULATION_MODE=true`.

## Local startup

Terminal 1:

```powershell
powershell -ExecutionPolicy Bypass -File .\scripts\run_medicine_dispenser.ps1
```

Terminal 2:

```powershell
powershell -ExecutionPolicy Bypass -File .\scripts\run_frontend.ps1
```

Open `http://127.0.0.1:5173`.

## Validation

```powershell
powershell -ExecutionPolicy Bypass -File .\scripts\run_m2_checks.ps1
```
