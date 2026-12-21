#!/bin/bash
# The API and the worker in one container (ROLE=all): for a small deployment with one database file and one folder of files.
# The API starts first because it makes the tables. The container ends when either one ends, so the platform restarts it.
uvicorn app.main:app --host 0.0.0.0 --port 8000 &
api=$!
for _ in $(seq 1 90); do
  python -c "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8000/api/v1/health')" 2>/dev/null && break
  sleep 1
done
python -m app.worker &
worker=$!
wait -n "$api" "$worker"
exit 1
