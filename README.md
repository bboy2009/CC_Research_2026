# CC Research 2026 — Medicine Dispensing Device

## Overview

This repository contains the software research, prototype implementations, and production application for a personal medicine dispensing device.

The project has evolved through several software prototypes and is now transitioning into a production-oriented architecture aligned with:

- **PRD v1.5**
- **SRD v1.2**
- **Mechanical Design V3**
- completed Milestone 0 production foundation
- completed Milestone 1 V3 domain, SQLite persistence, and FastAPI skeleton

The current production application is located in:

```text
src/medicine_dispenser/
```

Previous prototypes remain in the repository for reference, experimentation, comparison, and selective code migration.

They must remain isolated from the production application.

---

# Repository Structure

The high-level structure is:

```text
CC_Research_2026/
│
├── .github/
│   └── workflows/
│       └── medicine-dispenser-ci.yml
│
├── .env.example
├── .gitattributes
├── .gitignore
├── pyproject.toml
├── README.md
│
├── requirements/
│   ├── medicine-dispenser.in
│   ├── medicine-dispenser.txt
│   ├── medicine-dispenser-dev.in
│   └── medicine-dispenser-dev.txt
│
├── scripts/
│   ├── setup_m0.ps1
│   ├── run_m0_checks.ps1
│   └── run_medicine_dispenser.ps1
│
├── src/
│   ├── system_proto_1/
│   │   └── ...
│   │
│   ├── system_proto_2/
│   │   └── ...
│   │
│   ├── system_proto_3/
│   │   └── ...
│   │
│   └── medicine_dispenser/
│       ├── __init__.py
│       ├── main.py
│       ├── py.typed
│       │
│       ├── config/
│       │   ├── __init__.py
│       │   ├── settings.py
│       │   └── logging_config.py
│       │
│       ├── api/
│       │   └── __init__.py
│       │
│       ├── application/
│       │   └── __init__.py
│       │
│       ├── domain/
│       │   ├── __init__.py
│       │   ├── enums/
│       │   │   └── __init__.py
│       │   └── models/
│       │       └── __init__.py
│       │
│       ├── ports/
│       │   └── __init__.py
│       │
│       ├── adapters/
│       │   └── __init__.py
│       │
│       ├── persistence/
│       │   └── __init__.py
│       │
│       └── simulator/
│           └── __init__.py
│
├── data/
│   ├── system_proto_1/
│   ├── system_proto_2/
│   ├── system_proto_3/
│   └── medicine_dispenser/
│
├── tests/
│   ├── unit/
│   └── integration/
│
├── docs/
│   └── ...
│
└── firmware/
    └── ...
```

Some directories shown above are introduced progressively in later milestones and may not yet contain implementation code.

---

# Software Generations

## Prototype Systems

The prototype packages are:

```text
src/system_proto_1/
src/system_proto_2/
src/system_proto_3/
```

These packages contain earlier experiments and working prototype implementations.

They may include:

- vision experiments;
- calibration logic;
- SQLite prototype schemas;
- OpenAI Vision integration;
- computer-vision experiments;
- experiment runners;
- measurement tools;
- prototype workflow code.

The prototypes are retained because they provide useful evidence, experiments, and implementation references.

However, production code must not directly depend on them.

For example, this is prohibited:

```python
from system_proto_3.vision.vision_engine import VisionEngine
```

Production functionality that originates in a prototype must instead be selectively ported or refactored into the production package.

---

## Production Application

The production package is:

```text
src/medicine_dispenser/
```

The package name intentionally describes the product rather than the development stage.

Preferred imports therefore look like:

```python
from medicine_dispenser.config.settings import Settings
```

rather than:

```python
from system_production.config import Settings
```

or:

```python
from system_proto_3.config import Settings
```

The old `src/system_production/` scaffold has been retired in favor of the clean `medicine_dispenser` package.

---

# Production Architecture

The target dependency direction is:

```text
Browser / UI
     |
     v
API
     |
     v
Application Workflows
     |
     +--------------------+
     |                    |
     v                    v
   Domain               Ports
                          ^
                          |
                       Adapters
```

The main architectural areas are:

| Package | Responsibility |
|---|---|
| `api` | HTTP/API presentation layer |
| `application` | Product workflows and orchestration |
| `domain` | Pure product concepts and business rules |
| `ports` | Interfaces required by application logic |
| `adapters` | Technology-specific implementations |
| `persistence` | Database and repository implementation |
| `simulator` | Mechanical Design V3 development simulator |
| `config` | Runtime settings and logging |

A key architectural rule is:

> The application workflow must not depend directly on whether a device, camera, vision provider, clock, or notification system is simulated or physical.

---

# Dependency Rules

The following dependency direction is allowed:

