"""
cpu_load.py - turn a logic-analyser capture into the CPU-load and sweep-time numbers.

You need TWO signals on spare GPIO pins of the board:
  * SWEEP pin: high for the whole sweep (set before the first point, cleared after the last)
  * CPU pin:   high while the CPU is awake, low while it sleeps (set on wake-up, cleared before sleeping)
Export the capture as CSV: first column = time in seconds, then one column per channel (0 or 1).
Both numbers are only valid if you state which low-power mode the CPU used.

  python scripts\\cpu_load.py --file data\\capture.csv --sweep-col 1 --cpu-col 2
  python scripts\\cpu_load.py --selftest
Columns are counted from 0; column 0 is the time.
"""
import argparse
import numpy as np


def high_intervals(t, v):
    """(start, end) pairs where the signal is high. Samples are (time, level); level holds until the next sample."""
    t, v = np.asarray(t, float), (np.asarray(v) > 0).astype(int)
    out, start = [], None
    for k in range(len(t)):
        if v[k] and start is None: start = t[k]
        if not v[k] and start is not None: out.append((start, t[k])); start = None
    if start is not None: out.append((start, t[-1]))
    return out


def overlap(a, b):
    return max(0.0, min(a[1], b[1]) - max(a[0], b[0]))


def analyse(t, sweep, cpu):
    windows = high_intervals(t, sweep)
    cpu_iv = high_intervals(t, cpu)
    times, loads = [], []
    for w in windows:
        dur = w[1] - w[0]
        if dur <= 0: continue
        busy = sum(overlap(w, c) for c in cpu_iv)
        times.append(dur * 1000.0); loads.append(100.0 * busy / dur)
    return np.array(times), np.array(loads)


def report(times, loads):
    if len(times) == 0:
        print("no sweep windows found: check the column numbers and that the SWEEP pin toggles"); return
    print(f"sweeps measured: {len(times)}")
    print(f"sweep time: {times.mean():.2f} ms +/- {times.std(ddof=1) if len(times) > 1 else 0:.2f} (min {times.min():.2f}, max {times.max():.2f})")
    print(f"CPU load during sweep: {loads.mean():.2f}% +/- {loads.std(ddof=1) if len(loads) > 1 else 0:.2f} (max {loads.max():.2f}%)")
    print("Report both with the number of sweeps, the low-power mode used, and the logic analyser model and sample rate.")


def selftest():
    rng = np.random.default_rng(1)
    t, sw, cpu, now = [0.0], [0], [0], 0.0
    for _ in range(20):
        now += 0.050                                    # idle gap
        dur = 0.0502 + rng.normal(0, 0.0002)
        for tt, s, c in [(now, 1, 1), (now + 0.0015, 1, 0), (now + dur - 0.001, 1, 1), (now + dur, 0, 0)]:
            t.append(tt); sw.append(s); cpu.append(c)
        now += dur
    times, loads = analyse(t, sw, cpu)
    assert len(times) == 20 and 49.5 < times.mean() < 51.0, times.mean()
    assert 4.5 < loads.mean() < 5.5, loads.mean()                  # (1.5 ms + 1.0 ms) / 50.2 ms = 4.98 %
    print("cpu_load selftest OK (expected about 5.0% load and 50.2 ms):"); report(times, loads)


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--file"); ap.add_argument("--sweep-col", type=int, default=1)
    ap.add_argument("--cpu-col", type=int, default=2); ap.add_argument("--selftest", action="store_true")
    a = ap.parse_args()
    if a.selftest:
        selftest()
    elif a.file:
        import pandas as pd
        df = pd.read_csv(a.file)
        t = df.iloc[:, 0].to_numpy(); report(*analyse(t, df.iloc[:, a.sweep_col].to_numpy(), df.iloc[:, a.cpu_col].to_numpy()))
    else:
        ap.print_help()
