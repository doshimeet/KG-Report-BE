# API endpoints

The Development DataWorkBench back end in Phase 1. Base path `/api/v1`. The browser only talks to this API. It never calls a data source
or a model itself.

| Part | Endpoints | Status |
|---|---|---|
| 1. First build | 14 | Request and response shapes are fixed. Each has an example file. |
| 2. Next | 3 | Same conventions as part 1. |
| 3. Rest of Phase 1 | 23, plus the operations endpoints | For 21 of them only the path is known. |

The example files are in `examples/`. Back-end tests will check responses against the same files.

> **2026-12-13: the full, current list of routes is in [../api/README.md](../api/README.md)** (82 routes, one page for each group, a real
> example for each route, generated from the code). The same text is in Swagger UI at `/api/v1/docs`. This file keeps the first
> build's conventions and fixed example shapes. New since then: data (`POST /data/query`, indicator details, dimensions, coverage),
> `POST /requests/parse`, chats, documents, images, the canvas routes (page and widget layout, undo of a delete, versions), the
> export formats `html`, `docx` and `pptx`, job cancel, and the `code` field of every error.

## Conventions

- JSON in and out, UTF-8, snake_case names, times in ISO 8601 UTC.
- IDs are opaque strings. Send them back as received.
- Long-running work returns `202` with a job ID. Poll `GET /api/v1/jobs/{id}` once a second until `status` is
  `succeeded`, `failed` or `cancelled`, then load the report again.
- An edit sends the `row_version` it was based on. A stale edit returns `409`. A job changes no `row_version` but that of the one widget it builds again, so an edit saved while a job runs on another widget is not stale and does not disturb the job.
- Errors are problem details (RFC 9457) with the media type `application/problem+json`, and always carry a
  `correlation_id`.
- CORS allows `http://localhost:3000` for local development.

| Field | Values |
|---|---|
| Report `status` | `intake`, `planning`, `outline`, `generating`, `draft`, `finalised` |
| Widget `state` | `planned`, `generating`, `failed`, `draft`, `finalised`, `hidden` |
| Widget `type` | `kpi`, `narrative`, `chart`, `table` |
| Widget `width` | `full`, `half`, `third` |
| Job `status` | `queued`, `running`, `succeeded`, `failed`, `cancelled` |
| Job `kind` | `plan`, `generate`, `assist`, `suggest`, `export` |
| Proposal `status` | `pending`, `accepted`, `rejected` |

A job that failed carries `error` with a `code` and a `message`, and the report goes back to the status it had before. Otherwise `error` is null.

`POST /reports/{id}/outline` answers `409` while a job runs on the report. When the job queue does not answer, the job is accepted all the same. It stays `queued` and starts once the queue is back.

A report type carries `min_economies` and `pages`. `POST /reports` answers `422` on `intake.economies` when the request names fewer economies than `min_economies`. `pages` are the pages a report of that type starts with, each with a `title`, `columns` and `widgets` as `{type, width}`. The plan job makes a key figure, a chart or a table of the type once for each indicator of the request, and a text once on its page.

A type whose pages hold no widget, such as `scratch`, gives a report with nothing to generate. Once its plan job is done the report is a `draft` with its empty pages, and `verified` and `current_version` are null. Widgets are added with `POST /widgets`. When the request names no indicator, the report takes only a text written by hand.

`PUT /reports/{id}/outline` reads `row_version` and the IDs of the pages and widgets. Every other field is ignored. It answers `422` for a widget that is not in the report or is sent twice, and when no widget is left.

In a claim, `value` is the text Data360 sent and is never a number. `fingerprint` is the SHA-256 of the row as Data360 sent it, 64 hex digits, and the screens show the first eight. `methodology` and `license` come from the description of the indicator at Data360 and can be null.

`POST /reports/{id}/generate` answers `409` unless the report is in status `outline`. A widget whose data could not be fetched is `failed` and carries a `failure`. The job still ends `succeeded` and the other widgets are filled.

