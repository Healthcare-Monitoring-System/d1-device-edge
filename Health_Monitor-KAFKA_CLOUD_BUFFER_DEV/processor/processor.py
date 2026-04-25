import paho.mqtt.client as mqtt
import json
import time
import math
from collections import deque

# MQTT Config
BROKER = "mosquitto"
PORT = 1883
TOPIC_SUB = "sensor/raw"
TOPIC_PUB = "processeddata/pulse"

# SpO2 buffers (2.5 seconds of data at 40Hz)
red_buffer = deque(maxlen=100)
ir_buffer = deque(maxlen=100)

# Moving average windows for Peak detection
long_window = deque(maxlen=40)   # 1 second of data at 40Hz to find DC baseline
bpm_values = deque(maxlen=5)     # Average the last 5 beats for stability

# Peak detection variables
is_above_avg = False
samples_since_last_peak = 0
bpm = 0

def process_peak(value):
    global bpm, is_above_avg, samples_since_last_peak
    
    samples_since_last_peak += 1

    # Must wait for finger to be clearly present
    if value < 50000:
        long_window.clear()
        bpm_values.clear()
        samples_since_last_peak = 0
        bpm = 0
        return 0

    long_window.append(value)
    
    # Wait until we have exactly 1 full second
    if len(long_window) < 40:
        return bpm

    # DC Baseline
    avg = sum(long_window) / len(long_window)
    
    # In PPG, more blood = darker = lower IR value.
    inverted_signal = -value
    inverted_avg = -avg
    
    # If the pulse dips suddenly by a threshold (approximate noise guard)
    if inverted_signal > (inverted_avg + 40) and not is_above_avg:
        is_above_avg = True
        
        # Calculate interval based absolutely on the Arduino's 25ms physics tick
        interval = samples_since_last_peak * 0.025
        
        # Only accept beats that map to 40 - 150 BPM
        if 0.333 < interval < 1.5: 
            raw_bpm = int(60 / interval)
            bpm_values.append(raw_bpm)
            bpm = sum(bpm_values) // len(bpm_values)
            
        samples_since_last_peak = 0
        
    elif inverted_signal < inverted_avg:
        is_above_avg = False

    return bpm

def process_spo2(red, ir):
    # Finger detect
    if ir < 50000 or red < 50000:
        red_buffer.clear()
        ir_buffer.clear()
        return 0.0

    red_buffer.append(red)
    ir_buffer.append(ir)

    if len(red_buffer) < 100:
        return 0.0

    # AC/DC math
    red_ac = max(red_buffer) - min(red_buffer)
    red_dc = sum(red_buffer) / len(red_buffer)
    
    ir_ac = max(ir_buffer) - min(ir_buffer)
    ir_dc = sum(ir_buffer) / len(ir_buffer)

    if ir_ac == 0 or ir_dc == 0 or red_dc == 0:
        return 0.0

    ratio = (red_ac / red_dc) / (ir_ac / ir_dc)
    
    # Industry standard empirical SpO2 formula
    spo2 = 110.0 - (25.0 * ratio)

    # Output clamped to physiological limits (90-100%)
    return round(max(90.0, min(100.0, spo2)), 2)

def detect_movement(accel, gyro):
    ax = accel.get("x", 0)
    ay = accel.get("y", 0)
    az = accel.get("z", 0)

    gx = gyro.get("x", 0)
    gy = gyro.get("y", 0)
    gz = gyro.get("z", 0)

    mag_accel = math.sqrt(ax**2 + ay**2 + az**2)
    mag_gyro = math.sqrt(gx**2 + gy**2 + gz**2)

    is_falling = bool(mag_accel < 5000)
    is_moving = bool(abs(mag_accel - 16384) > 4000 or mag_gyro > 200)

    return is_falling, is_moving

# MQTT callbacks
def on_connect(client, userdata, flags, rc):
    print("Connected to MQTT:", rc)
    client.subscribe(TOPIC_SUB)

