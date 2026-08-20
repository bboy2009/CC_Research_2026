param(
    [string]$VenvDirectory = ".venv"
)

$ErrorActionPreference = "Stop"
$RepoRoot = Split-Path -Parent $PSScriptRoot
Set-Location $RepoRoot

Write-Host "Medicine Dispenser - Milestone 4 Validation"
Write-Host ""

powershell -ExecutionPolicy Bypass -File .\scripts\run_m3_checks.ps1 -VenvDirectory $VenvDirectory
if ($LASTEXITCODE -ne 0) {
    throw "M4 validation failed because the M3/Python/frontend quality gate failed."
}

Write-Host ""
Write-Host "Milestone 4 clock, scheduling, dose, pickup and API tests are included in pytest."
Write-Host "All Milestone 4 checks passed."
