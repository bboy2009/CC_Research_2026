# Milestone 5 — Production Vision Integration

## Objective

Replace the M3/M4 deterministic medication-verification path with a production-capable,
provider-backed vision subsystem while preserving `VisionPort` as the application boundary.
M5 qualifies medication/count verification against labelled images before any production
vision result is allowed to gate physical dispensing.

## Scope

1. Production medication-vision adapter behind `VisionPort`.
2. Slot-A and Slot-L camera adapters:
   - repeatable file-backed bench adapter;
   - OpenCV USB-camera adapter.
3. Calibration/reference-data catalog independent of all `system_proto_*` namespaces.
4. OpenAI Responses API provider adapter with structured detection output.
5. Exact expected-vs-detected medication/count multiset decision.
6. Explicit `MATCH`, `MISMATCH`, `AMBIGUOUS`, `UNKNOWN`, and `UNAVAILABLE` outcomes.
7. Evidence capture:
   - target image;
   - provider/result metadata;
   - optional annotated image;
   - persisted evidence reference on normal inspection events.
8. Labelled-dataset validation runner and metrics.
9. `/api/vision/status` diagnostics endpoint.
10. Regression coverage proving existing M4 workflows remain unchanged in simulated vision mode.

## Architecture

```text
Application workflows
        |
        v
     VisionPort
        |
        +----------------------------+
        |                            |
SimulatedVisionAdapter        HybridVisionAdapter
                                     |
                      +--------------+--------------+
                      |                             |
           identity verification          medication verification
             (simulated in M5)             ProductionVisionAdapter
                                                   |
                                    +--------------+--------------+
                                    |                             |
                                CameraPort               MedicationVisionProvider
                                    |                             |
                         File / OpenCV camera             OpenAI Responses API
                                                   |
                                             CalibrationCatalog
                                                   |
                                            VisionEvidenceStore
```

The application/domain layers do not import OpenAI, OpenCV, calibration-file, or camera
implementation details.

## Important M5 boundary

M5 production vision identifies medications and counts. It **does not claim that C-ID
identity has been solved**. The final C-ID sensing technology remains a separate hardware
selection. During simulator qualification, `HybridVisionAdapter` keeps deterministic C-ID
identity verification while production medication vision is evaluated.

## Exact-match rule

For a combined scheduled dispense, the adapter aggregates the expected contents into a
medication-ID/quantity multiset and compares it with the detected multiset.

A `MATCH` requires:

- every detected pill type maps to a registered calibration;
- every detection meets the configured confidence threshold;
- no required medication calibration is missing;
- detected medication IDs and counts exactly equal the expected multiset.

Low-confidence results become `AMBIGUOUS`. Uncalibrated/unsupported results become
`UNKNOWN`. Camera/provider failures become `UNAVAILABLE`. All non-MATCH outcomes fail
closed in the scheduled-dispense workflow.

## Evidence

Each completed provider inference writes a unique evidence directory under
`VISION_EVIDENCE_DIRECTORY` containing:

- target image;
- `inspection.json` with expected/detected counts, provider/model, raw structured response,
  confidence values, decision, and processing time;
- optional `annotation.jpg` when polygons are available and annotations are enabled.

The evidence directory path is stored through the existing `InspectionEvent.evidence_reference`.

## Calibration format

Each medication has one calibration subdirectory with `medication.json` and one or more
reference images. See `data/medicine_dispenser/vision/calibration/README.md`.

## Validation dataset

The validation CSV uses:

```csv
image,medication_id,quantity
images/case_001.jpg,101,2
images/case_001.jpg,202,1
images/case_002.jpg,101,1
```

Repeated image rows are grouped into one expected compartment multiset.

Metrics:

- whole-compartment exact-match rate;
- per-medication precision;
- per-medication recall;
- per-medication count-exact rate;
- counts of ambiguous, unknown, and unavailable cases.

The validation tool intentionally does **not** hard-code an acceptance threshold. The team
must approve explicit thresholds appropriate to the labelled dataset and intended risk model.
All four threshold arguments must be supplied together when running the acceptance gate.

## Runtime configuration

Default operation remains unchanged:

```text
SIMULATION_MODE=true
VISION_MODE=simulated
```

For M5 bench qualification:

```text
SIMULATION_MODE=true
VISION_MODE=production
VISION_CAMERA_MODE=file
VISION_SLOT_A_IMAGE=<bench image path>
VISION_SLOT_L_IMAGE=<bench image path>
OPENAI_API_KEY=<project API key>
```

For USB-camera capture:

```text
VISION_CAMERA_MODE=opencv
VISION_SLOT_A_CAMERA_INDEX=0
VISION_SLOT_L_CAMERA_INDEX=1
```

`VISION_GATING_ENABLED` defaults to `false`. Do not enable production vision as a physical
dispensing gate until the empirical validation dataset passes approved thresholds.

## Development sequence

### M5-A — Integration boundary

- Extend `VisionPort` result metadata without changing caller semantics.
- Add camera and provider boundaries.
- Add production calibration loader.

### M5-B — Production inference

- Port the validated prototype prompt/reference/structured-output approach into
  `OpenAIResponsesVisionProvider`.
- Add exact multiset comparison and fail-closed outcomes.
- Add evidence persistence and annotations.

### M5-C — Application integration

- Allow real medication vision with the simulated V4b mechanical device.
- Preserve simulated C-ID identity until the C-ID technology is selected.
- Map ambiguous/unknown/unavailable outcomes to auditable inspection states.
- Ensure inspection lighting is always turned off with `try/finally`.

### M5-D — Empirical validation

- Build representative labelled dataset.
- Run `tools/vision_validate.py`.
- Review false positives, false negatives, count errors, ambiguity, and provider failures.
- Approve explicit thresholds.
- Repeat until the approved gate passes.

## M5 completion gate

M5 is complete only when:

1. all M0-M4 regression checks pass;
2. M5 software tests pass;
3. calibration set is reviewed and versioned;
4. labelled dataset is representative of expected pills, quantities, touching/overlap,
   lighting, orientation, and relevant failure cases;
5. explicit precision/recall/count/exact-match thresholds are approved;
6. the validation report passes those thresholds;
7. provider-unavailable and ambiguous cases fail closed;
8. evidence is persisted and traceable from inspection events;
9. no production code imports `system_proto_*`;
10. only after these conditions may production vision be authorized to gate physical
    dispensing in later hardware milestones.

## Model comparison and selection

Before M5 is closed, run the same labelled dataset across multiple vision-capable models
using `tools/vision_compare_models.py`. The default exploratory shortlist is
`gpt-5-nano`, `gpt-5.6-luna`, `gpt-5-mini`, and `gpt-4.1-mini`; add
`gpt-5.6-terra` when a stronger quality anchor is desired. Model selection must be based
on the approved empirical gate. If multiple models pass, prefer the least expensive
passing model, then use latency as a secondary discriminator.
