# Tests

```
uv run pytest               # all
uv run pytest -k reports    # by name
uv run pytest -x -q         # stop at the first failure
```

No running service, no `.env` file and no network are needed. The database is a SQLite file in a temporary folder.

## How it fits together

- `conftest.py` has the fixtures. `client` calls the API in-process, with `/api/v1` as its base path. `example("me")` loads `docs/frontend-handoff/examples/me.json`.
- Every test starts with an empty database.
- The example files are the contract. A test compares a reply with the example file, never with a copy of it.
- IDs, timestamps and correlation IDs differ on every run. `stable(payload)` replaces them, so compare `stable(reply.json())` with `stable(example(...))`. A time in another format than the contract's is not replaced, so it still fails the comparison.
- `row_version` depends on how many writes came before. Set it in the expected payload.
- A test that needs known times uses the `clock` fixture in `test_reports.py`.
- One file per group of endpoints: `test_reports.py`, `test_jobs.py`, `test_widgets.py`, `test_claims.py`, `test_lookup.py`.
- A test name says what must hold: `test_stale_edit_answers_409`.
- A second caller is set up by overriding `current_user` through `app.dependency_overrides`. `test_errors.py` shows how.
- Jobs run inline in tests. When the POST that starts a job returns, the job has ended.

## Tests come before the endpoint

Write the test from the contract, mark it and push it:

```python
@pytest.mark.xfail(reason="POST /reports is not built")
def test_create_report_answers_201(client, example):
    ...
```

`xfail_strict` is on. A marked test keeps the run green while the endpoint is missing, and turns the run red once the endpoint works. The mark comes off in the commit that builds the endpoint.

## Covered

| File | What it checks |
|---|---|
| `test_config.py` | `GET /me`, `/config/report-types` and `/config/personas` equal their example files. A config file with a field outside its model is refused. |
| `test_errors.py` | Problem details on 404 and on a crash, the crash in the log under its correlation ID, CORS for the front-end origin, and 401 on every operation when sign-in is not in `dev` mode. |
| `test_settings.py` | `APP_ENV` picks the settings file. A missing sign-in mode, an unknown one, a missing database address or a misspelled name in the file stops the start. |
| `test_reports.py` | `POST /reports`, `GET /reports` and `GET /reports/{id}`: the created report against `report-outline.json`, the default title, each 422 case with the field it names, the list and its order, 404 for an unknown report and for another author's. |

## To cover

Expected results come from `docs/frontend-handoff/api-endpoints.md` and the example files. Where a rule is not in either, it is in the tables below.

### Every endpoint

| Case | Expected |
|---|---|
| Any error | `application/problem+json` with `type`, `title`, `status`, `detail` and `correlation_id` |
| An ID that does not exist | 404 |
| An object that belongs to another user | 404, the same as an unknown ID |

### POST and PUT /reports/{id}/outline

| Case | Expected |
|---|---|
| POST on a new report | 202 with a `job_id`. The job ends `succeeded` and the report reads like `report-outline.json`: one page, four widgets in state `planned`, `content` null |
| POST while a job runs on the report | 409 |
| PUT with the widgets in another order | 200. Later reads keep that order |
| PUT with one widget left out | 200. The widget is gone from later reads |
| PUT with a widget ID that is not in the report | 422 |
| PUT with a stale `row_version` | 409 |
| PUT when the status is not `outline` | 409 |

### POST /reports/{id}/generate and GET /jobs/{id}

| Case | Expected |
|---|---|
| POST after the outline | 202 with a `job_id`. The job ends `succeeded` and the report is `draft` |
| The Kenya report | 14 of 14 verified: `kpi` 1, `narrative` 3, `chart` 5, `table` 5. Values as in `report-draft.json` |
| POST before an outline exists | 409 |
| POST while a job runs on the report | 409 |
| Job reply at the end | The fields of `job-succeeded.json`, with `progress.done` equal to `progress.total` |
| One widget fails | That widget is `failed` with a `failure` like `widget-failed.json`. The others are `draft`. The report count leaves the failed widget out |

### PATCH /widgets/{id}/draft

| Case | Expected |
|---|---|
| `patch-draft-request.json` on the text widget | A reply like `patch-draft-reply.json`: `row_version` one higher, 1 of 2 verified |
| The report after that edit | 12 of 13 verified |
| Stale `row_version` | 409 like `problem-409.json`, with `current_row_version` |
| A claim reference with a changed `display` | `verified` false for that reference |
| `verified: true` sent for a number that does not match its claim | Ignored. The server decides |
| A reference to an unknown claim, or to a claim of another report | `verified` false |
| A year in plain text, such as 2023 | Not counted |
| A data number typed into the text, such as 1,850 | Counted in the total, not in the verified |
| Chart with `chart_type` set to `bar` | Stored. No job starts |
| Chart with a type outside `allowed_chart_types` | 422 |
| A new `title` and nothing else | Stored |
| Report not in `draft` | 409 |

### GET /claims/{id}

| Case | Expected |
|---|---|
| The 2023 claim of the Kenya report | Like `claim.json`. `value` is the string `1811.216518` and `source.source_row_id` is `dbcc27e9` |
| A claim of another user's report | 404 |

### GET /lookup/economies and GET /lookup/indicators

| Case | Expected |
|---|---|
| `economies?q=kenya` | `KEN` first, then the two power companies with Kenya in the name, as in `lookup-economies.json` |
| `economies` with no `q`, or with one character | 422 |
| `indicators?q=gdp per capita&economy=KEN` | Contains `WB_WDI_NY_GDP_PCAP_KD` with its database, unit and periodicity |

### The whole flow

One test that creates the Kenya report, runs the plan job and the generate job, and makes the hand edit from `patch-draft-request.json`. Data360 runs from saved replies, so the test needs no network.
