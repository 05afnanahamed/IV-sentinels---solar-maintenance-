# IV-Sentinel: the complete understanding (read this until you can explain it without notes)

Status tags: **[SIM]** = only shown in simulation, **[DESIGN]** = planned, not yet built or measured, **[VERIFY]** = must be checked
in a datasheet or on the bench. Nothing here is a measured result.

## 1. The problem, in plain words

A solar panel can produce less than it should for three very different reasons: it is **dirty**, part of it is in **shade**, or a
**connection** is bad. Today an owner usually cannot tell which, so they clean when it may not help, or do nothing. The
tool that tells the causes apart is an **I-V curve tracer**, and professional ones are expensive and manual.
IV-Sentinel is a small, cheap tracer that measures the curve by itself, decides which fault it is, and sends a message
**only when the diagnosis changes**.

## 2. The idea in one analogy

A doctor takes an ECG of a heart and reads the shape. IV-Sentinel takes the "ECG" of a solar panel, the I-V curve, and reads its shape:
a lower plateau means dirt, a step means shade, a slumped corner means a resistive fault.

## 3. The physics you must know cold

* A cell is a current source (light makes current, **Iph**) with a diode across it.
* **Voc** = voltage with nothing connected (current 0). **Isc** = current when shorted (voltage 0). Power is zero at both ends; the best point in between is **Pmax**.
* **Fill factor** FF = Pmax / (Voc x Isc): how square the curve is.
* Voc = a x ln(Iph / I0). Light enters through a logarithm, so **dirt cuts Isc a lot but Voc only slightly**.
* **Shading:** series cells share one current. A shaded panel can't pass the current of the others, so its **bypass diode** switches on and removes its voltage: a **step** in the curve.
* **Series resistance:** an extra resistance wastes I x R volts and makes the slope near Voc less steep; Voc and Isc barely move.
* **Dirt vs. cloud:** both lower the current. A **clean reference cell** next to the string measures the sunlight alone. Isc divided by the reference cell's current is about the same in cloud and drops only with dirt. **Limit:** if the reference cell is also dirty, soiling is invisible (it is cleaned by hand in the prototype).

## 4. The hardware, signal by signal [DESIGN]

```
 Panel A (-) ---- GND
 Panel A (+) -- Panel B (-)           bypass diode across each panel
 Panel B (+) -- fuse 1 A -- STRING+ --+-- Q1 drain (IRLZ44N)
                                      |        Q1 source -- shunt 0.47 ohm -- GND
                                      +-- 56k -- node V -- 10k -- GND      -> ADC (voltage)
 shunt top -> op-amp gain 11 -> 1k -> ADC (current)
 gate <- DAC12 (or PWM + RC) via 100 ohm, with 10k to GND so Q1 is OFF at reset
 Panel C (reference cell) with 2.2 ohm across it -> ADC (sunlight)
 NTC 10k + 10k divider on the back of Panel A -> ADC (temperature)
```

* **Q1 is the load.** Gate low: no current (open circuit, Voc). Gate rising: current rises, the panel slides along its curve. Gate high: nearly a short (Isc).
* **Divider** (56k over 10k): ratio 0.1515, so 18 V becomes 2.73 V at the pin (limit 3.3 V).
* **Shunt + amplifier:** 0.35 A through 0.47 ohm is 0.165 V; gain 11 makes it about 1.8 V. One ADC step is 0.806 mV, which is 5.3 mV on the string voltage and 0.156 mA on the current.
* **Accuracy limits:** resistor tolerance (up to about 1.7% on the divider, 1.8% on the gain) and op-amp offset (about 1.2% for 2 mV) are removed by **measuring the real parts and subtracting the zero-current code**. The final limit is the **multimeter's own accuracy**. So "within 3%" is a target that holds only after calibration. [VERIFY datasheet offset, multimeter accuracy]

## 5. The sweep, one point at a time

Target: 256 points in 50 ms, so **195 microseconds per point**.

1. A timer (**GPT**) overflows.
2. The **ELC** (event link controller) carries that event to the ADC with no CPU involved: the ADC starts converting V and I.
3. When the scan ends, the ELC activates the **DTC** (data transfer controller).
4. The DTC's first transfer copies the two results into SRAM. Its chained second transfer copies the next gate code from a 256-entry table into the **DAC**.
5. The gate voltage changes, Q1's current changes, the circuit settles, and the next timer event comes. Repeat 256 times.

The CPU only wakes up at the end to interpret the curve. **Why this matters:** the timing is set by hardware, not software, so the sample spacing does not wobble, and the CPU can sleep (low power). [DESIGN, VERIFY the low-power mode that keeps timer, ADC, DTC and DAC running]

**The real speed limit is analog, not the chip:** amplifier bandwidth, gate capacitance and the **panel's own capacitance** must settle each point. We check with a forward and a backward sweep: if the curves differ, the sweep is too fast. [to be measured]

**Why a calibrated gate table:** the MOSFET reacts over a narrow gate-voltage window and nonlinearly. Evenly spaced gate steps would bunch points on the flat part and skip the knee. `gate_table.py` measures where each code lands and re-spaces them evenly *along the curve*. [SIM: spread improved from 10.6x to 2.0x over three passes]

## 6. The software, end to end

```
boot: read flash block -> CRC ok? -> baseline + gate table loaded   (else: default ramp, no baseline)
loop every 5 s (demo value):
   read reference cell  -> sweep -> read reference cell again
   if the reference moved > 5%  -> discard (light changed mid-sweep)
   features: Voc Isc Pmax FF knee-position slopes n_knees isc_ratio
   relative to the commissioning baseline: isc_rel ff_rel slope_rel knee_rel
   decision tree -> healthy | soiling | shading | series_resistance | undetermined
   filter: needs 3 identical results to believe a change; heartbeat every 10 min
   publish over Wi-Fi (MQTT) only when the filter says so
```

