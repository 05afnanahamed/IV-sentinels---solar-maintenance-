"""
gate_table.py - build the 256-entry gate-code table so sweep points are spaced EVENLY ALONG THE CURVE.

WHY: the MOSFET turns on over a narrow gate-voltage window and its current is strongly nonlinear in the
gate voltage. Evenly spaced gate codes therefore bunch points on the flat plateau and skip the steep
knee. This tool measures where each code lands on the curve and re-spaces the codes.

WORKFLOW ON THE REAL BENCH (the same for the simulation below):
  1. Find the gate window by hand: lowest code where current starts (CODE_LO) and the code where the
     current stops rising (CODE_HI). Use the polled/slow sweep or the DAC with a multimeter.
  2. Take one sweep with a straight ramp CODE_LO..CODE_HI (the default table). Log it with serial_logger.
  3. python scripts\\gate_table.py --sweep <that csv> --ramp-lo CODE_LO --ramp-hi CODE_HI
  4. Paste the printed G,... line into the serial terminal. The board stores it in flash.
  5. Repeat steps 2-4 once or twice: each pass improves the spacing. Stop when the spread is small.

  python scripts\\gate_table.py --demo      runs the whole thing on a SIMULATED MOSFET + panel (no hardware)
"""
import argparse
import numpy as np
from iv_models import (string_curve, to_adc_codes, IPH_REF, DIV_RATIO, SHUNT_OHM, AMP_GAIN, VREF, ADC_MAX, N_POINTS)

LSB = VREF / (ADC_MAX + 1)


def curve_position(vcode, icode):
    """Distance travelled along the curve (V and I normalised to their ends), starting at 0."""
    V = np.asarray(vcode) * LSB / DIV_RATIO
    I = np.asarray(icode) * LSB / (AMP_GAIN * SHUNT_OHM)
    voc, isc = V.max(), I.max()
    step = np.hypot(np.diff(V / voc), np.diff(I / isc))
    return np.concatenate([[0.0], np.cumsum(step)])


def spacing_report(s, icode=None, codes=None):
    """Biggest step divided by the typical step, over the part where the curve moves."""
    if icode is not None:
        w = trim_window(codes, icode); s = s[w]
    d = np.diff(s)
    return d.max() / np.median(d), d.max(), d.min()


def trim_window(codes, icode, margin=15):
    """Keep only the part of the sweep where the curve actually moves.
    Below the MOSFET threshold the string just sits at open circuit, and at the top of the gate range it sits at
    short circuit; points there are wasted. margin = ADC codes of current that count as "started"/"finished"."""
    ic = np.asarray(icode, float)
    start = int(np.argmax(ic > ic[:5].mean() + margin)) - 1
    end = int(np.argmax(ic >= ic.max() - margin))
    start = max(start, 0)
    return slice(start, max(end, start + 2) + 1)


def next_table(codes_used, s, icode, n=N_POINTS):
    """codes_used[k] is the gate code that produced curve position s[k]. Return a re-spaced table
    that uses only the gate window where the curve really moves."""
    w = trim_window(codes_used, icode)
    s = np.maximum.accumulate(s[w]); s = s - s[0]
    codes = np.asarray(codes_used, float)[w]
    s, idx = np.unique(s, return_index=True)
    codes = codes[idx]
    targets = np.linspace(0, s[-1], n)
    table = np.round(np.interp(targets, s, codes)).astype(int)
    return np.maximum.accumulate(np.clip(table, 0, 4095))


def g_command(table):
    return "G," + ",".join(str(int(c)) for c in table) + f"*{int(sum(table)) % 65536}"


# ---------------- simulation of the real thing ----------------
def simulate_sweep(codes, rng, vth=1.8, k=1.5, rs=SHUNT_OHM, G=1.0, T_C=25.0):
    """What the real tracer measures for these gate codes (ILLUSTRATIVE MOSFET: square law, Vth, K)."""
    Vs, Is = string_curve(IPH_REF * G, IPH_REF * G, T_C)          # panel string curve (I ascending)
    v_of_i = lambda i: np.interp(i, Is, Vs)
    vcodes, icodes = [], []
    for c in codes:
        vg = c * VREF / (ADC_MAX + 1)

        def f(i):                                                 # Q1 current minus panel current
            vgs, vds = vg - i * rs, v_of_i(i) - i * rs
            vov = vgs - vth
            if vov <= 0 or vds <= 0: return -i
            idm = k * vov * vov if vds >= vov else k * (2 * vov * vds - vds * vds)
            return idm - i
        lo, hi = 0.0, Is.max()
        for _ in range(60):
            mid = (lo + hi) / 2
            if f(mid) > 0: lo = mid
            else: hi = mid
        i = (lo + hi) / 2
        vcodes.append(v_of_i(i)); icodes.append(i)
    vc, ic = to_adc_codes(np.array(vcodes), np.array(icodes), rng)
    return vc, ic


def demo():
    rng = np.random.default_rng(3)
    lo, hi = 1500, 3500                                           # a deliberately wide first guess
    codes = np.round(np.linspace(lo, hi, N_POINTS)).astype(int)
    print("SIMULATED MOSFET and panel. Shows the method, not your hardware.\n")
    for p in range(1, 5):
        vc, ic = simulate_sweep(codes, rng)
        s = curve_position(vc, ic)
        ratio, dmax, dmin = spacing_report(s, ic, codes)
        print(f"pass {p}: biggest step / typical step = {ratio:5.1f}   (1.0 would be perfectly even); "
              f"codes {codes[0]}..{codes[-1]}")
        codes = next_table(codes, s, ic)
    print("\nFirst 8 codes of the final table:", codes[:8].tolist())
    print("Paste this line into the serial terminal (it is what the board stores):")
    print(g_command(codes)[:100] + " ...")


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--demo", action="store_true")
    ap.add_argument("--sweep", help="CSV written by serial_logger.py (one sweep per row)")
    ap.add_argument("--row", type=int, default=-1, help="which sweep row to use (default: the last)")
    ap.add_argument("--ramp-lo", type=int); ap.add_argument("--ramp-hi", type=int)
    ap.add_argument("--table-csv", help="gate table used for that sweep (one code per line); default = straight ramp")
    a = ap.parse_args()
    if a.demo:
        demo()
    elif a.sweep:
        import pandas as pd
        df = pd.read_csv(a.sweep)
        r = df.iloc[a.row]
        n = int(r["n"])
        vc = r[[f"v{k}" for k in range(n)]].astype(int).to_numpy()
        ic = r[[f"i{k}" for k in range(n)]].astype(int).to_numpy()
        if a.table_csv:
            used = np.loadtxt(a.table_csv, dtype=int)
        else:
            used = np.round(np.linspace(a.ramp_lo, a.ramp_hi, n)).astype(int)
        s = curve_position(vc, ic)
        ratio, dmax, dmin = spacing_report(s, ic, used)
        print(f"this sweep: biggest step / typical step = {ratio:.1f} (1.0 = perfectly even)")
        t = next_table(used, s, ic)
        np.savetxt("data/gate_table_next.csv", t, fmt="%d")
        print("saved data/gate_table_next.csv. Paste this into the serial terminal:\n" + g_command(t))
    else:
        ap.print_help()
