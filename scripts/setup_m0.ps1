param(
    [string]$VenvDirectory = ".venv",
    [switch]$SkipCompile
)

$ErrorActionPreference = "Stop"


# ===========================================================================
# Medicine Dispenser
# Milestone 0 - Shared Virtual Environment Setup
#
# This script intentionally uses the SAME Python virtual environment as:
#
#   system_proto_2
#   system_proto_3
#
# Conservative dependency rules:
#
#   - DOES NOT create a new virtual environment
#   - DOES NOT upgrade pip
#   - DOES NOT install or upgrade pip-tools
#   - DOES NOT call pip-compile.exe directly
#   - DOES NOT use pip-sync
#   - DOES NOT remove unrelated prototype packages
#   - DOES NOT intentionally upgrade/downgrade existing prototype packages
#
# Existing installed package versions are captured into a temporary constraint
# file. pip-tools compiles the M0 dependencies against those current versions.
#
# IMPORTANT:
#
# Editable requirements such as:
#
#   -e .
#
# are intentionally NOT present in the *.in files or compiled lock files.
# The medicine_dispenser package is installed separately at the end with:
#
#   python -m pip install --no-deps -e .
#
# This avoids:
#
#   "Editable requirements are not allowed as constraints"
# ===========================================================================


# ---------------------------------------------------------------------------
# 1. Repository and environment paths
# ---------------------------------------------------------------------------

$RepoRoot = Split-Path -Parent $PSScriptRoot
Set-Location $RepoRoot

$VenvPath = Join-Path $RepoRoot $VenvDirectory
$PythonPath = Join-Path $VenvPath "Scripts\python.exe"

$ProductionInput = Join-Path `
    $RepoRoot `
    "requirements\medicine-dispenser.in"

$DevelopmentInput = Join-Path `
    $RepoRoot `
    "requirements\medicine-dispenser-dev.in"

$ProductionLock = Join-Path `
    $RepoRoot `
    "requirements\medicine-dispenser.txt"

$DevelopmentLock = Join-Path `
    $RepoRoot `
    "requirements\medicine-dispenser-dev.txt"


Write-Host ""
Write-Host "============================================================"
Write-Host "Medicine Dispenser - Milestone 0 Setup"
Write-Host "============================================================"
Write-Host ""

Write-Host "Repository:"
Write-Host "  $RepoRoot"
Write-Host ""

Write-Host "Shared virtual environment:"
Write-Host "  $VenvPath"
Write-Host ""

Write-Host "Safety rules:"
Write-Host "  - pip will NOT be upgraded"
Write-Host "  - pip-tools will NOT be installed or upgraded"
Write-Host "  - pip-sync will NOT be used"
Write-Host "  - pip-compile.exe will NOT be executed directly"
Write-Host "  - existing installed versions will be used as constraints"
Write-Host ""


# ---------------------------------------------------------------------------
# 2. Require the existing shared virtual environment
# ---------------------------------------------------------------------------

if (-not (Test-Path $PythonPath)) {

    throw @"
Shared virtual environment Python was not found at:

$PythonPath

This script intentionally does not create a new environment.

Make sure the prototype virtual environment already exists.

If it uses another directory name:

  .\scripts\setup_m0.ps1 -VenvDirectory "YOUR_VENV_DIRECTORY"

"@
}


# ---------------------------------------------------------------------------
# 3. Verify Python and pip
# ---------------------------------------------------------------------------

Write-Host "Python:"
& $PythonPath --version

if ($LASTEXITCODE -ne 0) {
    throw "Unable to execute Python from the shared virtual environment."
}


Write-Host ""
Write-Host "pip:"
& $PythonPath -m pip --version

if ($LASTEXITCODE -ne 0) {
    throw "pip is not available in the shared virtual environment."
}


# ---------------------------------------------------------------------------
# 4. Verify the shared environment is internally consistent before changes
# ---------------------------------------------------------------------------

