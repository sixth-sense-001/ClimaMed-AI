# Chronos-2 Model Assessment — Stage 1

Assessment date: 2026-12-16. All claims below are backed by actual execution on this
machine (see "Execution evidence").

## 1. Model identity and provenance

| Item | Value |
|---|---|
| Model | `amazon/chronos-2` (Amazon Chronos-2) |
| Architecture | `Chronos2Model` — T5-style encoder, 12 layers, d_model=768, 12 heads |
| Parameters | ~120M (0.1B), fp32 |
| Weights size | 477,930,472 bytes (`model.safetensors`) |
| Context length | 8,192 time steps |
| Max prediction length | 1,024 |
| Native quantiles | 19 levels (0.01 … 0.99); we request 0.1/0.5/0.9 |
| Package | `chronos-forecasting==3.0.0` |
| `transformers` | 5.27.1 (config authored against 4.49.0 — works, see notes) |
| `torch` | 2.15.0 **CPU build** (`+cpu`, CUDA unavailable on this host) |

### Provenance / integrity

Hugging Face Hub (`huggingface.co`) returned **HTTP 429 Too Many Requests** for every
request during setup (API, resolve, and HEAD calls), including via `hf-mirror.com`.
The weights were therefore fetched from the **ModelScope mirror**
(`modelscope.cn/models/amazon/chronos-2`) and verified:

- `model.safetensors` SHA-256 = `ddcda3c7508bf2528087723e98a20707cc04b7f370ae275a9fd88078ddba4f42`
  — matches the SHA-256 published by the ModelScope repository metadata.
- `config.json` SHA-256 = `ef1143bfdc9c0376d9a056eefca46cb4b1ec3d0ffacd541ff56feb40fb708031`
  — matches the hash listed by independent HF mirrors.

Files: `models/chronos-2/{config.json, configuration.json, model.safetensors}`.
`configuration.json` is a ModelScope-side manifest (`{"framework":"pytorch", ...}`) and is
ignored by `transformers` when loading from a local directory.

## 2. Execution evidence (actually run on this machine)

Environment: Windows, Python 3.13.14, 8 CPU cores, ~3.9 GB total RAM, no GPU.

| Step | Result |
|---|---|
| `uv venv` + `uv pip install chronos-forecasting` | ✅ 48 packages, ~27 min (torch 121 MB download dominated) |
| `torch.cuda.is_available()` | `False` — CPU-only build; CPU inference is the target path |
| Model load `Chronos2Pipeline.from_pretrained("models/chronos-2", device_map="cpu")` | ✅ 1.7–7.0 s (warm OS cache), 170 tensors |
| Process RSS after load | ≈ **0.58 GB** (weights ~0.48 GB fp32 + runtime) |
| Inference, 3 series × 96 monthly steps → h=3 | ✅ **0.9 s** on CPU |
| Quantile output | ✅ `predictions` (median) + `0.1`, `0.5`, `0.9` columns |
| Covariate inference (`future_df`) | ✅ runs; predictions shifted vs baseline (see deltas) |
| Plot export | ✅ `chronos2_forecast_SIMULATED.png` |

Sample baseline output (FAC-A-SIM, SIMULATED data):

| timestamp | predictions (q50) | q10 | q90 |
|---|---|---|---|
| 2025-01 | 123.40 | 110.70 | 135.23 |
| 2025-02 | 143.13 | 130.61 | 154.77 |
| 2025-03 | 173.24 | 161.61 | 184.37 |

Covariate-informed run produced deltas of roughly −2.9 to +2.5 cases on synthetic data
(expected to be small — synthetic covariates are weakly coupled to the target by design).

## 3. Chronos-2 capabilities verified from installed source (`chronos/chronos2/pipeline.py` v3.0.0)

| Capability | Status | Mechanism |
|---|---|---|
| Univariate zero-shot forecasting | ✅ verified | `predict_df` / `predict` / `predict_quantiles` |
| Probabilistic quantile forecasts | ✅ verified | 19 native quantiles; `quantile_levels` arg |
| Multivariate (multiple targets) | ✅ supported | multiple `target` columns or 2-D inputs |
| Cross-learning across series | ✅ supported | `cross_learning=True`; recommended batch ≈100 |
| Past-only covariates | ✅ supported | extra `df` columns aligned to history |
| Known-future covariates | ✅ supported | `future_df`; timestamps must equal forecast horizon |
| Categorical covariates | ✅ supported | dict API in `predict()`; numpy str arrays |
| Context length | 8,192 | `context_length` arg can shorten |
| Max horizon | 1,024 | autoregressive unrolling for long horizons |

