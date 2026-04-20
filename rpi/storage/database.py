import os
import sqlite3
from config import DB_PATH

# Ensure folder exists
db_dir = os.path.dirname(DB_PATH)
os.makedirs(db_dir, exist_ok=True)

# Connect to SQLite
conn = sqlite3.connect(DB_PATH, check_same_thread=False)
c = conn.cursor()

# Create table if it doesn't exist
c.execute("""
CREATE TABLE IF NOT EXISTS data (
    ts TEXT,
    bpm REAL,
    spo2 REAL,
    temp REAL,
    sent INTEGER DEFAULT 0
)
""")
conn.commit()

# Insert a row
def insert(ts, bpm, spo2, temp):
    c.execute(
        "INSERT INTO data (ts, bpm, spo2, temp, sent) VALUES (?, ?, ?, ?, 0)",
        (ts, bpm, spo2, temp)
    )
    conn.commit()

# Get all unsent rows
def get_unsent():
    return c.execute(
        "SELECT rowid, ts, bpm, spo2, temp, sent FROM data WHERE sent=0"
    ).fetchall()

# Mark a row as sent
def mark_sent(rowid):
    c.execute(
        "UPDATE data SET sent=1 WHERE rowid=?",
        (rowid,)
    )
    conn.commit()