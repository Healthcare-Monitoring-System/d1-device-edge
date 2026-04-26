import utils.net
import utils.clients
import utils.http_session
import utils.transport
import utils.session
import json
from datetime import datetime

from mqtt_subscriber import create_client
from processor.hr_spo2 import Processor
from storage.database import insert, get_unsent, mark_sent
from kafka_producer import send

# Initialize processor
proc = Processor()

def handle_message(client, userdata, msg):
    """Callback for incoming MQTT messages containing raw sensor data"""
    try:
        payload = json.loads(msg.payload.decode())

        device_id = payload.get("device_id")
        ir = payload.get("ir")
        red = payload.get("red")
        temp = payload.get("temperature")
        accel = payload.get("accel", {})
        gyro = payload.get("gyro", {})  


        # Process IR/RED values to get BPM and SpO2
        bpm, spo2 = proc.process(red, ir)

        timestamp = datetime.now().isoformat()

        # Print raw and processed data for debugging
        print("\nRAW DATA")
        print(f"IR: {ir} | RED: {red} | Temp: {temp}")
        print("PROCESSED DATA")
        print(f"Device ID: {device_id}")
        print(f"BPM: {bpm} | SpO2: {spo2} | Temp: {temp}")
        print(f"Accel: {accel} | Gyro: {gyro}")

        # Only send if both BPM and SpO2 are valid
        if bpm is not None and spo2 is not None:
            # Save to SQLite (offline buffer)
            insert(timestamp, device_id, bpm, spo2, temp, accel, gyro)

            # Attempt to send all unsent rows to Kafka
            unsent_rows = get_unsent()
            for row in unsent_rows:
                rowid, ts, deviceid, bpm_val, spo2_val, temp_val, accel_val, gyro_val, sent = row
                success = send({
                    "timestamp": ts,
                    "device_id": deviceid,
                    "bpm": bpm_val,
                    "spo2": spo2_val,
                    "temperature": temp_val,
                    "accel": accel_val,
                    "gyro": gyro_val    
                })
                if success:
                    mark_sent(rowid)
        else:
            print("BPM or SpO2 not detected, skipping DB/Kafka insert.")

    except Exception as e:
        print("Error processing message:", e)

# Create MQTT client and subscribe
client = create_client(handle_message)
print("MQTT client running, waiting for messages...")
client.loop_forever()