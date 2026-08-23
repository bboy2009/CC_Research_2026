param(
    [string]$Manifest = ".\data\medicine_dispenser\vision\validation\manifest.csv",
    [string]$CalibrationDir = ".\data\medicine_dispenser\vision\calibration",
    [string]$Models = "gpt-5-nano,gpt-5.6-luna,gpt-5-mini,gpt-4.1-mini",
    [string]$OutputDir = ".\data\medicine_dispenser\vision\validation\model_comparison",
    [ValidateSet("low", "auto", "high")]
    [string]$ImageDetail = "high",
    [double]$MinimumConfidence = 0.80,
    [switch]$NoAnnotations
)

$ErrorActionPreference = "Stop"
$RepoRoot = Split-Path -Parent $PSScriptRoot
Set-Location $RepoRoot

$PythonPath = Join-Path $RepoRoot ".venv\Scripts\python.exe"
if (-not (Test-Path $PythonPath)) {
    throw "Shared virtual environment Python was not found at $PythonPath"
}

if (-not $env:OPENAI_API_KEY) {
    Write-Warning "OPENAI_API_KEY is not present in this PowerShell environment. The OpenAI SDK may still load it from other supported configuration."
}

$Arguments = @(
    ".\tools\vision_compare_models.py",
    "--manifest", $Manifest,
    "--calibration-dir", $CalibrationDir,
    "--models", $Models,
    "--output-dir", $OutputDir,
    "--image-detail", $ImageDetail,
    "--minimum-confidence", $MinimumConfidence
)

if ($NoAnnotations) {
    $Arguments += "--no-annotations"
}

Write-Host "Medicine Dispenser - M5 Vision Model Comparison"
Write-Host "Models: $Models"
Write-Host "Manifest: $Manifest"
Write-Host "Output: $OutputDir"
Write-Host ""

& $PythonPath @Arguments
if ($LASTEXITCODE -ne 0) {
    throw "Vision model comparison failed."
}
