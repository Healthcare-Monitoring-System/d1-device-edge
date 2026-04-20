import os
import json
from kafka import KafkaProducer
from config import KAFKA_BROKER, KAFKA_TOPIC

# ---------------- Dynamic certs path ----------------
BASE_DIR = os.path.dirname(os.path.abspath(__file__))
CERTS_DIR = os.path.join(BASE_DIR, "certs")

CA_FILE = os.path.join(CERTS_DIR, "ca.pem")
CERT_FILE = os.path.join(CERTS_DIR, "service.cert")
KEY_FILE = os.path.join(CERTS_DIR, "service.key")

# ---------------- Kafka producer ----------------
producer = KafkaProducer(
    bootstrap_servers=KAFKA_BROKER,
    security_protocol="SSL",
    ssl_cafile=CA_FILE,
    ssl_certfile=CERT_FILE,
    ssl_keyfile=KEY_FILE,
    value_serializer=lambda v: json.dumps(v).encode('utf-8')
)

def send(data):
    """Send data to Kafka topic with error handling"""
    try:
        producer.send(KAFKA_TOPIC, data)
        producer.flush()
        return True
    except Exception as e:
        print("Kafka error:", e)
        return False