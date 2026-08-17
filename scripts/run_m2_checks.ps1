param(
    [string]$VenvDirectory = ".venv"
)

$ErrorActionPreference = "Stop"
$RepoRoot = Split-Path -Parent $PSScriptRoot
Set-Location $RepoRoot

Write-Host "Medicine Dispenser - Milestone 2 Validation"
Write-Host ""

Write-Host "1/3 Python production checks"
powershell -ExecutionPolicy Bypass -File .\scripts\run_m0_checks.ps1 -VenvDirectory $VenvDirectory
if ($LASTEXITCODE -ne 0) {
    throw "Python production checks failed."
}

$FrontendRoot = Join-Path $RepoRoot "frontend"
if (-not (Test-Path (Join-Path $FrontendRoot "node_modules"))) {
    throw "frontend/node_modules was not found. Run .\scripts\setup_m2_frontend.ps1 first."
}

Push-Location $FrontendRoot
try {
    Write-Host ""
    Write-Host "2/3 Frontend TypeScript check"
    npm run typecheck
    if ($LASTEXITCODE -ne 0) {
        throw "Frontend TypeScript check failed."
    }

    Write-Host ""
    Write-Host "3/3 Frontend production build"
    npm run build
    if ($LASTEXITCODE -ne 0) {
        throw "Frontend production build failed."
    }
}
finally {
    Pop-Location
}

Write-Host ""
Write-Host "All Milestone 2 checks passed."
