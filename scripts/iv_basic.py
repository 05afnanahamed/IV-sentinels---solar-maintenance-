import matplotlib.pyplot as plt
import numpy as np

voc = 0.62
isc = 0.50
v = np.linspace(0, voc, 200)
i = isc * (1 - np.exp((v - voc) / 0.04)) / (1 - np.exp(-voc / 0.04))
i = np.clip(i, 0, isc)
p = v * i
idx = int(np.argmax(p))
print(f"Voc={voc:.3f} V, Isc={isc:.3f} A, Pmax={p[idx]:.4f} W @ Vmp={v[idx]:.3f} V, Imp={i[idx]:.3f} A")

plt.figure(figsize=(7, 4))
plt.plot(v, i, label="I-V")
plt.plot(v, p, label="P-V")
plt.xlabel("Voltage [V]")
plt.ylabel("Current [A] / Power [W]")
plt.title("Baseline IV-Sentinel Curve")
plt.legend()
plt.tight_layout()
plt.savefig("plots\\iv_basic.png", dpi=150)
print("Saved plots\\iv_basic.png")
