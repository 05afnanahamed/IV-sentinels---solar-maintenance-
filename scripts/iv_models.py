"""
iv_models.py  -  synthetic I-V curves for IV-Sentinel (SIMULATION ONLY).

PURPOSE: write and test our software before the real hardware data exists.
NOT A RESULT: nothing produced here may be reported as a measurement.
All panel and circuit numbers are ILLUSTRATIVE starting values and will be
replaced by measured constants from the hardware build.

Model (single-diode, per 6 V panel, 12 cells in series):
    V(I) = a * ln((Iph - I)/I0 + 1) - I*Rs        <- explicit in current
Two panels in series; each has a bypass diode that clamps it near -0.3 V when
the string current exceeds what that panel can produce (this creates the
"step" in a partially shaded curve).
"""
import numpy as np

K_B_OVER_Q = 8.617333e-5        # Boltzmann constant / electron charge, V/K
NS, N_IDEAL = 12, 1.3           # cells per panel, diode ideality factor
I0_25C      = 1e-9              # diode leakage at 25 C, A (illustrative)
EG          = 1.12              # silicon band gap, eV
RS_PANEL    = 0.5               # internal series resistance per panel, ohm (illustrative)
IPH_REF     = 0.35              # photocurrent of one panel at full sun, A (illustrative)
V_BYPASS    = 0.3               # Schottky bypass diode drop, V
N_POINTS    = 256               # points per sweep (matches the firmware plan)

# Front-end constants: STARTING DESIGN VALUES from the hardware plan (to be replaced by measured values)
DIV_RATIO   = 10.0 / 66.0       # 56 k / 10 k divider
SHUNT_OHM   = 0.47
AMP_GAIN    = 11.0
VREF        = 3.3               # ADC full scale, V (VERIFY on the kit)
ADC_MAX     = 4095              # 12-bit ADC
CLASSES     = ["healthy", "soiling", "shading", "series_r"]


def _panel_voltage(I, iph, T_K, rs):
    """Voltage of one panel at string current I (array). Bypass diode clamps below -V_BYPASS."""
    a  = NS * N_IDEAL * K_B_OVER_Q * T_K
    i0 = I0_25C * (T_K / 298.15) ** 3 * np.exp(EG / (N_IDEAL * K_B_OVER_Q) * (1 / 298.15 - 1 / T_K))
    arg = (iph - I) / i0 + 1.0
    v = np.where(arg > 1.0, a * np.log(np.maximum(arg, 1.0)) - I * rs, -V_BYPASS)
    return np.maximum(v, -V_BYPASS)


def string_curve(iph_a, iph_b, T_C=25.0, rs_extra=0.0):
    """Dense I-V curve of the 2-panel string. Returns V, I arrays (V falls as I rises).

    SAMPLING NOTE: near each panel's photocurrent the voltage collapses within a few
    microamps (the curve is almost vertical there). Evenly spaced currents would skip
    that whole region, so we add current points spaced on a LOG scale below each Iph.
    (The tracer hardware has the same problem with its gate voltage: the calibrated
    code table exists to solve it.)"""
    T_K = T_C + 273.15
    i_max = max(iph_a, iph_b)
    grids = [np.linspace(0.0, i_max, 3000)]
    for iph in {iph_a, iph_b}:
        grids.append(iph - np.logspace(-13, np.log10(iph), 3000))
    I = np.unique(np.clip(np.concatenate(grids), 0.0, i_max))
    V = _panel_voltage(I, iph_a, T_K, RS_PANEL) + _panel_voltage(I, iph_b, T_K, RS_PANEL) - I * rs_extra
    keep = V >= 0.0                       # the tracer stops at short circuit (V = 0)
    I, V = I[keep], V[keep]
    i_sc = np.interp(0.0, V[::-1], I[::-1])   # current exactly at V = 0
    return np.append(V, 0.0), np.append(I, i_sc)


def resample_evenly_along_curve(V, I, n=N_POINTS):
    """Pick n points spaced evenly along the curve's LENGTH (V and I normalised first).
    This imitates what the calibrated gate-code table does in hardware: without it,
    points bunch where the curve is flat and miss the steep parts."""
    vn, in_ = V / V.max(), I / I.max()
    s = np.concatenate([[0], np.cumsum(np.hypot(np.diff(vn), np.diff(in_)))])
    targets = np.linspace(0, s[-1], n)
    return np.interp(targets, s, V), np.interp(targets, s, I)


def to_adc_codes(V, I, rng, noise_lsb=2.0, i_offset_mV=1.5):
    """Convert true V and I into 12-bit ADC codes through the planned front end, with noise."""
    v_pin = V * DIV_RATIO
    i_pin = I * SHUNT_OHM * AMP_GAIN + i_offset_mV * 1e-3 * AMP_GAIN   # amplifier offset
    lsb = VREF / (ADC_MAX + 1)
    vc = np.round(v_pin / lsb + rng.normal(0, noise_lsb, V.shape))
    ic = np.round(i_pin / lsb + rng.normal(0, noise_lsb, I.shape))
    return np.clip(vc, 0, ADC_MAX).astype(int), np.clip(ic, 0, ADC_MAX).astype(int)


def make_sweep(label, rng, G=None, T_C=None):
    """One simulated sweep for a class. G = irradiance relative to full sun, T_C = panel temperature."""
    G   = rng.uniform(0.3, 1.0) if G is None else G
    T_C = rng.uniform(20, 60) if T_C is None else T_C
    iph = IPH_REF * G * (1 + 0.0005 * (T_C - 25))
    iph_a = iph_b = iph
    rs_extra, severity = 0.0, 0.0
    if label == "soiling":                     # uniform dirt on both string panels
        severity = rng.uniform(0.10, 0.40)
        iph_a = iph_b = iph * (1 - severity)
    elif label == "shading":                   # part of ONE panel shaded
        severity = rng.uniform(0.20, 0.70)     # fraction of current that survives
        iph_a = iph * severity
    elif label == "series_r":                  # added resistor in series with the string
        severity = rng.choice([1.0, 2.2, 4.7])
        rs_extra = severity
    elif label != "healthy":
        raise ValueError(label)
    V, I = string_curve(iph_a, iph_b, T_C, rs_extra)
    Vp, Ip = resample_evenly_along_curve(V, I)
    vc, ic = to_adc_codes(Vp, Ip, rng)
    ref_a = iph * (1 + rng.normal(0, 0.005))   # clean reference cell: tracks sunlight only
    return dict(label=label, V=Vp, I=Ip, vcode=vc, icode=ic, ref_current_A=ref_a,
                temp_C=T_C + rng.normal(0, 0.5), G=G, severity=severity)


def make_dataset(n_per_class, seed=0):
    rng = np.random.default_rng(seed)
    return [make_sweep(c, rng) for c in CLASSES for _ in range(n_per_class)]
