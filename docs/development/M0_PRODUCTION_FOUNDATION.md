# Medicine Dispenser — Milestone 0 Production Foundation

## Purpose

Milestone 0 establishes a clean production Python package without yet implementing product features.

The production package is:

```text
src/medicine_dispenser/
```

Previous prototypes remain separate:

```text
src/system_proto_1/
src/system_proto_2/
src/system_proto_3/
```

Production code must not import either prototype.

## Architecture boundaries

The production package is divided into:

```text
api          HTTP/presentation boundary; implemented from M1 onward
application  Product workflows/use cases
domain       Pure product concepts and rules
ports        Interfaces required by application logic
adapters     Technology-specific implementations
persistence  Database implementation
simulator    Stateful V3 development simulator
config       Runtime configuration and logging
```

Expected dependency direction:

```text
API
 |
 v
Application
 |
 +----> Domain
 |
 +----> Ports
          ^
          |
      Adapters
```

The `domain` layer must not depend on FastAPI, SQLite, OpenAI, OpenCV, serial libraries, or hardware SDKs.

## Environment setup

From the repository root:

```powershell
powershell -ExecutionPolicy Bypass -File .\scripts\setup_m0.ps1
```

## Run the M0 smoke test

```powershell
powershell -ExecutionPolicy Bypass -File .\scripts\run_medicine_dispenser.ps1
```

## Run validation

```powershell
powershell -ExecutionPolicy Bypass -File .\scripts\run_m0_checks.ps1
```

## Configuration

Runtime settings are defined in:

```text
src/medicine_dispenser/config/settings.py
```

Local values are read from `.env`.

`.env.example` is committed.

`.env` is not committed.

## Dependency management

Application and development dependency ranges are declared in `pyproject.toml`.

Input files for `pip-tools` are:

```text
requirements/medicine-dispenser.in
requirements/medicine-dispenser-dev.in
```

The setup script generates:

```text
requirements/medicine-dispenser.txt
requirements/medicine-dispenser-dev.txt
```

These generated lock files should be committed once successfully compiled on the project's supported Python environment.

## What M0 intentionally does not implement

M0 does not yet implement:

- V3 domain entities
- SQLite product schema
- FastAPI routes
- V3 simulator behavior
- React UI
- medication scheduling
- OpenAI/OpenCV vision
- camera integration
- serial communication
- Arduino firmware

Those are later milestones.