def on_message(client, userdata, msg):
    try:
        raw_json = json.loads(msg.payload.decode())
        
        ir_value = raw_json.get("ir", 0)
        red_value = raw_json.get("red", 0)
        temperature = raw_json.get("temperature", 0.0)
        accel = raw_json.get("accel", {})
        gyro = raw_json.get("gyro", {})

        # Calculate metrics
        bpm_val = process_peak(ir_value)
        spo2_val = process_spo2(red_value, ir_value)
        is_falling, is_moving = detect_movement(accel, gyro)

        # Added logic to suppress 0-value noise:
        if ir_value < 50000:
            bpm_val = 0
            spo2_val = 0

        data = {
            "timestamp": time.time(),
            "device_id": raw_json.get("device_id", "unknown"),
            "pulse": bpm_val,
            "blood_oxygen": spo2_val,
            "temperature": temperature,
            "accel": accel,
            "gyro": gyro,
            "IsFalling": is_falling,
            "IsMoving": is_moving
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



# import paho.mqtt.client as mqtt
# import json
# import time
# import math
# from collections import deque

# # MQTT Config
# BROKER = "mosquitto"
# PORT = 1883
# TOPIC_SUB = "sensor/raw"
# TOPIC_PUB = "processeddata/pulse"

# # SpO2 buffers (2.5 seconds of data at 40Hz)
# red_buffer = deque(maxlen=100)
# ir_buffer = deque(maxlen=100)

# # Moving average windows for Peak detection
# long_window = deque(maxlen=40)   # 1 second of data at 40Hz to find DC baseline
# bpm_values = deque(maxlen=5)     # Average the last 5 beats for stability

# # Peak detection variables
# is_above_avg = False
# samples_since_last_peak = 0
# bpm = 0

# def process_peak(value):
#     global bpm, is_above_avg, samples_since_last_peak
    
#     samples_since_last_peak += 1

#     # Must wait for finger to be clearly present
#     if value < 50000:
#         long_window.clear()
#         bpm_values.clear()
#         samples_since_last_peak = 0
#         bpm = 0
#         return 0

#     long_window.append(value)
    
#     # Wait until we have exactly 1 full second
#     if len(long_window) < 40:
#         return bpm

#     # DC Baseline
#     avg = sum(long_window) / len(long_window)
    
#     # In PPG, more blood = darker = lower IR value.
#     inverted_signal = -value
#     inverted_avg = -avg
    
#     # If the pulse dips suddenly by a threshold (approximate noise guard)
#     if inverted_signal > (inverted_avg + 40) and not is_above_avg:
#         is_above_avg = True
        
#         # Calculate interval based absolutely on the Arduino's 25ms physics tick
#         interval = samples_since_last_peak * 0.025
        
#         # Only accept beats that map to 40 - 150 BPM
#         if 0.333 < interval < 1.5: 
#             raw_bpm = int(60 / interval)
#             bpm_values.append(raw_bpm)
#             bpm = sum(bpm_values) // len(bpm_values)
            
#         samples_since_last_peak = 0
        
#     elif inverted_signal < inverted_avg:
#         is_above_avg = False

#     return bpm

# def process_spo2(red, ir):
#     # Finger detect
#     if ir < 50000 or red < 50000:
#         red_buffer.clear()
#         ir_buffer.clear()
#         return 0.0

#     red_buffer.append(red)
#     ir_buffer.append(ir)

#     if len(red_buffer) < 100:
#         return 0.0

#     # AC/DC math
#     red_ac = max(red_buffer) - min(red_buffer)
#     red_dc = sum(red_buffer) / len(red_buffer)
    
#     ir_ac = max(ir_buffer) - min(ir_buffer)
#     ir_dc = sum(ir_buffer) / len(ir_buffer)

#     if ir_ac == 0 or ir_dc == 0 or red_dc == 0:
#         return 0.0

#     ratio = (red_ac / red_dc) / (ir_ac / ir_dc)
    
#     # Industry standard empirical SpO2 formula
#     spo2 = 110.0 - (25.0 * ratio)

#     # Output clamped to physiological limits (90-100%)
#     return round(max(90.0, min(100.0, spo2)), 2)

# def detect_movement(accel, gyro):
#     ax = accel.get("x", 0)
#     ay = accel.get("y", 0)
#     az = accel.get("z", 0)

#     gx = gyro.get("x", 0)
#     gy = gyro.get("y", 0)
#     gz = gyro.get("z", 0)

#     mag_accel = math.sqrt(ax**2 + ay**2 + az**2)
#     mag_gyro = math.sqrt(gx**2 + gy**2 + gz**2)

#     is_falling = bool(mag_accel < 5000)
#     is_moving = bool(abs(mag_accel - 16384) > 4000 or mag_gyro > 200)

#     return is_falling, is_moving

# # MQTT callbacks
# def on_connect(client, userdata, flags, rc):
#     print("Connected to MQTT:", rc)
#     client.subscribe(TOPIC_SUB)

# def on_message(client, userdata, msg):
#     try:
#         raw_json = json.loads(msg.payload.decode())
        
#         ir_value = raw_json.get("ir", 0)
#         red_value = raw_json.get("red", 0)
#         temperature = raw_json.get("temperature", 0.0)
#         accel = raw_json.get("accel", {})
#         gyro = raw_json.get("gyro", {})

#         bpm_val = process_peak(ir_value)
#         spo2_val = process_spo2(red_value, ir_value)
#         is_falling, is_moving = detect_movement(accel, gyro)

#         data = {
#             "timestamp": time.time(),
#             "device_id": raw_json.get("device_id", "unknown"),
#             "pulse": bpm_val,
#             "blood_oxygen": spo2_val,
#             "temperature": temperature,
#             "accel": accel,
#             "gyro": gyro,
#             "IsFalling": is_falling,
#             "IsMoving": is_moving
#         }

#         payload = json.dumps(data)

#         # ✅ Only publish to MQTT
#         client.publish(TOPIC_PUB, payload)
#         print("Processed:", data)

#     except Exception as e:
#         print("Error:", e)

# # MQTT setup
# client = mqtt.Client()
# client.on_connect = on_connect
# client.on_message = on_message

# client.connect(BROKER, PORT, 60)
# client.loop_forever()


















# import paho.mqtt.client as mqtt
# import json
# import time
# from collections import deque

# # MQTT Config
# BROKER = "mosquitto"
# PORT = 1883
# TOPIC_SUB = "sensor/raw"
# TOPIC_PUB = "processeddata/pulse"

# # Moving average window
# window = deque(maxlen=10)

# # Peak detection variables
# last_value = 0
# threshold = 2000
# last_peak_time = 0
# bpm = 0


# def process_signal(value):
#     global last_value, last_peak_time, bpm

#     window.append(value)
#     avg = sum(window) / len(window)

#     current_time = time.time()
#     is_peak = False

#     if avg > threshold and last_value <= threshold:
#         is_peak = True

#         if last_peak_time != 0:
#             interval = current_time - last_peak_time
#             bpm = int(60 / interval)

#         last_peak_time = current_time

#     last_value = avg

#     return avg, bpm, is_peak


# # MQTT callbacks
# def on_connect(client, userdata, flags, rc):
#     print("Connected to MQTT:", rc)
#     client.subscribe(TOPIC_SUB)


# def on_message(client, userdata, msg):
#     try:
#         # Parse entire incoming JSON object
#         raw_json = json.loads(msg.payload.decode())
        
#         # Use IR signal for peak/heartrate detection
#         ir_value = raw_json.get("ir", 0)

#         avg, bpm_val, peak = process_signal(ir_value)

#         # Build fully qualified payload with both raw context and processed findings
#         data = {
#             "timestamp": time.time(),
#             "device_id": raw_json.get("device_id", "unknown"),
#             "ir_raw": ir_value,
#             "ir_filtered": round(avg, 2),
#             "bpm": bpm_val,
#             "peak": peak,
#             "red": raw_json.get("red", 0),
#             "temperature": raw_json.get("temperature", 0.0),
#             "accel": raw_json.get("accel", {}),
#             "gyro": raw_json.get("gyro", {})
#         }

#         payload = json.dumps(data)

#         # ✅ Only publish to MQTT
#         client.publish(TOPIC_PUB, payload)

#         print("Processed:", data)

#     except Exception as e:
#         print("Error:", e)


# # MQTT setup
# client = mqtt.Client()
# client.on_connect = on_connect
# client.on_message = on_message

# client.connect(BROKER, PORT, 60)
# client.loop_forever()