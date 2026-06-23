"""Thin HTTP client for the IoT Sensor Dashboard API.

Each function maps to one backend endpoint and returns parsed JSON. The base URL
comes from API_BASE_URL (default http://localhost:8000) so the same code works
both locally and inside docker-compose, where it's set to http://api:8000.
"""

import os

import requests

BASE_URL = os.getenv("API_BASE_URL", "http://localhost:8000").rstrip("/")
TIMEOUT = 5  # seconds; the API is local, so this is plenty


def _get(path, params=None):
    """GET a path, raise on HTTP errors, and return parsed JSON."""
    resp = requests.get(f"{BASE_URL}{path}", params=params, timeout=TIMEOUT)
    resp.raise_for_status()
    return resp.json()


def get_machines():
    """List of machine ids."""
    return _get("/machines")


def get_latest(machine_id, limit=50):
    """Most recent readings for a machine (all sensor types mixed)."""
    return _get("/readings/latest", {"machine_id": machine_id, "limit": limit})


def get_aggregates(machine_id, sensor_type, window):
    """Per-bucket count/avg/min/max for one machine + sensor type."""
    params = {"machine_id": machine_id, "sensor_type": sensor_type, "window": window}
    return _get("/aggregates", params)


def get_anomalies(sensor_type, sigma):
    """Readings beyond mean ± sigma*stddev for a sensor type."""
    return _get("/anomalies", {"sensor_type": sensor_type, "sigma": sigma})
