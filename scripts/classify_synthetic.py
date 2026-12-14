"""
classify_synthetic.py - train a small decision tree on SIMULATED sweeps (a CODE TEST, not a result).

The tree looks at features RELATIVE to a commissioning baseline (recorded once on the clean string),
so it does not depend on the exact panel, the reference-cell scale, or the burden resistor.
Train and test sets use different random seeds, standing in for different "sessions"/installations.
"""
import pandas as pd
from sklearn.tree import DecisionTreeClassifier, export_text
from sklearn.metrics import confusion_matrix, accuracy_score
from iv_models import CLASSES
from features import REL_FEATURES
from sim_dataset import build_dataset

train, _, base_tr = build_dataset(seed=10, n_per_class=200)
test, _, base_te = build_dataset(seed=99, n_per_class=100)

tree = DecisionTreeClassifier(max_depth=3, random_state=0).fit(train[REL_FEATURES], train["label"])
pred = tree.predict(test[REL_FEATURES])

print("SIMULATED data. Code test only.\n")
print(export_text(tree, feature_names=REL_FEATURES))
print("Held-out accuracy (simulated):", round(accuracy_score(test["label"], pred), 3))
cm = confusion_matrix(test["label"], pred, labels=CLASSES)
print("\nConfusion matrix (rows = true, columns = predicted):")
print(pd.DataFrame(cm, index=CLASSES, columns=CLASSES))

test = test.assign(pred=pred)
wrong = test[test["label"] != test["pred"]]
print("\nWrong answers by (true, predicted):")
print(wrong.groupby(["label", "pred"]).size())
print("\nSeries-resistance accuracy by added resistor (ohm):")
sr = test[test["label"] == "series_r"]
print(sr.groupby("severity").apply(lambda d: (d["pred"] == "series_r").mean(), include_groups=False).round(2))
print("\nSoiling accuracy by severity band:")
so = test[test["label"] == "soiling"].copy()
so["band"] = pd.cut(so["severity"], [0.0, 0.15, 0.25, 0.4])
print(so.groupby("band", observed=True).apply(lambda d: (d["pred"] == "soiling").mean(), include_groups=False).round(2))
