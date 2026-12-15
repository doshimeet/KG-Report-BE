# Development DataWorkBench back end

FastAPI service behind Development DataWorkBench. It builds reports from World Bank Data360 data and keeps the evidence for every number in them.

## Architecture

![Development DataWorkBench on Azure: the browser and Entra ID, a Container Apps environment with the web app, the API and the two workers, Service Bus, Azure SQL Database, Blob Storage, Key Vault, Application Insights and Container Registry, with Data360 and the LLM gateway outside](docs/architecture/azure.png)

Solid parts are Phase 1 and dashed parts come later. The line under each part is what stands in for it on a laptop, and the blue path is one press of Generate. Sign-in through Entra ID, Key Vault, Application Insights, the virtual network and the short-lived download link are not built yet: `deploy/azure.sh` keeps keys as Container Apps secrets, both apps write their log lines to the console, and the API passes a PDF through itself. The export worker is the same program started for the export queue alone, as `python -m app.worker export-jobs`. The script starts one worker for all three queues.

![One press of Generate, step by step across the browser, the API, Service Bus, the pipeline worker, Data360, the LLM gateway and Azure SQL](docs/architecture/generate.svg)

The API saves the job and puts its message on the queue before it answers. Progress is asked for in short calls, or followed on `GET /jobs/{id}/events`.

![How a number gets its mark: the row from Data360 is stored as a claim, the sentence names the claim, and code compares the two](docs/architecture/number-check.svg)

The check in `app/verifier.py` is plain arithmetic. It runs after the writer, and the writer cannot switch it off.

![The same code on a laptop and in Azure, with one variable that picks the settings file](docs/architecture/laptop-and-azure.svg)

`APP_ENV` picks the settings file, and `app/settings.py` is the only module that reads the environment.

### Later

Not built yet: staged copies of a bulk source beside the live one, and a shared map of the codes each source uses.

![Two ways to read a source: live from Data360, or staged copies of a bulk source that a nightly job loads](docs/architecture/sources.svg)

