# IV-Sentinel: solar panel fault diagnosis on a Renesas RA6E2

A low-voltage I-V curve tracer for a small solar string. A MOSFET load sweeps the string from open circuit to short circuit
while the RA6E2's timer, event link, ADC, DTC and DAC take 256 measurements without the CPU. The chip reads the curve's shape,
compares it with a baseline recorded at installation, and classifies four states (healthy, soiling, shading, series-resistance
fault). A Wi-Fi/MQTT message is sent only when the diagnosis changes.

Entry for the VLSID 2027 Design Contest (Platform 2: Renesas RA6E2 QuickConnect Beginner Kit). Team ASAP.

## Honest status

* The logic (features, diagnosis, baseline, flash checksum, send-on-change filter, commands, analysis tools) is written and
  **tested on a PC with simulated data**.
* **Nothing has run on the RA6E2 yet.** The chip-specific file `firmware_core/hal_ra6e2_TEMPLATE.c` is an unfinished template.
* All accuracy figures in this repository come from simulation. They are code tests, not results. Real measurements will be added here with raw data.

See `docs/STATUS.md` for what is done and what is left.

## Layout

| Folder | Contents |
|---|---|
| `scripts/` | Python: simulator, features, decision tree, serial logger, gate-table tool, real-data trainer, measurement tools, `run_all_checks.py` |
| `firmware_core/` | Portable C: feature extraction, decision tree, application, hardware interface (`hal.h`), PC test harness, RA6E2 templates |
| `docs/` | Project understanding, quickstart for the hardware owner, commands, status |
| `plots/`, `data/` | Generated plots and data (raw sweeps go in `data/raw/`) |

## Run the checks (Windows, Anaconda)

```
conda activate ivsentinel
python scripts\run_all_checks.py
```

The C checks need `gcc` and are skipped when it is missing.

## Documentation

* `docs/PROJECT_UNDERSTANDING.md` explains the whole project in plain language.
* `docs/FRIEND_QUICKSTART.md` is the step-by-step plan for bringing up the board.
* `docs/ALL_COMMANDS.md` lists every command.
