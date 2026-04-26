import sqlite3

DB_NAME = "/app/data/buffer.db"  # fixed: was "buffer.db"

def init_db():
    conn = sqlite3.connect(DB_NAME)
    c = conn.cursor()
    c.execute("""
    CREATE TABLE IF NOT EXISTS buffer (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        timestamp REAL,
        data TEXT,
        sent INTEGER DEFAULT 0
    )
    """)
    conn.commit()
    conn.close()

if __name__ == "__main__":
    init_db()
    print("Database initialized")