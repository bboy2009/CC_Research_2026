# CC Research 2026 — Medicine Dispensing Device

## Overview

This repository contains the software research, prototype implementations, and production application for a personalized medicine dispensing device.

The project has evolved through several prototype generations and is now being developed as a production-oriented modular application aligned with:

- **PRD v1.5**
- **SRD v1.2**
- **Mechanical Design V3**
- the approved milestone-based build plan

The production application is located under:

```text
src/medicine_dispenser/
```

Historical prototypes remain available for research and selective code migration, but production code must remain isolated from all `system_proto_*` packages.

The current production implementation includes:

- M0 — production engineering foundation;
- M1 — V3 domain model, SQLite persistence, repositories, Unit of Work, and FastAPI;
- M2 — stateful V3 simulator and first interactive React/TypeScript UI;
- M3 — guided Station-L loading/refill workflow using simulated device and vision adapters.

At the current development point, M3 has passed the automated local quality gate. Manual browser acceptance, GitHub CI, merge, and the final `m3-complete` tag should be completed before formally closing the milestone.

---

# Current Milestone Status

| Milestone | Scope | Status |
|---|---|---|
| **M0** | Production architecture foundation | ✅ Complete |
| **M1** | V3 domain model, SQLite persistence, repositories/UoW, FastAPI | ✅ Complete |
| **M2** | Stateful V3 simulator and first interactive React UI | ✅ Complete |
| **M3** | Guided Station-L loading and refill workflow | 🟡 Implemented / local automated validation passed |
| **M4** | Scheduling and complete simulated scheduled-dose workflow | ⏭ Next |
| **M5** | Production vision integration | Planned |
| **M6** | Serial protocol and firmware simulator | Planned |
| **M7** | Physical hardware integration | Planned |
| **M8** | Recovery, safety, security, and resilience | Planned |
| **M9** | Integrated prototype validation | Planned |

---

# High-Level Repository Structure

```text
Device/
│
├── .github/
│   ├── CODEOWNERS
│   └── workflows/
│       └── medicine-dispenser-ci.yml
│
├── .env.example
├── .gitattributes
├── .gitignore
├── pyproject.toml
├── README.md
│
├── requirements.in
├── requirements.txt
│
├── requirements/
│   ├── medicine-dispenser.in
│   ├── medicine-dispenser.txt
│   ├── medicine-dispenser-dev.in
│   └── medicine-dispenser-dev.txt
│
├── scripts/
│   ├── setup_m0.ps1
│   ├── setup_m2_frontend.ps1
│   ├── run_m0_checks.ps1
│   ├── run_m2_checks.ps1
│   ├── run_m3_checks.ps1
│   ├── run_medicine_dispenser.ps1
│   └── run_frontend.ps1
│
├── src/
│   ├── system_proto_1/
│   ├── system_proto_2/
│   ├── system_proto_3/
│   │
│   └── medicine_dispenser/
│       ├── __init__.py
│       ├── main.py
│       ├── py.typed
│       │
│       ├── config/
│       ├── api/
│       ├── application/
│       ├── domain/
│       ├── ports/
│       ├── adapters/
│       ├── persistence/
│       └── simulator/
│
├── frontend/
│   ├── index.html
│   ├── package.json
│   ├── package-lock.json
│   ├── tsconfig.json
│   ├── vite.config.ts
│   │
│   └── src/
│       ├── api/
│       ├── components/
│       ├── hooks/
│       ├── models/
│       ├── App.tsx
│       ├── main.tsx
│       ├── styles.css
│       └── vite-env.d.ts
│
├── tests/
│   ├── unit/
│   └── integration/
│
├── docs/
│   ├── OpenCV_Prototype_Architecture.txt
│   └── development/
│       ├── M0_ACCEPTANCE_CHECKLIST.md
│       ├── M0_PRODUCTION_FOUNDATION.md
│       ├── M1A_DOMAIN_MODEL.md
│       ├── M1B_PERSISTENCE.md
│       ├── M1C_API.md
│       ├── M1_ACCEPTANCE_CHECKLIST.md
│       ├── M2_SIMULATOR_UI.md
│       ├── M2_ACCEPTANCE_CHECKLIST.md
│       ├── M3_DETAILED_BUILD_PLAN.md
│       └── M3_ACCEPTANCE_CHECKLIST.md
│
└── data/
    ├── system_proto_1/
    ├── system_proto_2/
    ├── system_proto_3/
    └── medicine_dispenser/
```