Write-Host ""
Write-Host "Checking existing shared environment consistency..."

& $PythonPath -m pip check

if ($LASTEXITCODE -ne 0) {

    throw @"
The existing shared environment already contains dependency conflicts.

M0 setup stopped BEFORE installing anything.

Resolve the existing environment first, then rerun this script.
"@
}


# ---------------------------------------------------------------------------
# 5. Verify the existing pip-tools installation
#
# DO NOT install or upgrade it.
# ---------------------------------------------------------------------------

Write-Host ""
Write-Host "Checking existing pip-tools installation..."

& $PythonPath -m pip show pip-tools | Out-Null

if ($LASTEXITCODE -ne 0) {

    throw @"
pip-tools is not installed in the shared virtual environment.

This script will NOT install or upgrade pip-tools automatically.

Install the exact version approved for the prototype environment, then rerun.

Example:

  & "$PythonPath" -m pip install "pip-tools==7.6.0"

"@
}


Write-Host "Using existing pip-tools version:"
& $PythonPath -m pip show pip-tools |
    Select-String "^Version:"


# ---------------------------------------------------------------------------
# 6. Verify pip-tools runs through THIS Python interpreter
#
# This avoids stale Windows console-script launchers.
# ---------------------------------------------------------------------------

Write-Host ""
Write-Host "Verifying pip-tools through the shared Python interpreter..."

& $PythonPath -m piptools compile --version

if ($LASTEXITCODE -ne 0) {

    throw @"
pip-tools is installed, but it cannot run through:

$PythonPath

No dependency compilation or installation has been performed.
"@
}


# ---------------------------------------------------------------------------
# 7. Verify requirements inputs
# ---------------------------------------------------------------------------

if (-not (Test-Path $ProductionInput)) {
    throw "Missing production requirements input: $ProductionInput"
}

if (-not (Test-Path $DevelopmentInput)) {
    throw "Missing development requirements input: $DevelopmentInput"
}


# ---------------------------------------------------------------------------
# 8. Capture all currently installed versions as temporary constraints
#
# This protects the shared prototype environment from silent dependency
# upgrades/downgrades during compilation.
# ---------------------------------------------------------------------------

$ConstraintFile = Join-Path `
    ([System.IO.Path]::GetTempPath()) `
    (
        "medicine-dispenser-shared-env-" +
        [System.Guid]::NewGuid().ToString() +
        ".txt"
    )


Write-Host ""
Write-Host "Capturing existing installed package versions..."

$InstalledPackages = & $PythonPath -m pip list --format=freeze

if ($LASTEXITCODE -ne 0) {
    throw "Unable to capture the installed package list."
}


# Exclude the local Medicine Dispenser package itself if it is already
# installed. Everything else remains constrained to its current version.

$InstalledPackages |
    Where-Object {

        $_ -and

        (-not $_.StartsWith(
            "medicine-dispenser==",
            [System.StringComparison]::OrdinalIgnoreCase
        ))
    } |
    Set-Content `
        -Path $ConstraintFile `
        -Encoding ASCII


Write-Host "Temporary constraint file:"
Write-Host "  $ConstraintFile"


