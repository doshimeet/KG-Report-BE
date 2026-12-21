FROM python:3.13-slim
# Libraries the SQL Server driver loads.
RUN apt-get update && apt-get install -y --no-install-recommends libltdl7 libkrb5-3 libgssapi-krb5-2 \
    && rm -rf /var/lib/apt/lists/*
COPY --from=ghcr.io/astral-sh/uv:0.13.5 /uv /bin/uv
WORKDIR /srv
COPY pyproject.toml uv.lock ./
RUN uv sync --frozen --no-dev
COPY app app
COPY config config
COPY data360-replies data360-replies
COPY deploy/start-all.sh start-all.sh
ENV PATH="/srv/.venv/bin:$PATH" PYTHONUNBUFFERED=1
EXPOSE 8000
# ROLE=worker starts the worker, ROLE=all the API and the worker together. Anything else starts the API.
CMD ["sh", "-c", "if [ \"$ROLE\" = worker ]; then exec python -m app.worker; elif [ \"$ROLE\" = all ]; then exec bash start-all.sh; else exec uvicorn app.main:app --host 0.0.0.0 --port 8000; fi"]
