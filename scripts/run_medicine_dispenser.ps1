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

Run setup first or specify the correct shared venv:

powershell -ExecutionPolicy Bypass -File .\scripts\run_medicine_dispenser.ps1 -VenvDirectory YOUR_VENV
"@
}

Write-Host "Starting Medicine Dispenser API..."
Write-Host "Shared virtual environment: $VenvPath"
Write-Host "Default URL: http://127.0.0.1:8000"
Write-Host "OpenAPI docs: http://127.0.0.1:8000/docs"
Write-Host ""

& $PythonPath -m medicine_dispenser.main

if ($LASTEXITCODE -ne 0) {
    throw "Medicine Dispenser application exited with an error."
}
