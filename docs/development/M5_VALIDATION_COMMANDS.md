# M5 Validation Commands

## 1. Update the shared environment

From the repository root:

```powershell
python -m piptools compile .\requirements\medicine-dispenser.in `
  --output-file .\requirements\medicine-dispenser.txt

python -m piptools compile .\requirements\medicine-dispenser-dev.in `
  --output-file .\requirements\medicine-dispenser-dev.txt

python -m pip install -r .\requirements\medicine-dispenser.txt
python -m pip install -r .\requirements\medicine-dispenser-dev.txt
python -m pip install --no-deps -e .
```

Do not use `pip-sync` for this repository workflow.

## 2. Run software quality gates

```powershell
powershell -ExecutionPolicy Bypass -File .\scripts\run_m5_checks.ps1
```

## 3. Inspect vision status

With the backend running:

```text
GET http://127.0.0.1:8000/api/vision/status
```

## 4. Run labelled validation without a pass/fail threshold

```powershell
python .\tools\vision_validate.py `
  --manifest .\data\medicine_dispenser\vision\validation\manifest.csv `
  --calibration-dir .\data\medicine_dispenser\vision\calibration `
  --output .\data\medicine_dispenser\vision\validation\report.json
```

## 5. Run the formal acceptance gate

After thresholds have been approved, provide all four:

```powershell
python .\tools\vision_validate.py `
  --manifest .\data\medicine_dispenser\vision\validation\manifest.csv `
  --calibration-dir .\data\medicine_dispenser\vision\calibration `
  --output .\data\medicine_dispenser\vision\validation\report.json `
  --min-exact-match <approved value> `
  --min-precision <approved value> `
  --min-recall <approved value> `
  --min-count-exact <approved value>
```

Exit code `0` means the supplied gate passed. Exit code `2` means the supplied thresholds
were evaluated and failed.

## Multi-model comparison

See `docs/development/M5_MODEL_COMPARISON.md` or run:

```powershell
powershell -ExecutionPolicy Bypass -File .\scripts\run_m5_model_comparison.ps1
```
