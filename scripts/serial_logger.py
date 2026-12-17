"""
serial_logger.py - record every sweep the board prints, with metadata, into CSV files (raw data = evidence).

LINE PROTOCOL (board -> PC, plain text, one line per message, integers only):
  SW,<id>,<ref_code>,<ntc_code>,<n>,<v0>,...,<v(n-1)>,<i0>,...,<i(n-1)>*<checksum>
  FT,<id>,<label>,<Voc_mV>,<Isc_uA>,<Pmax_uW>,<FF_x1000>,<knees>,<isc_ratio_x1000>
checksum = (sum of every integer between "SW," and "*") mod 65536, written in decimal.
Order of points: index 0 = open-circuit end, last index = short-circuit end.

USAGE
  Live:    python scripts\\serial_logger.py --port COM3 --baud 115200 --label soiling --light sun_clear --setup 4
  Replay:  python scripts\\serial_logger.py --file data\\example_board_output.txt --label healthy --light lamp --setup 1
Metadata (label/light/setup/notes) is written next to every sweep. Change it between runs, not inside one.
"""
import argparse, csv, sys, time
from pathlib import Path
import urllib.request, json

ROOT = Path(__file__).resolve().parent.parent
RAW_DIR = ROOT / "data" / "raw"


def parse_sw(line):
    """Return (id, ref_code, ntc_code, v list, i list) or raise ValueError."""
    if not line.startswith("SW,") or "*" not in line:
        raise ValueError("not a SW line")
    body, chk = line[3:].rsplit("*", 1)
    nums = [int(x) for x in body.split(",")]
    if sum(nums) % 65536 != int(chk):
        raise ValueError("checksum mismatch")
    sid, ref, ntc, n = nums[:4]
    vals = nums[4:]
    if len(vals) != 2 * n:
        raise ValueError(f"expected {2*n} values, got {len(vals)}")
    return sid, ref, ntc, vals[:n], vals[n:]


def main():
    ap = argparse.ArgumentParser()
    src = ap.add_mutually_exclusive_group(required=True)
    src.add_argument("--port"); src.add_argument("--file")
    ap.add_argument("--baud", type=int, default=115200)
    ap.add_argument("--label", required=True, choices=["healthy", "soiling", "shading", "series_r", "unknown"])
    ap.add_argument("--light", required=True, help="e.g. sun_clear, sun_cloudy, lamp_20W (state it exactly)")
    ap.add_argument("--setup", required=True, help="set-up id: change it whenever the panels are re-placed")
    ap.add_argument("--notes", default="")
    ap.add_argument("--dashboard-url", default=None,
                     help="e.g. http://localhost:5000 - if given, each sweep's FEATURES are also pushed "
                          "to the dashboard so it shows up live (the dashboard also works without this)")
    a = ap.parse_args()

    RAW_DIR.mkdir(parents=True, exist_ok=True)
    stamp = time.strftime("%Y%m%d_%H%M%S")
    raw_path = RAW_DIR / f"sweeps_{stamp}_{a.label}_s{a.setup}.csv"
    ft_path = RAW_DIR / f"features_{stamp}_{a.label}_s{a.setup}.csv"

    if a.file:
        stream = open(a.file, "r", errors="replace")
    else:
        import serial                                   # pyserial
        stream = serial.Serial(a.port, a.baud, timeout=2)

    good = bad = 0
    with open(raw_path, "w", newline="") as rf, open(ft_path, "w", newline="") as ff:
        rw, fw = csv.writer(rf), csv.writer(ff)
        rw.writerow(["wall_time", "label", "light", "setup", "notes", "sweep_id", "ref_code", "ntc_code",
                     "n"] + [f"v{k}" for k in range(256)] + [f"i{k}" for k in range(256)])
        fw.writerow(["wall_time", "label_true", "light", "setup", "sweep_id", "label_board", "Voc_mV", "Isc_uA",
                     "Pmax_uW", "FF_x1000", "knees", "isc_ratio_x1000"])
        try:
            while True:
                raw = stream.readline()
                if not raw:
                    if a.file: break
                    continue
                line = raw.decode(errors="replace").strip() if isinstance(raw, bytes) else raw.strip()
                if line.startswith("SW,"):
                    try:
                        sid, ref, ntc, v, i = parse_sw(line)
                    except ValueError as e:
                        bad += 1; print("rejected sweep line:", e); continue
                    rw.writerow([time.strftime("%H:%M:%S"), a.label, a.light, a.setup, a.notes, sid, ref, ntc,
                                 len(v)] + v + [""] * (256 - len(v)) + i + [""] * (256 - len(i)))
                    rf.flush(); good += 1; print(f"sweep {sid}: saved ({good} good, {bad} rejected)")
                elif line.startswith("FT,"):
                    p = line.split(",")
                    fw.writerow([time.strftime("%H:%M:%S"), a.label, a.light, a.setup, p[1], p[2]] + p[3:]); ff.flush()
                    if a.dashboard_url:
                        push_to_dashboard(a.dashboard_url, a, p)
                elif line:
                    print("board:", line)              # boot messages, errors, debug prints
        except KeyboardInterrupt:
            pass
    print(f"Done. {good} sweeps saved to {raw_path}; {bad} rejected.")




def push_to_dashboard(url, a, ft_fields):
    """Best-effort: a dashboard that is not running must never stop the logger from saving data."""
    try:
        seq, label_board, voc_mv, isc_ua, pmax_uw, ff_x1000, knees, isc_x1000 = ft_fields[1:9]
        body = json.dumps({
            "label_true": a.label, "light": a.light, "setup": a.setup, "label_board": label_board,
            "Voc": int(voc_mv) / 1000.0, "Isc": int(isc_ua) / 1e6, "Pmax": int(pmax_uw) / 1e6,
            "FF": int(ff_x1000) / 1000.0, "knees": int(knees), "isc_ratio": int(isc_x1000) / 1000.0,
            "v": [], "i": [], "source": "real" if a.port else "sim",
        }).encode()
        req = urllib.request.Request(url.rstrip("/") + "/api/sweep", data=body, headers={"Content-Type": "application/json"})
        urllib.request.urlopen(req, timeout=3).read()
    except Exception as e:
        print("dashboard push failed (sweep was still saved to CSV):", e)


if __name__ == "__main__":
    main()