Generated files such as SQLite databases, Python caches, frontend build output, and package metadata are intentionally excluded from source control.

---

# Software Generations

## Prototype Systems

Historical prototype code is retained under:

```text
src/system_proto_1/
src/system_proto_2/
src/system_proto_3/
```

These prototypes may contain earlier implementations of:

- OpenCV image processing;
- OpenAI Vision experiments;
- calibration tooling;
- SQLite prototype schemas;
- measurement and annotation utilities;
- experiment runners;
- prototype orchestration and workflow code.

They remain useful as research references.

However, production code must not directly depend on them.

For example, this is prohibited:

```python
from system_proto_3.vision.vision_engine import VisionEngine
```

If prototype functionality is useful, it should be selectively reviewed and ported into the appropriate production package.

Production isolation is protected by automated tests.

---

# Production Application

The production package is:

```text
src/medicine_dispenser/
```

Preferred imports use the product namespace:

```python
from medicine_dispenser.config.settings import Settings
```

The production package is also the only package included in the `medicine-dispenser` Python distribution:

```toml
[tool.setuptools.packages.find]
where = ["src"]
include = ["medicine_dispenser*"]
```

This prevents historical prototypes from being packaged as part of the production application.

---

# Production Architecture

The application follows a modular-monolith structure with explicit dependency boundaries.

```text
React / Browser
      |
      v
    FastAPI
      |
      v
Application Services / Workflows
      |
      +---------------------------+
      |                           |
      v                           v
    Domain                      Ports
                                  ^
                                  |
                    +-------------+-------------+
                    |                           |
                    v                           v
                 Adapters                  Persistence
              device / vision               SQLite
```

The primary package responsibilities are:

| Package | Responsibility |
|---|---|
| `api` | FastAPI application, routes, request/response schemas |
| `application` | Product workflows, orchestration, application-level services |
| `domain` | Product entities, enums, invariants, business rules |
| `ports` | Technology-independent interfaces |
| `adapters` | Simulated or physical implementations of external/device interfaces |
| `persistence` | SQLite, migrations, repositories, Unit of Work |
| `simulator` | Stateful Mechanical Design V3 simulation |
| `config` | Typed runtime settings and logging |

A core architectural rule is:

> Product workflows must depend on interfaces and domain concepts rather than directly depending on FastAPI, SQLite, OpenAI, OpenCV, or serial libraries.

---

# Dependency Rules

Allowed direction:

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
  -> ports
```

Prohibited examples:

```text
domain -> FastAPI
domain -> SQLite
domain -> OpenAI
domain -> OpenCV
domain -> serial libraries

application -> sqlite3
application -> FastAPI
application -> OpenAI SDK
application -> OpenCV
application -> pyserial

medicine_dispenser -> system_proto_*
```

---

# Mechanical Design V3 Domain Model

The production software deliberately separates these concepts:

```text
RemovableCompartment
CarrierPosition
Station
CarouselPose
CompartmentPlacement
```

They must not be collapsed into a single identifier.

Example:

```text
Compartment C-4
      |
      v
CompartmentPlacement
      |
      v
Carrier Position P07
      |
      v
CarouselPose
      |
      v
currently aligned with fixed Station A
```

Current Mechanical Design V3 assumptions represented in the software include:

```text
12 indexed rotating carrier positions: P01-P12

12 fixed stations: A-L

maximum installed operational compartments: 11

Station A:
scheduled medication inspection position

Station L:
load / refill / handoff / pickup access position
```

C-ID is a logical identity and is independent from physical carrier position.

A compartment such as `C-4` may return to a different empty carrier position without changing its C-ID.

---

# Production Domain Areas

The current domain model includes concepts such as:

```text
Patient
Medication
Schedule
ScheduledDose
DoseAssignment

RemovableCompartment
CompartmentPlacement
CompartmentMedication

CarrierPosition
CarouselPose
Station