try {


    # =======================================================================
    # 9. Compile the lock files
    # =======================================================================

    if (-not $SkipCompile) {


        # -------------------------------------------------------------------
        # Delete stale generated lock files before recompiling.
        #
        # pip-compile can use an existing output file as a source of previous
        # pins. Older versions of these files may still contain "-e .", which
        # would reintroduce the editable-constraint error even after the input
        # files have been corrected.
        # -------------------------------------------------------------------

        if (Test-Path $ProductionLock) {
            Write-Host ""
            Write-Host "Removing stale generated production lock file..."
            Remove-Item $ProductionLock -Force
        }

        if (Test-Path $DevelopmentLock) {
            Write-Host "Removing stale generated development lock file..."
            Remove-Item $DevelopmentLock -Force
        }


        # -------------------------------------------------------------------
        # Production requirements
        # -------------------------------------------------------------------

        Write-Host ""
        Write-Host "Compiling production requirements against existing"
        Write-Host "prototype dependency versions..."
        Write-Host ""


        & $PythonPath -m piptools compile `
            --rebuild `
            --constraint $ConstraintFile `
            --output-file $ProductionLock `
            $ProductionInput


        if ($LASTEXITCODE -ne 0) {

            throw @"
Production requirements compilation failed.

Possible causes include:

  - invalid requirements input
  - pip-tools execution failure
  - an M0 dependency incompatible with the existing shared environment
  - an existing installed version outside the M0 allowed range

No package installation has been performed.
"@
        }


        # -------------------------------------------------------------------
        # Development requirements
        #
        # medicine-dispenser-dev.in references:
        #
        #   -c requirements/medicine-dispenser.txt
        #
        # The production lock now contains only normal package pins and no
        # editable "-e ." requirement.
        # -------------------------------------------------------------------

        Write-Host ""
        Write-Host "Compiling development requirements against existing"
        Write-Host "prototype dependency versions..."
        Write-Host ""


        & $PythonPath -m piptools compile `
            --rebuild `
            --constraint $ConstraintFile `
            --output-file $DevelopmentLock `
            $DevelopmentInput


        if ($LASTEXITCODE -ne 0) {

            throw @"
Development requirements compilation failed.

Possible causes include:

  - invalid development requirements
  - pip-tools execution failure
  - an M0 development dependency incompatible with the shared environment

No package installation has been performed.
"@
        }

    }
    else {


        # -------------------------------------------------------------------
        # Skip compilation only when valid lock files already exist.
        # -------------------------------------------------------------------

        Write-Host ""
        Write-Host "Skipping pip-tools compilation as requested."

        if (-not (Test-Path $ProductionLock)) {
            throw "-SkipCompile was specified but this file is missing: $ProductionLock"
        }

        if (-not (Test-Path $DevelopmentLock)) {
            throw "-SkipCompile was specified but this file is missing: $DevelopmentLock"
        }
    }


    # =======================================================================
    # 10. Guard against editable requirements in generated lock files
    # =======================================================================

    Write-Host ""
    Write-Host "Checking generated requirement files for editable entries..."

    $EditablePattern = '^\s*-e\s+'

    $ProductionEditable = Select-String `
        -Path $ProductionLock `
        -Pattern $EditablePattern

    $DevelopmentEditable = Select-String `
        -Path $DevelopmentLock `
        -Pattern $EditablePattern

    if ($ProductionEditable -or $DevelopmentEditable) {

        throw @"
A generated requirement file still contains an editable requirement (-e).

The lock files must contain package pins only.

Delete the generated lock files and confirm that neither input file contains:

  -e .

or:

  -e .[dev]

"@
    }


    # =======================================================================
    # 11. Dry-run dependency installation
    # =======================================================================

    Write-Host ""
    Write-Host "Performing dependency installation dry run..."

    & $PythonPath -m pip install `
        --dry-run `
        -r $ProductionLock `
        -r $DevelopmentLock

    if ($LASTEXITCODE -ne 0) {

        throw @"
Dependency installation dry run failed.

No packages were installed.

Review the generated requirement files and shared-environment constraints.
"@
    }


    # =======================================================================
    # 12. Install M0 dependencies
    #
    # NO pip-sync.
    # NO --upgrade.
    # =======================================================================

    Write-Host ""
    Write-Host "Installing M0 requirements into the shared environment..."
    Write-Host "No pip-sync and no --upgrade will be used."

    & $PythonPath -m pip install `
        -r $ProductionLock `
        -r $DevelopmentLock

    if ($LASTEXITCODE -ne 0) {
        throw "M0 dependency installation failed."
    }


    # =======================================================================
    # 13. Install the local Medicine Dispenser project separately
    #
    # --no-deps prevents dependency resolution from running again.
    # =======================================================================

    Write-Host ""
    Write-Host "Installing medicine-dispenser in editable mode..."

    & $PythonPath -m pip install `
        --no-deps `
        -e .

    if ($LASTEXITCODE -ne 0) {
        throw "Editable medicine-dispenser installation failed."
    }


    # =======================================================================
    # 14. Validate dependency consistency after installation
    # =======================================================================

    Write-Host ""
    Write-Host "Checking shared environment after installation..."

    & $PythonPath -m pip check

    if ($LASTEXITCODE -ne 0) {

        throw @"
pip check found dependency conflicts after M0 installation.

Review the shared environment before continuing.
"@
    }


    # =======================================================================
    # 15. Verify prototype package roots remain importable
    # =======================================================================

    Write-Host ""
    Write-Host "Checking prototype package imports..."

    $PrototypeImportCheck = @'
import importlib.util
import sys

prototype_packages = (
    "system_proto_1",
    "system_proto_2",
    "system_proto_3",
)

missing = [
    package
    for package in prototype_packages
    if importlib.util.find_spec(package) is None
]

if missing:
    print("Prototype package(s) not importable:", ", ".join(missing))
    sys.exit(1)

print("system_proto_1 is importable.")
print("system_proto_2 is importable.")
print("system_proto_3 is importable.")
'@

    $PrototypeImportCheck |
        & $PythonPath -

    if ($LASTEXITCODE -ne 0) {
        throw "Prototype package import smoke check failed."
    }


    # =======================================================================
    # 16. Verify medicine_dispenser is importable
    # =======================================================================

    Write-Host ""
    Write-Host "Checking medicine_dispenser package import..."

    $MedicineDispenserImportCheck = @'
import medicine_dispenser

print(
    "medicine_dispenser version:",
    medicine_dispenser.__version__,
)
'@

    $MedicineDispenserImportCheck |
        & $PythonPath -

    if ($LASTEXITCODE -ne 0) {
        throw "medicine_dispenser package import smoke check failed."
    }


    # =======================================================================
    # 17. Create local .env if necessary
    # =======================================================================

    Write-Host ""

    if (-not (Test-Path ".env")) {

        if (-not (Test-Path ".env.example")) {
            throw ".env.example was not found at repository root."
        }

        Copy-Item ".env.example" ".env"
        Write-Host "Created .env from .env.example"
    }
    else {
        Write-Host ".env already exists; leaving it unchanged."
    }


    # =======================================================================
    # 18. Completion information
    # =======================================================================

    Write-Host ""
    Write-Host "============================================================"
    Write-Host "Milestone 0 environment setup complete."
    Write-Host "============================================================"
    Write-Host ""

    Write-Host "Shared virtual environment:"
    Write-Host "  $VenvPath"
    Write-Host ""

    Write-Host "Confirmed:"
    Write-Host "  - pip was NOT upgraded"
    Write-Host "  - pip-tools was NOT upgraded"
    Write-Host "  - pip-sync was NOT used"
    Write-Host "  - pip-compile.exe was NOT called directly"
    Write-Host "  - Python -m piptools compile was used"
    Write-Host "  - stale lock files were removed before compilation"
    Write-Host "  - generated locks contain no editable requirements"
    Write-Host "  - system_proto_2 remains importable"
    Write-Host "  - system_proto_3 remains importable"
    Write-Host "  - medicine_dispenser is importable"
    Write-Host ""

    Write-Host "Next:"
    Write-Host ""
    Write-Host "  .\scripts\run_m0_checks.ps1"
    Write-Host ""

}
finally {

    # -----------------------------------------------------------------------
    # Always remove the temporary constraints file.
    # -----------------------------------------------------------------------

    if (Test-Path $ConstraintFile) {
        Remove-Item $ConstraintFile -Force
    }
}
