import json
import time
import os
import paho.mqtt.client as mqtt

# ── Local Mosquitto (source) ───────────────────────────────────────────────────
LOCAL_BROKER = "mosquitto"
LOCAL_PORT   = 1883
LOCAL_TOPIC  = "processeddata/pulse"

# ── ThingsBoard Cloud (destination) ───────────────────────────────────────────
TB_HOST              = "thingsboard.cloud"
TB_PORT              = 1883
TB_ACCESS_TOKEN      = os.getenv("TB_ACCESS_TOKEN")   # from .env / environment
TB_TELEMETRY_TOPIC   = "v1/devices/me/telemetry"
TB_ATTRIBUTES_TOPIC  = "v1/devices/me/attributes"

# ── Static device attributes (sent once on connect) ───────────────────────────
DEVICE_ATTRIBUTES = {
    "firmware"          : "1.0.0",
    "module"            : "D1 Device & Edge",
    "project"           : "Healthcare Monitoring System",
    "pipeline"          : "esp32→mosquitto→processor→thingsboard",
    "supported_sensors" : ["MAX30102", "DS18B20", "MPU6050"],
}

# ── Per-device lifecycle state ─────────────────────────────────────────────────
# Keyed by device_id so the bridge can track multiple devices at once.
device_registry = {}

def _init_device(device_id: str) -> dict:
    """Return a fresh lifecycle record for a new device."""
    now = time.time()
    return {
        "packet_count" : 0,
        "error_count"  : 0,
        "first_seen"   : now,
        "last_seen"    : now,
    }

def _get_or_create(device_id: str) -> dict:
    if device_id not in device_registry:
        device_registry[device_id] = _init_device(device_id)
        print(f"[REGISTRY] New device registered: {device_id}")
    return device_registry[device_id]

# ── Sensor health evaluation ───────────────────────────────────────────────────
def get_sensor_status(data: dict) -> dict:
    """
    Evaluate each sensor independently and return a dict of status strings.
    Status is "working" unless a fault condition is detected.
    """
    pulse         = data.get("pulse")
    blood_oxygen  = data.get("blood_oxygen")
    temperature   = data.get("temperature")
    accel         = data.get("accel")
    gyro          = data.get("gyro")

    # Heart-rate sensor (MAX30102 pulse channel)
    if pulse is None or pulse == 0 or pulse < 30 or pulse > 220:
        heart_rate_status = "faulty"
    else:
        heart_rate_status = "working"

    # SpO2 sensor (MAX30102 SpO2 channel)
    if blood_oxygen is None or blood_oxygen == 0 or blood_oxygen < 70 or blood_oxygen > 100:
        spo2_status = "faulty"
    else:
        spo2_status = "working"

    # Temperature sensor (DS18B20)
    if temperature is None or temperature < 25 or temperature > 45 or temperature == -127:
        temp_status = "faulty"
    else:
        temp_status = "working"

    # Motion sensor (MPU6050) — both accel and gyro must be dicts
    if not isinstance(accel, dict) or not isinstance(gyro, dict):
        motion_status = "faulty"
    else:
        motion_status = "working"

    return {
        "heart_rate_sensor_status" : heart_rate_status,
        "spo2_sensor_status"       : spo2_status,
        "temp_sensor_status"       : temp_status,
        "motion_sensor_status"     : motion_status,
    }

# ── Alert / derived values ─────────────────────────────────────────────────────
def get_alert_values(data: dict) -> dict:
    """Compute alert flags and movement status from the payload."""
    pulse        = data.get("pulse")
    blood_oxygen = data.get("blood_oxygen")
    temperature  = data.get("temperature")
    is_falling   = data.get("IsFalling", False)
    is_moving    = data.get("IsMoving", False)

    # Abnormal vitals — prototype thresholds
    abnormal = False
    if pulse is not None and (pulse < 50 or pulse > 120):
        abnormal = True
    if blood_oxygen is not None and blood_oxygen < 94:
        abnormal = True
    if temperature is not None and (temperature > 37.5 or temperature < 35):
        abnormal = True

    return {
        "fall_alert"      : bool(is_falling),
        "movement_status" : "moving" if is_moving else "not_moving",
        "abnormal_vitals" : abnormal,
    }

# ── Lifecycle telemetry builder ────────────────────────────────────────────────
def build_lifecycle_telemetry(data: dict, sensor_status: dict, alerts: dict) -> dict:
    """
    Combine vitals, sensor health, alerts, and lifecycle counters
    into a single telemetry payload for ThingsBoard.
    """
    device_id = data.get("device_id", "unknown")
    state     = _get_or_create(device_id)

    now                    = time.time()
    state["packet_count"] += 1
    state["last_seen"]     = now

    # patient_id derived from device_id
    #   "device_1"  →  "patient_device_1"
    #   "001"       →  "patient_001"
    patient_id = f"patient_{device_id}"

    # Determine overall device health
    any_faulty    = any(v == "faulty" for v in sensor_status.values())
    device_health = "faulty" if any_faulty else "working"

    operating_duration = now - state["first_seen"]   # seconds since first packet
    uptime_seconds     = operating_duration           # same reference in this bridge

    telemetry = {
        # ── Core vitals ────────────────────────────────────────────────
        "pulse"        : data.get("pulse"),
        "blood_oxygen" : data.get("blood_oxygen"),
        "temperature"  : data.get("temperature"),
        "accel"        : data.get("accel", {}),
        "gyro"         : data.get("gyro", {}),
        "IsFalling"    : data.get("IsFalling"),
        "IsMoving"     : data.get("IsMoving"),
        "timestamp"    : data.get("timestamp"),
        # ── Device identity ─────────────────────────────────────────────
        "device_id"    : device_id,
        "patient_id"   : patient_id,
        # ── Lifecycle ────────────────────────────────────────────────────
        "device_status"              : "online",
        "device_health"              : device_health,
        "data_transfer_status"       : "active",
        "packet_count"               : state["packet_count"],
        "error_count"                : state["error_count"],
        "first_seen"                 : state["first_seen"],
        "last_seen"                  : state["last_seen"],
        "operating_duration_seconds" : round(operating_duration, 1),
        "uptime_seconds"             : round(uptime_seconds, 1),
        "mqtt_source_status"         : "receiving",
        # ── Sensor health ────────────────────────────────────────────────
        **sensor_status,
        # ── Alerts ───────────────────────────────────────────────────────
        **alerts,
    }
    return telemetry

