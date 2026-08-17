param(
    [string]$VenvDirectory = ".venv"
)

$ErrorActionPreference = "Stop"
$RepoRoot = Split-Path -Parent $PSScriptRoot
Set-Location $RepoRoot

Write-Host "Medicine Dispenser - Milestone 3 Validation"
Write-Host ""

powershell -ExecutionPolicy Bypass -File .\scripts\run_m2_checks.ps1 -VenvDirectory $VenvDirectory
if ($LASTEXITCODE -ne 0) {
    throw "M3 validation failed because the M2/Python/frontend quality gate failed."
}

Write-Host ""
Write-Host "Milestone 3 loading/refill tests are included in the standard pytest suite."
Write-Host "All Milestone 3 checks passed."
