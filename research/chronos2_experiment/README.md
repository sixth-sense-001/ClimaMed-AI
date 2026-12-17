# ClimaMed AI — Chronos-2 Experiment (Stage 1)

Isolated research directory for verifying and preparing **Amazon Chronos-2**
(`amazon/chronos-2`) as the forecasting model for the ClimaMed AI
climate-informed malaria / pharmaceutical inventory decision-support system.

> **Scope:** This directory is fully isolated from the production application.
> No backend, frontend, Phase 3 model/schema/service, or migration files are
> touched. All data used here is **synthetic / simulated** — it is not real
> Rwanda malaria surveillance data.

## Contents

| File | Purpose |
|---|---|
| `chronos2_malaria_experiment.ipynb` | Executed, reproducible experiment notebook |
| `smoke_test.py` | Minimal download/load/inference verification script |
| `build_notebook.py` | Regenerates the notebook source (nbformat) |
| `models/chronos-2/` | Local model snapshot (`config.json`, `model.safetensors`) |
| `requirements.txt` | Verified dependency pins |
| `MODEL_ASSESSMENT.md` | Verified capabilities, limitations, covariate findings |
| `synthetic_malaria_cases_SIMULATED.csv` | Generated simulated monthly cases (3 facilities × 96 months) |
| `baseline_forecast_predictions.csv` | Univariate forecast output (h=3, q10/q50/q90) |
| `covariate_forecast_predictions_SIMULATED.csv` | Covariate-informed forecast output |
| `chronos2_forecast_SIMULATED.png` | History + forecast + interval plot |
| `smoke_test_predictions.csv` | Smoke-test output |

## Environment used

- OS: Windows, Python 3.13.14, isolated `uv` venv at `.venv/`
- `chronos-forecasting==3.0.0`, `torch==2.15.0` (**CPU build**), `transformers==5.27.1`
- Hardware: 8 CPU cores, ~3.9 GB RAM, **no CUDA GPU**
- Model: 120M params, fp32, ~478 MB weights; process RSS ≈ 0.6 GB after load

## Reproduce

```bash
cd research/chronos2_experiment
uv venv .venv --python 3.13
uv pip install --python .venv/Scripts/python.exe -r requirements.txt
# (Linux/macOS: .venv/bin/python)

# 1) smoke test (loads local snapshot; falls back note in MODEL_ASSESSMENT.md for HF)
.venv/Scripts/python.exe smoke_test.py

# 2) rebuild + execute the notebook
.venv/Scripts/python.exe build_notebook.py
.venv/Scripts/python.exe -m nbconvert --to notebook --execute --inplace chronos2_malaria_experiment.ipynb
```

To use the canonical Hugging Face weights instead of the local snapshot, set
`MODEL_DIR = "amazon/chronos-2"` in the notebook (requires HF Hub connectivity —
this machine hit HTTP 429 rate limits during setup; see `MODEL_ASSESSMENT.md`).

## Future integration flow (documented, not implemented)

```
DiseaseObservation history → Chronos-2 forecast (h=1..3, quantiles)
  → case-to-medicine demand mapping (per FacilityMedicine)
  → stock comparison vs InventoryBatch.quantity_remaining / safety stock
  → reorder & delivery recommendations
```

Climate covariates (rainfall, temperature, humidity) can be supplied as
past-only covariates from history, or as known-future covariates only when a
genuine climate *forecast* is available. Details in `MODEL_ASSESSMENT.md`.
