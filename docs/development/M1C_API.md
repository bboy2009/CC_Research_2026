# Milestone 1C — FastAPI Application/API Skeleton

## Purpose

M1C exposes the M1 domain and SQLite persistence foundation through a real HTTP API.
The API is intentionally thin: route handlers adapt HTTP contracts to the application
service, while application logic depends on domain models and repository/Unit-of-Work
ports rather than SQLite directly.

## Initial endpoints

- `GET /api/health`
- `GET /api/device`
- `GET /api/carousel`
- `GET /api/compartments`
- `GET /api/compartments/{compartment_id}`
- `GET /api/patients`
- `POST /api/patients`
- `GET /api/medications`
- `POST /api/medications`
- `GET /api/schedules`
- `POST /api/schedules`
- `GET /api/next-dose`
- `GET /api/alerts`

`GET /api/carousel` always returns the complete 12-position carrier view. Empty
positions remain visible, while installed C-IDs come from SQLite placement records.

## Runtime

Start the backend with:

```powershell
.\.venv\Scripts\Activate.ps1
python -m medicine_dispenser.main
```

Default address:

```text
http://127.0.0.1:8000
```

Interactive OpenAPI documentation:

```text
http://127.0.0.1:8000/docs
```

Use the non-blocking startup validation with:

```powershell
python -m medicine_dispenser.main --check
```

## Dependency boundary

```text
FastAPI routes
    -> MedicineDispenserService
        -> UnitOfWork / repository ports
            -> SQLite implementation (wired only in the composition root)
```

The application service does not import `sqlite3`, FastAPI, Uvicorn, or prototype
packages.

## Startup and migrations

The production composition root attaches database initialization to the FastAPI lifespan.
Migrations therefore run once when the application starts rather than once per Unit of Work
or API request. The non-blocking `--check` command initializes the schema explicitly and exits.
