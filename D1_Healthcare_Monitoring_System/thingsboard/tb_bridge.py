import json
import time
import os
import paho.mqtt.client as mqtt

# ── Local Mosquitto (source) ───────────────────────────────
LOCAL_BROKER   = "mosquitto"
LOCAL_PORT     = 1883
LOCAL_TOPIC    = "processeddata/pulse"

# ── ThingsBoard Cloud (destination) ───────────────────────
TB_HOST        = "demo.thingsboard.io"
TB_PORT        = 1883
TB_ACCESS_TOKEN = os.getenv("TB_ACCESS_TOKEN")  # from .env
TB_TELEMETRY_TOPIC = "v1/devices/me/telemetry"
TB_ATTRIBUTES_TOPIC = "v1/devices/me/attributes"

# ── ThingsBoard MQTT client ────────────────────────────────
tb_client = mqtt.Client(mqtt.CallbackAPIVersion.VERSION2,
                        client_id="tb-bridge")

def connect_tb():
    while True:
        try:
            tb_client.username_pw_set(TB_ACCESS_TOKEN)
            tb_client.connect(TB_HOST, TB_PORT, keepalive=60)
            tb_client.loop_start()

            # Mark device as online
            tb_client.publish(TB_ATTRIBUTES_TOPIC, json.dumps({
                "status": "online",
                "firmware": "1.0.0",
                "pipeline": "mosquitto→kafka→thingsboard"
            }))
            print("ThingsBoard Cloud connected.")
            break
        except Exception as e:
            print(f"TB connection failed: {e} — retrying in 5s...")
            time.sleep(5)

# ── Local MQTT callbacks ───────────────────────────────────
def on_local_connect(client, userdata, flags, rc, properties=None):
    print(f"Local MQTT connected (rc={rc})")
    client.subscribe(LOCAL_TOPIC)
    print(f"Subscribed to {LOCAL_TOPIC}")

def on_local_message(client, userdata, msg):
    try:
        data = json.loads(msg.payload.decode())

        # Forward derived telemetry to ThingsBoard
        tb_client.publish(TB_TELEMETRY_TOPIC, json.dumps({
            "pulse":        data.get("pulse"),
            "blood_oxygen": data.get("blood_oxygen"),
            "temperature":  data.get("temperature"),
            "accel":        data.get("accel", {}),
            "gyro":         data.get("gyro", {}),
            "IsFalling":    data.get("IsFalling"),
            "IsMoving":     data.get("IsMoving"),
            "timestamp":    data.get("timestamp")
        }))

        print(f"→ ThingsBoard: {data}")

    except Exception as e:
        print(f"Bridge error: {e}")

def on_local_disconnect(client, userdata, rc, properties=None, reasonCode=None):
    print("Local MQTT disconnected — reconnecting...")

# ── Local MQTT client ──────────────────────────────────────
local_client = mqtt.Client(mqtt.CallbackAPIVersion.VERSION2,
                           client_id="local-bridge")
local_client.on_connect    = on_local_connect
local_client.on_message    = on_local_message
local_client.on_disconnect = on_local_disconnect

# ── Start ──────────────────────────────────────────────────
if __name__ == "__main__":
    if not TB_ACCESS_TOKEN:
        raise RuntimeError("TB_ACCESS_TOKEN not set in environment.")

    connect_tb()

    while True:
        try:
            local_client.connect(LOCAL_BROKER, LOCAL_PORT, keepalive=60)
            local_client.loop_forever()
        except Exception as e:
            print(f"Local MQTT error: {e} — retrying in 5s...")
            time.sleep(5)