The generate job ends with the check. Every number that names a claim carries `verified`: true when what is shown is the claim's value rounded half up to the decimals shown. A widget and the report carry `verified` as `{n, m}`: n numbers that passed, of m numbers shown. A number typed into text has no claim and counts in m only. A year on its own is not counted. A claim carries a `verdict` once a widget shows it, with `status` `verified` or `failed`. A successful generate job stores version 1.

`PATCH /widgets/{id}/draft` sends the widget's own `row_version` and only what changed. `title` works on every widget. `content` is `{"blocks": [...]}` on a text widget and `{"chart_type": ...}` on a chart, and answers `422` on a key figure or a table, whose numbers come from data. `state` is `hidden` or `draft`: a hidden widget keeps its content and leaves the report's count. `insight` is `{"children": [...]}` with the same text and number pieces as a paragraph, and `null` removes it. Every save runs the check again on the whole report. It answers `409` unless the report is a `draft` and the widget is filled.

Every widget carries `insight`: a sentence or two on what stands out, or null. `origin` says who wrote it: `template`, `model` or `author`. The generate job writes one for a key figure, a chart and a table: the AI model when one is set up, a template otherwise. Its numbers are checked and counted like those of a paragraph.

Work on one widget of a draft starts a job that carries `widget_id`. The report stays a `draft` while it runs, and the widget is `generating`.

- `POST /widgets/{id}/regenerate` builds the widget again from the source, whether it failed or is filled. A text that was edited by hand is written anew. The widget's `row_version` goes up by one.
- `POST /widgets/{id}/assist` takes `{"instruction": "..."}`, up to 1,000 characters, and asks the AI model for a change. Only the widget's own text and facts go to the model. The job ends with a proposal in the widget's `proposal` field, and the widget itself is unchanged. A proposal holds `title`, `content` and `insight`, each null where nothing would change, and its own `verified` count. On a text widget it proposes new text. On a key figure, a chart or a table it proposes a new insight, and on a chart also a `chart_type`. It answers `503` when no AI model is set up and `409` while a proposal waits.
- `POST /proposals/{id}/accept` puts the proposal in place, runs the check and returns the widget. It answers `409` when the widget changed after the proposal was made. `POST /proposals/{id}/reject` leaves the widget as it is. `GET /widgets/{id}/proposals` lists every proposal of the widget, newest first, and `GET /reports/{id}/proposals` every proposal made in the report, newest first, each with the `widget_id` it is for. Both answer in the shape of `proposals.json`. A widget removed for good takes its proposals with it. Neither list of proposals is in the spec's list.
- `POST /widgets` adds a widget at the end of a page: `{"page_id", "type", "title", "width", "by_hand", "indicator", "instruction"}`, of which only the first two are needed. `by_hand: true` makes an empty text to write in. Otherwise a job fills the widget from the source, and `instruction` tells the AI model how to write it. `indicator` is `{source, database, id}` and can be any indicator the source has, also one the request did not name. Left out, the first indicator of the request is used. An indicator the source does not have answers `422`. The reply is `201` with `{"widget": ..., "job_id": ...}`.
- `DELETE /pages/{id}/widgets/{wid}` removes a widget for good and answers `204`. To keep it out of sight and bring it back later, save `state: hidden`.

`POST /reports/{id}/suggestions` asks the AI model which widgets are worth adding to a draft, and answers `202` with a job of kind `suggest`. The report stays a `draft`. Code makes the list the model picks from: the indicators of the report, and the ones the source finds under the same name. The model gets that list, the request of the author, the audience and what the report already has. `GET /reports/{id}/suggestions` returns what the last run picked, three at most: `suggestions.json`. Each has a `type`, an `indicator`, its `name` and a `reason`. To take one, send its `type` and `indicator` to `POST /widgets` with a page. A suggestion that the report has since taken is no longer listed. A pick that is not on the list, that the report already has, or whose reason holds a digit is dropped, since nothing would check that number. The call needs an AI model and counts against the cap like other AI work: `409` unless the report is a `draft`, `503` with no model or while AI work is stopped, `429` at the cap. These two paths are not in the spec's list.

