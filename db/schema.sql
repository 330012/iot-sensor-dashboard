-- Schema for the demo's single table of sensor readings.
-- IF NOT EXISTS makes this safe to run repeatedly (auto-applied by Postgres on
-- first boot, and also run by db/seed.py as a safety net).

CREATE TABLE IF NOT EXISTS sensor_readings (
    id          SERIAL PRIMARY KEY,
    machine_id  VARCHAR(20)  NOT NULL,
    sensor_type VARCHAR(30)  NOT NULL,
    value       DOUBLE PRECISION NOT NULL,
    recorded_at TIMESTAMPTZ  NOT NULL DEFAULT now()
);

-- Most queries filter by machine and time range, so index those together.
CREATE INDEX IF NOT EXISTS idx_sensor_readings_machine_time
    ON sensor_readings (machine_id, recorded_at);