```text
api
  -> application

application
  -> domain
  -> ports

adapters
  -> domain
  -> ports

persistence
  -> domain
```

The following dependency direction is prohibited:

```text
domain -> FastAPI
domain -> SQLite
domain -> OpenAI
domain -> OpenCV
domain -> serial libraries

application -> sqlite3
application -> OpenAI SDK
application -> OpenCV
application -> pyserial

medicine_dispenser -> system_proto_*
```

---

# Python Environment

## Shared Virtual Environment

At the current stage, the production application intentionally uses the **same virtual environment as the prototypes**.

The default environment is:

```text
.venv/
```

Example repository layout:

```text
Device/
├── .venv/
├── src/
│   ├── system_proto_1/
│   ├── system_proto_2/
│   ├── system_proto_3/
│   └── medicine_dispenser/
└── ...
```

This decision means dependency changes must be conservative.

The M0 setup process therefore intentionally:

- does **not** upgrade `pip`;
- does **not** install or upgrade `pip-tools`;
- does **not** use `pip-sync`;
- does **not** directly execute `pip-compile.exe`;
- does **not** remove unrelated prototype packages;
- uses the currently installed packages as dependency constraints;
- invokes pip-tools using the selected Python interpreter.

The existing approved `pip-tools` version is:

```text
7.6.0
```

---

# Activating the Virtual Environment

From the repository root in PowerShell:

```powershell
.\.venv\Scripts\Activate.ps1
```

The command prompt should then appear similar to:

```text
(.venv) PS C:\...\CC_Research_2026\Device>
```

Activation is useful for normal development but is not required by the supplied scripts because the scripts explicitly execute:

```text
.venv\Scripts\python.exe
```

---

# Dependency Management

Production dependency input:

```text
requirements/medicine-dispenser.in
```

Development dependency input:

```text
requirements/medicine-dispenser-dev.in
```

Generated production lock:

```text
requirements/medicine-dispenser.txt
```

Generated development lock:

```text
requirements/medicine-dispenser-dev.txt
```

The input files deliberately contain **no editable requirements** such as:

```text
-e .
```

The local application is installed separately in editable mode by the setup script.

This avoids pip/pip-tools constraint errors involving editable requirements.

---

# Initial Environment Setup

From the repository root:

```powershell
.\scripts\setup_m0.ps1
```

If PowerShell blocks execution:

```powershell
powershell -ExecutionPolicy Bypass -File .\scripts\setup_m0.ps1
```

The script performs the following steps:

1. verifies the existing `.venv`;
2. verifies Python and pip;
3. runs `pip check`;
4. verifies the existing `pip-tools` installation;
5. executes pip-tools using:

   ```text
   python -m piptools compile
   ```

6. captures currently installed package versions as temporary constraints;
7. removes stale M0 lock files before recompilation;
8. compiles the production requirements;
9. compiles the development requirements;
10. verifies generated locks contain no editable requirements;
11. performs a pip installation dry run;
12. installs required M0 dependencies without `pip-sync`;
13. installs `medicine_dispenser` in editable mode;
14. reruns `pip check`;
15. verifies prototype package imports;
16. verifies the production package import;
17. creates `.env` from `.env.example` if necessary.

---

# Configuration

The production application uses typed configuration implemented in:

```text
src/medicine_dispenser/config/settings.py
```

Local runtime configuration is stored in:

```text
.env
```

A template is provided in:

```text
.env.example
```

Example:

```dotenv
APP_NAME=Medicine Dispenser
ENVIRONMENT=development

DATA_DIRECTORY=data/medicine_dispenser
DATABASE_PATH=data/medicine_dispenser/database/medicine_dispenser.db

SIMULATION_MODE=true

LOG_LEVEL=INFO
```

Do not commit `.env`.

---

# Running the Production Application

Using the supplied script:

```powershell
.\scripts\run_medicine_dispenser.ps1
```

or:

```powershell
powershell -ExecutionPolicy Bypass -File .\scripts\run_medicine_dispenser.ps1
```

If the virtual environment is already activated:

```powershell
python -m medicine_dispenser.main
```

The current production entry point starts the FastAPI backend. By default it listens on:

```text
http://127.0.0.1:8000
```

Interactive OpenAPI documentation is available at:

```text
http://127.0.0.1:8000/docs
```

For a non-blocking startup/database validation, run:

```powershell
python -m medicine_dispenser.main --check
```

---

## Production Validation

Run the complete production quality gate with:

```powershell
.\scripts\run_m0_checks.ps1
```

or:

```powershell
powershell -ExecutionPolicy Bypass -File .\scripts\run_m0_checks.ps1
```

The script validates:

```text
0/6  Shared environment dependency check
1/6  Prototype package import smoke check
2/6  Ruff lint
3/6  Ruff format check
4/6  Mypy
5/6  Pytest
6/6  Medicine Dispenser startup smoke test
```

