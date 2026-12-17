"""
run_all_checks.py - one command that checks the whole software stack and prints PASS or FAIL for each part.

  python scripts\\run_all_checks.py

Python parts always run. The C parts need a C compiler (gcc); if none is found they are skipped, not failed.
Everything here uses SIMULATED data: it proves the code works, not that the project works.
"""
import shutil, subprocess, sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
PY = sys.executable
results = []


def run(name, cmd, cwd=ROOT, must_contain=None):
    try:
        p = subprocess.run(cmd, cwd=cwd, capture_output=True, text=True, timeout=300)
        out = p.stdout + p.stderr
        ok = p.returncode == 0 and (must_contain is None or must_contain in out)
    except Exception as e:                                   # missing compiler, timeout, ...
        ok, out = False, str(e)
    results.append((name, "PASS" if ok else "FAIL"))
    print(f"[{'PASS' if ok else 'FAIL'}] {name}")
    if not ok:
        print("   last output:", out.strip()[-600:].replace("\n", "\n   "))


run("simulated curves (plot_four_classes)", [PY, "scripts/plot_four_classes.py"], must_contain="Saved")
run("features on simulated sweeps", [PY, "scripts/features.py"], must_contain="Saved")
run("decision tree code test", [PY, "scripts/classify_synthetic.py"], must_contain="Held-out accuracy")
run("export C tree and test vectors", [PY, "scripts/export_c_assets.py"], must_contain="Wrote")
for tool in ("mqtt_logger", "cpu_load", "compare_reference", "hysteresis", "results_table"):
    run(f"self-test: {tool}", [PY, f"scripts/{tool}.py", "--selftest"], must_contain="OK")
run("gate-table calibration demo", [PY, "scripts/gate_table.py", "--demo"], must_contain="pass 4")

gcc = shutil.which("gcc")
if not gcc:
    print("[SKIP] C tests: no gcc found (see the study pack, section 2.9)")
else:
    fc = ROOT / "firmware_core"
    run("C core vs Python (400 sweeps)", [gcc, "-std=c99", "-Wall", "-Wextra", "-O2", "iv_core.c", "test_host.c", "-lm", "-o", "test_host"], cwd=fc)
    run("  run C core tests", [str(fc / "test_host")], cwd=fc, must_contain="ALL TESTS PASSED")
    run("application on simulated board", [gcc, "-std=c99", "-Wall", "-Wextra", "-O2", "-DIV_HEARTBEAT_MS=60000u",
                                           "iv_core.c", "iv_app.c", "hal_sim.c", "main_sim.c", "-lm", "-o", "main_sim"], cwd=fc)
    run("  run application tests", [str(fc / "main_sim")], cwd=fc, must_contain="APPLICATION TESTS PASSED")

db_test = ROOT / "dashboard" / "db_test.py"
if db_test.exists():
    run("dashboard: db and alerts", [PY, str(db_test)], cwd=ROOT / "dashboard", must_contain="ALL DB/ALERT TESTS PASSED")
    run("dashboard: seed_demo generator", [PY, "seed_demo.py", "--selftest"], cwd=ROOT / "dashboard", must_contain="OK")

bad = [n for n, r in results if r == "FAIL"]
print("\nALL CHECKS PASSED" if not bad else f"\n{len(bad)} CHECK(S) FAILED: " + ", ".join(bad))
sys.exit(1 if bad else 0)
