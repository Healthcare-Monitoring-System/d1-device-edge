import json, os, time
import paho.mqtt.client as mqtt
from kafka import KafkaProducer
from buffer.buffer import save_to_buffer

MQTT_BROKER = "mosquitto"
MQTT_TOPIC  = "processeddata/pulse"
KAFKA_TOPIC = os.getenv("KAFKA_TOPIC", "pulse-data")

AIVEN_BOOTSTRAP_SERVERS = os.getenv("AIVEN_BOOTSTRAP_SERVERS")
AIVEN_SSL_CAFILE   = os.getenv("AIVEN_SSL_CAFILE")
AIVEN_SSL_CERTFILE = os.getenv("AIVEN_SSL_CERTFILE")
AIVEN_SSL_KEYFILE  = os.getenv("AIVEN_SSL_KEYFILE")

if not all([AIVEN_BOOTSTRAP_SERVERS, AIVEN_SSL_CAFILE, AIVEN_SSL_CERTFILE, AIVEN_SSL_KEYFILE]):
    raise RuntimeError("Missing Aiven SSL env vars.")

producer = None
while producer is None:
    try:
        producer = KafkaProducer(
            bootstrap_servers=AIVEN_BOOTSTRAP_SERVERS.split(","),
            security_protocol="SSL",
            ssl_cafile=AIVEN_SSL_CAFILE,
            ssl_certfile=AIVEN_SSL_CERTFILE,
            ssl_keyfile=AIVEN_SSL_KEYFILE,
            api_version=(3, 7, 0),
            value_serializer=lambda v: json.dumps(v).encode("utf-8"),
            request_timeout_ms=15000,
            retries=5,
        )
        print("Aiven Kafka producer ready.")
    except Exception as e:
        print(f"Kafka not ready: {e} — retrying in 5s...")
        time.sleep(5)

def on_connect(client, userdata, flags, rc):
    print(f"MQTT connected (rc={rc})")
    client.subscribe(MQTT_TOPIC)

def on_message(client, userdata, msg):
    try:
        data = json.loads(msg.payload.decode())
        try:
            producer.send(KAFKA_TOPIC, data)
            producer.flush()
            print(f"→ Aiven Kafka: {data}")
        except Exception as e:
            print(f"Kafka failed → buffering: {e}")
            save_to_buffer(data)
    except Exception as e:
        print(f"Bridge error: {e}")

client = mqtt.Client()
client.on_connect = on_connect
client.on_message = on_message

while True:
    try:
        client.connect(MQTT_BROKER, 1883)
        client.loop_forever()
    except Exception as e:
        print(f"MQTT error: {e} — retrying in 5s...")
        time.sleep(5)