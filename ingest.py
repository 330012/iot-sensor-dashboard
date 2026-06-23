"""Live ingestion simulator for the iot-sensor-dashboard demo.

Every couple of seconds it inserts a fresh batch of readings — one per machine
per sensor type — so the dashboard updates live. Values reuse the seed's
generation logic so live data blends with the historical seed, and ~2% of
readings get a large spike so the 3-sigma anomaly detection (and the dashboard's
anomaly table) actually flag something.

Run locally:   python ingest.py
Run in docker: docker compose up simulator
"""

import os
import random
import time
from datetime import datetime, timezone

import psycopg
from dotenv import load_dotenv

# Reuse the seed's generation logic instead of re-deriving the constants.
from db.seed import MACHINES, PROFILES, sample_value

load_dotenv()  # picks up .env locally; a no-op in the container (env comes from compose)

BATCH_INTERVAL_SECONDS = 2
ANOMALY_RATE = 0.02   # ~2% of readings get a spike
SPIKE_AMPS = 5        # a spike rises this many "daily amplitudes" above the reading

# seed.py seeds the RNG to 42 for reproducible seed data; reseed here so the live
# stream (and where its anomalies land) varies between runs.
random.seed()


def connection_info():
    """Same env-driven connection settings as backend/db.py."""
    return dict(
        host=os.getenv("POSTGRES_HOST", "localhost"),
        port=os.getenv("POSTGRES_PORT", "5432"),
        dbname=os.getenv("POSTGRES_DB", "iot"),
        user=os.getenv("POSTGRES_USER", "iot"),
        password=os.getenv("POSTGRES_PASSWORD", "iot_password"),
    )


def connect(info, attempts=10, delay=2):
    """Connect to Postgres, retrying briefly so a just-started DB is tolerated."""
    for attempt in range(1, attempts + 1):
        try:
            return psycopg.connect(**info, autocommit=True)
        except psycopg.OperationalError as exc:
            print(f"[ingest] db not ready ({exc}); retry {attempt}/{attempts}", flush=True)
            time.sleep(delay)
    raise SystemExit("[ingest] could not connect to Postgres; is it running?")


def build_batch(now):
    """One reading per machine x sensor type; ~2% get an injected spike."""
    rows = []
    for machine in MACHINES:
        for sensor, profile in PROFILES.items():
            value = sample_value(machine, profile, now)
            if random.random() < ANOMALY_RATE:
                value += SPIKE_AMPS * profile["amp"]  # push well past the 3-sigma band
            rows.append((machine, sensor, round(value, 2), now))
    return rows


def insert_batch(conn, rows):
    """Insert one batch of readings (raw SQL, no ORM)."""
    with conn.cursor() as cur:
        cur.executemany(
            "INSERT INTO sensor_readings (machine_id, sensor_type, value, recorded_at) "
            "VALUES (%s, %s, %s, %s)",
            rows,
        )


def main():
    info = connection_info()
    print(f"[ingest] connecting to {info['host']}:{info['port']} as {info['user']}", flush=True)
    conn = connect(info)
    print(f"[ingest] inserting a batch every {BATCH_INTERVAL_SECONDS}s — Ctrl-C to stop.", flush=True)
    try:
        while True:
            now = datetime.now(timezone.utc)
            rows = build_batch(now)
            insert_batch(conn, rows)
            print(f"[ingest] {now.isoformat(timespec='seconds')} inserted {len(rows)} readings",
                  flush=True)
            time.sleep(BATCH_INTERVAL_SECONDS)
    finally:
        conn.close()


if __name__ == "__main__":
    try:
        main()
    except KeyboardInterrupt:
        print("\n[ingest] stopped.", flush=True)
