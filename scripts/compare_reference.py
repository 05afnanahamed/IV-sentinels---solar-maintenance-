"""
compare_reference.py - compare one sweep from the board with the hand-measured reference curve (rheostat + two
multimeters). This produces the "Voc, Isc, Pmax within 3%" evidence.

Reference CSV (from the hardware owner): columns  V_V, I_A  (one row per rheostat step, open circuit first or last).
Board sweep: a row of a CSV written by serial_logger.py, converted with scripts\\calibration.json.

  python scripts\\compare_reference.py --ref data\\ref_curve.csv --sweep data\\raw\\sweeps_....csv --row -1
  python scripts\\compare_reference.py --selftest

HONEST USE: the reference is itself limited by the multimeters (state their accuracy) and by sunlight drifting between
the two measurements. Compare sweeps taken minutes apart in steady light, report several, and report mean +/- spread.
"""
import argparse, json
from pathlib import Path
import numpy as np
from features import extract

ROOT = Path(__file__).resolve().parent.parent


def ref_quantities(V, I):
    V, I = np.asarray(V, float), np.asarray(I, float)
    P = V * I
    return dict(Voc=float(V.max()), Isc=float(I.max()), Pmax=float(P.max()))


def compare(ref_V, ref_I, vcode, icode, cal):
    f = extract(vcode, icode, ref_current_A=1.0, temp_C=0.0, cal=cal)
    r = ref_quantities(ref_V, ref_I)
    out = {}
    for k in ("Voc", "Isc", "Pmax"):
        out[k] = (r[k], f[k], 100.0 * (f[k] - r[k]) / r[k])
    return out


def show(res, plot_path=None, ref=None, board=None):
    print(f"{'quantity':8s} {'reference':>12s} {'board':>12s} {'error %':>9s}")
    for k, (r, b, e) in res.items():
        print(f"{k:8s} {r:12.4f} {b:12.4f} {e:+9.2f}")
    print("Limits: reference accuracy = the multimeters' own; sunlight drift between the two measurements; V and I are not sampled at the same instant.")
    if plot_path and ref is not None:
        import matplotlib; matplotlib.use("Agg"); import matplotlib.pyplot as plt
        fig, ax = plt.subplots(figsize=(6.5, 4))
        ax.plot(ref[0], ref[1], "o-", label="reference (multimeters)"); ax.plot(board[0], board[1], "-", label="board sweep")
        ax.set_xlabel("Voltage (V)"); ax.set_ylabel("Current (A)"); ax.grid(True); ax.legend(); fig.tight_layout()
        Path(plot_path).parent.mkdir(exist_ok=True); fig.savefig(plot_path, dpi=150); print("saved", plot_path)


def selftest():
    from iv_models import make_sweep, string_curve, IPH_REF
    rng = np.random.default_rng(2)
    s = make_sweep("healthy", rng, G=0.9, T_C=30.0)
    V, I = string_curve(IPH_REF * 0.9 * (1 + 0.0005 * 5), IPH_REF * 0.9 * (1 + 0.0005 * 5), 30.0)
    idx = np.unique(np.linspace(0, len(V) - 1, 30).astype(int))     # 30 "rheostat steps"
    cal = json.load(open(Path(__file__).resolve().parent / "calibration.json"))
    res = compare(V[idx], I[idx], s["vcode"], s["icode"], cal)
    for k, (_, _, e) in res.items():
        assert abs(e) < 3.0, (k, e)
    print("compare_reference selftest OK (simulated board vs simulated reference):"); show(res)


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--ref"); ap.add_argument("--sweep"); ap.add_argument("--row", type=int, default=-1)
    ap.add_argument("--selftest", action="store_true")
    a = ap.parse_args()
    if a.selftest:
        selftest()
    elif a.ref and a.sweep:
        import pandas as pd
        cal = json.load(open(Path(__file__).resolve().parent / "calibration.json"))
        rf = pd.read_csv(a.ref); sw = pd.read_csv(a.sweep).iloc[a.row]; n = int(sw["n"])
        vc = sw[[f"v{k}" for k in range(n)]].astype(int).to_numpy(); ic = sw[[f"i{k}" for k in range(n)]].astype(int).to_numpy()
        res = compare(rf["V_V"], rf["I_A"], vc, ic, cal)
        from features import codes_to_physical
        bv, bi = codes_to_physical(vc, ic, cal=cal)
        show(res, ROOT / "plots" / "compare_reference.png", (rf["V_V"], rf["I_A"]), (bv, bi))
    else:
        ap.print_help()
