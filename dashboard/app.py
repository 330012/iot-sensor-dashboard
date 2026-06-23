"""Streamlit dashboard for the IoT Sensor Dashboard demo.

Reads everything over HTTP from the FastAPI backend — it never touches Postgres
directly. Auto-refreshes every few seconds so it feels live.
"""

import pandas as pd
import streamlit as st
from streamlit_autorefresh import st_autorefresh

import api

# The seed/schema define a fixed set of sensor types, and the API has no route to
# list them, so we keep the known set (and their units) here.
SENSOR_TYPES = ["temperature", "vibration", "throughput"]
UNITS = {"temperature": "°C", "vibration": "mm/s", "throughput": "units/min"}
# Friendly label -> the API's ?window= value (the /aggregates bucket size).
WINDOWS = {"1 minute": "1m", "1 hour": "1h", "1 day": "1d"}
REFRESH_MS = 5000

st.set_page_config(page_title="IoT Sensor Dashboard", layout="wide")
st.title("🏭 IoT Sensor Dashboard")

# Rerun the whole script on a timer -> live feel.
st_autorefresh(interval=REFRESH_MS, key="auto-refresh")


# --- Sidebar filters ---------------------------------------------------------

st.sidebar.header("Filters")
try:
    machines = api.get_machines()
except Exception as exc:  # API down or unreachable
    st.error(f"Can't reach the API at {api.BASE_URL}. Is the backend running?\n\n{exc}")
    st.stop()

machine_id = st.sidebar.selectbox("Machine", machines)
sensor_type = st.sidebar.selectbox("Sensor type", SENSOR_TYPES)
window_label = st.sidebar.selectbox("Time window (bucket size)", list(WINDOWS), index=1)
window = WINDOWS[window_label]
sigma = st.sidebar.slider("Anomaly threshold (σ)", 1.0, 4.0, 3.0, 0.5)
unit = UNITS[sensor_type]

st.caption(
    f"**{sensor_type}** on **{machine_id}**, bucketed by **{window_label}**. "
    f"Auto-refreshing every {REFRESH_MS // 1000}s. "
    "(Seed data is static, so values hold steady until the Phase 4 simulator lands.)"
)


# --- Fetch data --------------------------------------------------------------

aggregates = api.get_aggregates(machine_id, sensor_type, window)
latest_rows = api.get_latest(machine_id, limit=50)

# /readings/latest mixes sensor types per machine, so pick the latest of THIS one.
latest_value = next(
    (r["value"] for r in latest_rows if r["sensor_type"] == sensor_type), None
)


def overall_stats(buckets):
    """Roll the per-bucket aggregates up into single avg/min/max/count numbers."""
    if not buckets:
        return None
    total = sum(b["count"] for b in buckets)
    return {
        "avg": round(sum(b["avg"] * b["count"] for b in buckets) / total, 2),
        "min": min(b["min"] for b in buckets),
        "max": max(b["max"] for b in buckets),
    }


stats = overall_stats(aggregates)


# --- Metric cards ------------------------------------------------------------

c1, c2, c3, c4 = st.columns(4)
c1.metric(f"Latest ({unit})", latest_value if latest_value is not None else "—")
c2.metric("Average", stats["avg"] if stats else "—")
c3.metric("Min", stats["min"] if stats else "—")
c4.metric("Max", stats["max"] if stats else "—")


# --- Line chart --------------------------------------------------------------

st.subheader(f"{sensor_type.title()} over time")
if aggregates:
    df = pd.DataFrame(aggregates)
    df["bucket"] = pd.to_datetime(df["bucket"])
    st.line_chart(df.set_index("bucket")[["avg", "min", "max"]])
else:
    st.info("No data for this selection.")


# --- Anomalies ---------------------------------------------------------------

st.subheader("Anomalies")
st.caption(
    f"Readings beyond mean ± {sigma:g}σ for this machine (computed in SQL). "
    "Clean seed data at 3σ is usually empty — lower σ to reveal the tails."
)

# /anomalies is per sensor_type across all machines; keep just the selected one.
anomalies = [
    a for a in api.get_anomalies(sensor_type, sigma) if a["machine_id"] == machine_id
]

if anomalies:
    st.warning(f"{len(anomalies)} anomaly(ies) flagged.")
    adf = pd.DataFrame(anomalies)[
        ["recorded_at", "machine_id", "value", "mean", "stddev", "z_score"]
    ]
    # Tint the deviation column so outliers stand out.
    styled = adf.style.map(lambda _: "background-color: #f8d7da", subset=["z_score"])
    st.dataframe(styled, use_container_width=True)
else:
    st.success(f"No readings beyond {sigma:g}σ — looks healthy.")
