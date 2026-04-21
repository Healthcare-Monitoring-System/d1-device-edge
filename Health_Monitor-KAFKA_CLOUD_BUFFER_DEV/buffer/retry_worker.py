import sqlite3
import json
import time
import os
from kafka import KafkaProducer
from db import init_db

init_db()

DB_NAME = "/app/data/buffer.db"
KAFKA_TOPIC = os.getenv("KAFKA_TOPIC", "pulse-data")

AIVEN_BOOTSTRAP_SERVERS = os.getenv("AIVEN_BOOTSTRAP_SERVERS")
AIVEN_SSL_CAFILE   = os.getenv("AIVEN_SSL_CAFILE")
AIVEN_SSL_CERTFILE = os.getenv("AIVEN_SSL_CERTFILE")
AIVEN_SSL_KEYFILE  = os.getenv("AIVEN_SSL_KEYFILE")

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
        print("Retry worker Kafka producer ready.")
    except Exception as e:
        print(f"Kafka not ready: {e} — retrying in 5s...")
        time.sleep(5)

def retry_loop():
    print("Retry worker started...")
    while True:
        conn = sqlite3.connect(DB_NAME)
        c = conn.cursor()
        c.execute("SELECT id, data FROM buffer WHERE sent=0 LIMIT 20")
        rows = c.fetchall()

        for row in rows:
            row_id, data = row
            try:
                parsed = json.loads(data)
                producer.send(KAFKA_TOPIC, parsed)
                producer.flush()
                c.execute("UPDATE buffer SET sent=1 WHERE id=?", (row_id,))
                conn.commit()
                print(f"Resent buffered data ID={row_id}")
            except Exception as e:
                print("Kafka still down:", e)
                break

        conn.close()
        time.sleep(5)

if __name__ == "__main__":
    retry_loop()