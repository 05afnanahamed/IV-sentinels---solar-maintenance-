# IV-Sentinel: team status

Deadline: demo video and report due **Mon 21 Dec 2026**. Plan to submit on **Sun 20 Dec**. In-person integration: **Fri 18 Dec**.
Everything below marked *simulated* is a code test, not a measured result. **Correction from an earlier version of this
file: the dashboard, website, database and alerts were NOT built as of 16 Dec. They were built on 16/17 Dec (see below) and
are a side tool, not a contest requirement — see `docs/SCOPE_NOTE.md`.**

## Done

| Item | Owner | Evidence |
|---|---|---|
| Stage 1 proposal accepted, Stage 2 requirements received (report template, 8 to 10 minute video, Drive link with edit access) | Afnan | Organizers' emails |
| Python environment, MQTT broker and listener working on a PC | Afnan | Listener prints the published message |
| Four-class curve simulator, features, decision tree (simulated) | Afnan | `python scripts\run_all_checks.py` |
| Portable C core: features, decision tree, baseline, flash checksum, send-on-change filter | Afnan | 400-sweep cross-check against Python (run on the assistant's machine; no gcc on Afnan's PC yet) |
| Application layer: commands `? C S B G V`, sweep loop, light-drift rejection, "undetermined" without a reference cell, forward/backward sweep | Afnan | Full run on a simulated board |
| Serial logger, gate-table tool, real-data trainer, measurement tools (CPU load, MQTT count, reference comparison, hysteresis, results table) | Afnan | Self-tests pass |
| **Dashboard (Flask website), SQLite database, Telegram/email alert system** — a side tool, not a contest requirement | Afnan | `python scripts\run_all_checks.py` (16 checks); smoke-tested with simulated data only, never with the real broker or board |
| Docs: project understanding, quickstart, commands, scope note | Afnan | `docs/` |
| Code on GitHub | Afnan | https://github.com/05afnanahamed/IV-sentinels---solar-maintenance- |
| Renesas Innovation Challenge deck (PDF) | Afnan | Needs theme and member names on slide 1 |
| Kit received | Hardware owner | Kit is with the hardware owner |
| Analog hardware build | Hardware owner | In progress |

## Left to do

| # | Task | Owner | Needed by |
|---|---|---|---|
| 1 | Toolchain installed, project builds, LED blinks, serial prints "hello" | Hardware owner | Before first call |
| 2 | Read the kit schematic: is the DAC12 output on a header? Which pins are the four ADC inputs? Which pin gives 3.3 V? Note the manual, schematic and datasheet revisions | Hardware owner | Before first call |
| 3 | Implement `hal_ra6e2.c` in order (UART, time, ADC reads, gate output, CPU-loop sweep, flash, Wi-Fi), following `docs/FRIEND_QUICKSTART.md`. First proof: the `?` command answers on the board | Hardware owner, with Afnan on a call | Thu 17 Dec |
| 4 | Finish analog board; measure every resistor, amplifier gain, zero-current offset; gate-voltage table for Q1; reference I-V curve with the rheostat and two multimeters | Hardware owner | Thu 17 Dec |
| 5 | Understand and be able to explain every part; answer the gate questions | Afnan | Before Fri 18 Dec |
| 6 | Real sweep, calibration (`calibration.json`), gate table (`gate_table.py`) | Both, in person | Fri 18 Dec |
| 7 | Hardware-timed sweep (GPT, ELC, ADC, DTC, DAC) replaces the CPU loop; CPU sleeps | Both | Fri 18 to Sat 19 Dec |
| 8 | Fault-injection data: at least 20 sweeps per class, at least 2 light conditions, at least 2 set-ups; `train_on_real.py` | Both | Sat 19 Dec |
| 9 | Measurements: sweep time and CPU load (logic analyser), accuracy vs multimeter, forward vs backward sweep, MQTT message count, RAM from the linker map | Both | Sat 19 Dec |
| 10 | Connect the dashboard to the real broker and a real Telegram bot; test it actually works; otherwise drop it from the video | Afnan | Sat 19 Dec |
| 11 | Report in the organizers' template, exported to PDF; results table only from measured numbers | Afnan | Sun 20 Dec |
| 12 | Demo video, 8 to 10 minutes, covering the six required points (dashboard appears for about 15 seconds, not the centerpiece) | Both | Sun 20 Dec |
| 13 | Renesas form: theme and member names | Afnan | Event deadline (to confirm) |

## Open questions (must be checked, not assumed)

* DAC12 pin exposed on the kit? If not, GPT PWM plus an RC filter (the filter must settle well inside about 195 microseconds per point).
* Which low-power mode keeps the timer, ADC, DTC and DAC running while the CPU sleeps?
* FPU available for `float`? Flash erase block size for the 540-byte data-flash block? DA16600 TLS support?
* Real submission number, IEC 60904-1 edition, IEC 60891 edition, document revision numbers.

## Known limits (to state in the report)

* Faults are lab-injected on a small low-voltage mini-string; accuracy is a proof of concept, not field accuracy.
* In simulation, series-resistance detection is weak below about 4.7 ohm (about 19% at 1 ohm, 55% at 2.2 ohm, 94% at 4.7 ohm).
* The clean reference cell is cleaned by hand; if it is as dirty as the string, soiling is invisible.
* No real measurement exists yet. Every target (sweep 50 ms or less, CPU under 5%, errors within 3%, accuracy 90% or more, 10x fewer messages) is unproven.
* The dashboard has never been tested against the real broker, real board data, or a real Telegram bot.

## Biggest risks

1. Only three days (18 to 20 Dec) with hardware and software in the same place.
2. The chip glue file does not exist yet.
3. Wi-Fi to the broker has never been tested.
4. Time spent on the dashboard is time not spent on 1 to 3 above — see `docs/SCOPE_NOTE.md`.
