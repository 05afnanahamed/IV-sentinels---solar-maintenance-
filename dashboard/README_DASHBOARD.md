# Dashboard, website, database and alerts

This is a **viewer and alert sender** that sits beside the project. It is not required by the VLSID contest
(see the scope note in `docs/SCOPE_NOTE.md`) but it gives you something to show on a screen and a way to get a
phone notification when the diagnosis changes.

## What it is

* **Database** = `data/ivsentinel.db`, a single SQLite file (`dashboard/db.py`). No server to install.
* **Website/dashboard** = `dashboard/app.py` (a small Flask web server) plus `dashboard/static/index.html`
  (one page, plain HTML/CSS/JS, no build step). It shows the current diagnosis, the latest I-V curve, recent
  status messages, the message-rate numbers for the "10x" claim, and the alert log.
* **Alert system** = `dashboard/alerts.py`. Always prints to the console and saves to the database. Optionally
  also sends a Telegram message and/or an email, if you configure them.

## Install (once)

```
conda activate ivsentinel
pip install flask
```

## Run it

```
python dashboard\app.py
```

Open http://localhost:5000 in a browser. Leave the Mosquitto broker (`mosquitto.conf`, see `docs/ALL_COMMANDS.md`
section F) running at the same time: the dashboard listens to the same broker the board publishes to.

## Try it without any hardware (cold demo / dry run)

```
python dashboard\seed_demo.py --n 3 --live
```

This writes SIMULATED example sweeps, clearly marked `source: sim` in the dashboard (a grey "sim" badge), so
they can never be mistaken for real measurements. Clear them before a real demo:

```
python dashboard\seed_demo.py --clear
```

## Connect the real board's data

* **Status messages (healthy/soiling/shading/series_r, change/heartbeat):** these arrive automatically, because
  the dashboard subscribes to the same MQTT broker as the board.
* **Full sweeps (for the curve view and the sweeps table):** run `serial_logger.py` as usual, with one extra flag:

```
python scripts\serial_logger.py --port COM3 --baud 115200 --label healthy --light sun_clear --setup 1 --dashboard-url http://localhost:5000
```

If the dashboard is not running, the logger still saves the CSV as normal; the push is best-effort only.

## Alerts: Telegram (free, about 5 minutes)

1. In Telegram, message **@BotFather**, send `/newbot`, follow the prompts. It gives you a **token**.
2. Message your new bot anything once (so it can reply to you), then open
   `https://api.telegram.org/bot<token>/getUpdates` in a browser and find your **chat id** in the reply.
3. Copy `dashboard/alerts_config.example.json` to `dashboard/alerts_config.json` and fill in `telegram.token`
   and `telegram.chat_id`. **Never commit this file** (it is in `.gitignore`).
4. Restart `app.py`. A real diagnosis change now also reaches your phone.

## Alerts: email (optional)

Fill in the `email` block of `alerts_config.json` (an app password is usually needed, not your normal password).
WhatsApp and SMS need a paid provider and are not included.

## Self-tests (no hardware, no Flask server needed)

```
python dashboard\db_test.py
python dashboard\seed_demo.py --selftest
```

## Honest status

Built and smoke-tested on a PC: the server starts, the API accepts and returns sweeps, the demo seeder works,
the alert cooldown logic is correct. **Never tested with the real broker, the real board, or a real Telegram
bot token.** Test all three before you rely on it for the demo video.
