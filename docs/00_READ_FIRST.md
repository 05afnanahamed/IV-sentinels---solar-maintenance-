# READ FIRST: what is done, what is not, and what to do before the morning call

## The honest summary (say this to your friend too)

I built everything that can be built and tested **without the chip**, and tested it on a PC with **simulated** data.
Nothing has touched the RA6E2. So the accurate sentence for tomorrow is:

> "The software side is written and tested on a PC. What is left on the board is one thin hardware file of about
> ten functions. We write it together in small tested steps, then flash."

That is not "connect the parts and flash", and I will not tell you it is. What it *is*: the hard logic (features,
diagnosis, baseline, flash checksum, report-by-exception, commands, serial protocol, gate-table tool) is already
done and checked, so the board work is mostly wiring the chip's peripherals to a fixed list of functions.

## What is DONE (all on simulated data, all passing)

| Part | Where | Proof |
|---|---|---|
| Four-class curve simulator (healthy, soiling, shading, series resistance) | `scripts/iv_models.py` | `plots/four_classes.png` |
| Feature extraction (Voc, Isc, Pmax, FF, knees, slopes, sunlight-normalised Isc, baseline-relative) | `scripts/features.py` | tables printed by `features.py` |
| Decision tree, honest evaluation | `scripts/classify_synthetic.py` | confusion matrix, per-fault detection limits |
| The same logic in C (runs on the chip) | `firmware_core/iv_core.c` | 400 sweeps, zero differences vs Python |
| Commissioning baseline + flash block with CRC | `iv_core.c` | bit-flip and blank-flash tests |
| Report-by-exception filter (debounce, heartbeat, clock wrap-around) | `iv_core.c` | unit tests |
| Application: commands `C S G V ?`, sweep loop, light-drift rejection, "undetermined" when no usable reference cell | `firmware_core/iv_app.c` | full run on a simulated board |
| Hardware interface (the only thing the chip must provide) | `firmware_core/hal.h` | |
| Serial protocol + PC logger + checksum | `scripts/serial_logger.py` | the C output parses in the Python logger |
| Gate-table calibration tool | `scripts/gate_table.py` | simulated spacing improves from 10.6x to 2.0x |
| Real-data trainer, leave-one-setup-out evaluation | `scripts/train_on_real.py` | runs on fake multi-setup logs |
| One-command check of everything | `python scripts\run_all_checks.py` | ALL CHECKS PASSED |

## What is NOT done

| Item | Why | Who |
|---|---|---|
| `hal_ra6e2.c` (ADC, DAC/PWM, timer, UART, flash, Wi-Fi on the chip) | Needs the FSP-generated names, the kit schematic, and the real pins. A template with the order of work is in `firmware_core/hal_ra6e2_TEMPLATE.c` | You and your friend, in Meets |
| The hardware-timed sweep (GPT -> ELC -> ADC -> DTC -> DAC) | Same reason. Do Phase 1 (CPU loop) first, then Phase 2 | Together |
| Any real measurement | No hardware data exists yet | Friend + you |
| Report PDF and demo video | Need real results | Together, 18 to 20 Dec |
| Your own understanding of all this | This is the part nobody can do for you | You (read `PROJECT_UNDERSTANDING.md`) |

## Before the morning call (30 minutes)

1. Unzip the pack into your project folder (commands in `ALL_COMMANDS.md`, section B).
2. Run `python scripts\run_all_checks.py`. You should see ALL CHECKS PASSED. (The C checks need gcc; if you do not have it they are skipped, which is fine.)
3. Read `PROJECT_UNDERSTANDING.md`, sections 1 to 5, once.
4. Send your friend: `FRIEND_QUICKSTART.md`, `firmware_core/` (the whole folder), and the hardware plan file.

## What to say and ask on the call (in this order)

1. "Software is ready on the PC. I need three answers from you today": (a) which toolchain does the kit manual name, and is it installed; (b) from the schematic, is the **DAC12 output** on a header, which pins are the **ADC inputs**, and which pin gives **3.3 V**; (c) what are the revision numbers of the manual, schematic and datasheet.
2. "Let's get a project that builds, blinks an LED, and prints 'hello' on the serial port."
3. "Then we fill `hal_uart_write`, and I type `?` and the app answers `STATUS,...`." That one moment proves the whole application is running on the chip.
4. Agree the next Meet and what he measures before it (his hardware plan, Stages H1 to H4).

## Reply to me with

```
PROGRESS LOG
Date/time:
run_all_checks result (paste the last 3 lines):
Call outcome: toolchain installed? DAC12 exposed? ADC pins? 3.3 V pin? Revisions?
What worked / what failed (paste exact errors):
Gate-question answers (study pack, Section 8), in my own words:
What I did not understand:
Next Meet time:
```
