$ErrorActionPreference = "Stop"

$RepoRoot = Split-Path -Parent $PSScriptRoot
Set-Location $RepoRoot

Write-Host "Medicine Dispenser - PrototypeDesignV4 Corrective Validation"
Write-Host ""

powershell -ExecutionPolicy Bypass -File .\scripts\run_m4_checks.ps1
if ($LASTEXITCODE -ne 0) {
    throw "Existing M4/Python/frontend quality gate failed."
}

$PythonPath = Join-Path $RepoRoot ".venv\Scripts\python.exe"
if (-not (Test-Path $PythonPath)) {
    throw "Shared virtual environment Python was not found at $PythonPath"
}

Write-Host ""
Write-Host "Running V4-specific acceptance tests..."
& $PythonPath -m pytest `
    tests\unit\domain\test_carousel.py `
    tests\unit\simulator\test_carousel_simulator.py `
    tests\integration\api\test_v4_debug_api.py `
    tests\integration\workflows\test_v4_grouped_dispense.py

if ($LASTEXITCODE -ne 0) {
    throw "PrototypeDesignV4 acceptance tests failed."
}

Write-Host ""
Write-Host "PrototypeDesignV4 corrective validation passed."
