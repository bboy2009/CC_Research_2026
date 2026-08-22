param(
    [switch]$Headed
)

$ErrorActionPreference = "Stop"
$RepoRoot = Split-Path -Parent $PSScriptRoot
$PythonPath = Join-Path $RepoRoot ".venv\Scripts\python.exe"

if (-not (Test-Path $PythonPath)) {
    throw "Shared virtual environment was not found at $PythonPath"
}

& $PythonPath -c "import playwright" 2>$null
if ($LASTEXITCODE -ne 0) {
    Write-Host "Optional browser driver dependency is not installed." -ForegroundColor Yellow
    Write-Host "Install with: .\.venv\Scripts\python.exe -m pip install playwright"
    Write-Host "You can still run the built-in V4 QA runner directly in the browser UI."
    exit 2
}

$arguments = @((Join-Path $RepoRoot "tools\v4_ui_qa.py"))
if ($Headed) {
    $arguments += "--headed"
}

Push-Location $RepoRoot
try {
    & $PythonPath @arguments
    if ($LASTEXITCODE -ne 0) {
        throw "V4 UI QA failed."
    }
}
finally {
    Pop-Location
}