InspectionEvent
PresentationEvent
PickupEvent
Alert
SystemEvent
```

Compartment physical state and scheduled-dose/adherence state are intentionally separate concepts.

For example, later workflows may legitimately contain:

```text
ScheduledDose = NOT_COLLECTED
RemovableCompartment = PRESENTED
Station L = FULLY_PRESENT
```

at the same time.

---

# Persistence

Production persistence uses Python's built-in SQLite support.

Core implementation:

```text
src/medicine_dispenser/persistence/
├── database.py
├── unit_of_work.py
│
├── migrations/
│   ├── runner.py
│   └── versions/
│       └── v001_initial_schema.py
│
└── repositories/
    ├── carousel_repository.py
    ├── compartment_medication_repository.py
    ├── compartment_repository.py
    ├── dose_assignment_repository.py
    ├── event_repository.py
    ├── medication_repository.py
    ├── patient_repository.py
    ├── placement_repository.py
    ├── schedule_repository.py
    └── scheduled_dose_repository.py
```

The initial schema contains persistent structures for:

```text
schema_version
patient
medication
schedule
scheduled_dose
dose_assignment
removable_compartment
compartment_medication
compartment_placement
carousel_state
inspection_event
presentation_event
pickup_event
alert
system_event
```

Foreign-key enforcement is enabled on SQLite connections.

Database migrations are initialized once through the application startup/lifespan path rather than by every Unit of Work.

---

# Unit of Work

Application workflows own transaction boundaries.

Conceptually:

```python
with unit_of_work_factory() as uow:
    uow.compartments.save(...)
    uow.placements.save(...)
    uow.events.add(...)

    uow.commit()
```

Repositories do not independently commit application workflow changes.

If a workflow fails before commit, the Unit of Work rolls back the transaction.

This is especially important for loading/refill, scheduled dispensing, inspection, pickup, and recovery workflows where several related records must remain consistent.

---

# M2 Stateful Simulator

Milestone 2 introduced the first stateful simulation of Mechanical Design V3.

The simulator supports device states including:

```text
POWER_ON
HOMING
READY
MOVING
ACCESS_WAIT
FAULT
```

Simulation capabilities include:

- homing;
- movement of a carrier position to a fixed station;
- lighting control;
- Station-L insertion/removal state;
- partial-removal simulation;
- unknown Station-L state;
- persisted carousel synchronization;
- fault injection;
- recovery.

Fault scenarios include:

```text
HOMING_FAILURE
MOTION_TIMEOUT
PARTIAL_REMOVAL
UNKNOWN_HANDOFF
MISSING_COMPARTMENT
MOTOR_FAILURE
```

The same application workflows are intended to remain usable when simulated device adapters are later replaced by serial/hardware adapters.

---

# M3 Loading and Refill Workflow

Milestone 3 adds the first guided caregiver-oriented product workflow.

The loading/refill flow uses:

```text
React UI
    |
    v
FastAPI
    |
    v
RefillWorkflow / LoadCompartmentWorkflow
    |
    +--------------------+
    |                    |
    v                    v
DevicePort            VisionPort
    |                    |
    v                    v
Simulated Device    Simulated Vision
    |
    v
Unit of Work / SQLite
```

The M3 workflow deliberately uses a simulated `VisionPort`.

Real camera capture and production vision-provider integration are deferred to M5.

## Successful load flow

```text
Request C-ID + medication + quantity
              |
              v
Require device READY
              |
              v
Require Station L EMPTY
              |
              v
Bind operation to current empty Pxx at Station L
              |
              v
WAITING_FOR_INSERTION
              |
              v
Station L becomes FULLY_PRESENT
              |
              v
Verify compartment identity
              |
              v
Verify medication contents
              |
              +----------- mismatch / unknown
              |                    |
              |                    v
              |              no placement write
              |              no contents write
              |              no VERIFIED transition
              |
              v match
BEGIN SQLite transaction
              |
              +--> compartment lifecycle = VERIFIED
              +--> placement saved
              +--> medication contents saved/replaced
              +--> inspection event saved
              +--> system event saved
              |
              v
COMMIT
              |
              v
Synchronize simulator
              |
              v
Move next empty carrier position to Station L
              |
              v
