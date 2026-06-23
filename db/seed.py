"""Seed sensor_readings with ~2000 rows of realistic demo data.

Generates readings for 3 machines x 3 sensor types over the last 24 hours and
inserts them into Postgres. Safe to re-run: it ensures the schema exists and
truncates existing rows first, so you always end up with a clean ~2000 rows.
"""

import math
import os
import random
from datetime import datetime, timedelta, timezone
from pathlib import Path

import psycopg
from dotenv import load_dotenv

# Load DB credentials from .env into the process environment.
load_dotenv()

# --- Configuration -----------------------------------------------------------

MACHINES = ["M-100", "M-200", "M-300"]
POINTS_PER_SERIES = 222          # 222 x 3 machines x 3 sensors = 1998 rows (~2000)
HOURS = 24                       # spread readings over the last 24 hours

# Each sensor has a "shape": a baseline, a daily swing (amp), random noise,
# and a clamp range so values stay physically plausible.
PROFILES = {
    "temperature": {"base": 70.0,  "amp": 8.0,  "noise": 1.5, "lo": 50.0, "hi": 95.0},
    "vibration":   {"base": 2.5,   "amp": 0.8,  "noise": 0.4, "lo": 0.3,  "hi": 6.0},
    "throughput":  {"base": 100.0, "amp": 20.0, "noise": 5.0, "lo": 50.0, "hi": 150.0},
}

# A small fixed offset per machine so the three don't look identical.
MACHINE_OFFSET = {"M-100": -2.0, "M-200": 0.0, "M-300": 2.5}

random.seed(42)  # deterministic data, so demo runs are reproducible


def sample_value(machine, profile, recorded_at):
    """Baseline + machine offset + daily sine cycle + Gaussian noise, clamped."""
    fraction_of_day = (recorded_at.hour * 60 + recorded_at.minute) / (24 * 60)
    daily = profile["amp"] * math.sin(2 * math.pi * fraction_of_day)
    noise = random.gauss(0, profile["noise"])
    value = profile["base"] + MACHINE_OFFSET[machine] + daily + noise
    value = max(profile["lo"], min(profile["hi"], value))  # clamp to range
    return round(value, 2)


def generate_rows():
    """Build (machine_id, sensor_type, value, recorded_at) tuples to insert."""
    now = datetime.now(timezone.utc)
    interval = timedelta(hours=HOURS) / POINTS_PER_SERIES
    rows = []

    for machine in MACHINES:
        for sensor, profile in PROFILES.items():
            for i in range(POINTS_PER_SERIES):
                # Oldest point first, walking forward to "now".
                recorded_at = now - interval * (POINTS_PER_SERIES - 1 - i)
                value = sample_value(machine, profile, recorded_at)
                rows.append((machine, sensor, value, recorded_at))
    return rows


def main():
    schema_sql = (Path(__file__).parent / "schema.sql").read_text()
    rows = generate_rows()

    # Connection details come from .env (host=localhost when run from your machine).
    conn_info = dict(
        host=os.getenv("POSTGRES_HOST", "localhost"),
        port=os.getenv("POSTGRES_PORT", "5432"),
        dbname=os.getenv("POSTGRES_DB", "iot"),
        user=os.getenv("POSTGRES_USER", "iot"),
        password=os.getenv("POSTGRES_PASSWORD", "iot_password"),
    )

    with psycopg.connect(**conn_info) as conn:
        with conn.cursor() as cur:
            cur.execute(schema_sql)                       # ensure table + index exist
            cur.execute("TRUNCATE sensor_readings RESTART IDENTITY;")
            cur.executemany(
                "INSERT INTO sensor_readings "
                "(machine_id, sensor_type, value, recorded_at) "
                "VALUES (%s, %s, %s, %s)",
                rows,
            )
            cur.execute("SELECT count(*) FROM sensor_readings;")
            total = cur.fetchone()[0]
        conn.commit()

    print(f"Seeded {total} rows across {len(MACHINES)} machines "
          f"and {len(PROFILES)} sensor types.")


if __name__ == "__main__":
    main()
