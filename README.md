# Atlas Studio back end

FastAPI service behind Atlas Studio. It builds reports from World Bank Data360 data and keeps the evidence for every number in them.

## Run

Needs [uv](https://docs.astral.sh/uv/). uv installs Python 3.13 if it is missing.

```
uv sync
cp .env.example .env.local
uv run uvicorn app.main:app --reload --port 8000
```

The API is at `http://localhost:8000/api/v1`. The interactive docs at `http://localhost:8000/api/v1/docs` list the endpoints built so far.

Reports are stored in `atlas.db` in this folder. Delete the file to start empty.

## Laptop stack

The queue and the file store run in Docker, in [Floci AZ](https://floci.io/az/), an emulator of Azure services.

```
docker compose up -d
curl http://localhost:4577/_floci/health
```

Port 4577 is the file store and port 5673 is the queue. `queues.json` lists the queues that exist. Floci AZ starts a second container for the queue, which is why it is given the Docker socket. Messages and files are kept in memory and are gone after a restart.

## Test

```
uv run pytest
```

`tests/README.md` has the conventions and the cases to cover.

## Layout

| Path | What it is |
|---|---|
| `app/main.py` | The app: routes, CORS, a correlation ID on every request, errors as problem details. |
| `app/settings.py` | The only module that reads the environment. |
| `app/auth.py` | Who is calling. A fixed local user in `dev` mode. |
| `app/schemas.py` | The payload models. |
| `app/catalog.py` | Loads `config/` at start. |
| `app/db.py` | The database: the engine, a session per request and the tables. |
| `app/api/` | One module per group of endpoints. |
| `config/` | Report types and persona presets. A file that fails validation stops the app at start. |
| `tests/` | Tests. They compare replies with the example payloads. |
| `docs/frontend-handoff/` | The API contract: endpoint list, example payloads and screens. |

## Settings

`APP_ENV` picks the settings file: `.env.local` on a laptop, which is the default, and `.env.azure` in Azure. An environment variable overrides the file. `.env.example` lists every setting. None has a default in code, so a missing or misspelled one stops the app at start.

`DATABASE_URL` is an SQLAlchemy address. On a laptop it points at a SQLite file. In Azure it points at Azure SQL Database.