COMPLETED
```

Because the V3 carrier contains 12 indexed positions while at most 11 compartments may be operationally installed, a valid operational configuration always retains at least one empty carrier position.

## Arbitrary-order refill

M3 does not infer a carrier position from the numeric portion of C-ID.

For example, returned compartments:

```text
C-1
C-2
C-4
```

may be loaded back in arbitrary order and assigned to whichever empty rotating carrier position is currently presented at Station L.

Unrelated installed C-ID placements remain unchanged.

---

# Frontend

The current graphical interface is implemented with:

```text
React
TypeScript
Vite
```

under:

```text
frontend/
```

The frontend communicates with the real FastAPI application through `/api`.

It does not maintain a separate frontend-only mock backend.

Current UI surfaces include:

- overall device status;
- Station-L status;
- installed-compartment count;
- next scheduled dose;
- active alerts;
- 12-station carousel visualization;
- carrier-position/C-ID mapping;
- compartment detail;
- guided load/refill workflow;
- collapsible development/simulator controls;
- simulator fault and recovery controls.

The UI intentionally distinguishes:

```text
Station     fixed physical location
Pxx         rotating carrier position
C-ID        removable compartment identity
```

Station A and Station L are visually treated as special-purpose stations.

---

# Guided Refill UI

The M3 guided panel supports:

```text
Select / enter C-ID
        |
        v
Select medication
        |
        v
Enter quantity
        |
        v
Start guided load
        |
        v
Wait for Station-L insertion
        |
        v
Simulation: mark Station L FULLY_PRESENT
        |
        v
Verify and complete
        |
        v
Persist placement/content/audit state
        |
        v
Move next empty position to Station L
```

The low-level simulator controls remain available for development and testing but are secondary to the guided workflow.

---

# API

The default API prefix is:

```text
/api
```

API documentation is provided by FastAPI at:

```text
http://127.0.0.1:8000/docs
```

Additional documentation endpoints:

```text
http://127.0.0.1:8000/redoc
http://127.0.0.1:8000/openapi.json
```

## Product endpoints

Current product routes include:

```text
GET  /api/health

GET  /api/device
GET  /api/carousel

GET  /api/compartments
GET  /api/compartments/{compartment_id}

GET  /api/patients
POST /api/patients

GET  /api/medications
POST /api/medications

GET  /api/schedules
POST /api/schedules

GET  /api/next-dose
GET  /api/alerts
```

## M3 refill endpoints

```text
GET  /api/refill

POST /api/refill/start
POST /api/refill/observe-insertion
POST /api/refill/verify
POST /api/refill/clear
```

## Simulation/development endpoints

When:

```dotenv
SIMULATION_MODE=true
```

the following development endpoints are available:

```text
GET  /api/development/status

POST /api/development/home
POST /api/development/move
POST /api/development/light
POST /api/development/insert
POST /api/development/remove
POST /api/development/fault
POST /api/development/handoff
POST /api/development/recover
```

These endpoints are development tools and are not intended to become normal caregiver product controls.

---

# Python Environment

## Shared Virtual Environment

The production application currently intentionally uses the same Python virtual environment as the historical prototypes.

Default:

```text
.venv/
```

Example:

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

The environment strategy is intentionally conservative.

The setup process:

- does not upgrade pip automatically;
- does not run `pip-sync`;
- does not automatically upgrade `pip-tools`;
- invokes pip-tools using `python -m piptools`;
- installs production dependencies without removing unrelated prototype packages;
- installs `medicine_dispenser` separately in editable mode.

The approved pip-tools version is:

```text
7.6.0
```

---

# Activating the Python Virtual Environment

From the repository root in PowerShell:

```powershell
.\.venv\Scripts\Activate.ps1
```

The prompt should then resemble:

```text
(.venv) PS C:\...\Device>
```

Activation is useful for interactive development, although the supplied PowerShell scripts explicitly use `.venv\Scripts\python.exe` and do not require prior activation.

---

# Python Dependency Management

Production input:

```text
requirements/medicine-dispenser.in
```

Development input:

```text
requirements/medicine-dispenser-dev.in
```

Compiled production lock:

```text
requirements/medicine-dispenser.txt
```

Compiled development lock:

```text
requirements/medicine-dispenser-dev.txt
```

The editable local package is deliberately not embedded in these lock files.

The application is installed separately with:

```powershell
python -m pip install --no-deps -e .
```

The current production dependency set includes FastAPI, Pydantic, Pydantic Settings, python-dotenv, timezone data, and Uvicorn.

---

# Initial Python Setup

From the repository root:

```powershell
powershell -ExecutionPolicy Bypass -File .\scripts\setup_m0.ps1
```

The script validates the shared environment, compiles the production/development requirements, installs required packages conservatively, installs the production application in editable mode, verifies prototype imports, and performs dependency checks.

Despite the historical `m0` name, this script remains the current controlled Python dependency/setup workflow.

---

# Frontend Environment

The current frontend uses Node/npm.

The repository's frontend package declares:

```text
Node.js >= 20.19.0
```

Frontend dependencies are installed under:

```text
frontend/node_modules/
```

which must not be committed.

The generated lock file:

```text
frontend/package-lock.json
```

should be committed.

---

# Frontend Setup

From the repository root:

```powershell
powershell -ExecutionPolicy Bypass -File .\scripts\setup_m2_frontend.ps1
```

The script:

```text
checks node
checks npm
runs npm install
generates/updates package-lock.json
runs TypeScript validation
runs Vite production build
```

The script retains its M2 name because the frontend foundation was introduced in M2 and continues to be reused by later milestones.

---

# Configuration

Runtime configuration is typed through:

```text
src/medicine_dispenser/config/settings.py
```

Local configuration is read from:

```text
.env
```

A template is provided:

```text
.env.example
```

Current example:

```dotenv
APP_NAME=Medicine Dispenser
ENVIRONMENT=development