`GET /sources` lists the data sources a report can draw on, as `{id, name}`: `sources.json`. An indicator of a request names its source in `source`, and one sent without it is from `data360`. Each lookup takes `source` as well and searches the first source of the list when it is left out. A source that is not in the list answers `422`.

The two lookups pass what was typed to Data360, in lower case, and return its ten best matches. `q` needs two characters at least. An economy match carries `score`, 100 for an exact match, and `is_group` for a region or an income group. An indicator match carries `years`, the first and last year with values, and `available`, which says whether the economy named in `economy` has values and is null when none was named. A search that finds nothing returns an empty list. When Data360 does not answer, the reply is `502`.

## 1. First build

| Method | Path | Purpose | Request | Response |
|---|---|---|---|---|
| `GET` | `/me` | Who is signed in, and with which roles | - | `me.json` |
| `GET` | `/config/report-types` | The report types for the intake form, each with the pages a report of that type starts with | - | `report-types.json` |
| `GET` | `/config/personas` | The persona presets that prefill audience, tone, length and outline | - | `personas.json` |
| `GET` | `/lookup/economies?q=kenya` | Name to code, for the economy picker | `q`: the text typed | `lookup-economies.json` |
| `GET` | `/lookup/indicators?q=gdp+per+capita&economy=KEN` | Indicator search, for the indicator picker | `q`: the text typed. `economy`: an economy code | `lookup-indicators.json` |
| `GET` | `/reports` | The signed-in author's reports | - | `reports.json` |
| `POST` | `/reports` | Create a report from an intake | `create-report-request.json` | `201` and the report, with `status: intake`. A validation error returns `422`: `problem-422.json` |
| `GET` | `/reports/{id}` | The whole report: pages, widgets and the claims they use | - | `report-outline.json` after the plan job, `report-draft.json` after the generate job |
| `POST` | `/reports/{id}/outline` | Start the plan job, which proposes pages and widgets | - | `202` and `job-accepted.json` |
| `PUT` | `/reports/{id}/outline` | Save the outline after reordering or removing widgets | The report as in `report-outline.json`, with the widgets in their new order and the removed ones left out | The stored report, in the same shape |
| `POST` | `/reports/{id}/generate` | Start the generate job, which fills the widgets | - | `202` and `job-accepted.json` |
| `GET` | `/jobs/{id}` | Job progress, polled once a second | - | `job-running.json` while it runs, `job-succeeded.json` when it is done |
| `PATCH` | `/widgets/{id}/draft` | Save a hand edit: text, title, chart type, insight, hide or show | `patch-draft-request.json` | `patch-draft-reply.json`. A stale `row_version` returns `409`: `problem-409.json` |
| `GET` | `/claims/{id}` | Everything the evidence panel shows for one number | - | `claim.json` |

`POST /reports/{id}/finalise` closes a draft. Every `draft` widget becomes `finalised`, a hidden one stays hidden, the report's status becomes `finalised`, and a new version with the event `finalised` is stored and returned. After that every edit, regenerate, assist, add and delete answers `409`. It answers `409` itself unless the report is a `draft` with no job running on a widget and no proposal waiting for an answer.

A version is a copy of the report and its claims at one moment and never changes. `POST /versions/{vid}/exports` starts a job of kind `export` that makes a PDF of that version, and answers `202` with `job_id` and `export_id`. The report keeps its status while the job runs. Once the job has `succeeded`, `GET /exports/{id}/download` returns the file as `application/pdf` with a file name made of the report's title and the version number. Before that, and after a failed job, it answers `409`. The PDF holds every widget on show, the count of verified numbers, a star on each number that did not pass, and a table of the evidence behind each number.

Every call to the AI model is written to a ledger with the person, the report, the job, the model and the tokens. `GET /usage/me` returns what the caller used since midnight UTC, the cap and whether AI work is stopped: `usage-me.json`. `GET /reports/{id}/usage` returns the calls and tokens of one report. Once a person's tokens of the day reach the cap, a request that would start AI work answers `429` with the type `usage-cap-reached`: generate, regenerate, assist, and a new widget that is not written by hand. The cap is checked when a job starts, so the job that crosses it still finishes.

