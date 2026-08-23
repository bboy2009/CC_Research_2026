# M5 Production Vision Calibration Data

Create one folder per calibrated medication/pill type:

```text
calibration/
  metformin_500_white_round/
    medication.json
    reference_01.jpg
    reference_02.jpg
```

`medication.json`:

```json
{
  "medication_id": 101,
  "pill_type": "metformin_500_white_round",
  "description": "White round tablet used as the calibrated visual identity",
  "reference_images": ["reference_01.jpg", "reference_02.jpg"]
}
```

Rules:

- `medication_id` must match the production medication ID in SQLite.
- `pill_type` must be unique across the calibration catalog.
- Reference images must be JPG/JPEG, PNG, or WEBP.
- Do not copy `system_proto_*` imports or database objects into this directory.
- Calibration/reference data should be versioned separately from patient data and reviewed before use.
