"""db_test.py - a few checks on db.py and alerts.py, with no server and no files on disk (in-memory DB)."""
import time
from db import DB
from alerts import Alerter, describe

failures = 0
def check(cond, msg):
    global failures
    if not cond:
        print("FAIL:", msg); failures += 1

d = DB(":memory:")
check(d.latest_event() is None, "empty db: no event")
check(d.latest_sweep() is None, "empty db: no sweep")

d.add_sweep({"label_true": "healthy", "light": "sun", "setup": "1", "label_board": "healthy",
             "Voc": 15.7, "Isc": 0.35, "Pmax": 4.3, "FF": 0.78, "knees": 1, "isc_ratio": 1.01,
             "v": [1, 2, 3], "i": [3, 2, 1], "source": "sim"})
check(d.latest_sweep()["label_board"] == "healthy", "sweep stored and read back")

import json
d.add_event("ivsentinel/status", json.dumps({"state": "soiling", "kind": "change", "seq": 1,
            "isc_rel_x1000": 800, "ff_rel_x1000": 990, "knees": 1}))
e = d.latest_event()
check(e["state"] == "soiling" and abs(e["isc_rel"] - 0.8) < 1e-9, "event stored and parsed")
check(d.count_events() == 1, "event count")

a = Alerter(d, config_path=None, cooldown_s=100)
check(a.send("warning", "test", key="k") is True, "first alert sends")
check(a.send("warning", "test again", key="k") is False, "second alert within cooldown is suppressed")
check(len(d.alerts()) == 1, "only one alert stored")
check("cleaning" in describe("soiling", 0.7).lower(), "soiling message mentions cleaning")
check("shad" in describe("shading").lower(), "shading message mentions shading")

print("ALL DB/ALERT TESTS PASSED" if failures == 0 else f"{failures} FAILURE(S)")
import sys; sys.exit(1 if failures else 0)
