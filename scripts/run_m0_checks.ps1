param(
    [string]$VenvDirectory = ".venv"
)

$ErrorActionPreference = "Stop"

$RepoRoot = Split-Path -Parent $PSScriptRoot
Set-Location $RepoRoot

$VenvPath = Join-Path $RepoRoot $VenvDirectory
$PythonPath = Join-Path $VenvPath "Scripts\python.exe"

if (-not (Test-Path $PythonPath)) {
    throw @"
Shared virtual environment was not found at:

$VenvPath

Run the M0 setup script first or specify the correct shared venv:

powershell -ExecutionPolicy Bypass -File .\scripts\run_m0_checks.ps1 -VenvDirectory YOUR_VENV
"@
}

Write-Host "Medicine Dispenser - Production Validation"
Write-Host "Shared virtual environment: $VenvPath"
Write-Host ""

# ---------------------------------------------------------------------------
# 0. Verify shared environment consistency first.
# ---------------------------------------------------------------------------

Write-Host "0/6 Shared environment dependency check"

& $PythonPath -m pip check

if ($LASTEXITCODE -ne 0) {
    throw "Shared environment dependency check failed."
}

# ---------------------------------------------------------------------------
# 1. Verify prototype package roots remain importable.
# ---------------------------------------------------------------------------

Write-Host ""
Write-Host "1/6 Prototype package import smoke check"

$PrototypeImportCheck = @'
import importlib.util
import sys

prototype_packages = ("system_proto_1", "system_proto_2", "system_proto_3")
missing = [
    package
    for package in prototype_packages
    if importlib.util.find_spec(package) is None
]

if missing:
    print("Prototype package(s) not importable:", ", ".join(missing))
    sys.exit(1)

print("Prototype package roots are importable.")
'@

$PrototypeImportCheck | & $PythonPath -

if ($LASTEXITCODE -ne 0) {
    throw "Prototype package import smoke check failed."
}

# ---------------------------------------------------------------------------
# 2. Ruff lint
# ---------------------------------------------------------------------------

Write-Host ""
Write-Host "2/6 Ruff lint"

# Scope M0 linting to the new production package and its tests.
# The older prototypes are intentionally not reformatted/re-linted in M0.
& $PythonPath -m ruff check `
    src/medicine_dispenser `
    tests

if ($LASTEXITCODE -ne 0) {
    throw "Ruff lint failed."
}

# ---------------------------------------------------------------------------
# 3. Ruff format check
# ---------------------------------------------------------------------------

Write-Host ""
Write-Host "3/6 Ruff format check"

& $PythonPath -m ruff format --check `
    src/medicine_dispenser `
    tests

if ($LASTEXITCODE -ne 0) {
    throw "Ruff format check failed."
}

# ---------------------------------------------------------------------------
# 4. Mypy
# ---------------------------------------------------------------------------

Write-Host ""
Write-Host "4/6 Mypy"

& $PythonPath -m mypy `
    src/medicine_dispenser `
    tests

if ($LASTEXITCODE -ne 0) {
    throw "Mypy failed."
}

# ---------------------------------------------------------------------------
# 5. Pytest
# ---------------------------------------------------------------------------

Write-Host ""
Write-Host "5/6 Pytest"

& $PythonPath -m pytest `
    --cov=medicine_dispenser `
    --cov-report=term-missing

if ($LASTEXITCODE -ne 0) {
    throw "Pytest failed."
}

# ---------------------------------------------------------------------------
# 6. Production startup smoke test
# ---------------------------------------------------------------------------

Write-Host ""
Write-Host "6/6 Medicine Dispenser startup smoke test"

& $PythonPath -m medicine_dispenser.main --check

if ($LASTEXITCODE -ne 0) {
    throw "Medicine Dispenser startup smoke test failed."
}

Write-Host ""
Write-Host "----------------------------------------"
Write-Host "All production checks passed."
Write-Host "Shared prototype environment is intact."
Write-Host "----------------------------------------"
Write-Host ""
