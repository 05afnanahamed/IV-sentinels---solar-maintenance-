"""sim_dataset.py - build SIMULATED labelled data with a commissioning baseline (code tests only)."""
import numpy as np
import pandas as pd
from iv_models import make_sweep, CLASSES
from features import extract, make_baseline


def commissioning_baseline(rng, n=5):
    """What the installer does once: record a few sweeps on the clean, healthy string."""
    fs = []
    for _ in range(n):
        s = make_sweep("healthy", rng, G=rng.uniform(0.6, 1.0))
        fs.append(extract(s["vcode"], s["icode"], s["ref_current_A"], s["temp_C"]))
    return make_baseline(fs)


def build_dataset(seed, n_per_class):
    rng = np.random.default_rng(seed)
    baseline = commissioning_baseline(rng)
    rows, sweeps = [], []
    for c in CLASSES:
        for _ in range(n_per_class):
            s = make_sweep(c, rng)
            f = extract(s["vcode"], s["icode"], s["ref_current_A"], s["temp_C"], baseline=baseline)
            f["label"] = c
            f["severity"] = s["severity"]
            rows.append(f); sweeps.append(s)
    return pd.DataFrame(rows), sweeps, baseline
