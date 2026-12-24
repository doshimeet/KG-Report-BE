# Tests

```
uv run pytest               # all
uv run pytest -k reports    # by name
uv run pytest -x -q         # stop at the first failure
```

No running service, no `.env` file and no network are needed. The database is a SQLite file in a temporary folder, the queue is a list in memory and Data360 answers from `data360-replies/`.

The tests in `tests/stack/` are the exception. They need the laptop stack (`docker compose up -d`) and are skipped when it is not running.

## How it fits together

- `conftest.py` has the fixtures. `client` calls the API in-process, with `/api/v1` as its base path. `example("me")` loads `docs/frontend-handoff/examples/me.json`.
- Every test starts with an empty database and an empty queue.
- `intake_request` is the Kenya request from the contract, as a copy a test can change.
- The example files are the contract. A test compares a reply with the example file, never with a copy of it.
- IDs, timestamps and correlation IDs differ on every run. `stable(payload)` replaces them, so compare `stable(reply.json())` with `stable(example(...))`. A time in another format than the contract's is not replaced, so it still fails the comparison.
- `row_version` depends on how many writes came before. Set it in the expected payload.
- A test that needs known times uses the `clock` fixture in `test_reports.py`.
- One file per group of endpoints: `test_reports.py`, `test_outline.py`, `test_generate.py`, `test_widgets.py`, `test_claims.py`, `test_lookup.py`.
- A test name says what must hold: `test_stale_edit_answers_409`.
- `switch_author()` makes every later request come from another author.
- A job waits until the test calls `run_jobs()`, which does what the worker does. Before the call the job is `queued`, after it the job is `succeeded` or `failed`.

## Tests come before the endpoint

Write the test from the contract, mark it and push it:

```python
@pytest.mark.xfail(reason="POST /reports is not built")
def test_create_report_answers_201(client, example):
    ...
```

`xfail_strict` is on. A marked test keeps the run green while the endpoint is missing, and turns the run red once the endpoint works. The mark comes off in the commit that builds the endpoint.

## Where to start

Three pieces of work that need nothing that is not built yet. Each has its own file, so it does not collide with the tests written alongside the code.

1. `tests/stack/`: what the code relies on from the queue and the file store. `test_queue.py` shows the pattern. To add: a message given back is delivered again, a message is in the dead-letter queue after three deliveries, two workers never get the same message, and a file written to the store reads back the same. The same tests run against Azure later, unchanged.
2. `tests/test_limits.py`: requests at the edges. A request text of 2,000 and of 2,001 characters, 50 and 51 economies, a year sent as text, a year far in the past or the future, an economy code in lower case, the same economy twice. Where a reply looks wrong, keep the test, mark it `xfail` and give the reason.
3. `tests/test_together.py`: two requests at the same moment, from two threads. Two starts of the plan job on one report: one answers 202, the other 409, and one job exists. Two saves of the outline with the same `row_version`: one answers 200, the other 409.

After that come the tables under "To cover", in the order of the build: the rest of generate, hand edits, lookups.

## Covered

