$ErrorActionPreference = "Stop"

$PreviousDeviceMode = $env:DEVICE_MODE
$PreviousVisionMode = $env:VISION_MODE

try {
    $env:DEVICE_MODE = "firmware-simulator"
    $env:VISION_MODE = "simulated"

    Write-Host "Starting Medicine Dispenser with the M6 firmware simulator..."
    Write-Host "Device path: SerialDeviceAdapter -> FirmwareSimulatorTransport -> FirmwareProtocolSimulator"
    Write-Host "Vision mode: simulated"
    Write-Host ""

    powershell -ExecutionPolicy Bypass -File "$PSScriptRoot\run_medicine_dispenser.ps1"
}
finally {
    if ($null -eq $PreviousDeviceMode) {
        Remove-Item Env:DEVICE_MODE -ErrorAction SilentlyContinue
    }
    else {
        $env:DEVICE_MODE = $PreviousDeviceMode
    }

    if ($null -eq $PreviousVisionMode) {
        Remove-Item Env:VISION_MODE -ErrorAction SilentlyContinue
    }
    else {
        $env:VISION_MODE = $PreviousVisionMode
    }
}