DATA_DIRECTORY=data/medicine_dispenser
DATABASE_PATH=data/medicine_dispenser/database/medicine_dispenser.db

SIMULATION_MODE=true

API_HOST=127.0.0.1
API_PORT=8000

LOG_LEVEL=INFO
```

Do not commit `.env`.

---

# Running the Application Locally

Use two PowerShell terminals.

## Terminal 1 — backend

```powershell
powershell -ExecutionPolicy Bypass -File .\scripts\run_medicine_dispenser.ps1
```

Default API:

```text
http://127.0.0.1:8000
```

FastAPI docs:

```text
http://127.0.0.1:8000/docs
```

## Terminal 2 — frontend

```powershell
powershell -ExecutionPolicy Bypass -File .\scripts\run_frontend.ps1
```

Open:

```text
http://127.0.0.1:5173
```

The Vite development server proxies `/api` calls to the real FastAPI backend.

---

# Running the M3 Browser Acceptance Flow

Before formally closing M3, perform the guided flow through the actual browser UI.

Recommended sequence:

```text
1. Start backend.
2. Start frontend.
3. Home the simulated device if necessary.
4. Create or select a medication.
5. Enter a C-ID, for example C-7.
6. Enter the expected quantity.
7. Start the guided load workflow.
8. Simulate insertion at Station L.
9. Verify and complete.
10. Confirm the workflow reports COMPLETED.
11. Confirm the C-ID appears in the carousel.
12. Select the C-ID and confirm medication/quantity.
13. Confirm Station L is aligned with the next empty Pxx.
```

This verifies the real chain:

```text
React
  -> FastAPI
  -> application workflow
  -> simulated DevicePort
  -> simulated VisionPort
  -> Unit of Work
  -> SQLite
  -> simulator synchronization
  -> React refresh
