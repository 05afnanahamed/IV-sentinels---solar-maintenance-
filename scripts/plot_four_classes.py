"""Plot one simulated example of each class at the same sunlight and temperature (SIMULATION)."""
from pathlib import Path
import numpy as np, matplotlib
import matplotlib.pyplot as plt
from iv_models import make_sweep, CLASSES

rng = np.random.default_rng(1)
fig, ax = plt.subplots(figsize=(7, 4.5))
for c in CLASSES:
    s = make_sweep(c, rng, G=1.0, T_C=25.0)
    ax.plot(s["V"], s["I"], label=f'{c} (severity {s["severity"]:.2f})')
    print(f'{c:9s} Voc={s["V"].max():5.2f} V  Isc={s["I"].max():.3f} A  Pmax={(s["V"]*s["I"]).max():.2f} W')
ax.set_xlabel("String voltage (V)"); ax.set_ylabel("String current (A)")
ax.set_title("Simulated I-V curves, 2 x 6 V string (illustrative, not measured)")
ax.grid(True); ax.legend()
fig.tight_layout(); out = Path(__file__).resolve().parent.parent / "plots" / "four_classes.png"
out.parent.mkdir(exist_ok=True)
fig.savefig(out, dpi=150)
print("Saved", out)
