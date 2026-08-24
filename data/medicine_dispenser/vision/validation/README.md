# M5 Labelled Validation Dataset

Create a CSV manifest with one row per medication type expected in an image:

```csv
image,medication_id,quantity
images/case_001.jpg,101,2
images/case_001.jpg,202,1
images/case_002.jpg,101,1
```

Rows sharing the same `image` are grouped into one expected compartment multiset.
Image paths are resolved relative to the CSV file.

Run `tools/vision_validate.py` to calculate:

- whole-compartment exact-match rate;
- per-medication precision;
- per-medication recall;
- per-medication count-exact rate;
- ambiguous, unknown, and provider-unavailable case counts.

Production gating should remain disabled until the team approves explicit thresholds and a
representative labelled dataset passes them.