```

---

# Validation

## Python production gate

```powershell
powershell -ExecutionPolicy Bypass -File .\scripts\run_m0_checks.ps1
```

This currently validates:

```text
shared dependency consistency
prototype import isolation
Ruff lint
Ruff formatting
mypy
pytest + coverage
backend startup smoke test
```

## M2 backend + frontend gate

```powershell
powershell -ExecutionPolicy Bypass -File .\scripts\run_m2_checks.ps1
```

This runs the Python gate plus:

```text
frontend TypeScript check
frontend production build
```

## M3 gate

```powershell
powershell -ExecutionPolicy Bypass -File .\scripts\run_m3_checks.ps1
```

M3-specific workflow tests are included in the standard pytest suite, while `run_m3_checks.ps1` also reuses the full M2/Python/frontend quality gate.

At the current development point, the local M3 automated gate passes.

---

# Manual Development Commands

After activating `.venv`:

## Ruff lint

```powershell
python -m ruff check src\medicine_dispenser tests
```

## Ruff safe auto-fix

```powershell
python -m ruff check --fix src\medicine_dispenser tests
```

## Ruff format

```powershell
python -m ruff format src\medicine_dispenser tests
```

## Ruff format validation

```powershell
python -m ruff format --check src\medicine_dispenser tests
```

## Mypy

```powershell
python -m mypy src\medicine_dispenser tests
```

## Pytest

```powershell
python -m pytest
```

## Pytest with coverage

```powershell
python -m pytest --cov=medicine_dispenser --cov-report=term-missing
```

## Dependency consistency

```powershell
python -m pip check
```

## Frontend TypeScript check

```powershell
cd frontend
npm run typecheck
```

## Frontend production build

```powershell
npm run build
```

---

# Runtime Data Policy

Production runtime data lives under:

```text
data/medicine_dispenser/
```

Typical future structure may include:

```text
data/medicine_dispenser/
├── database/
├── images/
├── inspections/
└── exports/
```

Runtime contents are intentionally excluded from normal Git tracking.

This includes:

```text
SQLite databases
SQLite WAL/SHM/journal files
captured images
inspection artifacts
exports
runtime medication data
patient operational data
generated logs
```

Only intentionally maintained documentation or directory-marker files such as `.gitkeep` should normally be tracked under the production runtime-data tree.

Product database schema and migration source belongs in:

```text
src/medicine_dispenser/persistence/migrations/
```

Deterministic automated-test fixtures should belong under:

```text
tests/fixtures/
```

rather than production runtime data.

Prototype runtime data directories are also ignored for new/untracked files to reduce the risk of accidentally committing large research datasets.

---

# Generated Files That Must Not Be Committed

Examples:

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

frontend/node_modules/
frontend/dist/
frontend/.vite/

data/medicine_dispenser/database/*.db
other production runtime data
```

Before every commit:

```powershell
git status
```

For additional review:

```powershell
git diff
git diff --cached
```

Press:

```text
q
```

to exit Git's pager when reviewing a long diff.

---

# Git Workflow

Recommended milestone/feature workflow:

```powershell
git switch main
git pull origin main

git switch -c feature/<feature-name>
```

Make the changes and run the applicable milestone gate.

Then:

```powershell
git status
git add -A
git status
git diff --cached
```

Commit:

```powershell
git commit -m "descriptive commit message"
```

Push:

```powershell
git push -u origin feature/<feature-name>
```

For later pushes on the same branch:

```powershell
git push
```

Open a Pull Request into:

```text
main
```

Wait for GitHub CI to pass before merging.

---

# Milestone Tags

After a milestone PR is merged into `main`, update local `main`:

```powershell
git switch main
git pull origin main
```

Then create an annotated milestone tag.

Example for M3:

```powershell
git tag -a m3-complete -m "Milestone 3 complete: loading and refill workflows"
git push origin m3-complete
```

Recommended convention:

```text
m0-complete
m1-complete
m2-complete
m3-complete
m4-complete
...
```

The tag should identify the accepted merged `main` commit, not the pre-merge feature branch commit.

---

# Branch Cleanup

After the milestone PR is merged and tagged:

```powershell
git switch main
git pull origin main

git branch -d feature/<feature-name>
git push origin --delete feature/<feature-name>
git fetch --prune
```

Use `git branch -d`, not `-D`, unless you intentionally want to force-delete an unmerged local branch.

---

# Milestone Documentation

Development milestone documents are stored under:

```text
docs/development/
```

Current documents include:

```text
M0_PRODUCTION_FOUNDATION.md
M0_ACCEPTANCE_CHECKLIST.md

M1A_DOMAIN_MODEL.md
M1B_PERSISTENCE.md
M1C_API.md
M1_ACCEPTANCE_CHECKLIST.md

M2_SIMULATOR_UI.md
M2_ACCEPTANCE_CHECKLIST.md

M3_DETAILED_BUILD_PLAN.md
M3_ACCEPTANCE_CHECKLIST.md
```

Acceptance checklists should be updated only when the associated evidence is actually complete.