`PUT /admin/ai-work` takes `{"stopped": true, "reason": "..."}` and stops new AI work for everyone, and `{"stopped": false}` lets it start again. Only a caller with the role `product_owner` may send it, and `403` answers anyone else. `GET /admin/ai-work` returns the state with who changed it and when: `ai-work.json`. While AI work is stopped the same requests answer `503` with the type `ai-work-stopped`. Reading, edits by hand, finalise and export keep working. A report that was already waiting in the queue is written by the template, and a waiting assist job fails with the code `ai-work-stopped`. With no AI model set up, neither the cap nor the switch refuses anything.

`GET /jobs/{id}/events` gives the same progress as a stream of server-sent events. Each event is named `job` and its data is the job exactly as `GET /jobs/{id}` returns it. One is sent when the stream opens and one each time the job changes. The stream ends after the event in which the job is `succeeded`, `failed` or `cancelled`. A comment line keeps a quiet stream open, and a stream closes by itself after 200 seconds, which is under the 240 seconds at which Azure cuts a request, after which the browser opens a new one and gets the current state first. `GET /jobs/{id}` stays as the fallback.

Pages are laid out in an outline or a draft. `POST /reports/{id}/pages` takes `{"title", "columns"}`, both optional, and adds an empty page after the last one: `201` and the page. `PATCH /pages/{id}/layout` takes any of `title`, `columns` (1 to 3) and `widgets`, and returns the page: `layout-request.json`. `widgets` is the whole page in its new order, as `{"id", "width"}` with `width` optional. A widget of another page of the same report moves to this page. Leaving out a widget of the page answers `422`, so nothing is deleted by a layout save. A layout save changes no widget's content, `row_version` or count, and makes no version. A page with nothing on show is left out of the PDF.

Finalise also runs the governance checks on the new version. They are fixed rules in code, and `config/checks.json` says which run and how severe a finding of each is: `info`, `warn` or `blocking`. The first set: no widget failed to build, every number matches its claim, every number names a claim, every widget with data has a source line, every claim has a unit, a source, a time of retrieval and a fingerprint, every indicator comes with its methodology, no year asked for lacks a value, every chart names its axes and its unit. A hidden widget is not checked. Each version carries `checks`: the ID of its last run, the decision and a count for each severity, or null when no run was made. `GET /grace-runs/{id}` returns one run with its findings: `check-run.json`. A finding names its rule, its severity, a message, and the widget or the claim it is about. `POST /versions/{vid}/grace` runs the checks again and answers `201` with the new run. Earlier runs are kept. The checks only report. With `enforce` switched on in the file, `POST /versions/{vid}/exports` answers `409` with the type `checks-blocking` for a version whose last run has a blocking finding.

## 2. Next

| Method | Path | Purpose | Request | Response |
|---|---|---|---|---|
| `POST` | `/widgets/{id}/regenerate` | Build one widget again. Built | - | `202` and `job-accepted.json` |
| `POST` | `/reports/{id}/finalise` | Create a version that never changes. Built | - | One version, shaped like an item of `versions.json` |
| `GET` | `/reports/{id}/versions` | The list of versions. Built | - | `versions.json` |

## 3. Rest of Phase 1

Two endpoints with settled behaviour:

| Method | Path | Purpose | Request | Response |
|---|---|---|---|---|
| `GET` | `/jobs/{id}/events` | The same progress as a stream of events. Built | - | A stream of events, each with the fields of `job-running.json` |
| `POST` | `/versions/{vid}/exports` | Ask for a PDF of a version. Built | - | `202` and `export-accepted.json` |

The remaining paths come from section 11 of the product spec. Only the paths are fixed. The purposes follow the spec's
wording, and no request or response is designed yet. `{kind}` is `reports` in Phase 1.

