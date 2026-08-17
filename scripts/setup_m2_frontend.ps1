$ErrorActionPreference = "Stop"

$RepoRoot = Split-Path -Parent $PSScriptRoot
$FrontendRoot = Join-Path $RepoRoot "frontend"

Write-Host "Medicine Dispenser - Milestone 2 Frontend Setup"
Write-Host "Frontend: $FrontendRoot"
Write-Host ""

if (-not (Get-Command node -ErrorAction SilentlyContinue)) {
    throw "Node.js is not installed or is not available on PATH. Vite 8 requires Node.js 20.19+ or 22.12+."
}

if (-not (Get-Command npm -ErrorAction SilentlyContinue)) {
    throw "npm is not installed or is not available on PATH."
}

Write-Host "Node:"
node --version
Write-Host "npm:"
npm --version
Write-Host ""

Push-Location $FrontendRoot
try {
    Write-Host "Installing frontend dependencies and generating/updating package-lock.json..."
    npm install
    if ($LASTEXITCODE -ne 0) {
        throw "npm install failed."
    }

    Write-Host ""
    Write-Host "Validating TypeScript and production build..."
    npm run build
    if ($LASTEXITCODE -ne 0) {
        throw "Frontend build failed."
    }
}
finally {
    Pop-Location
}

Write-Host ""
Write-Host "Milestone 2 frontend setup complete."
Write-Host "Commit frontend/package-lock.json after successful installation."
