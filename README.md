# iot-sensor-dashboard

A small demo that simulates industrial IoT sensor data flowing into PostgreSQL,
exposed via a FastAPI backend, and visualised in a Streamlit dashboard.
Everything runs via docker-compose.

This is a demo, not a production system — it's built to be read and understood.

## Stack

- **PostgreSQL 16** — stores sensor readings
- **FastAPI** — runs SQL queries and serves them as JSON *(later phase)*
- **Streamlit** — charts the data *(later phase)*
- **Docker Compose** — ties it together

## Project layout

```
iot-sensor-dashboard/
├── docker-compose.yml   # services (Phase 1: just Postgres)
├── .env                 # DB credentials / connection settings
├── requirements.txt     # Python deps for the seed script
└── db/
    ├── schema.sql       # sensor_readings table + index
    └── seed.py          # inserts ~2000 rows of demo data
```

## The data

One table, `sensor_readings`:

| column        | type             | notes                                  |
|---------------|------------------|----------------------------------------|
| `id`          | SERIAL PK        |                                        |
| `machine_id`  | VARCHAR(20)      | `M-100`, `M-200`, `M-300`              |
| `sensor_type` | VARCHAR(30)      | `temperature`, `vibration`, `throughput` |
| `value`       | DOUBLE PRECISION | the reading                            |
| `recorded_at` | TIMESTAMPTZ      | defaults to `now()`                    |

Indexed on `(machine_id, recorded_at)` since queries filter by machine and time.

The seed script generates ~2000 rows across 3 machines and 3 sensor types over
the last 24 hours. Values follow a baseline + a daily sine cycle + noise, so the
charts look believable. Data is deterministic (fixed random seed) and re-running
the seed truncates first, so you always get a clean ~2000 rows.

## Phase 1 — start Postgres and load data

Prerequisites: **Docker Desktop** and **Python 3.10+**.

1. **Start Postgres** (runs in the background, applies `schema.sql` on first boot):

   ```powershell
   docker compose up -d db
   ```

   Wait until it's healthy:

   ```powershell
   docker compose ps
   ```

2. **Set up a Python environment and install deps:**

   ```powershell
   python -m venv .venv
   .\.venv\Scripts\Activate.ps1
   pip install -r requirements.txt
   ```

3. **Seed the data:**

   ```powershell
   python db/seed.py
   ```

   Expected output:

   ```
   Seeded 1998 rows across 3 machines and 3 sensor types.
   ```

4. **Confirm it loaded** (query straight from the container):

   ```powershell
   docker compose exec db psql -U iot -d iot -c "SELECT machine_id, sensor_type, count(*) FROM sensor_readings GROUP BY 1, 2 ORDER BY 1, 2;"
   ```

## Phase 2 — the FastAPI backend

A read-only API (`backend/`) that runs raw SQL against `sensor_readings`. No ORM,
so every query is visible in [backend/main.py](backend/main.py).

| Endpoint | What it does | SQL highlight |
|----------|--------------|---------------|
| `GET /machines` | distinct machine ids | `SELECT DISTINCT` |
| `GET /readings/latest?machine_id=&limit=` | most recent readings | `ORDER BY recorded_at DESC LIMIT` |
| `GET /aggregates?machine_id=&sensor_type=&window=1h` | avg/min/max/count per time bucket | `date_trunc` + `GROUP BY` |
| `GET /anomalies?sensor_type=&sigma=3` | readings beyond mean ± σ·stddev | window function (`avg`/`stddev` `OVER`) |

`window` accepts `1m`, `1h`, or `1d`. The anomaly mean/stddev are computed
**per machine** for the chosen sensor type.

### Run it

```powershell
docker compose up -d --build   # starts db + api
docker compose ps              # both should be running; db healthy
```

The API listens on `http://localhost:8000` (interactive docs at `/docs`).

### Verify each endpoint

Use `curl.exe` in PowerShell (plain `curl` is an alias for `Invoke-WebRequest`):

```powershell
curl.exe http://localhost:8000/machines
curl.exe "http://localhost:8000/readings/latest?machine_id=M-100&limit=5"
curl.exe "http://localhost:8000/aggregates?machine_id=M-100&sensor_type=temperature&window=1h"
curl.exe "http://localhost:8000/anomalies?sensor_type=temperature"
```

> The seeded data is clean (a daily cycle plus small noise), so `/anomalies` at
> the default 3σ usually returns `[]` — that's correct, not a bug. Lower the bar
> to see it flag the tails, e.g. `?sensor_type=temperature&sigma=2`. Real spikes
> arrive once the Phase 3 simulator is added.

## Stopping / resetting

```powershell
docker compose down          # stop, keep data
docker compose down -v       # stop and wipe the database volume
```
