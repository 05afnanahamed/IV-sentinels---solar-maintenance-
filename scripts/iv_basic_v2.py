import numpy as np
import matplotlib.pyplot as plt

# ILLUSTRATIVE values, not your real panel
Iph, I0, a = 0.25, 1e-9, 0.403           # A, A, V (a = 12 cells * 1.3 * 0.02585 V)

Voc = a * np.log(Iph / I0 + 1)           # voltage where the current is zero
V = np.linspace(0, Voc, 500)             # sample VOLTAGE evenly, 0 to Voc
I = Iph - I0 * (np.exp(V / a) - 1)       # now current follows directly
P = V * I
k = np.argmax(P)

print(f"Voc={Voc:.2f} V, Isc={I[0]:.3f} A, Pmax={P[k]:.3f} W at {V[k]:.2f} V, FF={P[k]/(Voc*I[0]):.2f}")

fig, ax1 = plt.subplots()
ax1.plot(V, I, label="Current")
ax1.set_xlabel("Voltage (V)"); ax1.set_ylabel("Current (A)")
ax2 = ax1.twinx()                         # power gets its own axis so both are readable
ax2.plot(V, P, color="tab:orange", label="Power")
ax2.plot(V[k], P[k], "ro")
ax2.set_ylabel("Power (W)")
ax1.grid(True)
plt.savefig("plots/iv_basic_v2.png")
plt.show()
