"""
train_on_real.py - train and HONESTLY evaluate the decision tree on logged sweeps (real data, or fake_board data).

Reads every data/raw/sweeps_*.csv written by serial_logger.py. Rules it enforces:
  * the first 5 healthy sweeps of each set-up are the COMMISSIONING sweeps (they define that set-up's
    baseline) and are not used for training or testing;
  * evaluation is LEAVE-ONE-SETUP-OUT: the tree is trained on all other set-ups and tested on the one
    held out, so a result can never come from a set-up the tree has seen;
  * it prints the confusion matrix and the per-set-up accuracy, not just one number.

Usage:   python scripts\\train_on_real.py            (uses scripts\\calibration.json)
         python scripts\\train_on_real.py --export   (also rewrites firmware_core\\iv_tree.h from ALL data)
"""
import argparse, glob, json
from pathlib import Path
import numpy as np, pandas as pd
from sklearn.tree import DecisionTreeClassifier, export_text
from sklearn.metrics import confusion_matrix
from features import extract, make_baseline, REL_FEATURES
from iv_models import CLASSES

ROOT = Path(__file__).resolve().parent.parent
N_COMMISSION = 5


def load_sweeps(cal):
    rows = []
    for path in sorted(glob.glob(str(ROOT / "data" / "raw" / "sweeps_*.csv"))):
        df = pd.read_csv(path)
        for _, r in df.iterrows():
            n = int(r["n"])
            rows.append(dict(
                label=r["label"], setup=str(r["setup"]), light=r["light"], file=Path(path).name,
                vcode=r[[f"v{k}" for k in range(n)]].astype(int).to_numpy(),
                icode=r[[f"i{k}" for k in range(n)]].astype(int).to_numpy(),
                ref_A=r["ref_code"] * cal["lsb"] / cal["ref_burden_ohm"], ntc=r["ntc_code"]))
    return rows


def build_table(rows, cal):
    """Features relative to each set-up's own commissioning baseline."""
    out = []
    for setup in sorted({r["setup"] for r in rows}):
        sr = [r for r in rows if r["setup"] == setup]
        healthy = [r for r in sr if r["label"] == "healthy"]
        if len(healthy) <= N_COMMISSION:
            print(f"set-up {setup}: needs more than {N_COMMISSION} healthy sweeps, skipped"); continue
        base = make_baseline([extract(r["vcode"], r["icode"], r["ref_A"], 0.0, cal=cal) for r in healthy[:N_COMMISSION]])
        used = {id(r) for r in healthy[:N_COMMISSION]}
        for r in sr:
            if id(r) in used or r["label"] not in CLASSES: continue
            f = extract(r["vcode"], r["icode"], r["ref_A"], 0.0, cal=cal, baseline=base)
            f.update(label=r["label"], setup=setup, light=r["light"])
            out.append(f)
    return pd.DataFrame(out)


def main():
    ap = argparse.ArgumentParser(); ap.add_argument("--export", action="store_true"); a = ap.parse_args()
    cal = json.load(open(Path(__file__).resolve().parent / "calibration.json"))
    rows = load_sweeps(cal)
    if not rows: raise SystemExit("no sweeps found in data/raw - run serial_logger.py first")
    df = build_table(rows, cal)
    print(f"{len(df)} usable sweeps from {df['setup'].nunique()} set-ups, light conditions: {sorted(df['light'].unique())}")
    print(df.groupby(["label"]).size().to_string(), "\n")
    if df["setup"].nunique() < 2:
        raise SystemExit("need at least 2 set-ups for a held-out evaluation")

    truth, pred, per_setup = [], [], {}
    for held in sorted(df["setup"].unique()):
        tr, te = df[df["setup"] != held], df[df["setup"] == held]
        tree = DecisionTreeClassifier(max_depth=3, random_state=0).fit(tr[REL_FEATURES], tr["label"])
        p = tree.predict(te[REL_FEATURES])
        truth += list(te["label"]); pred += list(p)
        per_setup[held] = float(np.mean(p == te["label"].to_numpy()))
    cm = confusion_matrix(truth, pred, labels=CLASSES)
    print("LEAVE-ONE-SETUP-OUT confusion matrix (rows = true, columns = predicted):")
    print(pd.DataFrame(cm, index=CLASSES, columns=CLASSES))
    print("\nAccuracy per held-out set-up:", {k: round(v, 3) for k, v in per_setup.items()})
    print("Overall accuracy:", round(float(np.mean(np.array(truth) == np.array(pred))), 3),
          f"over {len(truth)} sweeps. Report the matrix and the number of set-ups; with few trials the error bars are wide.")

    final = DecisionTreeClassifier(max_depth=3, random_state=0).fit(df[REL_FEATURES], df["label"])
    print("\nTree trained on ALL data (this is the one that would go on the board):")
    print(export_text(final, feature_names=REL_FEATURES))
    if a.export:
        from export_c_assets import tree_to_c
        hdr = (ROOT / "firmware_core" / "iv_tree.h").read_text()
        a0 = hdr.index("static inline iv_label_t iv_tree_predict"); b0 = hdr.index("#endif", a0)
        new = hdr[:a0] + tree_to_c(final, REL_FEATURES) + "\n" + hdr[b0:]
        new = new.replace("Trained on SIMULATED sweeps (code test)", "Trained by train_on_real.py")
        (ROOT / "firmware_core" / "iv_tree.h").write_text(new)
        print("Rewrote firmware_core/iv_tree.h. NOTE: the C test (vectors.csv) was made for the OLD tree; "
              "ignore its label comparison after retraining on real data.")


if __name__ == "__main__":
    main()
