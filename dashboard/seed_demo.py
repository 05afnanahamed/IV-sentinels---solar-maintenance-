"""
seed_demo.py - fill the dashboard with SIMULATED example data so it has something to show before the real
board exists, or in a cold room with no sunlight.

  python dashboard\\seed_demo.py              writes straight into the database (no server needed)
  python dashboard\\seed_demo.py --live        also posts to a running dashboard's API (http://localhost:5000)
  python dashboard\\seed_demo.py --selftest    checks the generator with no files touched

Every row this script creates has source="sim": the dashboard marks these rows and they must never be
quoted as a measurement. Clear them with: python dashboard\\seed_demo.py --clear
"""
import argparse, json, sys, time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))
from iv_models import make_sweep, CLASSES          # noqa: E402
from features import extract                        # noqa: E402
from db import DB                                    # noqa: E402

DB_PATH = ROOT / "data" / "ivsentinel.db"


def build_rows(n_per_class=3, seed=0):
    import numpy as np
    rng = np.random.default_rng(seed)
    rows = []
    for c in CLASSES:
        for _ in range(n_per_class):
            s = make_sweep(c, rng)
            f = extract(s["vcode"], s["icode"], s["ref_current_A"], s["temp_C"])
            rows.append(dict(label_true=c, light="simulated", setup="demo", label_board=c,
                              Voc=f["Voc"], Isc=f["Isc"], Pmax=f["Pmax"], FF=f["FF"], knees=int(f["n_knees"]),
                              isc_ratio=f["isc_ratio"], v=[round(x, 4) for x in s["V"].tolist()],
                              i=[round(x, 4) for x in s["I"].tolist()], source="sim"))
    return rows


def selftest():
    rows = build_rows(2, seed=1)
    assert len(rows) == 2 * len(CLASSES)
    assert all(r["source"] == "sim" for r in rows)
    assert {r["label_true"] for r in rows} == set(CLASSES)
    print(f"seed_demo selftest OK: {len(rows)} simulated rows across {len(CLASSES)} classes")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--n", type=int, default=3)
    ap.add_argument("--live", action="store_true", help="also POST to a running dashboard server")
    ap.add_argument("--clear", action="store_true", help="delete all source='sim' rows and exit")
    ap.add_argument("--selftest", action="store_true")
    a = ap.parse_args()
    if a.selftest:
        return selftest()

    db = DB(DB_PATH)
    if a.clear:
        with db.lock:
            db.c.execute("DELETE FROM sweeps WHERE source='sim'"); db.c.commit()
        print("cleared simulated rows"); return

    rows = build_rows(a.n)
    for r in rows:
        db.add_sweep(r)
    print(f"wrote {len(rows)} simulated sweeps into {DB_PATH}")

    if a.live:
        import urllib.request
        ok = 0
        for r in rows:
            try:
                req = urllib.request.Request("http://localhost:5000/api/sweep", data=json.dumps(r).encode(),
                                             headers={"Content-Type": "application/json"})
                urllib.request.urlopen(req, timeout=3).read(); ok += 1
            except Exception as e:
                print("push failed (is the server running?):", e); break
        print(f"pushed {ok}/{len(rows)} to the live dashboard")


if __name__ == "__main__":
    main()