A successful run should end with:

```text
All production checks passed.
```

---

# Manual Development Commands

After activating `.venv`:

## Ruff lint

```powershell
python -m ruff check src/medicine_dispenser tests
```

## Ruff auto-format

```powershell
python -m ruff format src/medicine_dispenser tests
```

## Ruff formatting validation

```powershell
python -m ruff format --check src/medicine_dispenser tests
```

## Mypy

```powershell
python -m mypy src/medicine_dispenser tests
```

## Pytest

```powershell
python -m pytest
```

## Pytest with coverage

```powershell
python -m pytest `
    --cov=medicine_dispenser `
    --cov-report=term-missing
```

## Dependency consistency

```powershell
python -m pip check
```

---

# GitHub Continuous Integration

The production CI workflow is:

```text
.github/workflows/medicine-dispenser-ci.yml
```

CI currently validates:

```text
src/medicine_dispenser/
tests/
```

It deliberately does not run Ruff or mypy against the historical prototypes.

CI uses the committed lock files:

```text
requirements/medicine-dispenser.txt
requirements/medicine-dispenser-dev.txt
```

CI does not:

- run `pip-compile`;
- run `pip-sync`;
- require OpenAI credentials;
- require camera hardware;
- require Arduino hardware;
- modify prototype environments.

The workflow performs:

```text
checkout
    |
    v
Python setup
    |
    v
install locked dependencies
    |
    v
install medicine_dispenser
    |
    v
pip check
    |
    v
import smoke test
    |
    v
Ruff
    |
    v
Ruff formatting check
    |
    v
mypy
    |
    v
pytest
    |
    v
application startup smoke test
```

---

# Git Workflow

Recommended workflow for each milestone or feature:

```powershell
git checkout main
git pull origin main

git checkout -b feature/<feature-name>
```

Make the required changes.

Then:

```powershell
git status
git add -A
git status
git commit -m "descriptive commit message"
git push -u origin feature/<feature-name>
```

Open a Pull Request into:

```text
main
```

Confirm the GitHub CI checks pass before merging.

After merge:

```powershell
git checkout main
git pull origin main
git branch -d feature/<feature-name>
```

If appropriate, remove the remote feature branch through GitHub or:

```powershell
git push origin --delete feature/<feature-name>
```

---

# Milestone 0

## Purpose

Milestone 0 establishes the clean production engineering foundation.

It intentionally does **not** implement product features.

M0 provides:

- production package namespace;
- project configuration;
- typed runtime settings;
- logging;
- dependency-management foundation;
- test infrastructure;
- Ruff;
- mypy;
- pytest;
- GitHub CI;
- architectural package boundaries;
- prototype-isolation safeguards.

---

## Milestone 0 Completion Gate

M0 is complete when:

- `medicine_dispenser` installs successfully;
- the package imports successfully;
- `system_proto_1`, `system_proto_2`, and `system_proto_3` remain isolated;
- production code contains no `system_proto_*` dependency;
- production configuration loads correctly;
- `pip check` passes;
- Ruff lint passes;
- Ruff formatting passes;
- mypy passes;
- pytest passes;
- application startup smoke test passes;
- GitHub CI passes.

---


# Milestone 1

Milestone 1 establishes the first functional production backend. It is delivered in three slices:

1. **M1A — Mechanical Design V3 domain model and invariants**
2. **M1B — SQLite migrations, repositories, and Unit of Work**
3. **M1C — FastAPI application service and initial API contracts**

Key outcomes include:

- independent C-ID, carrier-position, station, and carousel-pose concepts;
- 12 carrier positions with a maximum of 11 operationally installed compartments;
- versioned SQLite persistence with foreign keys and transactional Unit of Work;
- migrations executed at application startup rather than per request;
- real persisted API state for carousel, compartments, patients, medications, schedules, next dose, and alerts;
- thin FastAPI routes over a technology-independent application service.

The milestone acceptance checklist is maintained in:

```text
docs/development/M1_ACCEPTANCE_CHECKLIST.md
```

---

# Current Production Package

After Milestone 1, the production package contains the real V3 domain model, application
service, SQLite persistence layer, and FastAPI delivery layer:

```text
src/medicine_dispenser/
├── __init__.py
├── main.py
├── py.typed
├── config/
├── domain/
│   ├── enums/
│   ├── errors/
│   └── models/
├── ports/
│   ├── repositories.py
│   └── unit_of_work.py
├── persistence/
│   ├── database.py
│   ├── unit_of_work.py
│   ├── migrations/
│   └── repositories/
├── application/
│   ├── errors.py
│   ├── read_models.py
│   └── service.py
├── api/
│   ├── app.py
│   ├── routes.py
│   └── schemas.py
├── adapters/
└── simulator/
```

