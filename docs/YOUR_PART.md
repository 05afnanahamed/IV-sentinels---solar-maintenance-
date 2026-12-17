# YOUR PART: what you own, what you must learn, what you hand over

## First, the honest split

"He just connects hardware and flashes" is not accurate, and believing it will hurt you on the day. The work has three layers:

| Layer | What it is | Owner | State |
|---|---|---|---|
| 1. Logic | features, diagnosis, baseline, flash checksum, send-on-change, commands, serial protocol, analysis tools | **You** | Written and tested on a PC (simulated data) |
| 2. Chip glue | `hal_ra6e2.c`: about ten functions that read the ADC, drive the gate, start the timer, use the UART, flash and Wi-Fi | **Your friend** (he learnt the chip tools) | Template only |
| 3. Analog board | divider, shunt, amplifier, MOSFET, protection, reference cell, NTC, wiring; calibration constants; reference measurements | **Your friend** | He is building it |

Layer 2 is exactly where his FSP knowledge matters, and the template tells him the order. **You do not need to learn FSP syntax.** You need to understand what each function must do and read his code to check it.

## What you must learn (concept level, in this order)

| # | Topic | Read | Time | You pass when you can... |
|---|---|---|---|---|
| 1 | I-V curve, Voc, Isc, FF, why dirt hits Isc | `PROJECT_UNDERSTANDING.md` s.3 | 30 min | explain it to a first-year without notes |
| 2 | Faults and their curve shapes | s.3 and `plots/four_classes.png` | 20 min | sketch all four curves and say why |
| 3 | The front end: divider, shunt, gain, ADC step, error budget | s.4 | 40 min | recompute 18 V -> 2.73 V and 0.35 A -> about 1.8 V |
| 4 | One sweep point: GPT, ELC, ADC, DTC, DAC | s.5 | 40 min | redraw the 5-step loop from memory |
| 5 | The software flow and the baseline | s.6 | 30 min | walk through boot, sweep, diagnose, filter, publish |
| 6 | The classifier and its limits | s.7 | 30 min | say why series resistance is the weak class |
| 7 | MQTT and the 10x arithmetic | s.8 | 20 min | compute 12x and 7.5x |
| 8 | The judge Q&A bank | study pack s.6 | 60 min | answer 10 random questions aloud |

Do one topic, then explain it aloud to your friend for 10 minutes on the call. That is your daily explain-back.

## What the tools in `scripts/` are for (all tested; run when real data exists)

| Tool | Use it when | Produces |
|---|---|---|
| `serial_logger.py` | every real sweep | raw CSV with metadata (the evidence) |
| `gate_table.py` | after the first real sweep | the calibrated 256-code gate table |
| `compare_reference.py` | you have the rheostat reference curve | Voc, Isc, Pmax error in % |
| `hysteresis.py` | forward `S` and backward `B` sweeps logged | is the sweep too fast? |
| `cpu_load.py` | a logic-analyser capture exists | sweep time and CPU load |
| `mqtt_logger.py` | the board publishes | message count and the reduction factor |
| `train_on_real.py` | at least 2 set-ups of fault data | leave-one-setup-out confusion matrix and the chip's tree |
| `results_table.py` | writing the report | target / measured / pass-fail table (only from numbers you enter) |

## What you hand your friend, and what he hands back

You give him: the GitHub repo (or the zip), `FRIEND_QUICKSTART.md`, the hardware plan.
He gives you, step by step: a screenshot or text proof for each step in the quickstart, measured resistor values, the gate-voltage table, the reference curve CSV, photos, logic-analyser captures, and the three revision numbers.

## Your checklist until Sunday 20 Dec

- [ ] Gate questions answered (five, in your own words)
- [ ] Concepts 1 to 7 above done
- [ ] Call 1: toolchain, blink, serial hello, pin answers (DAC12, ADC pins, 3.3 V)
- [ ] Call 2: the `?` command answering from the real board (this proves the application runs on the chip)
- [ ] Call 3 onward: steps 5 to 11 of the quickstart
- [ ] Fri 18 Dec in person: real sweep, calibration, reference curve, fault data in at least 2 set-ups
- [ ] Sat 19 Dec: measurements with the tools, results table, forward/backward test
- [ ] Sun 20 Dec: video, report PDF, upload, reply to the organizers with the link
- [ ] Renesas form: theme and member names (still missing)
- [ ] `git push` after every session
