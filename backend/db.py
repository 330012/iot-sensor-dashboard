"""Database access helper.

Reads connection settings from the environment (loaded from .env when running
locally; provided by docker-compose inside the container) and hands out a
short-lived psycopg connection per request. Raw SQL only — no ORM.

Opening a connection per request is plenty for a demo; a real service would use
a connection pool.
"""

import os
from contextlib import contextmanager

import psycopg
from psycopg.rows import dict_row
from dotenv import load_dotenv

load_dotenv()  # picks up .env when run locally; a harmless no-op in the container

# Built once at import time from the environment.
CONN_INFO = dict(
    host=os.getenv("POSTGRES_HOST", "localhost"),
    port=os.getenv("POSTGRES_PORT", "5432"),
    dbname=os.getenv("POSTGRES_DB", "iot"),
    user=os.getenv("POSTGRES_USER", "iot"),
    password=os.getenv("POSTGRES_PASSWORD", "iot_password"),
)


@contextmanager
def get_cursor():
    """Yield a dict-returning cursor; connection is committed and closed on exit."""
    with psycopg.connect(**CONN_INFO) as conn:
        with conn.cursor(row_factory=dict_row) as cur:
            yield cur
