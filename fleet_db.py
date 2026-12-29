"""Local SQLite database for the custom fleet MCP server.

Cars and renters live in the in-memory store while the app runs. sync_from_store()
copies them into fleet.db so the MCP server can read them from disk. Cars that
are not in the database yet are seeded from config.CARS.
"""
import sqlite3
from pathlib import Path

from config import CARS

FLEET_DB_PATH = Path(__file__).with_name("fleet.db")

SCHEMA = """
CREATE TABLE IF NOT EXISTS cars (
    id TEXT PRIMARY KEY,
    model TEXT,
    tank_l REAL,
    km_per_l REAL,
    odometer INTEGER,
    last_service_km INTEGER,
    service_every_km INTEGER
);
CREATE TABLE IF NOT EXISTS renters (
    id TEXT PRIMARY KEY,
    rentals INTEGER,
    late_count INTEGER,
    fuel_flags INTEGER,
    alerts INTEGER,
    risk_score INTEGER
);
"""


def connect(path=FLEET_DB_PATH) -> sqlite3.Connection:
    conn = sqlite3.connect(path)
    conn.row_factory = sqlite3.Row
    conn.executescript(SCHEMA)
    return conn


def init_db(path=FLEET_DB_PATH):
    """Create the tables and add any config cars that are missing."""
    conn = connect(path)
    try:
        for car_id, c in CARS.items():
            conn.execute(
                "INSERT OR IGNORE INTO cars VALUES (?, ?, ?, ?, ?, ?, ?)",
                (car_id, c["model"], c["tank_l"], c["km_per_l"], c["odometer"],
                 c["last_service_km"], c["service_every_km"]))
        conn.commit()
    finally:
        conn.close()


def sync_from_store(store, path=FLEET_DB_PATH):
    """Copy the cars and renters from the in-memory store into the database."""
    init_db(path)
    conn = connect(path)
    try:
        for item in store.search(("cars",), limit=1000):
            c = item.value
            conn.execute(
                "INSERT OR REPLACE INTO cars VALUES (?, ?, ?, ?, ?, ?, ?)",
                (item.key, c.get("model"), c.get("tank_l"), c.get("km_per_l"),
                 c.get("odometer"), c.get("last_service_km"), c.get("service_every_km")))
        for item in store.search(("renters",), limit=1000):
            r = item.value
            conn.execute(
                "INSERT OR REPLACE INTO renters VALUES (?, ?, ?, ?, ?, ?)",
                (item.key, r.get("rentals", 0), r.get("late_count", 0),
                 r.get("fuel_flags", 0), r.get("alerts", 0), r.get("risk_score", 0)))
        conn.commit()
    finally:
        conn.close()
