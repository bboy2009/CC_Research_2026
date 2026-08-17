$ErrorActionPreference = "Stop"

$RepoRoot = Split-Path -Parent $PSScriptRoot
$FrontendRoot = Join-Path $RepoRoot "frontend"

if (-not (Test-Path (Join-Path $FrontendRoot "node_modules"))) {
    throw "frontend/node_modules was not found. Run .\scripts\setup_m2_frontend.ps1 first."
}

Push-Location $FrontendRoot
try {
    npm run dev -- --host 127.0.0.1
}
finally {
    Pop-Location
}
