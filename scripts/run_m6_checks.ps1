$ErrorActionPreference = "Stop"

$RepoRoot = Split-Path -Parent $PSScriptRoot
Set-Location $RepoRoot

$PythonPath = Join-Path $RepoRoot ".venv\Scripts\python.exe"
if (-not (Test-Path $PythonPath)) {
    throw "Shared virtual environment Python was not found at $PythonPath"
}

Write-Host "Medicine Dispenser - Milestone 6 Serial/Firmware Simulator Validation"
Write-Host ""

$PreviousVisionMode = $env:VISION_MODE
$PreviousDeviceMode = $env:DEVICE_MODE

try {
    Write-Host "1/6 Milestone 5 regression with deterministic adapters"
    $env:VISION_MODE = "simulated"
    $env:DEVICE_MODE = "simulated"

    powershell -ExecutionPolicy Bypass -File .\scripts\run_m5_checks.ps1
    if ($LASTEXITCODE -ne 0) {
        throw "Milestone 5 regression gate failed."
    }
}
finally {
    if ($null -eq $PreviousVisionMode) {
        Remove-Item Env:VISION_MODE -ErrorAction SilentlyContinue
    }
    else {
        $env:VISION_MODE = $PreviousVisionMode
    }

    if ($null -eq $PreviousDeviceMode) {
        Remove-Item Env:DEVICE_MODE -ErrorAction SilentlyContinue
    }
    else {
        $env:DEVICE_MODE = $PreviousDeviceMode
    }
}

Write-Host ""
Write-Host "2/6 M6 runtime dependency check"
& $PythonPath -c "import serial; print('pyserial', serial.VERSION)"
if ($LASTEXITCODE -ne 0) {
    throw "pyserial is missing. Compile/install the updated M6 requirements first."
}

Write-Host ""
Write-Host "3/6 Ruff lint and format"
& $PythonPath -m ruff check src\medicine_dispenser tests tools
if ($LASTEXITCODE -ne 0) {
    throw "Ruff lint failed."
}
& $PythonPath -m ruff format --check src\medicine_dispenser tests tools
if ($LASTEXITCODE -ne 0) {
    throw "Ruff format check failed."
}

Write-Host ""
Write-Host "4/6 Mypy"
& $PythonPath -m mypy src\medicine_dispenser tests
if ($LASTEXITCODE -ne 0) {
    throw "Mypy failed."
}

Write-Host ""
Write-Host "5/6 M6 protocol, adapter, and workflow tests"
& $PythonPath -m pytest `
    tests\unit\adapters\test_serial_protocol.py `
    tests\unit\adapters\test_serial_device.py `
    tests\integration\workflows\test_m6_serial_scheduled_dose.py
if ($LASTEXITCODE -ne 0) {
    throw "M6 serial/firmware simulator tests failed."
}

Write-Host ""
Write-Host "6/6 Firmware-simulator composition smoke test"
$SmokePreviousVisionMode = $env:VISION_MODE
$SmokePreviousDeviceMode = $env:DEVICE_MODE
try {
    $env:VISION_MODE = "simulated"
    $env:DEVICE_MODE = "firmware-simulator"
    & $PythonPath -m medicine_dispenser.main --check
    if ($LASTEXITCODE -ne 0) {
        throw "M6 firmware-simulator startup smoke test failed."
    }
}
finally {
    if ($null -eq $SmokePreviousVisionMode) {
        Remove-Item Env:VISION_MODE -ErrorAction SilentlyContinue
    }
    else {
        $env:VISION_MODE = $SmokePreviousVisionMode
    }
    if ($null -eq $SmokePreviousDeviceMode) {
        Remove-Item Env:DEVICE_MODE -ErrorAction SilentlyContinue
    }
    else {
        $env:DEVICE_MODE = $SmokePreviousDeviceMode
    }
}

Write-Host ""
Write-Host "Milestone 6 software validation passed."
Write-Host "NOTE: physical serial hardware acceptance belongs to Milestone 7."
