import json
import time
import paho.mqtt.client as mqtt

client = mqtt.Client(mqtt.CallbackAPIVersion.VERSION2)
client.connect("localhost", 1883, keepalive=60)
payload = json.dumps({"device": "iv-sentinel", "status": "ok", "ts": int(time.time())})
client.publish("ivsentinel/test", payload, qos=0)
print("Published:", payload)
client.disconnect()
