import paho.mqtt.client as mqtt
import json
import time
from collections import deque

# MQTT Config
BROKER = "mosquitto"
PORT = 1883
TOPIC_SUB = "rawdata/pulse"
TOPIC_PUB = "processeddata/pulse"

# Moving average window
window = deque(maxlen=10)

# Peak detection variables
last_value = 0
threshold = 2000
last_peak_time = 0
bpm = 0


def process_signal(value):
    global last_value, last_peak_time, bpm

    window.append(value)
    avg = sum(window) / len(window)

    current_time = time.time()
    is_peak = False

    if avg > threshold and last_value <= threshold:
        is_peak = True

        if last_peak_time != 0:
            interval = current_time - last_peak_time
            bpm = int(60 / interval)

        last_peak_time = current_time

    last_value = avg

    return avg, bpm, is_peak


# MQTT callbacks
def on_connect(client, userdata, flags, rc):
    print("Connected to MQTT:", rc)
    client.subscribe(TOPIC_SUB)


def on_message(client, userdata, msg):
    try:
        raw_value = int(msg.payload.decode())

        avg, bpm_val, peak = process_signal(raw_value)

        data = {
            "timestamp": time.time(),
            "raw": raw_value,
            "filtered": round(avg, 2),
            "bpm": bpm_val,
            "peak": peak
        }

        payload = json.dumps(data)

        # ✅ Only publish to MQTT
        client.publish(TOPIC_PUB, payload)

        print("Processed:", data)

    except Exception as e:
        print("Error:", e)


# MQTT setup
client = mqtt.Client()
client.on_connect = on_connect
client.on_message = on_message

client.connect(BROKER, PORT, 60)
client.loop_forever()