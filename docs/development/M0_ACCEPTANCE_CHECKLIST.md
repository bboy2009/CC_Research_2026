# Milestone 0 Acceptance Checklist

## Source/package structure

- [X] `src/medicine_dispenser/` exists.
- [X] `src/system_proto_1/` remains unchanged.
- [X] `src/system_proto_2/` remains unchanged.
- [X] `src/system_proto_3/` remains unchanged.
- [X] Production package imports successfully.
- [X] No production file references `system_proto_2`.
- [X] No production file references `system_proto_3`.
- [X] No production file references `data/system_proto_*`.

## Configuration

- [X] `.env.example` exists.
- [X] `.env` is ignored.
- [X] typed `Settings` loads successfully.
- [X] environment variables override defaults.
- [X] configuration does not import OpenCV/OpenAI/hardware libraries.

## Development tooling

- [X] editable install works.
- [X] production requirements compile.
- [X] development requirements compile.
- [X] Ruff lint passes.
- [X] Ruff format check passes.
- [X] mypy passes.
- [X] pytest passes.

## CI

- [ ] `Medicine Dispenser CI` runs on pull requests into `main`.
- [ ] CI requires no OpenAI credentials.
- [ ] CI requires no camera.
- [ ] CI requires no Arduino/device hardware.
- [ ] CI passes.

## Cleanup

After all checks above pass:

- [ ] remove obsolete `src/system_production/` using `git rm`.
- [ ] verify prototypes remain.
- [ ] commit generated requirements lock files.
- [ ] open PR from `feature/m0-production-foundation`.
