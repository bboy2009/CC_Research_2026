# Milestone 5 Acceptance Checklist

## Software integration

- [ ] `VisionPort` remains the application-facing boundary.
- [ ] `ProductionVisionAdapter` has no prototype namespace dependency.
- [ ] File-backed camera capture works for repeatable bench testing.
- [ ] OpenCV USB-camera capture works on target hardware.
- [ ] Calibration catalog loads all intended medication IDs and reference images.
- [ ] Missing calibration fails closed as `UNKNOWN`.
- [ ] Provider/camera failure fails closed as `UNAVAILABLE`.
- [ ] Low-confidence detection fails closed as `AMBIGUOUS`.
- [ ] Combined same-time medication/count multiset requires exact match.
- [ ] Slot-A scheduled inspection persists an `InspectionEvent` and evidence reference.
- [ ] Evidence directory includes target image and `inspection.json`.
- [ ] Annotation is generated when enabled and polygon data is available.
- [ ] Inspection light is turned off even when verification raises/fails.
- [ ] `/api/vision/status` reports current mode/provider/model/calibration count.
- [ ] Existing M4 V4b workflows pass unchanged with `VISION_MODE=simulated`.

## C-ID scope

- [ ] Team acknowledges that M5 medication vision is not C-ID identification.
- [ ] C-ID identity remains deterministic/simulated during M5 qualification unless a
      separate approved identity technology is supplied.

## Empirical validation

- [ ] Validation dataset is labelled and reviewed.
- [ ] Dataset includes every intended medication type.
- [ ] Dataset includes single and mixed-medication compartments.
- [ ] Dataset includes relevant pill counts.
- [ ] Dataset includes orientation/lighting/background variation.
- [ ] Dataset includes touching/overlapping pills when product use can produce them.
- [ ] Dataset includes intentional mismatch cases.
- [ ] Team approves explicit whole-compartment exact-match threshold.
- [ ] Team approves per-medication precision threshold.
- [ ] Team approves per-medication recall threshold.
- [ ] Team approves per-medication count-exact threshold.
- [ ] `tools/vision_validate.py` report passes all approved thresholds.
- [ ] Ambiguous/unknown/unavailable rates are reviewed and acceptable.
- [ ] Production gating remains disabled until the above gate is approved.

## Quality gate

- [ ] `powershell -ExecutionPolicy Bypass -File .\scripts\run_m5_checks.ps1` passes.
- [ ] GitHub CI passes.
- [ ] Manual camera/evidence inspection passes.
- [ ] Validation report is archived with the M5 release evidence.

## Model selection

- [ ] `tools/vision_compare_models.py` has been run against the same reviewed validation set.
- [ ] A low-cost candidate and at least one stronger quality candidate were compared.
- [ ] Selected production model meets all approved empirical thresholds.
- [ ] Model choice is based on measured exact-match/precision/recall/count accuracy and not price alone.
- [ ] Selected primary/fallback models and confidence thresholds are recorded with the archived M5 validation report.