![The shared map: each source's code for Kenya points at one identity, which belongs to groups](docs/architecture/shared-map.svg)

## Run

### Quick start: two things installed, one command

You need **Python 3.13 or later** and **Node.js 20.9 or later**. Nothing else: no Docker, no uv. Paste this in a terminal.

Clone the back end and the front end side by side in one folder (the front end is not downloaded for you):

```
mkdir atlas && cd atlas
git clone https://github.com/doshimeet/KG-Report-BE.git
git clone -b dev https://github.com/doshimeet/Report-FE.git
```

Then, on macOS and Linux:

```
cd KG-Report-BE && python3 run.py
```

On Windows (PowerShell):

```
cd KG-Report-BE; py -3.13 run.py
```

No git: download each zip (Code, Download ZIP), unzip both into one folder, name them `KG-Report-BE` and `Report-FE` (the front end unzips as `Report-FE-dev`), then run the same command inside `KG-Report-BE`. If the front end is somewhere else, set `ATLAS_WEB_DIR` to its folder.

The first run installs everything and takes a few minutes; then the terminal prints the link to open (usually http://localhost:3000), where the API is, and whether Data360 can be reached. After that the terminal keeps showing all the logs (the API, the worker and the web app) live. Ctrl+C only stops the watching: the program keeps running. Add `--no-logs` to get your prompt back instead. Stop it with `python3 run.py down`; start it again with `python3 run.py`. Nothing else needs setting up: the settings file `.env.local` is written for you.

### The manual way, step by step

Use this when you would rather do each step yourself, or the one command above does not suit the computer.

1. Make one empty folder anywhere, for example `atlas`, and open a terminal in it.
2. Get the two projects into that folder, side by side. With git:
   ```
   git clone https://github.com/doshimeet/KG-Report-BE.git
   git clone -b dev https://github.com/doshimeet/Report-FE.git
   ```
   Without git, download each page's zip (Code, Download ZIP), unzip both into the folder, and rename the front end's folder to `Report-FE` (it unzips as `Report-FE-dev`) and the backend's to `KG-Report-BE`. The folder then holds exactly `KG-Report-BE` and `Report-FE`.
3. Open the terminal in `KG-Report-BE` (`cd KG-Report-BE`).
4. Run `python3 run.py` (Windows: `py -3.13 run.py`). It does the rest: it makes a private Python environment in the `.venv` folder, installs the packages for both projects, writes `.env.local`, starts the API, the worker and the web page, and prints the link.
5. Open the link it prints (usually http://localhost:3000) in a browser. Use the **New report** form in the top bar: pick an economy and an indicator, then press Generate.
6. The terminal now shows all the logs (API, worker, web app) live. Ctrl+C stops the watching only; the program keeps running. To stop it, run `python3 run.py down` in the same folder. Your reports stay in `atlas.db`.

If the Python on the computer is older than 3.13 and you have a newer one installed elsewhere, run it as `ATLAS_PYTHON=/path/to/python3.13 python3 run.py`.

### What run.py does

On a computer with Python 3.13 and Node.js 20.9 or later. It installs the API's packages into `.venv`, installs the front end's packages (it finds `Report-FE` beside this folder, or the folder named in `ATLAS_WEB_DIR`; it does not download it, and when it is missing it stops and says where it looked), writes `.env.local`, starts the API, the worker and the front end, and prints where to open. Jobs wait in the database and the worker runs them (`QUEUE_CONNECTION=local`), exports go to the folder `exports/`, and Data360 is called live (`DATA360_URL`), so nothing needs a container. `python run.py status`, `logs api|worker|web` and `down` do what they say. A busy port is skipped for the next free one.

If the computer is behind a company proxy, set `HTTPS_PROXY`; for a company certificate set `SSL_CERT_FILE` (Python and pip) and `NODE_EXTRA_CA_CERTS` (Node and npm). The summary at the end says whether Data360 can be reached; when it cannot, only the saved replies in `data360-replies/` answer. `ATLAS_PYTHON` picks the Python, `ATLAS_API_PORT`, `ATLAS_WEB_PORT` and `ATLAS_WEB_DIR` change the ports and the front end's folder.

The AI model is off unless `MODEL_URL` is set in `.env.local`. It receives report content, so it must be a model you may send that to (the company gateway or one on this computer), never a public service.

### With Docker (the Azure-like setup)


Needs [uv](https://docs.astral.sh/uv/), Docker and Node.js 20 or later. Clone this repository and [Report-FE](https://github.com/doshimeet/Report-FE) side by side. Until pull request 1 of Report-FE is merged, its connection to this API is on the branch `backend-connection`.

| Where | Command | What it does |
|---|---|---|
| This folder, once | `uv sync` | Installs the packages, and Python 3.13 if it is missing |
| This folder, once | `cp .env.example .env.local` | Copies the example settings into `.env.local`, which the app reads. With them the app needs no key: Data360 answers from saved replies and a template writes the text |
| `Report-FE/frontend`, once | `npm install` | Installs the packages of the front end |
| `Report-FE/frontend`, once | `printf '%s\n' NEXT_PUBLIC_API_BASE_URL=http://localhost:8000/api/v1 NEXT_PUBLIC_API_LIVE=all NEXT_PUBLIC_AUTH_BYPASS=true > .env.local` | Tells the front end where the API is and turns its connection on. The last setting lets Sign in work without Entra ID |
| This folder | `docker compose up -d` | Starts Floci AZ, which stands in for Service Bus and Blob Storage |
| This folder | `curl http://localhost:4577/_floci/health` | Checks that Floci AZ is up: the reply says `"status":"UP"` |
| This folder, terminal 1 | `uv run uvicorn app.main:app --reload --port 8000 --no-access-log` | Starts the API at `http://localhost:8000/api/v1`, with its interactive docs at `/api/v1/docs`. It reloads when the code changes |
| This folder, terminal 2 | `uv run python -m app.worker` | Starts the worker, which takes jobs off the queue and runs them |
| `Report-FE/frontend`, terminal 3 | `npm run dev` | Starts the front end at `http://localhost:3000`. Sign in on the landing page, then open the editor at `/canvas` |

The last three keep running, so each gets a terminal of its own. The API writes one line per request: method, path, status, time and the correlation ID, which the worker's line for the job of that request carries too. With queue names after it, as in `uv run python -m app.worker export-jobs`, a worker takes the jobs of those queues only. A job started while no worker runs waits in the queue. A job started while the queue is down waits in the database, and the worker sends its message once the queue is back.

Or run all of it in Docker, with SQL Server as the database:

```
docker compose --profile full up -d --build
```

The API is at the same address, and `docker compose logs -f worker` shows the jobs. Stop the two `uv run` commands first, because both ways use port 8000. In this mode the model and live Data360 calls are off unless `MODEL_URL`, `MODEL_NAME` and `DATA360_URL` are set in the shell that starts the stack. A model that runs on the laptop is reached from a container as `http://host.docker.internal:<port>/v1`.

Text is written by the AI model when `MODEL_URL` in `.env.local` holds the address of a chat completions API, with `MODEL_NAME` and, if the service wants one, `MODEL_KEY`. With `MODEL_URL` empty no model is called and a template writes. The model's answer is used only when every value in it names a fact it was given. Otherwise it gets one more try, and then the template writes.

Data360 answers from the saved replies in `data360-replies/` while `DATA360_URL` is empty, so nothing is called and only the saved economies, indicators and years work. With the address of the Data360 MCP endpoint in `DATA360_URL` every call is live, at most one a second, and a saved reply is used when a call fails and one exists. `uv run python -m app.data360 TOOL 'ARGUMENTS AS JSON'` makes one live call and saves its reply.

Reports are stored in `atlas.db` in this folder. Delete the file to start empty. Tables are created at start and never altered, so after a change to a table the app stops at start and says so. Move the file aside and start again.

## Laptop stack

The queue and the file store run in Docker, in [Floci AZ](https://floci.io/az/), an emulator of Azure services. `docker compose up -d` starts it and this shows whether it is up:

```
curl http://localhost:4577/_floci/health
```

With `--profile full` the stack also has SQL Server on port 1433, the API and the worker. SQL Server is built for Intel and AMD only, so on Apple silicon Docker runs it under emulation. Its data is kept in a volume. On a Mac the driver, `mssql-python`, loads OpenSSL from the folder of Homebrew's `openssl` formula and takes version 3 or older. Where that formula is version 4, the driver connects from the containers and not from the Mac itself.

Port 4577 is the file store and port 5673 is the queue. `queues.json` lists the queues that exist. Floci AZ starts a second container for the queue, which is why it is given the Docker socket. Messages and files are kept in memory and are gone after a restart.

When the queue cannot be reached, the worker stops with one line that says so and how to start the queue. The API still answers `202`, keeps the job and logs one line. The worker sends the job's message once it runs again.

## Test

```
uv run pytest
```

The same tests on SQL Server, in a container:

```
docker compose --profile test run --rm tests
```

`tests/README.md` has the conventions and the cases to cover.

## API reference

Swagger UI is at `/api/v1/docs` (the document at `/api/v1/openapi.json`): every route is in a group, has a summary, its error
replies and, where the walk below could make one, a real example. The same text is written out in `docs/api/`: `README.md` lists
all 82 routes and each group has a page with the parameters, the request fields, the answer fields and an example.

```
python -m scripts.make_docs         # rewrites docs/api (needs the network: it walks the API against the live Data360)
python -m scripts.check_live        # calls every route of the running stack and prints what each answered
```

`scripts/api_tour.py` is that walk, one pass through every route in the order a person uses them. The tests run it too
(`tests/test_api_tour.py`), so a route the walk does not reach fails the build. `tests/test_api_docs.py` fails while `docs/api`
is out of date.

## Layout

| Path | What it is |
|---|---|
| `app/main.py` | The app: routes, CORS, a correlation ID on every request, errors as problem details. |
| `app/settings.py` | The only module that reads the environment. |
| `app/auth.py` | Who is calling. A fixed local user in `dev` mode. |
| `app/schemas.py` | The payload models. |
| `app/catalog.py` | Loads `config/` at start. |
| `app/db.py` | The database: the engine, a session per request and the tables. |
| `app/queue.py` | Puts a job on the queue of its kind, and sends the messages that could not be sent earlier. |
| `app/worker.py` | Takes jobs off the queue and runs them. |
| `app/plan.py` | The plan job: builds the pages and widgets of a report from its report type. |
| `app/generate.py` | The generate job: fetches the rows of each indicator, stores them as claims and fills the widgets. |
| `app/builders.py` | The content of a key figure, a chart and a table, made by code from claims. |
| `app/writer.py` | The text and the insight of a widget, written from claims by the AI model or, without one, by a template. |
| `app/model.py` | The one call to the AI model. |
| `app/assist.py` | The assist job: a change to one widget asked of the AI model, kept as a proposal. |
| `app/suggest.py` | The suggest job: widgets the AI model picks as worth adding, from a list made by code. |
| `app/verifier.py` | The check: every shown number against the claim it names. |
| `app/versions.py` | The report as it was at one moment, kept with its claims. |
| `app/export.py` | The export job: one version as a PDF file, in the look of `config/brand.json`. |
| `app/checks.py` | The governance checks: rules run on a version when a report is finalised. |
| `app/usage.py` | Cost control: the ledger of calls to the AI model, the cap for each person, the switch that stops AI work. |
| `app/files.py` | The file store, where exported files are kept. |
| `app/sources.py` | The data sources named in `config/sources.json`, and which one an indicator comes from. |
| `app/data360.py` | The first source, and the only module that talks to Data360: live, or from the saved replies in `data360-replies/`. |
| `app/claims.py` | Turns a Data360 row into a claim: the value with its indicator, economy, period, unit and source. Also how a value is shown. |
| `app/api/` | One module per group of endpoints. |
| `app/data_query.py` | The data query: the values of indicators for economies and years, a claim for each point. |
| `app/parse.py` | Reads a request typed in words (economies, indicators, years) against Data360's own lists. No AI model. |
| `app/chat.py`, `app/documents.py` | The reply of a chat from the request and the data, and the text of uploaded documents with its search. |
| `app/export_formats.py` | The HTML, Word and PowerPoint exports. |
| `app/openapi_docs.py` | The groups, summaries, error replies and examples of the OpenAPI document. |
| `scripts/` | `api_tour.py` (a walk through every route), `check_live.py` (the same against a running stack), `make_docs.py` (writes `docs/api`). |
| `docs/api/` | The API reference, generated. |
| `config/` | Report types, persona presets, data sources, the limits on AI work, the governance checks and the look of the PDF. A file that fails validation stops the app at start. |
| `data360-replies/` | Replies saved from the public Data360 endpoint, one file per call. |
| `compose.yaml`, `queues.json` | The laptop stack and the queues it has. |
| `Dockerfile` | The image of the API and the worker. `ROLE=worker` starts the worker. |
| `deploy/azure.sh`, `.env.azure.example` | The two apps on Azure Container Apps, and the settings they take. Not run yet. |
| `tests/` | Tests. They compare replies with the example payloads. |
| `docs/frontend-handoff/` | The API contract: endpoint list, example payloads and screens. |
| `docs/architecture/` | The pictures under Architecture. |

## Azure

Nothing has run on Azure yet. `deploy/azure.sh` was checked against the help of Azure CLI 2.91 and against a stand-in for `az`, and `tests/test_deploy.py` runs it that way.

```
cp .env.azure.example .env.azure
RESOURCE_GROUP=<group> REGISTRY=<registry> ./deploy/azure.sh
```

The script builds the image in the container registry and makes two container apps from it, `atlas-api` and `atlas-worker`. Every setting of `.env.azure` becomes an environment variable of both, and the four that hold a password or a key are kept as secrets. A second run puts a new commit in place.

It expects what the settings point at to exist: an Azure SQL database, a storage account, the model gateway, and a Service Bus namespace with the three queues:

```
for queue in plan-jobs generate-jobs export-jobs; do
  az servicebus queue create --resource-group <group> --namespace-name <namespace> --name $queue \
    --lock-duration PT5M --max-delivery-count 3
done
```

Three things are not built, and they shape what the script does:

- Sign-in. `AUTH_MODE=entra` answers 401 to everything, and `AUTH_MODE=dev` answers anyone as one user with every role. So the API gets an address inside the Container Apps environment only, and the script refuses `INGRESS=external` with `dev`.
- Managed identities. The database, the queue and the file store are reached with the connection strings of the settings file.
- The virtual network. The script makes the Container Apps environment without one, and an environment cannot join a network later, so the subnet goes into the script before its first run.

## Report types

A report type is an entry in `config/report-types.json`: its name, the fewest economies a request must name, and the pages a report of that type starts with. Each page lists its widgets as a type and a width. A key figure, a chart or a table is made once for each indicator of the request, and a text once on its page. A page with no widget starts empty.

A new entry is a new report type. No code changes, and the app reads the file when it starts.

## Sources

A data source is a module with four functions, named in `config/sources.json`:

| Function | What it returns |
|---|---|
| `economies(text)` | The economies that match what was typed, best match first, as `{code, name, is_group, score}`. |
| `indicators(text, economy)` | The indicators that match, as `{database, id, name, periodicity, years, available}`. |
| `indicator(database, id)` | What one indicator is. `name` and `measurement_unit` are needed, `periodicity` is read. |
| `claims(about, economies, first, last)` | Its values as claims, oldest first. `about` is what `indicator()` returned. |

A claim has the fields of `docs/frontend-handoff/examples/claim.json`. A function that cannot answer raises `Failure` with a code, such as `indicator-not-found`, `no-data` or `source-unavailable`.

A call to Data360 that fails for a passing reason (it timed out, a network error, "try again", overloaded) is tried twice more, after 3 s and then 8 s; any other error fails at once. A guided plan never shows the same figure twice: a data slot takes the next indicator its widget type does not show yet, and is skipped when none is left; a report gets one narrative; images always stay.

To add a source, write the module, add an entry with its `id`, `name` and `module` to the file, and restart the app. A module that is missing, or lacks one of the four functions, stops the app at start. `app/data360.py` is the one to read first, and `tests/test_sources.py` plugs in a second one.

## Brand

`config/brand.json` sets how an exported PDF looks: the name in the bar at the top of every page, the fonts, and the colors of the bar, the headings, the text, the tables and the lines of a chart. The colors in the file are the World Bank's navy, blues and chart colors.

- `fonts` names two TTF files under `config/`. When both are there they are put in the PDF. When one is missing the PDF is set in Helvetica, which every PDF reader has. No font file is in the repository. For Open Sans, which is under the SIL Open Font License, put `OpenSans-Regular.ttf` and `OpenSans-Bold.ttf` in `config/fonts/`.
- `logo` names an image under `config/`, drawn at the left of the bar at half the bar's height. The one in `config/logo/` is the World Bank Group mark for dark backgrounds. Empty means no logo.
- `footer` is a line for the foot of every page, such as a classification. Empty prints the title and the version there.

A color that is not `#` and six hex digits stops the app at start.

## Settings

`APP_ENV` picks the settings file: `.env.local` on a laptop, which is the default, and `.env.azure` in Azure. An environment variable overrides the file. `.env.example` lists every setting. None has a default in code, so a missing or misspelled one stops the app at start.

`DATABASE_URL` is an SQLAlchemy address. With `uv run` on a laptop it points at a SQLite file. In the containers it points at SQL Server. In Azure it points at Azure SQL Database.

`QUEUE_CONNECTION` is a Service Bus connection string. On a laptop it points at Floci AZ. In Azure it points at the Service Bus namespace.

`FILES_CONNECTION` is a Blob Storage connection string, for the exported files. On a laptop it points at Floci AZ. In Azure it points at the storage account. `folder:<path>` keeps the files in a folder instead, which is what the tests do.
