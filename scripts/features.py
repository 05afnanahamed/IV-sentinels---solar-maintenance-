"""
features.py - turn one 256-point sweep (ADC codes) into the numbers the classifier uses.

Works on the SAME ADC codes the firmware will store, so the logic can later be ported to C.
Constants come from iv_models.py (starting design values) until the hardware gives measured ones.
"""
import numpy as np
from pathlib import Path
from iv_models import DIV_RATIO, SHUNT_OHM, AMP_GAIN, VREF, ADC_MAX

LSB = VREF / (ADC_MAX + 1)


def codes_to_physical(vcode, icode, i_offset_codes=0.0, cal=None):
    """ADC codes -> volts and amps (undo the divider, the amplifier and the shunt).
    cal = optional dict with MEASURED constants: lsb, div_ratio, shunt_ohm, amp_gain, i_offset_codes."""
    lsb, div, shunt, gain = LSB, DIV_RATIO, SHUNT_OHM, AMP_GAIN
    if cal:
        lsb, div, shunt, gain = cal["lsb"], cal["div_ratio"], cal["shunt_ohm"], cal["amp_gain"]
        i_offset_codes = cal.get("i_offset_codes", i_offset_codes)
    V = np.asarray(vcode) * lsb / div
    I = (np.asarray(icode) - i_offset_codes) * lsb / (gain * shunt)
    return V, I


def count_knees(vn, in_, hi=0.6, lo=0.4, min_run=8, merge_gap=10):
    """Count steep falls of the curve (1 = normal; 2 = a step, typical of partial shading).
    Walking from open circuit to short circuit, a 'steep' piece is one where current changes
    more than voltage does (in normalised units). Two thresholds (hysteresis) stop noise at the
    edge of a steep piece from splitting it, and pieces closer than merge_gap points are merged."""
    def smooth(x, w=9):                      # moving average that keeps both ends in place
        pad = np.pad(x, (w // 2, w // 2), mode="edge")
        return np.convolve(pad, np.ones(w) / w, mode="valid")
    vs, is_ = smooth(vn), smooth(in_)        # average out ADC noise BEFORE taking differences
    dv = -np.diff(vs)                        # voltage drops as we walk towards short circuit
    di = np.diff(is_)                        # current rises
    frac = di / (di + np.abs(dv) + 1e-12)
    runs, start, on = [], 0, False
    for k, f in enumerate(frac):
        if not on and f > hi:
            on, start = True, k
        elif on and f < lo:
            on = False
            runs.append([start, k - 1])
    if on:
        runs.append([start, len(frac) - 1])
    merged = []
    for r in runs:
        if merged and r[0] - merged[-1][1] <= merge_gap:
            merged[-1][1] = r[1]
        else:
            merged.append(r)
    return sum(1 for r in merged if r[1] - r[0] + 1 >= min_run)


def extract(vcode, icode, ref_current_A, temp_C, i_offset_codes=0.0, cal=None, baseline=None):
    V, I = codes_to_physical(vcode, icode, i_offset_codes, cal)
    Voc, Isc = V[:3].mean(), I[-3:].mean()          # ends of the sweep
    P = V * I
    k = int(np.argmax(P))
    Pmax, Vmp, Imp = P[k], V[k], I[k]
    vn, in_ = V / Voc, I / Isc
    hi = vn > 0.85                                   # near open circuit
    lo = vn < 0.30                                   # near short circuit
    slope_end = abs(np.polyfit(vn[hi], in_[hi], 1)[0]) if hi.sum() > 3 else np.nan
    slope_plateau = abs(np.polyfit(vn[lo], in_[lo], 1)[0]) if lo.sum() > 3 else np.nan
    f = dict(
        Voc=Voc, Isc=Isc, Pmax=Pmax, Vmp=Vmp, Imp=Imp,
        FF=Pmax / (Voc * Isc),                       # fill factor
        knee_pos=Vmp / Voc,
        slope_end=slope_end, slope_plateau=slope_plateau,
        n_knees=count_knees(vn, in_),
        isc_ratio=Isc / ref_current_A,               # sunlight-normalised Isc (clean reference cell)
        temp_C=temp_C,
    )
    if baseline:                                     # features RELATIVE to the commissioning baseline
        f.update(relative_features(f, baseline))
    return f


# The baseline is recorded once, on a clean healthy string, and stored in data flash.
BASELINE_KEYS = ["isc_ratio", "FF", "slope_end", "knee_pos"]
REL_FEATURES = ["isc_rel", "ff_rel", "n_knees", "slope_rel", "knee_rel"]   # what the tree uses


def make_baseline(feature_dicts):
    """Average of several healthy commissioning sweeps."""
    return {k: float(np.mean([f[k] for f in feature_dicts])) for k in BASELINE_KEYS}


def relative_features(f, b):
    return dict(isc_rel=f["isc_ratio"] / b["isc_ratio"], ff_rel=f["FF"] / b["FF"],
                slope_rel=f["slope_end"] / b["slope_end"], knee_rel=f["knee_pos"] / b["knee_pos"])


if __name__ == "__main__":
    import pandas as pd
    from iv_models import make_dataset
    rows = []
    for s in make_dataset(40, seed=0):
        f = extract(s["vcode"], s["icode"], s["ref_current_A"], s["temp_C"])
        f["label"] = s["label"]
        rows.append(f)
    df = pd.DataFrame(rows)
    pd.set_option("display.width", 160)
    cols = ["isc_ratio", "FF", "n_knees", "slope_end", "slope_plateau", "knee_pos"]
    print("SIMULATED data (code test, not a result). Mean per class:")
    print(df.groupby("label")[cols].mean().round(3))
    print("\nStd per class:")
    print(df.groupby("label")[cols].std().round(3))
    out = Path(__file__).resolve().parent.parent / "data" / "synthetic_features.csv"
    out.parent.mkdir(exist_ok=True)
    df.to_csv(out, index=False)
    print("\nSaved", out)