For example, GitHub CI, merge, and milestone tagging should remain unchecked until they occur.

---

# M3 Acceptance Summary

Automated implementation currently covers:

- loading starts only from a valid device/Station-L state;
- insertion evidence is required before verification;
- compartment identity verification occurs through `VisionPort`;
- medication verification occurs through `VisionPort`;
- mismatch does not persist placement or medication contents;
- successful verification persists related state transactionally;
- next empty position is moved to Station L;
- C-ID remains independent of carrier position;
- initial loading supports 11 unique operational compartments;
- arbitrary-order return/refill is supported;
- unrelated placements remain unchanged;
- maximum 11 operational compartments remains enforced;
- the React UI uses real FastAPI endpoints;
- existing M0-M2 automated tests continue to run through the M3 quality gate.

Before formal M3 closure, also confirm:

```text
guided browser workflow passes
git status contains only intended changes
GitHub CI passes
PR is merged into main
m3-complete tag is created
```

---

# Next Milestone — M4

After M3 is formally closed, the next major development phase is:

## M4 — Scheduling and Complete Simulated Scheduled-Dose Workflow

M4 is expected to build on the existing:

```text
domain model
SQLite repositories / Unit of Work
FastAPI
stateful simulator
React UI
Station-L workflow foundation
```

and add the complete simulated scheduled-dose lifecycle, including concepts such as:

```text
schedule evaluation
        |
        v
ScheduledDose becomes due
        |
        v
locate assigned C-ID
        |
        v
move target to Station A
        |
        v
inspection / verification
        |
        v
move same compartment to Station L
        |
        v
presentation / pickup window
        |
        v
collected / not-collected outcome
        |
        v
persist audit/adherence state
```

M4 should continue to preserve the separation between:

```text
medication schedule state
dose/adherence state
physical compartment lifecycle
carrier position
fixed station
Station-L physical presence state
```

Production camera/vision-provider integration remains deferred to M5.

---

# Development Principles

The production implementation follows these principles:

1. **Keep historical prototypes isolated from production code.**
2. **Do not build production features directly on prototype namespaces.**
3. **Implement in small, testable vertical slices.**
4. **Use interfaces so simulators can later be replaced by physical hardware.**
5. **Use the real FastAPI/application workflow from the React UI rather than disposable frontend mocks.**
6. **Keep domain logic independent from infrastructure frameworks.**
7. **Make state transitions explicit and testable.**
8. **Persist multi-record workflow transitions transactionally.**
9. **Keep medication/dose state separate from physical compartment/device state.**
10. **Never infer medication consumption solely from compartment movement or removal.**
11. **Keep C-ID independent from rotating carrier position.**
12. **Treat Station A and Station L as fixed physical stations with distinct responsibilities.**
13. **Do not commit production runtime patient/medication data to Git.**
14. **Preserve reproducibility through committed Python and npm lock files.**

---

# Current Development State

The project has progressed beyond the initial infrastructure phase.

The current end-to-end development stack is:

```text
React / TypeScript / Vite
          |
          v
       FastAPI
          |
          v
Application Services + Guided Workflows
          |
          +-------------------+
          |                   |
          v                   v
       DevicePort          VisionPort
          |                   |
          v                   v
Stateful V3 Simulator   Simulated Vision
          |
          v
 Repository Ports / Unit of Work
          |
          v
        SQLite
          |
          v
     Domain Model
```

This provides a solid simulated product foundation for the next phase: scheduled-dose orchestration in M4 and production vision integration in M5.

## Current mechanical terminology

Production-facing code and UI use the PrototypeDesign terminology migration:

- **Base Position A-L**: fixed locations on the static Base Assembly.
- **Carrier Slot 1-12**: indexed locations on the rotating Carrier.
- **Container / Container ID**: removable medication-holding object and its persistent identity.

The invariant is `Container ID != Carrier Slot != Base Position`. Historical migrations and compatibility aliases may retain pre-migration names so existing databases and M0-M6 integrations remain readable while the semantic migration is completed.

## Current M6.5 baseline

For the current Milestone M6.5 implementation scope and validation status, see `M6_5_IMPLEMENTATION_STATUS.md`. This package follows the v5 documentation baseline and does not retain earlier generated M6.5A/B/C snapshots.
