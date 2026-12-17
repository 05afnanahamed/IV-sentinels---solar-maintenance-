"""
mqtt_logger.py - listen to the board's MQTT messages, save every one to CSV, and count them for the "10x fewer
transmissions" claim. The CSV is the raw evidence (the broker's view of what really arrived).

  python scripts\\mqtt_logger.py                      listen on localhost:1883, topic ivsentinel/#  (Ctrl+C to stop and summarise)
  python scripts\\mqtt_logger.py --host 192.168.1.5   another broker address
  python scripts\\mqtt_logger.py --selftest           check the counting logic with made-up data

HONEST COUNTING: state the scenario next to the number (hours observed, how many faults you injected).
Baseline = one message every 30 s = 120 per hour.
"""
import argparse, csv, json, time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


def summarize(rows, duration_s, baseline_period_s=30.0):
    n = len(rows)
    hours = duration_s / 3600.0
    per_hour = n / hours if hours > 0 else float("nan")
    base = 3600.0 / baseline_period_s
    return dict(messages=n,
                changes=sum(1 for r in rows if r.get("kind") == "change"),
                heartbeats=sum(1 for r in rows if r.get("kind") == "heartbeat"),
                hours=hours, per_hour=per_hour, baseline_per_hour=base,
                reduction=(base / per_hour) if per_hour and per_hour > 0 else float("inf"))


def print_summary(s):
    print(f"\nmessages {s['messages']} ({s['changes']} change, {s['heartbeats']} heartbeat) in {s['hours']:.2f} h")
    print(f"rate {s['per_hour']:.1f} per hour; baseline {s['baseline_per_hour']:.0f} per hour; reduction {s['reduction']:.1f}x")
    print("State the scenario with this number: hours observed, faults injected, heartbeat period.")


def selftest():
    rows = [{"kind": "change"}] * 4 + [{"kind": "heartbeat"}] * 6          # 10 messages in one hour
    s = summarize(rows, 3600)
    assert s["messages"] == 10 and abs(s["reduction"] - 12.0) < 1e-9, s
    s2 = summarize([{"kind": "heartbeat"}] * 16, 3600)                       # 5-minute heartbeat case
    assert abs(s2["reduction"] - 7.5) < 1e-9, s2
    print("mqtt_logger selftest OK: 10 msgs/h = 12x; 16 msgs/h = 7.5x (misses 10x)")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--host", default="localhost"); ap.add_argument("--port", type=int, default=1883)
    ap.add_argument("--topic", default="ivsentinel/#"); ap.add_argument("--selftest", action="store_true")
    a = ap.parse_args()
    if a.selftest:
        return selftest()

    import paho.mqtt.client as mqtt
    out_dir = ROOT / "data" / "mqtt_logs"; out_dir.mkdir(parents=True, exist_ok=True)
    path = out_dir / f"mqtt_{time.strftime('%Y%m%d_%H%M%S')}.csv"
    fh = open(path, "w", newline=""); w = csv.writer(fh)
    w.writerow(["wall_time", "topic", "state", "kind", "payload"])
    rows, t0 = [], time.time()

    def on_message(client, userdata, msg):
        payload = msg.payload.decode(errors="replace")
        try:
            j = json.loads(payload)
        except ValueError:
            j = {}
        row = {"state": j.get("state", ""), "kind": j.get("kind", "")}
        rows.append(row)
        w.writerow([time.strftime("%H:%M:%S"), msg.topic, row["state"], row["kind"], payload]); fh.flush()
        print(f"[{len(rows)}] {msg.topic} {payload}")

    try:
        c = mqtt.Client(mqtt.CallbackAPIVersion.VERSION2)
    except AttributeError:                                  # older paho
        c = mqtt.Client()
    c.on_message = on_message
    c.connect(a.host, a.port)
    c.subscribe(a.topic)
    print(f"listening on {a.host}:{a.port} topic {a.topic}; saving to {path}; Ctrl+C to stop")
    try:
        c.loop_forever()
    except KeyboardInterrupt:
        pass
    fh.close()
    print_summary(summarize(rows, time.time() - t0))


if __name__ == "__main__":
    main()