| Area | Method | Path | Purpose |
|---|---|---|---|
| Profile and configuration | `GET` | `/config/templates` | The report templates |
| Profile and configuration | `GET` | `/sources` | The data sources a report can draw on. Built |
| Profile and configuration | `GET` | `/usage/me` | The signed-in person's usage against the cap. Built |
| Intake and assistant | `PUT` | `/{kind}/{id}/intake` | Save a changed intake |
| Intake and assistant | `POST` | `/{kind}/{id}/intake/validate` | Check an intake |
| Intake and assistant | `POST` | `/{kind}/{id}/assistant/messages` | Send a message to the assistant: the clarification round, and edits aimed at one widget |
| Reports and outline | `POST` | `/reports/{id}/regenerate` | Generate the whole report again |
| Pages and layout | `POST` | `/reports/{id}/pages` | Add a page. Built |
| Pages and layout | `PATCH` | `/pages/{id}/layout` | Save the layout of a page. Built |
| Pages and layout | `POST` | `/pages/{id}/widgets` | Put a widget on a page. Covered by `POST /widgets` and by the layout save |
| Pages and layout | `DELETE` | `/pages/{id}/widgets/{wid}` | Take a widget off a page. Built |
| Widgets and proposals | `POST` | `/widgets` | Create a widget. Built |
| Widgets and proposals | `GET` | `/widgets/{id}/draft` | The draft of one widget. Built: the widget as it is in the report |
| Widgets and proposals | `POST` | `/widgets/{id}/assist` | Ask the AI to change one widget. The answer is a proposal. Built |
| Widgets and proposals | `POST` | `/proposals/{id}/accept` | Accept a proposal. Built |
| Widgets and proposals | `POST` | `/proposals/{id}/reject` | Reject a proposal. Built |
| Jobs | `POST` | `/jobs/{id}/cancel` | Cancel a job |
| Claims and checks | `GET` | `/versions/{vid}/claims/summary` | A summary of the claims of one version |
| Claims and checks | `POST` | `/versions/{vid}/grace` | Run the GRACE checks on a version. Built |
| Claims and checks | `GET` | `/grace-runs/{id}` | The result of one GRACE run. Built |
| Exports | `GET` | `/exports/{id}/download` | Download an exported file. Built |

The spec also mentions operations endpoints for the product owner (a kill switch and usage) without giving paths. Built as `GET` and `PUT /admin/ai-work` and `GET /reports/{id}/usage`.

Four paths in parts 1 and 2 are not in the spec's list: the report list, the report itself and the two lookups. The
lookups cover the job of the assistant, which is not in the first build.

Out of scope for Phase 1 according to the spec: shares, locks, refresh, restore, compare, data download, review, products and publishing, library, imports, skills, connector requests, translations, administration beyond the kill switch, and the delivery API.

## Calls per screen

| Screen | What the author does | Calls |
|---|---|---|
| Reports | Sees the reports made so far and starts a new one. | `GET /me`, `GET /reports` |
| New report | Types the request, picks a preset, an economy, an indicator and the years. | `GET /config/report-types`, `GET /config/personas`, the two lookups while typing, then `POST /reports` and `POST /reports/{id}/outline` |
| Workspace: outline | Reorders or removes widget placeholders, then presses Generate. | `GET /jobs/{id}` until the plan job is done, `GET /reports/{id}`, `PUT /reports/{id}/outline`, `POST /reports/{id}/generate` |
| Workspace: generating | Watches the widgets fill in one by one. | `GET /jobs/{id}` once a second, and `GET /reports/{id}` each time one more widget is done |
| Workspace: draft | Reads, selects a badge, edits the text, switches the chart, asks the AI for a change to one widget and applies or discards it, reads the history of those requests. | `GET /claims/{id}`, `PATCH /widgets/{id}/draft`, `POST /widgets/{id}/assist`, `POST /proposals/{id}/accept` or `POST /proposals/{id}/reject`, `GET /reports/{id}/proposals` |

## OpenAPI

Once the back end runs, it serves an OpenAPI document at `/api/v1/openapi.json`, generated from the same models as the
responses. Front-end types can be generated from it.
