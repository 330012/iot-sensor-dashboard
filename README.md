# IoT Sensor Dashboard

Demo pipeline simulating industrial sensor data to explore SQL-driven dashboards
and a FastAPI backend. All sensor data is simulated; this is a demo, not a
production system.

## Overview

A generator writes sensor readings into PostgreSQL, a FastAPI backend exposes
them through raw SQL queries, and a Streamlit dashboard visualises them — all via
docker-compose. Data starts from a one-time seed (~2000 rows) and can be extended
live by an opt-in simulator that also injects occasional anomalies.

## Architecture

```text
db/seed.py  (one-time)  ─┐
                         ├─►  PostgreSQL  ─►  FastAPI  ─►  Streamlit
ingest.py  (live, opt-in)─┘   sensor_readings
```

Ports: Postgres `5432`; FastAPI host `8001` (in-network `api:8000`); Streamlit
host `8501`. The API container listens on 8000 — only the published host port is
8001, because 8000 is used by another local project. The dashboard reaches the
API via `API_BASE_URL=http://api:8000` inside the compose network.

## Tech Stack

- Python (3.12 in containers, 3.10+ locally)
- FastAPI + Uvicorn — backend API
- PostgreSQL 16 — storage
- psycopg 3 — raw SQL, no ORM
- Streamlit — dashboard
- Docker + docker-compose — orchestration

## Data Model

One table, `sensor_readings`:

| Column | Type | Notes |
| --- | --- | --- |
| `id` | SERIAL | primary key |
| `machine_id` | VARCHAR(20) | `M-100`, `M-200`, `M-300` |
| `sensor_type` | VARCHAR(30) | `temperature`, `vibration`, `throughput` |
| `value` | DOUBLE PRECISION | the reading |
| `recorded_at` | TIMESTAMPTZ | defaults to `now()` |

Index on `(machine_id, recorded_at)`. The seed generates 1998 deterministic rows
(222 per series × 3 machines × 3 sensor types) over the last 24h, using a
baseline + daily sine cycle + small noise.

## API Endpoints

Host base URL `http://localhost:8001` (interactive docs at `/docs`).

| Endpoint | Query params | Returns |
| --- | --- | --- |
| `GET /machines` | — | distinct machine ids |
| `GET /readings/latest` | `machine_id`, `limit` | most recent readings |
| `GET /aggregates` | `machine_id`, `sensor_type`, `window` (`1m`/`1h`/`1d`) | count/avg/min/max per `date_trunc` bucket |
| `GET /anomalies` | `sensor_type`, `sigma` (default 3) | readings beyond mean ± sigma·stddev (SQL window function, per machine) |

With only seed data, `/anomalies` at 3σ is usually empty; the simulator injects
~2% spikes so it flags readings.

## Getting Started

Prerequisites: Docker Desktop and Python 3.10+.

```powershell
# 1. Build and start db + api + dashboard
docker compose up -d --build

# 2. Seed ~2000 rows (one-time)
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
python db/seed.py

# 3. Open the dashboard:  http://localhost:8501
#    (API docs:           http://localhost:8001/docs)

# 4. Optional: stream live data with injected anomalies
docker compose up simulator      # Ctrl-C to stop; never starts with the main stack
```

Stop the stack with `docker compose down` (add `-v` to also wipe the database).

## Project Status

- [x] Phase 1 — Postgres schema, deterministic seed, docker-compose
- [x] Phase 2 — FastAPI backend with SQL endpoints
- [x] Phase 3 — Streamlit dashboard
- [x] Phase 4 — live ingestion simulator
- [ ] Phase 5 (optional) — Redis caching