* **Commissioning (`C`):** once, on a clean healthy string, 5 sweeps are averaged into the **baseline** and stored in data flash with a CRC. Everything is judged **relative to this baseline**, so the tree does not depend on the exact panels or resistor values.
* **Undetermined:** with no usable reference cell, soiling cannot be told from low light, so it says so rather than guess. A **step** (shading) is still recognised by its shape alone.
* **Flash safety:** if power fails mid-write, the CRC fails at boot and the board starts uncalibrated instead of trusting garbage.

## 7. The classifier, and what it can and cannot do

| Feature (relative to baseline) | Detects |
|---|---|
| `isc_rel` = (Isc / reference cell) divided by the same at commissioning | Soiling |
| `n_knees` = number of steep falls (2 means a step) | Shading |
| `slope_rel` = slope near Voc relative to baseline | Series resistance |
| `ff_rel`, `knee_rel` | Shape checks |

Why a **decision tree**: three small if/else rules fit in a few hundred bytes, every decision can be read aloud, and a neural net needs far more data than 20 trials per class.

**Simulated test results (not real, depend on how hard I made the simulated faults):**
* Shading and soiling: separated in every simulated case (soiling from 10% to 40%).
* **Series resistance is the weak class:** detected 19% of the time at 1 ohm, 55% at 2.2 ohm, 94% at 4.7 ohm. A small resistance in a 15 V string barely changes the curve. This is a limitation to state, not hide.
* Real accuracy will only come from real fault-injection data, evaluated **leave-one-setup-out** with a confusion matrix (`train_on_real.py`).

## 8. Communication and the "10x" claim

* **MQTT**: devices publish small messages to topics; a **broker** forwards them to subscribers. Ours: topic `ivsentinel/status`, JSON payload with the state, whether it is a change or a heartbeat, and key numbers. Retained, so a late subscriber sees the current state.
* Baseline for comparison: one message every 30 s = **120 per hour**.
* Ours: heartbeat every 10 min = 6 per hour, plus the real changes. With 4 changes in the hour: 10 messages, **12 times fewer**. A 5-minute heartbeat would give only 7.5x, so the heartbeat must be at least 10 minutes. Count messages at the broker over a stated scenario. [to be measured]
* Security for a real deployment: TLS, a password, topic permissions. [VERIFY what the DA16600 supports]

## 9. How we prove it (the measurement plan)

| Claim | Metric | Instrument and method | Raw data |
|---|---|---|---|
| Curve accuracy | Voc, Isc, Pmax within 3% | Multimeters + rheostat reference curve, accuracy stated | `data/` CSVs |
| Sweep time | 256 points <= 50 ms | GPIO marker + logic analyser | capture files |
| CPU load | < 5% of the sweep window | GPIO high while awake, duty cycle on the analyser | capture files |
| Diagnosis accuracy | confusion matrix, leave-one-setup-out | `train_on_real.py` on >= 20 sweeps per class, >= 2 light conditions | `data/raw/` |
| Transmissions | >= 10x fewer than 120/h | Broker log over a stated hour | broker log |
| Memory | analytics <= 8 KB | Linker map | map file |
| Sampling skew (V and I not simultaneous) | quantified | Analysis at the knee | notes |
| Sweep too fast? | forward vs backward difference | Two sweeps | CSVs |

## 10. What is new, and what is not

Low-cost tracers are an established idea (the references in the report). Our contribution is **engineering**: a sweep timed entirely by
hardware events on a low-cost Cortex-M33, a diagnosis computed on the chip, and communication only on change. Say "to our knowledge"
only with the literature log behind it.

**Honest limits to state:** lab-injected faults, a small low-voltage mini-string, one site, a hand-cleaned reference cell,
and weak detection of small series resistance. Higher-voltage strings need isolated front ends.

## 11. Two-minute pitch (learn this)

"Solar panels lose energy to dirt, shade and bad connections, but owners can't tell which. IV-Sentinel is a small, low-cost I-V curve
tracer on a Renesas RA6E2. A MOSFET load slides a two-panel string from open circuit to short circuit while the chip's own timer,
event link, ADC, DTC and DAC take 256 measurements without waking the CPU. A clean reference cell tells dirt from clouds. The chip reads the curve's
shape: a lower plateau means dirt, a step means shade, a lazy corner means a resistive fault. It compares to a baseline recorded at installation
and sends a Wi-Fi message only when the diagnosis changes. We measured [numbers], tested on lab-injected faults, and we know
its limits: [limits]."

## 12. Glossary

ADC12: 12-bit analog-to-digital converter. DAC12: 12-bit digital-to-analog converter. GPT: general PWM timer. ELC: event link controller. DTC: data transfer controller. SRAM: working memory (40 KB). Data flash: small non-volatile memory (4 KB). FSP: Flexible Software Package (Renesas configuration and driver tool). HAL: hardware abstraction layer (our `hal.h`). Voc, Isc, Pmax, FF: see section 3. MOSFET: voltage-controlled transistor, here Q1. Shunt: small resistor that turns current into a voltage. NTC: temperature-sensing resistor. MQTT: lightweight messaging protocol. Broker: the MQTT server. QoS: delivery guarantee level. Heartbeat: periodic "still alive" message. Debounce: requiring a result several times in a row. CRC: checksum detecting corrupted data. Baseline: features recorded on the clean healthy string at installation. Confusion matrix: table of true vs predicted classes. Leave-one-setup-out: test only on a set-up the model never saw.
