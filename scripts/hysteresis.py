"""
hysteresis.py - forward vs backward sweep: is the sweep too fast?

If the panel (and the circuit) cannot settle between points, the curve measured while the gate rises differs from the curve
measured while it falls. The board command `S` takes a forward sweep and `B` a backward one (both stored with index 0 = open
circuit). Log one of each, then:

  python scripts\\hysteresis.py --fwd data\\raw\\sweeps_...fwd.csv --bwd data\\raw\\sweeps_...bwd.csv
  python scripts\\hysteresis.py --selftest

Result: the largest current difference at the same voltage (percent of Isc) and the Pmax difference. Pick the shortest sweep
time where these are small (state your threshold, for example 1%) and report that time as the achieved sweep time.
"""
import argparse, json
from pathlib import Path
import numpy as np
from features import codes_to_physical

ROOT = Path(__file__).resolve().parent.parent


def hysteresis(vf, if_, vb, ib):
    """Inputs are physical V (volts) and I (amps) arrays, forward and backward sweep."""
    ordf, ordb = np.argsort(vf), np.argsort(vb)
    vf, if_, vb, ib = vf[ordf], if_[ordf], vb[ordb], ib[ordb]
    lo, hi = max(vf.min(), vb.min()), min(vf.max(), vb.max())
    grid = np.linspace(lo, hi, 400)
    di = np.interp(grid, vb, ib) - np.interp(grid, vf, if_)
    isc = max(if_.max(), ib.max())
    pf, pb = (vf * if_).max(), (vb * ib).max()
    return dict(max_di_pct=100 * np.abs(di).max() / isc, mean_di_pct=100 * np.abs(di).mean() / isc,
                dpmax_pct=100 * (pb - pf) / pf)


def selftest():
    from iv_models import make_sweep
    rng = np.random.default_rng(4)
    s = make_sweep("healthy", rng, G=1.0, T_C=25.0)
    V, I = s["V"], s["I"]
    same = hysteresis(V, I, V, I)
    assert same["max_di_pct"] < 1e-6, same
    lag = np.empty_like(I); lag[0] = I[0]
    for k in range(1, len(I)): lag[k] = lag[k - 1] + (I[k] - lag[k - 1]) / 4.0     # first-order lag along the sweep
    slow = hysteresis(V, I, V, lag)
    assert slow["max_di_pct"] > 1.0, slow
    print("hysteresis selftest OK: identical curves ->", round(same["max_di_pct"], 6), "% ; lagging curve ->", round(slow["max_di_pct"], 1), "%")


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--fwd"); ap.add_argument("--bwd"); ap.add_argument("--row", type=int, default=-1)
    ap.add_argument("--selftest", action="store_true")
    a = ap.parse_args()
    if a.selftest:
        selftest()
    elif a.fwd and a.bwd:
        import pandas as pd
        cal = json.load(open(Path(__file__).resolve().parent / "calibration.json"))
        def load(p):
            r = pd.read_csv(p).iloc[a.row]; n = int(r["n"])
            return codes_to_physical(r[[f"v{k}" for k in range(n)]].astype(int).to_numpy(), r[[f"i{k}" for k in range(n)]].astype(int).to_numpy(), cal=cal)
        (vf, if_), (vb, ib) = load(a.fwd), load(a.bwd)
        h = hysteresis(vf, if_, vb, ib)
        print(f"max current difference {h['max_di_pct']:.2f}% of Isc, mean {h['mean_di_pct']:.2f}%, Pmax difference {h['dpmax_pct']:+.2f}%")
        print("Repeat at several sweep times. Report the shortest time where the difference is below your stated threshold.")
    else:
        ap.print_help()