# ── Publish static attributes (once per connection) ───────────────────────────
_attributes_published = False

def publish_attributes_once():
    """Publish static device attributes to ThingsBoard exactly once per run."""
    global _attributes_published
    if _attributes_published:
        return
    result = tb_client.publish(TB_ATTRIBUTES_TOPIC, json.dumps(DEVICE_ATTRIBUTES))
    if result.rc == mqtt.MQTT_ERR_SUCCESS:
        _attributes_published = True
        print(f"[ATTRIBUTES] Published static attributes: {DEVICE_ATTRIBUTES}")
    else:
        print(f"[ATTRIBUTES] Failed to publish attributes (rc={result.rc})")

# ── ThingsBoard MQTT client ────────────────────────────────────────────────────
tb_client = mqtt.Client(
    mqtt.CallbackAPIVersion.VERSION2,
    client_id="tb-bridge"
)

def connect_tb():
    """Connect to ThingsBoard Cloud with retry loop."""
    while True:
        try:
            tb_client.username_pw_set(TB_ACCESS_TOKEN)
            tb_client.connect(TB_HOST, TB_PORT, keepalive=60)
            tb_client.loop_start()
            publish_attributes_once()
            print("[TB] ThingsBoard Cloud connected.")
            break
        except Exception as e:
            print(f"[TB] Connection failed: {e} — retrying in 5s...")
            time.sleep(5)

# ── Local MQTT callbacks ───────────────────────────────────────────────────────
def on_local_connect(client, userdata, flags, rc, properties=None):
    print(f"[LOCAL] MQTT connected (rc={rc})")
    client.subscribe(LOCAL_TOPIC)
    print(f"[LOCAL] Subscribed to {LOCAL_TOPIC}")

def on_local_message(client, userdata, msg):
    """
    Called for every message on processeddata/pulse.
    Evaluates sensor health, builds lifecycle telemetry, and
    forwards everything to ThingsBoard.
    """
    try:
        raw = msg.payload.decode("utf-8")
        data = json.loads(raw)
    except Exception as e:
        print(f"[ERROR] Could not parse payload: {e}")
        return   # Drop un-parseable messages — do not crash

    device_id = data.get("device_id", "unknown")
    state     = _get_or_create(device_id)

    try:
        sensor_status = get_sensor_status(data)
        alerts        = get_alert_values(data)
        telemetry     = build_lifecycle_telemetry(data, sensor_status, alerts)

        # Ensure static attributes have been published
        publish_attributes_once()

        result = tb_client.publish(TB_TELEMETRY_TOPIC, json.dumps(telemetry))
        if result.rc != mqtt.MQTT_ERR_SUCCESS:
            raise RuntimeError(f"MQTT publish returned rc={result.rc}")

        # ── Clean console log ──────────────────────────────────────────────
        print(
            f"\n[→ TB] device={device_id} | pkt={telemetry['packet_count']} "
            f"| health={telemetry['device_health']} | err={telemetry['error_count']}"
        )
        print(
            f"       vitals  → pulse={telemetry['pulse']} bpm  "
            f"SpO2={telemetry['blood_oxygen']}%  temp={telemetry['temperature']}°C"
        )
        print(
            f"       sensors → HR={sensor_status['heart_rate_sensor_status']}  "
            f"SpO2={sensor_status['spo2_sensor_status']}  "
            f"Temp={sensor_status['temp_sensor_status']}  "
            f"Motion={sensor_status['motion_sensor_status']}"
        )
        print(
            f"       alerts  → fall={alerts['fall_alert']}  "
            f"movement={alerts['movement_status']}  "
            f"abnormal_vitals={alerts['abnormal_vitals']}"
        )

    except Exception as e:
        # Increment error counter and log — do NOT crash
        state["error_count"] += 1
        print(f"[ERROR] Failed to forward telemetry for {device_id}: {e} "
              f"(total errors: {state['error_count']})")

def on_local_disconnect(client, userdata, rc, properties=None, reasonCode=None):
    print("[LOCAL] MQTT disconnected — will reconnect...")

# ── Local MQTT client ──────────────────────────────────────────────────────────
local_client = mqtt.Client(
    mqtt.CallbackAPIVersion.VERSION2,
    client_id="local-bridge"
)
local_client.on_connect    = on_local_connect
local_client.on_message    = on_local_message
local_client.on_disconnect = on_local_disconnect

# ── Entry point ────────────────────────────────────────────────────────────────
if __name__ == "__main__":
    if not TB_ACCESS_TOKEN:
        raise RuntimeError(
            "TB_ACCESS_TOKEN is not set. "
            "Add it to your .env file or set it as an environment variable."
        )

    connect_tb()

    while True:
        try:
            local_client.connect(LOCAL_BROKER, LOCAL_PORT, keepalive=60)
            local_client.loop_forever()
        except Exception as e:
            print(f"[LOCAL] Connection error: {e} — retrying in 5s...")
            time.sleep(5)