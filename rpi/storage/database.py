import os
import sqlite3
from config import DB_PATH

db_dir = os.path.dirname(DB_PATH)
os.makedirs(db_dir, exist_ok=True)

# Connect to SQLite
conn = sqlite3.connect(DB_PATH, check_same_thread=False)
c = conn.cursor()


c.execute("""
CREATE TABLE IF NOT EXISTS data (
    ts TEXT,
    device_id TEXT,
    bpm REAL,
    spo2 REAL,
    temp REAL,
    accel TEXT,
    gyro TEXT,
    sent INTEGER DEFAULT 0
)
""")
conn.commit()


def insert(ts, device_id, bpm, spo2, temp, accel, gyro):
    c.execute("""
        INSERT INTO data (ts, device_id, bpm, spo2, temp, accel, gyro, sent)
        VALUES (?, ?, ?, ?, ?, ?, ?, 0)
    """, (
        ts,
        device_id,
        bpm,
        spo2,
        temp,
        str(accel),   
        str(gyro)
    ))
    conn.commit()


def get_unsent():
    return c.execute("""
        SELECT rowid, ts, device_id, bpm, spo2, temp, accel, gyro, sent
        FROM data
        WHERE sent=0
    """).fetchall()


def mark_sent(rowid):
    c.execute("""
        UPDATE data SET sent=1 WHERE rowid=?
    """, (rowid,))
    conn.commit()