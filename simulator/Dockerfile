FROM python:3.12-slim

# Unbuffered stdout so batch logs show up promptly in `docker compose logs`.
ENV PYTHONUNBUFFERED=1
WORKDIR /app

# NOTE: the build context is the project root (see docker-compose.yml), so the
# COPY paths below are relative to the repo root.
COPY simulator/requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

# The generator logic (db/seed.py) and the simulator entrypoint (ingest.py).
COPY db/seed.py db/seed.py
COPY ingest.py ingest.py

CMD ["python", "ingest.py"]
