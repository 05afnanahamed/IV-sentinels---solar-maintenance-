"""
results_table.py - the "target / measured / pass-fail" table for the report, built ONLY from numbers you typed in.

  1. python scripts\\results_table.py --init        creates results\\results.json with every value empty (null)
  2. fill in a number ONLY after you measured it; write the method, instrument, number of trials and where the raw data is
  3. python scripts\\results_table.py                prints a Markdown table to paste into the report

A null value prints NOT MEASURED. The script never invents or estimates anything.
"""
import argparse, json
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
PATH = ROOT / "results" / "results.json"
TARGETS = [  # key, label, comparison, target, unit
    ("sweep_time_ms", "256-point sweep time", "<=", 50, "ms"),
    ("cpu_load_pct", "CPU active during sweep", "<", 5, "%"),
    ("voc_err_pct", "Voc error vs multimeter", "<=", 3, "%"),
    ("isc_err_pct", "Isc error vs multimeter", "<=", 3, "%"),
    ("pmax_err_pct", "Pmax error vs multimeter", "<=", 3, "%"),
    ("accuracy_pct", "4-class accuracy (leave-one-setup-out)", ">=", 90, "%"),
    ("analytics_ram_bytes", "Analytics RAM (linker map)", "<=", 8192, "bytes"),
    ("tx_reduction_x", "Transmissions vs 120/h", ">=", 10, "x"),
]
OPS = {"<=": lambda m, t: m <= t, "<": lambda m, t: m < t, ">=": lambda m, t: m >= t}


def template():
    return {k: {"value": None, "n": None, "method": "", "instrument": "", "raw_data": ""} for k, *_ in TARGETS}


def status(m, op, t, key=""):
    if m is None:
        return "NOT MEASURED"
    if key.endswith("_err_pct"):                 # errors are signed; the limit applies to the size of the error
        m = abs(m)
    return "PASS" if OPS[op](m, t) else "FAIL"


def table(data):
    lines = ["| Metric | Target | Measured | n | Method / instrument | Raw data | Status |", "|---|---|---|---|---|---|---|"]
    for key, label, op, t, unit in TARGETS:
        d = data.get(key, {})
        m = d.get("value")
        lines.append(f"| {label} | {op} {t} {unit} | {'-' if m is None else f'{m} {unit}'} | {d.get('n') or '-'} | "
                     f"{(d.get('method') or '')} {(d.get('instrument') or '')} | {d.get('raw_data') or '-'} | {status(m, op, t, key)} |")
    return "\n".join(lines)


if __name__ == "__main__":
    ap = argparse.ArgumentParser(); ap.add_argument("--init", action="store_true"); ap.add_argument("--selftest", action="store_true")
    a = ap.parse_args()
    if a.selftest:
        d = template()
        assert "NOT MEASURED" in table(d) and "PASS" not in table(d)
        d["sweep_time_ms"]["value"] = 49.0; d["cpu_load_pct"]["value"] = 6.0; d["voc_err_pct"]["value"] = -2.5
        t = table(d)
        assert "PASS" in t and "FAIL" in t and t.count("PASS") == 2
        print("results_table selftest OK: empty = NOT MEASURED, 49 ms = PASS, 6% CPU = FAIL")
    elif a.init:
        PATH.parent.mkdir(exist_ok=True)
        if PATH.exists(): raise SystemExit(f"{PATH} already exists: not overwriting")
        PATH.write_text(json.dumps(template(), indent=2)); print("created", PATH)
    else:
        if not PATH.exists(): raise SystemExit("run with --init first")
        print(table(json.loads(PATH.read_text())))
