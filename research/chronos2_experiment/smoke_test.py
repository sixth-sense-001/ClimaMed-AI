"""Chronos-2 smoke test: download, load, and run inference on synthetic data.

READ-ONLY w.r.t. the ClimaMed AI application: lives entirely inside
research/chronos2_experiment/ and only writes its own outputs.
"""

import time
import numpy as np
import pandas as pd
import psutil
import torch

print(f"python={torch.__version__} cuda={torch.cuda.is_available()}")
print(f"cpu_count={psutil.cpu_count()} ram_GB={psutil.virtual_memory().total/1e9:.1f}")

from chronos import Chronos2Pipeline

t0 = time.time()
MODEL_DIR = "models/chronos-2"  # local snapshot (HF Hub was rate-limiting; see README)
pipeline = Chronos2Pipeline.from_pretrained(MODEL_DIR, device_map="cpu")
print(f"load_seconds={time.time()-t0:.1f}")
print(f"ram_after_load_GB={psutil.virtual_memory().used/1e9:.2f}")

# Synthetic monthly malaria-like series (SIMULATED - not real data)
rng = np.random.default_rng(42)
n = 96  # 8 years monthly
t = np.arange(n)
seasonal = 120 + 60 * np.sin(2 * np.pi * t / 12)
trend = 0.15 * t
noise = rng.normal(0, 15, n)
y = np.maximum(seasonal + trend + noise, 5).round(1)

timestamps = pd.date_range("2017-01-01", periods=n, freq="MS")
context_df = pd.DataFrame({
    "id": "facility_A_simulated",
    "timestamp": timestamps,
    "target": y,
})

pred_df = pipeline.predict_df(
    context_df,
    prediction_length=3,
    quantile_levels=[0.1, 0.5, 0.9],
    id_column="id",
    timestamp_column="timestamp",
    target="target",
)
print(pred_df.to_string())
print(f"ram_after_infer_GB={psutil.virtual_memory().used/1e9:.2f}")

pred_df.to_csv("smoke_test_predictions.csv", index=False)
print("DONE")
