"""FastAPI backend for the iot-sensor-dashboard demo.

Runs raw SQL against the sensor_readings table and returns JSON. No ORM — each
query is written out in full so it's easy to read and explain. Read-only here;
the data simulator comes in a later phase.
"""

from fastapi import FastAPI, HTTPException, Query

from db import get_cursor

app = FastAPI(title="IoT Sensor Dashboard API")

# Maps the friendly ?window= value to a date_trunc unit. date_trunc's first
# argument is plain text, so we can pass it safely as a bound parameter.
WINDOW_UNITS = {"1m": "minute", "1h": "hour", "1d": "day"}


@app.get("/")
def index():
    """List the available endpoints (handy for poking around)."""
    return {
        "endpoints": [
            "/machines",
            "/readings/latest?machine_id=&limit=",
            "/aggregates?machine_id=&sensor_type=&window=1h",
            "/anomalies?sensor_type=&sigma=3",
        ]
    }


@app.get("/machines")
def list_machines():
    """Distinct machine ids, sorted."""
    sql = "SELECT DISTINCT machine_id FROM sensor_readings ORDER BY machine_id;"
    with get_cursor() as cur:
        cur.execute(sql)
        return [row["machine_id"] for row in cur.fetchall()]


@app.get("/readings/latest")
def latest_readings(
    machine_id: str | None = Query(None),
    limit: int = Query(20, ge=1, le=500),
):
    """Most recent readings, optionally filtered to one machine."""
    sql = """
        SELECT id, machine_id, sensor_type, value, recorded_at
        FROM sensor_readings
        -- ::text tells Postgres the param's type; without it "$1 IS NULL" is ambiguous.
        WHERE (%(machine_id)s::text IS NULL OR machine_id = %(machine_id)s)
        ORDER BY recorded_at DESC
        LIMIT %(limit)s;
    """
    params = {"machine_id": machine_id, "limit": limit}
    with get_cursor() as cur:
        cur.execute(sql, params)
        return cur.fetchall()


@app.get("/aggregates")
def aggregates(
    machine_id: str | None = Query(None),
    sensor_type: str | None = Query(None),
    window: str = Query("1h"),
):
    """avg/min/max/count per time bucket, using SQL date_trunc for bucketing."""
    unit = WINDOW_UNITS.get(window)
    if unit is None:
        raise HTTPException(
            status_code=400, detail=f"window must be one of {list(WINDOW_UNITS)}"
        )

    sql = """
        SELECT
            date_trunc(%(unit)s, recorded_at)    AS bucket,
            count(*)                             AS count,
            round(avg(value)::numeric, 2)::float AS avg,
            min(value)                           AS min,
            max(value)                           AS max
        FROM sensor_readings
        -- ::text casts resolve "param IS NULL" type ambiguity (see /readings/latest).
        WHERE (%(machine_id)s::text IS NULL OR machine_id = %(machine_id)s)
          AND (%(sensor_type)s::text IS NULL OR sensor_type = %(sensor_type)s)
        GROUP BY bucket
        ORDER BY bucket;
    """
    params = {"unit": unit, "machine_id": machine_id, "sensor_type": sensor_type}
    with get_cursor() as cur:
        cur.execute(sql, params)
        return cur.fetchall()


@app.get("/anomalies")
def anomalies(
    sensor_type: str = Query(..., description="sensor_type to scan"),
    sigma: float = Query(3.0, gt=0, description="threshold in standard deviations"),
):
    """Readings beyond mean ± sigma*stddev, computed per machine in SQL.

    A window function attaches each machine's mean and stddev to every row of the
    chosen sensor_type; the outer query keeps only rows outside the threshold.
    """
    sql = """
        SELECT id, machine_id, sensor_type, value, recorded_at, mean, stddev,
               round(((value - mean) / stddev)::numeric, 2)::float AS z_score
        FROM (
            SELECT
                id, machine_id, sensor_type, value, recorded_at,
                round((avg(value)    OVER w)::numeric, 2)::float AS mean,
                round((stddev(value) OVER w)::numeric, 2)::float AS stddev
            FROM sensor_readings
            WHERE sensor_type = %(sensor_type)s
            WINDOW w AS (PARTITION BY machine_id)
        ) s
        WHERE stddev > 0
          AND abs(value - mean) > %(sigma)s * stddev
        ORDER BY recorded_at DESC;
    """
    params = {"sensor_type": sensor_type, "sigma": sigma}
    with get_cursor() as cur:
        cur.execute(sql, params)
        return cur.fetchall()