`adapters/` and `simulator/` remain intentionally light until Milestone 2 and later hardware/vision slices.

---

# Production Roadmap

The planned implementation sequence is:

| Milestone | Objective |
|---|---|
| **M0 ✅** | Production architecture foundation |
| **M1 ✅** | Mechanical Design V3 domain model, persistence foundation, API skeleton |
| **M2 ⏳** | Stateful V3 simulator and first interactive UI |
| **M3** | Loading and refill workflows |
| **M4** | Scheduling and complete simulated scheduled-dose workflow |
| **M5** | Production vision integration |
| **M6** | Serial protocol and firmware simulator |
| **M7** | Physical hardware integration |
| **M8** | Recovery, safety, security, and resilience |
| **M9** | Integrated prototype validation |

---

# Mechanical Design V3 Direction

The production application is being designed around the current Mechanical Design V3 architecture.

The product model separates:

```text
RemovableCompartment
CarrierPosition
Station
CarouselPose
CompartmentPlacement
```

These concepts must not be collapsed into one identifier.

For example:

```text
C-4
 |
 v
CompartmentPlacement
 |
 v
CarrierPosition P07
 |
 v
CarouselPose
 |
 v
currently aligned with Station A
```

The current product direction uses:

```text
12 indexed carrier positions
maximum 11 installed operational compartments
fixed Stations A through L
Station A = scheduled medication inspection
Station L = load / refill / handoff / pickup verification
```

These domain concepts are introduced beginning in Milestone 1.

---

# Simulator Strategy

Physical hardware is not required for early product development.

The application will eventually operate through interfaces such as:

```text
DevicePort
CameraPort
VisionPort
ClockPort
NotificationPort
```

Development implementations can provide:

```text
SimulatedDevice
SimulatedCamera
SimulatedVision
SimulatedClock
```

while production implementations can later provide:

```text
SerialDeviceAdapter
PhysicalCameraAdapter
ProductionVisionAdapter
SystemClock
```

The application workflows should remain unchanged when simulated adapters are replaced with physical adapters.

---

# Vision Prototype Reuse

The existing prototype Vision implementation remains valuable.

Useful functionality may later be selectively moved from the prototype into:

```text
src/medicine_dispenser/adapters/vision/
```

Potential reusable concepts include:

- OpenAI Vision integration;
- structured output models;
- calibration handling;
- image serialization;
- annotation generation;
- experiment metrics;
- evaluation tooling.

Production code must not simply import these components from `system_proto_3`.

They should be ported, reviewed, and adapted to the production interfaces during the appropriate milestone.

---

# Runtime Data

Prototype and production data must remain separated.

Example:

```text
data/
├── system_proto_1/
├── system_proto_2/
├── system_proto_3/
└── medicine_dispenser/
    ├── database/
    ├── images/
    ├── inspections/
    └── exports/
```

Production code must not reference paths such as:

```text
data/system_proto_3/
```

---

# Files That Must Not Be Committed

The following local/generated files should remain outside Git:

```text
.env
.venv/
.coverage
htmlcov/
.pytest_cache/
.mypy_cache/
.ruff_cache/
__pycache__/
*.pyc
*.egg-info/
```

Before committing, always check:

```powershell
git status
```

---

# Windows Line Endings

The repository uses `.gitattributes` to normalize source files.

Typical rules include:

```text
*.py    LF
*.toml  LF
*.yml   LF
*.yaml  LF
*.md    LF

*.ps1   CRLF
```

This minimizes unnecessary changes between Windows development and Linux GitHub CI.

---

# Development Principles

The production implementation follows these principles:

1. **Keep prototypes isolated.**
2. **Do not build production features directly on prototype namespaces.**
3. **Prefer small vertical slices over large subsystem rewrites.**
4. **Build against interfaces so simulation can later be replaced by hardware.**
5. **Use the real API and application workflows for the UI rather than disposable frontend-only mock data.**
6. **Keep domain logic independent from infrastructure.**
7. **Make state transitions explicit and testable.**
8. **Persist workflow changes transactionally once persistence is introduced.**
9. **Treat physical safety state separately from medication/dose state.**
10. **Do not silently infer patient medication consumption from compartment removal.**

---

# Current Status

The clean `medicine_dispenser` production architecture is established and Milestones 0 and 1 are functionally complete.

Current state:

```text
M0  Production foundation                         COMPLETE
M1  V3 domain + SQLite persistence + FastAPI      COMPLETE
M2  Stateful simulator + first React UI           NEXT
```

Milestone 2 will extend the real backend with a stateful Mechanical Design V3 simulator and the first interactive React/TypeScript frontend. The UI should use the production API rather than frontend-only mock state.
