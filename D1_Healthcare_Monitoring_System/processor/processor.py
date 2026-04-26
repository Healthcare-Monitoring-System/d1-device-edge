import paho.mqtt.client as mqtt
import json
import time
import math
from collections import deque

# ================================
# CONFIGURATION
# ================================
MQTT_BROKER = "mosquitto"
MQTT_PORT   = 1883
TOPIC_SUB   = "sensor/raw"
TOPIC_PUB   = "processeddata/pulse"

# ================================
# SIGNAL PROCESSING BUFFERS
# ================================
red_buffer = deque(maxlen=50)
ir_buffer  = deque(maxlen=50)
long_window = deque(maxlen=40)
bpm_values  = deque(maxlen=5)

# Physiological Calculation State
is_above_avg = False
samples_since_last_peak = 0
current_bpm  = 0
current_spo2 = 0.0

# Movement Detection State
prev_accel = {"x": None, "y": None, "z": None}
prev_gyro  = {"x": None, "y": None, "z": None}

# Thresholds
ACCEL_THRESHOLDS = {"x": 800,   "y": 600,   "z": 3000}
GYRO_THRESHOLDS  = {"x": 10000, "y": 15000, "z": 15000}

# Rate Control
last_publish_time = 0

# ================================
# CORE ALGORITHMS
# ================================

def process_peak(value):
    """
    Detects peaks in the IR signal and calculates BPM.
    Based on 40Hz sampling (25ms per sample).
    """
    global current_bpm, is_above_avg, samples_since_last_peak

    samples_since_last_peak += 1

    # Finger detect (signal must be strong enough)
    if value < 50000:
        long_window.clear()
        bpm_values.clear()
        samples_since_last_peak = 0
        current_bpm = 0
        return 0

    long_window.append(value)
    if len(long_window) < 40:
        return current_bpm

    avg = sum(long_window) / len(long_window)

    # Simple peak detection with hysteresis
    if value > avg + 40 and not is_above_avg:
        is_above_avg = True

        interval = samples_since_last_peak * 0.025 # 25ms tick
        if 0.333 < interval < 1.5:  # 40 - 180 BPM range
            raw_bpm = int(60 / interval)
            bpm_values.append(raw_bpm)
            current_bpm = sum(bpm_values) // len(bpm_values)

        samples_since_last_peak = 0

    elif value < avg:
        is_above_avg = False

    return current_bpm


def process_spo2(red, ir):
    """
    Calculates SpO2 using AC/DC ratio.
    """
    if ir < 50000 or red < 50000:
        red_buffer.clear()
        ir_buffer.clear()
        return 0.0

    red_buffer.append(red)
    ir_buffer.append(ir)

    if len(red_buffer) < 50:
        return 0.0

    red_ac = max(red_buffer) - min(red_buffer)
    red_dc = sum(red_buffer) / len(red_buffer)
    ir_ac  = max(ir_buffer) - min(ir_buffer)
    ir_dc  = sum(ir_buffer) / len(ir_buffer)

    if ir_ac == 0 or ir_dc == 0 or red_dc == 0:
        return 0.0

    ratio = (red_ac / red_dc) / (ir_ac / ir_dc)
    spo2  = 110.0 - (25.0 * ratio)

    return round(max(90.0, min(100.0, spo2)), 2)


def detect_movement(accel, gyro):
    """
    Detects sudden changes in acceleration and orientation.
    """
    global prev_accel, prev_gyro

    is_moving = False
    is_falling = False

    # Check Acceleration Deltas (Moving)
    if all(prev_accel[ax] is not None for ax in "xyz"):
        for ax in "xyz":
            delta = abs(accel.get(ax, 0) - prev_accel[ax])
            if delta >= ACCEL_THRESHOLDS[ax]:
                is_moving = True
                break

    # Check Gyro Deltas (Falling/Impact)
    if all(prev_gyro[ax] is not None for ax in "xyz"):
        for ax in "xyz":
            delta = abs(gyro.get(ax, 0) - prev_gyro[ax])
            if delta >= GYRO_THRESHOLDS[ax]:
                is_falling = True
                break

    # Update state for next sample
    for ax in "xyz":
        prev_accel[ax] = accel.get(ax, 0)
        prev_gyro[ax]  = gyro.get(ax, 0)

    return is_falling, is_moving


# ================================
# MQTT HANDLERS
# ================================

def on_connect(client, userdata, flags, rc):
    print(f"Connected to MQTT Broker with result code {rc}")
    client.subscribe(TOPIC_SUB)


def on_message(client, userdata, msg):
    global last_publish_time, current_spo2

    try:
        payload = json.loads(msg.payload.decode())
        
        # 1. Direct Sensor Extraction
        ir          = payload.get("ir", 0)
        red         = payload.get("red", 0)
        temperature = payload.get("temperature", 0.0)
        accel       = payload.get("accel", {})
        gyro        = payload.get("gyro", {})
        device_id   = payload.get("device_id", "unknown")

        # 2. Sequential Signal Processing (Must happen for EVERY 40Hz sample)
        bpm_val               = process_peak(ir)
        current_spo2          = process_spo2(red, ir)
        is_falling, is_moving = detect_movement(accel, gyro)

        # 3. Throttled Publishing (Exactly 1Hz)
        now = time.time()
        if now - last_publish_time >= 1.0:
            last_publish_time = now

            data = {
                "timestamp":    now,
                "device_id":    device_id,
                "pulse":        bpm_val,
                "blood_oxygen": current_spo2,
                "temperature":  temperature,
                "accel":        accel,
                "gyro":         gyro,
                "IsFalling":    is_falling,
                "IsMoving":     is_moving
            }

            client.publish(TOPIC_PUB, json.dumps(data))
            print(f"Published to Kafka/MQTT (1Hz): {data}")

    except Exception as e:
        print(f"Detailed processing error: {e}")


# ================================
# MAIN ENTRY
# ================================

if __name__ == "__main__":
    client = mqtt.Client()
    client.on_connect = on_connect
    client.on_message = on_message

    print(f"Connecting to {MQTT_BROKER}:{MQTT_PORT}...")
    client.connect(MQTT_BROKER, MQTT_PORT, 60)
    
    # loop_forever handles reconnection and event processing automatically
    client.loop_forever()