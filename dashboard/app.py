"""
app.py - the website/dashboard server. Serves the live dashboard, a JSON API, and runs the alert system.

It is a VIEWER into the SQLite database (db.py). It does not replace serial_logger.py or the MQTT broker;
it listens to the same broker the board publishes to, and stores what it hears.

RUN:
  python dashboard\app.py
  then open http://localhost:5000 in a browser

CONFIG: copy alerts_config.example.json to alerts_config.json and fill in only the channels you want
(Telegram and/or email). That file is in .gitignore: never commit real tokens or passwords.

STATUS: written and smoke-tested with a fake publisher. Needs the real MQTT broker and real board data to
be meaningful; until then its dashboard shows simulated/example data only, clearly labelled as such.
"""
import json, threading, time
from pathlib import Path
from flask import Flask, jsonify, request, send_from_directory

from db import DB
from alerts import Alerter, describe

ROOT = Path(__file__).resolve().parent
PROJECT_ROOT = ROOT.parent
DB_PATH = PROJECT_ROOT / "data" / "ivsentinel.db"
CONFIG_PATH = ROOT / "alerts_config.json"
MQTT_HOST, MQTT_PORT, MQTT_TOPIC = "localhost", 1883, "ivsentinel/#"
BASELINE_MSG_PER_HOUR = 120.0            # one message every 30 s: the figure the 10x claim is measured against

DB_PATH.parent.mkdir(parents=True, exist_ok=True)
db = DB(DB_PATH)
alerter = Alerter(db, CONFIG_PATH if CONFIG_PATH.exists() else None)
app = Flask(__name__, static_folder=str(ROOT / "static"))

mqtt_status = {"connected": False, "last_error": "", "last_message_ts": None}


def start_mqtt_listener():
    """Runs forever in a background thread. If the broker is unreachable it retries every 5 s; the
    dashboard still works (it just shows no live data, clearly marked disconnected)."""
    try:
        import paho.mqtt.client as mqtt
    except ImportError:
        mqtt_status["last_error"] = "paho-mqtt not installed in this environment"
        return

    def on_connect(client, userdata, flags, rc, properties=None):
        mqtt_status["connected"] = (rc == 0)
        if rc != 0:
            mqtt_status["last_error"] = f"broker connect failed, rc={rc}"
        client.subscribe(MQTT_TOPIC)

    def on_disconnect(client, userdata, rc, properties=None, *a):
        mqtt_status["connected"] = False

    def on_message(client, userdata, msg):
        text = msg.payload.decode(errors="replace")
        db.add_event(msg.topic, text, source="real")
        mqtt_status["last_message_ts"] = time.time()
        try:
            j = json.loads(text)
        except ValueError:
            j = {}
        if j.get("kind") == "change":
            level = "critical" if j.get("state") in ("soiling", "shading", "series_r") else "info"
            isc_rel = (j.get("isc_rel_x1000") or 1000) / 1000.0
            alerter.send(level, describe(j.get("state", ""), isc_rel), key=j.get("state"))

    try:
        client = mqtt.Client(mqtt.CallbackAPIVersion.VERSION2)
    except AttributeError:
        client = mqtt.Client()
    client.on_connect, client.on_disconnect, client.on_message = on_connect, on_disconnect, on_message
    while True:
        try:
            client.connect(MQTT_HOST, MQTT_PORT, keepalive=30)
            client.loop_forever()
        except Exception as e:
            mqtt_status["connected"] = False
            mqtt_status["last_error"] = str(e)
            time.sleep(5)


@app.get("/")
def index():
    return send_from_directory(ROOT / "static", "index.html")


@app.get("/api/status")
def api_status():
    latest = db.latest_event()
    first_ts = db.first_event_ts()
    hours = max((time.time() - first_ts) / 3600.0, 1e-6) if first_ts else 0
    n = db.count_events(since_ts=first_ts or 0)
    return jsonify({
        "mqtt": mqtt_status,
        "latest_state": latest["state"] if latest else None,
        "latest_text": describe(latest["state"], latest["isc_rel"]) if latest else None,
        "latest_ts": latest["ts"] if latest else None,
        "messages_total": n, "hours_observed": round(hours, 3),
        "messages_per_hour": round(n / hours, 2) if hours > 0 else None,
        "baseline_per_hour": BASELINE_MSG_PER_HOUR,
        "reduction_x": round(BASELINE_MSG_PER_HOUR / (n / hours), 1) if hours > 0 and n > 0 else None,
        "note": "Real only if mqtt.connected is true and messages come from the real board, not fake_board.py.",
    })


@app.get("/api/events")
def api_events():
    return jsonify(db.events(limit=int(request.args.get("limit", 50))))


@app.get("/api/sweeps")
def api_sweeps():
    return jsonify(db.sweeps(limit=int(request.args.get("limit", 20))))


@app.get("/api/sweep/latest")
def api_sweep_latest():
    s = db.latest_sweep()
    if not s:
        return jsonify(None)
    s["v"] = json.loads(s.pop("v_json")); s["i"] = json.loads(s.pop("i_json"))
    return jsonify(s)


@app.get("/api/alerts")
def api_alerts():
    return jsonify(db.alerts(limit=int(request.args.get("limit", 30))))


@app.post("/api/sweep")
def api_add_sweep():
    """Lets serial_logger.py (or anything else) push a sweep in here as it is recorded. Optional: the
    dashboard also works purely as an MQTT viewer without this."""
    d = request.get_json(force=True)
    return jsonify({"id": db.add_sweep(d)})


if __name__ == "__main__":
    threading.Thread(target=start_mqtt_listener, daemon=True).start()
    app.run(host="0.0.0.0", port=5000, debug=False)
