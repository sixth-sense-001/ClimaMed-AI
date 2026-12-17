"""Builds chronos2_malaria_experiment.ipynb (nbformat JSON).

Run: .venv/Scripts/python.exe build_notebook.py
Then execute: .venv/Scripts/python.exe -m nbconvert --to notebook --execute --inplace chronos2_malaria_experiment.ipynb
"""

import nbformat as nbf

nb = nbf.v4.new_notebook()

cells = []

cells.append(nbf.v4.new_markdown_cell("""# ClimaMed AI — Chronos-2 Malaria Forecasting Experiment (Stage 1)

**Model:** `amazon/chronos-2` (Amazon Chronos-2, 120M parameters, encoder-only time-series foundation model)
**Package:** `chronos-forecasting`
**Status:** Stage 1 research experiment — isolated from the production application.

> **Data disclaimer:** All observations in this notebook are **synthetic / simulated**.
> They are NOT real Rwanda malaria surveillance data and must not be treated as such.
> Every generated record is labelled `is_simulated=True` / `SIMULATED`.

## Goal
Verify that Chronos-2 installs, downloads, loads, and runs inference on CPU, then produce a
reproducible monthly malaria-case forecast that can later feed the ClimaMed AI
medicine-demand calculation."""))

cells.append(nbf.v4.new_code_cell("""import json
import time
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
import psutil
import torch

import chronos
from chronos import Chronos2Pipeline

print("chronos-forecasting:", chronos.__version__)
print("torch:", torch.__version__, "| cuda_available:", torch.cuda.is_available())
print("cpu_count:", psutil.cpu_count(),
      "| total_ram_GB:", round(psutil.virtual_memory().total / 1e9, 2))
proc = psutil.Process()
print("process_rss_GB_at_start:", round(proc.memory_info().rss / 1e9, 2))"""))

cells.append(nbf.v4.new_markdown_cell("""## 1. Load the pretrained Chronos-2 model

The model weights are loaded from a **local snapshot** in `models/chronos-2/`
(Hugging Face Hub returned HTTP 429 rate-limit errors during setup; the snapshot was
obtained via the ModelScope mirror and its SHA-256 verified against the published hash —
see `MODEL_ASSESSMENT.md`).

To use the canonical source instead, replace `MODEL_DIR` with `"amazon/chronos-2"` once
HF Hub is reachable."""))

cells.append(nbf.v4.new_code_cell("""MODEL_DIR = "models/chronos-2"  # or "amazon/chronos-2"

t0 = time.time()
pipeline = Chronos2Pipeline.from_pretrained(MODEL_DIR, device_map="cpu")
load_seconds = time.time() - t0

print(f"load_seconds: {load_seconds:.1f}")
print(f"process_rss_GB_after_load: {proc.memory_info().rss / 1e9:.2f}")
print(f"model_device: {pipeline.model.device}")
print(f"model_prediction_length: {pipeline.model_prediction_length}")"""))

cells.append(nbf.v4.new_markdown_cell("""## 2. Synthetic monthly malaria dataset (SIMULATED)

Because real facility-level malaria case data is unavailable at this stage, we generate a
clearly-labelled synthetic monthly series per facility:

- 96 months (8 years) of monthly aggregated cases
- seasonal component (annual cycle), mild upward trend, Gaussian noise
- all values clipped at >= 5 cases/month
- metadata column `is_simulated = True` on every row"""))

cells.append(nbf.v4.new_code_cell("""rng = np.random.default_rng(42)

N_MONTHS = 96
FACILITIES = ["FAC-A-SIM", "FAC-B-SIM", "FAC-C-SIM"]

def make_series(seed: int, base: float, amplitude: float, trend: float) -> np.ndarray:
    r = np.random.default_rng(seed)
    t = np.arange(N_MONTHS)
    seasonal = amplitude * np.sin(2 * np.pi * (t - 2) / 12)  # peak ~March
    noise = r.normal(0, amplitude * 0.18, N_MONTHS)
    return np.maximum(base + seasonal + trend * t + noise, 5).round(1)

rows = []
for i, fac in enumerate(FACILITIES):
    cases = make_series(seed=100 + i, base=140 + 40 * i,
                        amplitude=55 + 10 * i, trend=0.35)
    for j, (ts, val) in enumerate(zip(pd.date_range("2017-01-01", periods=N_MONTHS, freq="MS"), cases)):
        rows.append({
            "facility_id": fac,
            "is_simulated": True,
            "observed_month": ts,
            "reported_cases": float(val),
        })

malaria_df = pd.DataFrame(rows)
malaria_df.to_csv("synthetic_malaria_cases_SIMULATED.csv", index=False)
print(malaria_df.head(8).to_string(index=False))
print("rows:", len(malaria_df), "| all_simulated:", malaria_df["is_simulated"].all())"""))

