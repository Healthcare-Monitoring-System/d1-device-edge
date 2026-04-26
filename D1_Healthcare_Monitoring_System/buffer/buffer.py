import sqlite3
import json

DB_NAME = "/app/data/buffer.db"

def save_to_buffer(data):
    conn = sqlite3.connect(DB_NAME)
    c = conn.cursor()
    c.execute(
        "INSERT INTO buffer (timestamp, data, sent) VALUES (?, ?, 0)",
        (data["timestamp"], json.dumps(data))
    )
    conn.commit()
    conn.close()