## 4. Covariate integration findings (climate → Chronos-2)

This is the key finding for ClimaMed AI:

- **`future_df` values are treated as KNOWN.** Chronos-2 was pretrained with covariates
  that are genuinely observable into the future (calendar effects, weather forecasts,
  promotions). Passing *realized* future climate observations as `future_df` would be
  **look-ahead leakage** and must never be done in backtesting or production.
- **Safe usage modes for rainfall / temperature / humidity:**
  1. **Past-only covariates** (always safe): include `rainfall_mm`, `temperature_c`,
     `humidity_pct` as extra columns in `df` covering the historical window. Chronos-2
     natively models lagged/temporal covariate effects — no manual lag engineering needed.
  2. **Known-future covariates** (only with a real forecast source): when a seasonal
     climate forecast or weather forecast exists for months t+1..t+h, supply it via
     `future_df` with timestamps exactly matching the prediction horizon.
  3. **Climatology fallback**: multi-year monthly normals can serve as a *simulated*
     known-future covariate for experiments (clearly labelled), but must not be
     represented as real forecasts.
- **Data format requirements**: long-format DataFrame; regular frequency (monthly `MS`
  worked); sorted by `(id, timestamp)`; no gaps; `future_df` needs exactly
  `prediction_length` rows per id with matching timestamps (enforced when
  `validate_inputs=True`).
- **Preprocessing**: none required for numeric covariates; Chronos-2 handles scaling
  internally (arcsinh transform per config). Categorical covariates require the dict
  API and numpy string arrays.
- **Per-variable caveat**: covariate support is all-or-nothing per column — any column
  in `df` not present in `future_df` is treated as past-only. Do not accidentally leave
  a "future climate" column in `df` expecting it to be ignored.

## 5. Suitability for ClimaMed AI

**Strengths**
- Zero-shot: no training required for Phase 3; directly consumes monthly
  `DiseaseObservation`-style histories.
- Native quantiles → uncertainty-aware inventory buffers (q10/q90) for
  `InventoryBatch.quantity_remaining` vs `safety_stock_quantity` decisions.
- Covariate support maps cleanly onto the planned rainfall/temperature/humidity inputs.
- Small enough (0.6 GB RSS) to run on CPU alongside the FastAPI backend on modest
  hardware; GPU optional.

**Limitations / risks**
- **Sparse count data**: malaria case counts are low-count, seasonal, and often
  zero-inflated. Chronos-2 was pretrained largely on continuous-valued series; accuracy
  on small integer counts should be validated against real data before trusting
  forecasts (this is a Stage-2+ task).
- **Monthly granularity**: context patch size 16 steps; 8 years of monthly history
  (96 points) worked fine, but very short facility histories (< ~24 months) may be weak.
- **transformers 5.x compatibility**: config declares `transformers_version 4.49.0`;
  loading worked under 5.27.1, but pin and re-verify if the package upgrades.
- **No fine-tuning done**: zero-shot only, per Stage-1 scope.
- HF Hub reachability is currently impaired from this network (429); the ModelScope
  mirror + SHA-256 verification is the working fallback.

## 6. Blockers encountered & resolutions

| Blocker | Resolution |
|---|---|
| `python` not on PATH | used `py` launcher / `uv` with explicit interpreter |
| HF Hub HTTP 429 (all endpoints) | downloaded identical weights via ModelScope; SHA-256 verified |
| No GPU / 3.9 GB RAM | CPU inference confirmed fast enough (0.9 s for 3×h3); RSS ~0.6 GB |
| `pandas 3.x` freq-string changes | `freq="MS"` used; inference validated end-to-end |

## 7. Recommended next steps (Stage 2, not implemented here)

1. Acquire/curate real monthly malaria case data per facility; repeat experiment with
   honest backtesting (expanding-window, no future leakage).
2. Evaluate covariate value: past-only climate covariates vs univariate baseline on
   real data; only add `future_df` once a climate forecast source exists.
3. Map forecast quantiles → medicine demand via `FacilityMedicine` regimens.
4. Decide serving strategy: batch notebook-style inference vs. `Chronos2Pipeline`
   embedded in a FastAPI worker (CPU is viable at pilot scale).
