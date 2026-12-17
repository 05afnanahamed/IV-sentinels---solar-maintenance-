# ALL_COMMANDS: everything you run, in order (Anaconda Prompt, Windows)

Lines starting with `REM` are comments: do not type them.

## A. Start every terminal
```
conda activate ivsentinel
cd %USERPROFILE%\Documents\IV-Sentinel
python -c "import numpy, scipy, pandas, matplotlib, sklearn, serial, paho.mqtt.client; print('all good')"
```

## B. Install the pack (once)
```
dir %USERPROFILE%\Downloads\IV-Sentinel_software_pack*
tar -xf "%USERPROFILE%\Downloads\IV-Sentinel_software_pack.zip" -C .
REM if tar fails:
powershell -command "Expand-Archive -Force '%USERPROFILE%\Downloads\IV-Sentinel_software_pack.zip' ."
dir scripts
dir firmware_core
dir docs
```
(If the file name has a `(1)`, use that exact name.)

## C. One command to check everything
```
python scripts\run_all_checks.py
```
Expect `ALL CHECKS PASSED`. C checks are skipped (not failed) if there is no gcc.

## D. The individual steps, if you want to run them one by one
```
python scripts\plot_four_classes.py
python scripts\features.py
python scripts\classify_synthetic.py
python scripts\export_c_assets.py
python scripts\gate_table.py --demo
```

## E. C tests by hand (needs gcc; see study pack 2.9)
```
cd firmware_core
gcc --version
gcc -std=c99 -Wall -Wextra -O2 iv_core.c test_host.c -lm -o test_host.exe
test_host.exe
gcc -std=c99 -Wall -Wextra -O2 -DIV_HEARTBEAT_MS=60000u iv_core.c iv_app.c hal_sim.c main_sim.c -lm -o main_sim.exe
main_sim.exe
cd ..
```
Expect `ALL TESTS PASSED` and `APPLICATION TESTS PASSED`.

## F. MQTT, three terminals (do A first in each)
```
REM Terminal 1: broker (skip if netstat shows LISTENING)
netstat -ano | findstr 1883
"C:\Program Files\mosquitto\mosquitto.exe" -c mosquitto.conf -v

REM Terminal 2: listener
python scripts\mqtt_listen.py

REM Terminal 3: publisher
python scripts\mqtt_test.py
```
Stop any program with Ctrl+C.

## G. Logging without hardware
```
python scripts\fake_board.py healthy 5 > data\example_board_output.txt
python scripts\serial_logger.py --file data\example_board_output.txt --label healthy --light test_sim --setup 0
dir data\raw
```

## H. With the real board
```
python -m serial.tools.list_ports
python -m serial.tools.miniterm COM3 115200
```
Close the viewer (Ctrl+]) before logging, because only one program can hold the port. Replace COM3 and check the baud rate in the kit manual.

Commands typed in the terminal (each followed by Enter): `?` status, `C` commission on a clean healthy string, `S` one sweep now, `V1` / `V0` raw lines on or off, `G,...` store a gate table.

Log fault data (change label, light and setup honestly every time; change `--setup` whenever the panels are moved):
```
python scripts\serial_logger.py --port COM3 --baud 115200 --label healthy  --light sun_clear --setup 1
python scripts\serial_logger.py --port COM3 --baud 115200 --label shading  --light sun_clear --setup 1
python scripts\serial_logger.py --port COM3 --baud 115200 --label soiling  --light sun_clear --setup 1
python scripts\serial_logger.py --port COM3 --baud 115200 --label series_r --light sun_clear --setup 1 --notes "4.7 ohm"
```
For each set-up log at least 6 healthy sweeps first (the first 5 become that set-up's commissioning baseline for the PC analysis).

## I. After real data exists
```
REM 1. calibration: edit scripts\calibration.json with the MEASURED values
notepad scripts\calibration.json

REM 2. gate table: log one sweep with the default ramp, then
python scripts\gate_table.py --sweep data\raw\sweeps_YYYYMMDD_HHMMSS_healthy_s1.csv --ramp-lo 1500 --ramp-hi 3500
REM paste the printed G,... line into the serial terminal, repeat once or twice

REM 3. honest evaluation (needs data from at least 2 set-ups)
python scripts\train_on_real.py
python scripts\train_on_real.py --export
```
`--export` rewrites `firmware_core\iv_tree.h` from your real data. Rebuild the firmware afterwards.

## J. Save and back up (every session)
```
git status
git add .
git commit -m "What I did today"
git log --oneline
conda env export > docs\environment.yml
tar -a -c -f backup.zip scripts data docs plots firmware_core
```

## L. Measurement tools (self-tests need no hardware)
```
python scripts\mqtt_logger.py --selftest
python scripts\cpu_load.py --selftest
python scripts\compare_reference.py --selftest
python scripts\hysteresis.py --selftest
python scripts\results_table.py --selftest
```
With real data:
```
REM count messages at the broker (leave running for the whole test hour, Ctrl+C to summarise)
python scripts\mqtt_logger.py

REM CPU load and sweep time from a logic-analyser CSV (column 0 = time, then channels)
python scripts\cpu_load.py --file data\capture.csv --sweep-col 1 --cpu-col 2

REM accuracy against the rheostat reference (CSV columns V_V and I_A)
python scripts\compare_reference.py --ref data\ref_curve.csv --sweep data\raw\sweeps_....csv --row -1

REM forward (S) and backward (B) sweep logged to two files
python scripts\hysteresis.py --fwd data\raw\sweeps_..._fwd.csv --bwd data\raw\sweeps_..._bwd.csv

REM results table for the report
python scripts\results_table.py --init
notepad results\results.json
python scripts\results_table.py
```
Board commands now: `?`, `C`, `S`, `B` (backward sweep), `V0`/`V1`, `G,...`.

## M. Dashboard, database, alerts (side tool, see docs/SCOPE_NOTE.md)
```
pip install flask
python dashboard\db_test.py
python dashboard\seed_demo.py --selftest
python dashboard\app.py
REM open http://localhost:5000 in a browser; leave this terminal running

REM in another terminal, with the dashboard running: fill it with simulated example data
python dashboard\seed_demo.py --n 3 --live
REM clear the simulated rows before a real demo
python dashboard\seed_demo.py --clear

REM push real logged sweeps into the dashboard as you record them (add this flag to the usual command)
python scripts\serial_logger.py --port COM3 --baud 115200 --label healthy --light sun_clear --setup 1 --dashboard-url http://localhost:5000
```
Telegram/email alerts: copy `dashboard\alerts_config.example.json` to `dashboard\alerts_config.json`, fill it in, restart `app.py`. See `dashboard\README_DASHBOARD.md`. Never commit `alerts_config.json` (it is in `.gitignore`).

## K. When something fails
```
where python
python --version
conda info --envs
dir
type mosquitto.conf
tasklist | findstr mosquitto
```
| Symptom | Check |
|---|---|
| `No module named 'iv_models'` | `dir scripts`: is the file there? |
| `mosquitto is not recognized` | Use the full-path command in F |
| `Address already in use` | A broker already runs: skip Terminal 1 |
| `Published` but the listener is silent | Is Terminal 1 running? Same environment in Terminal 2? |
| `could not open port` | Another program holds the COM port |
| `conda` not recognized | Use **Anaconda Prompt**, not Command Prompt |
Paste the exact error, the command and the output of `dir` when you ask me.
