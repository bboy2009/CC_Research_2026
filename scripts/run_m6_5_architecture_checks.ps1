$ErrorActionPreference = "Stop"

Write-Host "M6.5 architecture alignment checks"

python -m compileall -q src tests
if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }

python -m pytest -q `
  tests/unit/domain `
  tests/unit/persistence `
  tests/unit/application/test_storage_planner.py `
  tests/unit/application/test_service.py `
  tests/unit/application/test_m4_scheduling.py `
  tests/unit/application/test_container_storage_acceptance.py `
  tests/unit/application/test_dispense_event_materializer.py `
  tests/unit/adapters/test_serial_protocol.py `
  tests/unit/simulator/test_carousel_simulator.py `
  tests/unit/test_no_prototype_dependencies.py `
  tests/unit/test_architecture_dependency_boundaries.py `
  tests/unit/test_settings.py
if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }

Write-Host "M6.5 architecture alignment checks passed."
