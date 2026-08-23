# M5 Vision Model Comparison

The M5 comparison runner evaluates the same labelled medication-image dataset against
multiple OpenAI vision-capable models. It is intended to find the least expensive model
that still meets the product's empirical accuracy gate.

## Default candidate set

The default run compares:

- `gpt-5-nano` — cheapest floor/baseline;
- `gpt-5.6-luna` — current cost-sensitive GPT-5.6 candidate;
- `gpt-5-mini` — older low-cost quality comparison;
- `gpt-4.1-mini` — older non-reasoning vision comparison.

For a quality anchor, add `gpt-5.6-terra` explicitly.

## Run

With an activated environment or using the supplied PowerShell wrapper:

```powershell
powershell -ExecutionPolicy Bypass -File .\scripts\run_m5_model_comparison.ps1
```

To choose your own models:

```powershell
powershell -ExecutionPolicy Bypass -File .\scripts\run_m5_model_comparison.ps1 `
  -Models "gpt-5-nano,gpt-5.6-luna,gpt-5.6-terra"
```

Direct Python invocation is also supported:

```powershell
python .\tools\vision_compare_models.py `
  --manifest .\data\medicine_dispenser\vision\validation\manifest.csv `
  --calibration-dir .\data\medicine_dispenser\vision\calibration `
  --models gpt-5-nano,gpt-5.6-luna,gpt-5-mini,gpt-4.1-mini `
  --output-dir .\data\medicine_dispenser\vision\validation\model_comparison `
  --no-annotations
```

## Formal acceptance run

Supply all four thresholds together:

```powershell
python .\tools\vision_compare_models.py `
  --manifest .\data\medicine_dispenser\vision\validation\manifest.csv `
  --calibration-dir .\data\medicine_dispenser\vision\calibration `
  --models gpt-5-nano,gpt-5.6-luna,gpt-5.6-terra `
  --min-exact-match 0.98 `
  --min-precision 0.99 `
  --min-recall 0.99 `
  --min-count-exact 0.98
```

The example values above are examples only, not approved project thresholds.

When thresholds are supplied, the tool recommends the lowest listed input-token-price
model that passes all four gates. If no model passes, it recommends none and returns exit
code 2.

When thresholds are omitted, the recommendation is exploratory and prioritizes observed
exact-match/accuracy metrics before price.

## Outputs

The output directory contains:

- `model_comparison.json` — machine-readable combined report;
- `model_comparison.csv` — sortable summary;
- `model_comparison.md` — human-readable table;
- `<model>/validation_report.json` — full per-model report;
- `<model>/evidence/` — target/result evidence for that model.

The comparison includes whole-compartment exact-match, macro precision, macro recall,
macro count-exact rate, ambiguous/unknown/unavailable counts, average latency, P95
latency, the acceptance gate, and reference standard API token prices.

Pricing is intentionally labelled with a reference date. The list price is useful for
relative selection but is not an exact per-image cost because actual image/detail token
usage varies.
