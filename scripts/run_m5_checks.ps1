$ErrorActionPreference = "Stop"

$RepoRoot = Split-Path -Parent $PSScriptRoot
Set-Location $RepoRoot

Write-Host "Medicine Dispenser - Milestone 5 Production Vision Validation"
Write-Host ""

$PreviousVisionMode = $env:VISION_MODE

try {
    Write-Host "Running Milestone 4 regression with VISION_MODE=simulated..."
    $env:VISION_MODE = "simulated"

    powershell -ExecutionPolicy Bypass -File .\scripts\run_m4_v4_checks.ps1
    if ($LASTEXITCODE -ne 0) {
        throw "Milestone 4 regression gate failed."
    }
}
finally {
    if ($null -eq $PreviousVisionMode) {
        Remove-Item Env:VISION_MODE -ErrorAction SilentlyContinue
    }
    else {
        $env:VISION_MODE = $PreviousVisionMode
    }
}

$PythonPath = Join-Path $RepoRoot ".venv\Scripts\python.exe"
if (-not (Test-Path $PythonPath)) {
    throw "Shared virtual environment Python was not found at $PythonPath"
}

Write-Host ""
Write-Host "Checking M5 runtime dependencies..."
& $PythonPath -c "import openai, cv2; print('openai', openai.__version__); print('opencv', cv2.__version__)"
if ($LASTEXITCODE -ne 0) {
    throw "M5 runtime dependencies are missing. Compile/install updated requirements first."
}

Write-Host ""
Write-Host "Running Ruff for M5 source/tests/tools..."
& $PythonPath -m ruff check src\medicine_dispenser tests tools
if ($LASTEXITCODE -ne 0) {
    throw "Ruff check failed."
}

Write-Host ""
Write-Host "Checking Ruff formatting..."
& $PythonPath -m ruff format --check src\medicine_dispenser tests tools
if ($LASTEXITCODE -ne 0) {
    throw "Ruff format check failed."
}

Write-Host ""
Write-Host "Running M5 unit/integration tests..."
& $PythonPath -m pytest `
    tests\unit\adapters\test_production_vision.py `
    tests\unit\application\test_vision_validation.py `
    tests\unit\application\test_vision_model_comparison.py `
    tests\integration\api\test_vision_status_api.py
if ($LASTEXITCODE -ne 0) {
    throw "M5 acceptance tests failed."
}

Write-Host ""
Write-Host "Milestone 5 software validation passed."
Write-Host "NOTE: empirical labelled-dataset acceptance is a separate M5 completion gate."

Write-Host ""
Write-Host "Checking model-comparison CLI..."
& $PythonPath .\tools\vision_compare_models.py --help | Out-Null
if ($LASTEXITCODE -ne 0) {
    throw "M5 model-comparison CLI smoke test failed."
}