cells.append(nbf.v4.new_markdown_cell("""## 3. Chronos-2 input format

`Chronos2Pipeline.predict_df` expects **long-format** data:

| column | role |
|---|---|
| `id` | unique time-series identifier (here: facility) |
| `timestamp` | regular monthly timestamps, no gaps |
| `target` | value to forecast (monthly reported cases) |
| any other column | treated as **past-only covariate** unless also present in `future_df` |

`future_df` (optional) supplies **known-future covariates**: same `id`/`timestamp` layout,
timestamps must exactly match the generated prediction horizon."""))

cells.append(nbf.v4.new_code_cell("""context_df = (
    malaria_df.rename(columns={"facility_id": "id", "observed_month": "timestamp"})
    [["id", "timestamp", "reported_cases"]]
    .rename(columns={"reported_cases": "target"})
    .sort_values(["id", "timestamp"])
    .reset_index(drop=True)
)

PREDICTION_LENGTH = 3  # forecast next 1-3 months
QUANTILES = [0.1, 0.5, 0.9]

t0 = time.time()
pred_df = pipeline.predict_df(
    context_df,
    prediction_length=PREDICTION_LENGTH,
    quantile_levels=QUANTILES,
    id_column="id",
    timestamp_column="timestamp",
    target="target",
)
infer_seconds = time.time() - t0
pred_df.to_csv("baseline_forecast_predictions.csv", index=False)

print(f"inference_seconds (3 series x {PREDICTION_LENGTH} steps): {infer_seconds:.1f}")
print(f"process_rss_GB_after_inference: {proc.memory_info().rss / 1e9:.2f}")
print(pred_df.to_string(index=False))"""))

cells.append(nbf.v4.new_markdown_cell("""## 4. Covariate experiment — climate variables (SIMULATED)

Chronos-2 natively supports covariates in two modes:

1. **Past-only covariates** — extra columns in `df` covering the historical window
   (e.g., observed rainfall, temperature, humidity). Always safe: only past values are used.
2. **Known-future covariates** — columns in `future_df` covering exactly the prediction
   horizon. These must be *genuinely known* future values (e.g., seasonal climate
   normals or a weather forecast). **We must never pass realized future observations**
   that would not have been available at forecast time.

Here both are tested with clearly-labelled synthetic climate data."""))

cells.append(nbf.v4.new_code_cell("""# --- Synthetic climate covariates (SIMULATED, aligned to malaria_df) ---
rngc = np.random.default_rng(7)
climate_rows = []
for fac_i, fac in enumerate(FACILITIES):
    t = np.arange(N_MONTHS)
    # wet season ~Oct-May: rainfall peaks around month index 1 (Feb)
    rainfall = 90 + 110 * np.maximum(np.cos(2 * np.pi * (t - 1) / 12), 0) \\
               + rngc.normal(0, 20, N_MONTHS)
    temp = 24 + 3 * np.sin(2 * np.pi * (t - 4) / 12) + rngc.normal(0, 0.8, N_MONTHS)
    humid = np.clip(70 + 0.35 * rainfall + rngc.normal(0, 4, N_MONTHS), 20, 100)
    for j in range(N_MONTHS):
        climate_rows.append({
            "id": fac,
            "timestamp": pd.Timestamp("2017-01-01") + pd.DateOffset(months=j),
            "rainfall_mm": float(np.clip(rainfall[j], 0, None)),
            "temperature_c": float(temp[j]),
            "humidity_pct": float(humid[j]),
            "is_simulated": True,
        })
climate_df = pd.DataFrame(climate_rows)

# past-only covariates: merge climate history into context_df
context_cov_df = context_df.merge(
    climate_df.drop(columns=["is_simulated"]), on=["id", "timestamp"], how="left"
)
assert context_cov_df[["rainfall_mm", "temperature_c", "humidity_pct"]].notna().all().all()

# known-future covariates: SIMULATED 3-month-ahead "climate forecast" = seasonal normals + noise
future_rows = []
last_ts = context_df["timestamp"].max()
for fac in FACILITIES:
    for k in range(1, PREDICTION_LENGTH + 1):
        m = (last_ts.month - 1 + k) % 12  # 0=Jan
        future_rows.append({
            "id": fac,
            "timestamp": last_ts + pd.DateOffset(months=k),
            "rainfall_mm": float(np.clip(80 + 100 * max(np.cos(2 * np.pi * (m - 1) / 12), 0), 0, None)),
            "temperature_c": float(24 + 3 * np.sin(2 * np.pi * (m - 4) / 12)),
            "humidity_pct": float(np.clip(72 + 0.3 * (80 + 100 * max(np.cos(2 * np.pi * (m - 1) / 12), 0)), 20, 100)),
        })
future_cov_df = pd.DataFrame(future_rows)
future_cov_df["is_simulated_future_covariate"] = True

pred_cov_df = pipeline.predict_df(
    context_cov_df,
    future_df=future_cov_df.drop(columns=["is_simulated_future_covariate"]),
    prediction_length=PREDICTION_LENGTH,
    quantile_levels=QUANTILES,
    id_column="id",
    timestamp_column="timestamp",
    target="target",
)
pred_cov_df.to_csv("covariate_forecast_predictions_SIMULATED.csv", index=False)
print(pred_cov_df.to_string(index=False))"""))