| File | What it checks |
|---|---|
| `test_config.py` | `GET /me`, `/config/report-types` and `/config/personas` equal their example files. A config file with a field outside its model is refused. |
| `test_errors.py` | Problem details on 404 and on a crash, the crash in the log under its correlation ID, CORS for the front-end origin, and 401 on every operation when sign-in is not in `dev` mode. |
| `test_entra_auth.py` | `AUTH_MODE=entra` with tokens signed by a key made in the test: a good token names the user, and each person sees only their own reports. A token that is expired, for another tenant or app, signed by another key, unsigned, without the scope or an ID token is refused. The keys are also fetched once from a stand-in on this machine. |
| `test_settings.py` | `APP_ENV` picks the settings file. A missing sign-in mode, an unknown one, a missing database address or a misspelled name in the file stops the start. So does a database whose tables were made by older code. |
| `test_outline.py` | `POST` and `PUT /reports/{id}/outline` and `GET /jobs/{id}`: the outline against `report-outline.json`, the job from `queued` to `succeeded`, a second start while a job waits, a message delivered twice, a plan that fails, a job started while the queue is down and sent later, the one line the API logs for it and the one line a worker stops with when it cannot reach the queue, neither with the key of the queue in it, the correlation ID kept on the job, the saved order, a removed widget, each 422 case, a stale `row_version`, two writers on one report. |
| `test_data360.py` | The connector: an indicator from a saved reply, an indicator Data360 does not have, a call with no saved reply. The rows of Kenya for 2019 to 2023, oldest first, and the three replies that are refused: an error, no rows, a reply that is cut off. |
| `test_claims.py` | A row becomes a claim: the 2023 row against `claim.json`, the value kept as the text Data360 sent, a fingerprint that follows the row and not the time of the fetch, extra columns kept, no licence at the source. How a value is shown: two decimals, a half rounded up. `GET /claims/{id}` against `claim.json`, and 404 for an unknown claim and for another author's. |
| `test_generate.py` | `POST /reports/{id}/generate`: 202 and the job in `queued`, 409 outside `outline`, the whole draft against `report-draft.json` with 14 of 14 numbers verified, a number shown wrongly caught by the check, version 1 and the list of versions, the stage of a widget while the job runs, each number tied to the claim of its own year, one claim per row, the job's widget list, a message delivered twice, rows Data360 does not give, a failure that is not worth a retry, a crash in the job, a job that runs again, two economies. |
| `test_writer.py` | The text: the Kenya paragraph, a number as a piece that names its claim and never typed in, the sentence for each shape of a series (a rise, a fall, a dip, a peak, a flat year, one or two years), one paragraph per indicator and economy, the sentence in a chart description, the source line. |
| `test_verify.py` | The check: a shown number against its claim for each way of rounding, a mark the caller sent, an unknown claim, numbers typed into text, years and names with digits, a chart point by point. |
| `test_edits.py` | `PATCH` and `GET /widgets/{id}/draft`: the edit of `patch-draft-request.json` against `patch-draft-reply.json`, the report count after it (12 of 13), a stale `row_version` against `problem-409.json`, a number shown with other decimals or another value, a mark sent by the caller, a claim of another report, the verdict of a claim shown wrongly, a chart type, each kind of content that is refused, a title alone, hide and show, the insight of each widget, an insight edited and removed. |
| `test_model.py` | The AI model, with a stand-in for the service: what one call sends and returns, the key, an answer that cannot be used, a service that is down. The rules on an answer: a marker becomes a number that names its claim, a value typed in or worked out goes back once with the reason, then the template writes. A number in the name of an indicator, a title, the text as it stands and the author's request, a whole report written by the model and checked. |
| `test_one_widget.py` | Work on one widget of a draft. Built again: a failed one, a text edited by hand, no new version, not twice at once, a crash. A request to the AI model: 503 without a model, the proposal and the unchanged widget, what goes to the model, accept, reject, a stale proposal, a chart, an answer refused twice. The report's list of requests against `proposals.json`, newest first, only its own and only for its author, a hidden widget keeping its requests and a removed one taking them along. A widget added by hand and from the data, and one removed. |
| `test_lookups.py` | `GET /lookup/economies` and `/lookup/indicators` against their example files, a group of economies, a search that finds nothing, 422 below two characters, 502 when the source has no answer. Live calls against a stand-in for the endpoint: one handshake, a reply as an event stream or as JSON, rows that come in several replies, a saved reply when the endpoint is down, a new handshake after a failure, the pause between two calls. A report on two economies and one on two indicators. |
| `test_versions.py` | `POST /reports/{id}/finalise`: a second version, widget states, no change afterwards, 409 for an outline, a running job or a waiting proposal. A version keeps the report as it was. `POST /versions/{vid}/exports` and `GET /exports/{id}/download`: the job, the PDF with its numbers, count and evidence, a star on a number that did not pass, a hidden widget left out, an earlier version, a file that is not ready, a job that crashes. The look of the PDF from `config/brand.json`: the name and the page number on every page, a changed name, footer and colors, the fonts put in the file only when both are there, a logo drawn once, the colors of a chart in order, a bar chart that starts at zero, a color that is not one refused. The queues in `queues.json` against the ones the code uses. |
| `test_usage.py` | The ledger: a row for each call of a job, the widget of a one-widget job, a failed job, nothing without a model. `GET /usage/me` and `GET /reports/{id}/usage`. The cap: 429 for every request that starts AI work, everything else still works, one token under the cap, each person and each day. `PUT` and `GET /admin/ai-work`: 403 without the role, 503 for AI work while stopped, reading, edits and export while stopped, jobs that waited in the queue. |
| `test_stream.py` | `GET /jobs/{id}/events`: one event for a finished job, a job followed to its end, an event only when something changed, the comment that keeps a quiet stream open, the stream that ends by itself, 404 for another author's job. |
| `test_layout.py` | `POST /reports/{id}/pages` and `PATCH /pages/{id}/layout`: a new page, order and widths, a widget moved to another page, title and columns alone, 422 for a widget left out, sent twice or unknown, an outline, 409 on a finalised report, 404 for another author's page, content and versions left alone, an empty page left out of the PDF. |
| `test_checks.py` | The governance checks: a run on finalise and its summary on the version, each rule on a small report with one thing wrong, a hidden widget, `POST /versions/{vid}/grace` and `GET /grace-runs/{id}`, 404 for another author's run, export with enforcement off and on, severity and the set of rules from the file. |
| `test_report_types.py` | Report types: a report gets the pages, columns and widgets of its type, a data widget once for each indicator and a text once on its page. Each type of the file fills in with every number verified. A type that needs two economies refuses one, and a type that is switched off is refused. A report from scratch is a draft with one empty page that takes widgets, and with no indicator it takes only a text written by hand. A plan job fails with its reason when the type is gone from the file. An entry the app cannot build is refused: an unknown widget type, four columns, no page. |
| `test_sources.py` | Sources: `GET /sources` equals its example file. A second source plugged in beside Data360 gives a whole report with every number verified, and its claims name it. A lookup goes to the source it names, and to the first one when none is named. A source that is unknown or switched off is refused by the lookups and by `POST /reports`. An indicator stored without a source is from Data360. A module that lacks one of the four functions is not accepted as a source. |
| `test_suggest.py` | Suggestions: the picks of the model against `suggestions.json`, and what the model is sent. A pick is dropped when it is not on the list, when its type is not a data widget, when the report has it, when its reason is empty, too long or holds a digit, and three are kept. An answer with no list gives none. A suggestion is taken with `POST /widgets` and then leaves the list. The newest run is the one listed. When the search of the source fails, the report's own indicators are still offered. 409 outside a draft, 503 with no model, 404 on another author's report. A model that gives no answer fails the job and leaves the report a draft, and so does AI work stopped while the job waited. The call is in the ledger. A widget can show any indicator the source has, and one it does not have answers 422. |
| `test_deploy.py` | `deploy/azure.sh` against a stand-in for `az` that only writes down what it is called with: a first run makes the environment and both apps, with the passwords as secrets and each value as one word. A later run changes the image and the settings. `AUTH_MODE=dev` with a public address is refused before `az` is called. |
| `stack/test_queue.py` | A job goes from the API through the Floci AZ queue to the worker. A job whose message could not be sent is sent by the worker. A generate job goes through its own queue. Work on one widget goes through the generate queue. An export goes through its own queue and the file store. A worker started for one queue leaves the jobs of the others. |
| `test_reports.py` | `POST /reports`, `GET /reports` and `GET /reports/{id}`: the created report against `report-outline.json`, the default title, each 422 case with the field it names, the list and its order, 404 for an unknown report and for another author's. |

## To cover

Expected results come from `docs/frontend-handoff/api-endpoints.md` and the example files. Where a rule is not in either, it is in the tables below.

### Every endpoint

| Case | Expected |
|---|---|
| Any error | `application/problem+json` with `type`, `title`, `status`, `detail` and `correlation_id` |
| An ID that does not exist | 404 |
| An object that belongs to another user | 404, the same as an unknown ID |

### The whole flow

One test that creates the Kenya report, runs the plan job and the generate job, and makes the hand edit from `patch-draft-request.json`. Data360 runs from saved replies, so the test needs no network.
