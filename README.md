# Development DataWorkBench: back end

The API behind Development DataWorkBench. It builds reports from World Bank [Data360](https://data360.worldbank.org/) data, and every number in a report is checked against the data it came from.

## Contents

- [How it works](#how-it-works)
- [Requirements](#requirements)
- [Quick start](#quick-start)
- [Configuration](#configuration)
- [Run it by hand](#run-it-by-hand)
- [Tests](#tests)
- [API reference](#api-reference)
- [Extending it](#extending-it)
- [Deployment](#deployment)
- [Troubleshooting](#troubleshooting)

## How it works

![One press of Generate, step by step across the browser, the API, Service Bus, the pipeline worker, Data360, the LLM gateway and Azure SQL](docs/architecture/generate.svg)

1. The browser asks the **API** for a report. The API saves the job and puts its message on a queue before it answers.
2. A **worker** takes the job off the queue, fetches the rows from Data360 and stores each one as a *claim*: a value with its indicator, economy, period, unit and source.
3. The text of the report is written from the claims, by an AI model if one is set, or by a template if not.
4. A **check** (`app/verifier.py`) compares every number in the text with the claim it names. It is plain arithmetic, and the writer cannot switch it off.

More pictures are in `docs/architecture/`.

## Requirements

- Python 3.13 or later
- Node.js 20.9 or later
- The front end, [Report-FE](https://github.com/doshimeet/Report-FE) (branch `dev`), in a folder next to this one
- [uv](https://docs.astral.sh/uv/) and Docker, only if you run it by hand or run the tests

## Quick start

**1. Get both projects, side by side in one folder**

```
mkdir workbench && cd workbench
git clone https://github.com/doshimeet/KG-Report-BE.git
git clone -b dev https://github.com/doshimeet/Report-FE.git
```

No git? Download each project as a zip from GitHub (Code, Download ZIP), unzip both into one folder, and name them `KG-Report-BE` and `Report-FE`.

**2. Run it**

```
cd KG-Report-BE
python3 run.py
```

On Windows use `py -3.13 run.py`.

The first run installs everything and takes a few minutes. When it is done the terminal prints a link. Open it, press Sign in, and use **New report**.

**3. Stop it**

```
python3 run.py down
```

Your reports are kept in `atlas.db` in this folder. Delete that file to start empty.

Other commands: `python3 run.py status` shows what is running, and `python3 run.py logs api` (or `worker`, `web`) shows the logs.

## Configuration

`run.py` writes the settings file (`.env.local`) for you. To change something, edit that file or set it as an environment variable. `.env.example` lists every setting.

| Setting | What it does |
|---|---|
| `ATLAS_WEB_DIR` | The folder of the front end, if it is not `Report-FE` next to this one |
| `ATLAS_PYTHON` | The Python to use, if the default one is older than 3.13 |
| `ATLAS_API_PORT`, `ATLAS_WEB_PORT` | The ports. A busy port is skipped for the next free one |
| `DATA360_URL` | The Data360 address. Empty means only the saved replies in `data360-replies/` answer |
| `MODEL_URL`, `MODEL_NAME`, `MODEL_KEY` | The AI model. Empty means no model and a template writes the text |
| `HTTPS_PROXY` | Your company proxy |
| `SSL_CERT_FILE`, `NODE_EXTRA_CA_CERTS` | A company certificate, for Python and for Node |

> **Data privacy.** The AI model receives report content. Use only a model you may send that to (the company gateway or a model on your computer), never a public service.

## Run it by hand

Use this if you do not want `run.py`. You need `uv`, Docker and Node.js, with the front end next to this folder.

```
uv sync                                   # install the packages
cp .env.example .env.local                # the settings
docker compose up -d                      # the queue and file store (Floci AZ, an Azure emulator)
uv run uvicorn app.main:app --reload --port 8000 --no-access-log   # the API, terminal 1
uv run python -m app.worker               # the worker, terminal 2
```

Then, in `Report-FE/frontend`, run `npm install` once and `npm run dev` (terminal 3). The API is at http://localhost:8000/api/v1 and the web page at http://localhost:3000.

To run all of it in Docker with SQL Server as the database: `docker compose --profile full up -d --build`.

## Tests

```
uv run pytest
```

The same tests on SQL Server, in a container: `docker compose --profile test run --rm tests`.

## API reference

- **Swagger UI:** `/api/v1/docs` on the API's port, for example http://localhost:8000/api/v1/docs. Every route has a summary, its error replies and, where possible, a real example. It needs no token; set `API_DOCS=off` to stop serving it and `openapi.json` on an API that other people reach.
- **Written out:** `docs/api/README.md` lists every route, and each group of routes has its own page in `docs/api/` with the parameters, request fields, answer fields and an example.
- **Keeping it current:** `python -m scripts.make_docs` rewrites `docs/api/`. It needs the network and a working model setting, because it walks the API against live Data360. `tests/test_api_docs.py` fails while `docs/api/` is out of date.

## Extending it

**A new report type.** Add an entry to `config/report-types.json`: its name, the fewest economies a request must name, and the pages a report of that type starts with. Each page lists its widgets as a type and a width. No code changes; the app reads the file when it starts.

**A new data source.** Write a module with four functions, add an entry with its `id`, `name` and `module` to `config/sources.json`, and restart.

| Function | What it returns |
|---|---|
| `economies(text)` | The economies that match, best first, as `{code, name, is_group, score}` |
| `indicators(text, economy)` | The indicators that match, as `{database, id, name, periodicity, years, available}` |
| `indicator(database, id)` | What one indicator is. `name` and `measurement_unit` are needed |
| `claims(about, economies, first, last)` | Its values as claims, oldest first |

`app/data360.py` is the first source and the one to read first; `tests/test_sources.py` plugs in a second one.

**Behaviours worth knowing.** A call to Data360 that fails for a passing reason (a timeout, a network error, "try again", overloaded) is tried twice more, after 3 s and then 8 s. A guided plan never shows the same figure twice, and a report gets one narrative.

## Deployment

Nothing has run on Azure yet. `deploy/azure.sh` builds the image in a container registry and makes two container apps from it, one for the API and one for the worker. Copy `.env.azure.example` to `.env.azure`, fill it in, and run:

```
RESOURCE_GROUP=<group> REGISTRY=<registry> ./deploy/azure.sh
```

It expects an Azure SQL database, a storage account, the model gateway, and a Service Bus namespace with the queues `plan-jobs`, `generate-jobs` and `export-jobs`. Managed identities and the virtual network are not built yet. For sign-in with Microsoft Entra ID, see [Sign-in](#sign-in-with-microsoft-entra-id).

## Troubleshooting

| What you see | What to do |
|---|---|
| "The front end was not found" | Clone `Report-FE` next to this folder, or set `ATLAS_WEB_DIR` to its folder |
| The first run is slow | It is installing the packages; the first start takes a few minutes |
| A port is busy | Nothing to do; the app takes the next free port, and the link it prints shows which |
| Data360 cannot be reached | Check the summary at the end of the start. Behind a company proxy set `HTTPS_PROXY`; for a company certificate set `SSL_CERT_FILE` and `NODE_EXTRA_CA_CERTS`. Meanwhile only the saved replies answer |
| The app stops at start and names a table | Tables are never altered. Move `atlas.db` aside and start again |
| A setting is missing or misspelled | The app stops at start; compare your `.env.local` with `.env.example` |

## Sign-in with Microsoft Entra ID

With `AUTH_MODE=entra` every request but health must carry the user's own access token. The web app signs the user in and gets the token; this API only checks it: Microsoft's signature, the tenant, the app it was issued for, its expiry and the scope `access_as_user`. No client secret is needed. The API must be able to reach `login.microsoftonline.com` for the public keys.

In the app registration:

- Platform: single-page application, with `<web-app-address>/redirect` as a redirect URI.
- Expose an API: the Application ID URI `api://<client-id>` and the scope `access_as_user`.
- To limit who gets in: Enterprise applications, "Assignment required" = Yes, then add users or groups.
- To let someone stop and start AI work: an app role with the value `product_owner`, given to them.

The API needs `AUTH_MODE=entra`, `ENTRA_TENANT_ID` and `ENTRA_CLIENT_ID`. The web app must request the scope `api://<client-id>/access_as_user` and send that token on each request; a proxy in front of the API must pass it on unchanged.

A person's reports, chats and documents belong to their Entra object ID. What was made with `AUTH_MODE=dev` or `token` belongs to those fixed users and does not show for anyone who signs in.