cells.append(nbf.v4.new_code_cell("""# Compare baseline vs covariate-informed point forecasts
cmp = pred_df.merge(
    pred_cov_df,
    on=["id", "timestamp"],
    suffixes=("_baseline", "_covariates"),
)
cmp["delta_cases"] = (cmp["predictions_covariates"] - cmp["predictions_baseline"]).round(2)
print(cmp[["id", "timestamp", "predictions_baseline", "predictions_covariates", "delta_cases"]].to_string(index=False))"""))

cells.append(nbf.v4.new_code_cell("""# --- Plot: history + baseline forecast with 80% interval ---
fig, axes = plt.subplots(len(FACILITIES), 1, figsize=(11, 3.2 * len(FACILITIES)), sharex=False)
if len(FACILITIES) == 1:
    axes = [axes]
for ax, fac in zip(axes, FACILITIES):
    hist = malaria_df[malaria_df["facility_id"] == fac]
    fc = pred_df[pred_df["id"] == fac].sort_values("timestamp")
    ax.plot(hist["observed_month"], hist["reported_cases"], "o-", ms=3, label="history (SIMULATED)")
    ax.plot(fc["timestamp"], fc["predictions"], "s--", color="tab:red", label="Chronos-2 forecast")
    ax.fill_between(fc["timestamp"], fc["0.1"], fc["0.9"], color="tab:red", alpha=0.2, label="q10-q90 interval")
    ax.set_title(f"{fac} — monthly reported cases (SIMULATED)")
    ax.set_ylabel("cases / month")
    ax.legend(fontsize=8)
    ax.grid(alpha=0.3)
fig.tight_layout()
fig.savefig("chronos2_forecast_SIMULATED.png", dpi=130)
plt.show()
print("saved chronos2_forecast_SIMULATED.png")"""))

cells.append(nbf.v4.new_markdown_cell("""## 5. How this feeds medicine-demand calculation (future integration)

Planned downstream flow (NOT implemented in this stage):

```
DiseaseObservation (historical monthly cases per facility)
        │
        ▼
Chronos-2 forecast  ──►  predicted cases/month per facility (h=1..3, with q10/q50/q90)
        │
        ▼
case-to-medicine mapping  ──►  estimated units demanded per medicine
        (e.g., cases x treatment regimen x units/course, from Medicine catalog)
        │
        ▼
stock comparison vs InventoryBatch.quantity_remaining + safety_stock
        │
        ▼
reorder / redistribution recommendations  ──►  Delivery planning
```

Key design points for integration:
- Forecast output is probabilistic — use q50 for planning and q10/q90 for risk buffers.
- Medicine demand must be computed per `FacilityMedicine` (the Phase 3 link entity),
  joined on `facility_id`, using each medicine's category/regimen mapping.
- `is_simulated=True` must propagate: simulated forecasts must never trigger real
  delivery recommendations.
- Climate covariates (rainfall/temp/humidity) improve malaria forecasts; until a real
  climate *forecast* source exists, only **past-only covariates** may be used in
  backtesting — realized future climate must not leak into "predictions"."""))

cells.append(nbf.v4.new_markdown_cell("""## 6. Covariate support findings (verified against chronos-forecasting 3.0.0 source)

From `chronos.Chronos2Pipeline.predict_df` / `predict` docstrings and `preprocess.py`:

| Covariate type | Supported? | How supplied | Constraint |
|---|---|---|---|
| Past-only real covariates | ✅ | extra columns in `df` | length = history length |
| Known-future real covariates | ✅ | `future_df` columns | length = prediction_length; timestamps must match forecast horizon exactly |
| Categorical covariates | ✅ | `predict()` dict API (`past_covariates`/`future_covariates` as numpy arrays) | str dtype only via numpy, not torch |
| Multivariate targets | ✅ | multiple `target` columns or 2-D inputs | shared-information forecasting |
| Cross-learning across series | ✅ | `cross_learning=True` | batch ~100 recommended; results batch-size dependent |

**Critical rule for ClimaMed AI:** `future_df` values are treated as *known*. Only supply
columns there that would genuinely be known at forecast time (weather forecasts,
seasonal normals). Historical climate observations belong in `df` as past-only covariates.
For the malaria use-case, rainfall is the primary candidate covariate (lagged effects are
handled natively by Chronos-2, unlike external-regressor approaches)."""))

nb["cells"] = cells
nb["metadata"]["kernelspec"] = {"display_name": "Python 3", "language": "python", "name": "python3"}
nb["metadata"]["language_info"] = {"name": "python", "version": "3.13.14"}

with open("chronos2_malaria_experiment.ipynb", "w", encoding="utf-8") as f:
    nbf.write(nb, f)
print("wrote chronos2_malaria_experiment.ipynb")
