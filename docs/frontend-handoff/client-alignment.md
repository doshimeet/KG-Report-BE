# Aligning the front-end client with the API

The API client of the front end is `frontend/src/atlas/services/` in `Report-FE`. This note compares it, as of commit `16e090a` on `dev`, with the API in this repository. It lists what is already the same, what differs, and what each call of the client becomes.

The client has 46 calls. 24 are paths the API has, 22 are not. The API has 38 calls, and 14 of them are not in the client yet.

`api-endpoints.md` and `examples/` stay the reference. Where this note and they disagree, they win.

## Running the two together

The back end starts with the commands under "Run" in the README of this repository. The API is then at `http://localhost:8000/api/v1` and lists every call at `http://localhost:8000/api/v1/docs`.

In the front end:

```
NEXT_PUBLIC_API_BASE_URL=http://localhost:8000/api/v1
NEXT_PUBLIC_API_LIVE=auth
NEXT_PUBLIC_AUTH_BYPASS=true
```

`NEXT_PUBLIC_API_LIVE` takes one service at a time, so the client can move over service by service. `auth` works today: the name on screen falls back to the local user until `displayName` is read from `name`.

Sign-in with Entra ID is not built in the API. It runs with `AUTH_MODE=dev`, answers every call as one fixed user and ignores a bearer token. CORS allows `http://localhost:3000`, and the preflight lets through the headers the client sends.

## Already the same

- The base path and 24 paths.
- Errors are problem details, and every reply carries `X-Correlation-ID`, which the browser may read.
- The reader in `apiStream` works on `GET /jobs/{id}/events` as it is. Each event is named `job` and its data is the job. The line that keeps a quiet stream open carries no data, so the reader skips it.
- Widget widths: `third`, `half`, `full`.
- `POST /widgets/{id}/assist` takes `{"instruction": "..."}`.

## Differences that touch every call

| Topic | Client | API |
|---|---|---|
| Field names | camelCase: `rowVersion`, `jobId`, `createdAt` | snake_case: `row_version`, `job_id`, `created_at` |
| Row version of an edit | `If-Match` header | `row_version` in the body. The header is not read |
| A stale edit | 409 with the current content | 409 with `current_row_version`. The client then loads the report again |
| Error code | `code` | The last part of `type`, for example `https://atlas.example/problems/stale-write` |
| Correlation ID in an error | `correlationId` | `correlation_id` |
| Field errors on 422 | A map of field to messages | A list of `{"field", "message"}`. See `problem-422.json` |
| AI work stopped | `code` equal to `kill_switch` | 503 with type `ai-work-stopped`. The daily cap is 429 with type `usage-cap-reached` |
| Repeat of a request | `Idempotency-Key` header | Not read. A second start of the plan job or the generate job on the same report answers 409 |
| Lists | `{items, nextCursor}` | A plain array, no cursor |
| Start of a job | `{jobId}` | `{"job_id"}`, and `{"job_id", "export_id"}` for an export |
| Job status | `queued`, `running`, `done`, `failed`, `cancelled` | `queued`, `running`, `succeeded`, `failed`, `cancelled` |

The types of every request and reply can be generated from `http://localhost:8000/api/v1/openapi.json`. It holds 56 schemas, among them `Report`, `Page`, `Widget`, `Job`, `Claim` and `Version`.

## The request form

The client sends `{fields}` with `reportTypeId`, `personaId`, `audience`, `toneLength`, `economies` as text and `period` as text. The API takes `create-report-request.json`:

| Field | What the API takes |
|---|---|
| `title` | Optional |
| `intake.request` | The sentence, up to 2,000 characters |
| `intake.report_type` | `country_profile`, `comparative_analysis`, `thematic_brief` or `scratch`, from `GET /config/report-types`. The label is `name` |
| `intake.persona` | `{"id", "version"}` from `GET /config/personas`: `researcher`, `economist`, `policy_specialist`, `data_analyst`, `custom` |
| `intake.audience`, `intake.tone`, `intake.length` | Three texts. A persona gives a value for each |
| `intake.economies` | Codes such as `KEN`, from `GET /lookup/economies?q=kenya`. At least one, and at least `min_economies` of the report type |
| `intake.indicators` | `{"source", "database", "id"}`, taken from a match of `GET /lookup/indicators?q=gdp+per+capita&economy=KEN`: its `database.id` and its `id`. `source` is an `id` from `GET /sources` and may be left out, which means `data360`. May be empty for `scratch` |
| `intake.period` | `{"from": 2019, "to": 2023}`, as numbers |

## The order of calls for one report

1. `POST /reports` returns the whole report with status `intake`.
2. `POST /reports/{id}/outline` starts the plan job. The client has no function for it yet.
3. The job is followed on `GET /jobs/{id}/events` or `GET /jobs/{id}`. When it has `succeeded`, `GET /reports/{id}` returns the pages with widgets in state `planned`.
4. `PUT /reports/{id}/outline` saves a reorder or a removal. Optional, and also not in the client yet.
5. `POST /reports/{id}/generate` starts the generate job. `GET /reports/{id}` then returns the draft.

A report of type `scratch` has nothing to generate. After step 3 it is a `draft` with one empty page, and widgets are added with `POST /widgets`.

The stream closes by itself after 200 seconds. When it closes and the job is not finished, the client opens it again.

## Widgets

| Topic | Client | API |
|---|---|---|
| Kind | `kind`: `text`, `bar`, `scatter`, `pie` | `type`: `narrative`, `kpi`, `chart`, `table`. A chart has `chart_type` `line` or `bar`. There is no scatter and no pie |
| Size | `size` | `width` |
| Progress | `stage`: `queued`, `loading`, `writing`, `done`, `failed` | `state`: `planned`, `generating`, `failed`, `draft`, `finalised`, `hidden`. While `generating`, `stage` is `claims` or `write` |
| Hidden | `hidden: true`, saved with `PATCH /widgets/{id}` | `state: "hidden"`, saved with `PATCH /widgets/{id}/draft`. `state: "draft"` shows it again |
| Text | `{kind: "text", body}` | `content.blocks`, each a paragraph of pieces: `{"text"}` or a number `{"claim", "display", "verified"}` |
| Data | An array of label and value | Made by the API from claims. See the `content` of each widget in `report-draft.json` |
| Verified count | `verifiedCount`, `claimCount` | `verified: {"n", "m"}` on the widget, the report and each version |
| A failure | `failureCode` | `failure: {"reason", "retryable", "correlation_id"}` |

A mapping of `state` and `stage` onto the client's stages: `planned` is `queued`, `generating` with `claims` is `loading`, `generating` with `write` is `writing`, `draft` and `finalised` are `done`, `failed` is `failed`.

## The canvas

The API stores a report as pages. A page has `columns`, 1 to 3, and its widgets in order, each with a `width`. That covers the single-page and multi-page modes of the editor: a page break is a new page (`POST /reports/{id}/pages`), and a move is a layout save of the page the widget goes to.

The API stores no `x` and `y`. Positions of the free-form mode are not saved by it.

## Call by call

| Service | Function | Client path | In the API |
|---|---|---|---|
| auth | `getMe` | `GET /me` | Same path. Returns `{id, name, email, roles}`. Whether AI work is stopped is `ai_work_stopped` in `GET /usage/me` |
| catalog | `getReportTypes` | `GET /config/report-types` | Same path. `{id, name, enabled, min_economies, pages}` |
| catalog | `getPersonas` | `GET /config/personas` | Same path. `{id, version, name, audience, tone, length, outline}` |
| intake | `createReport` | `POST /reports` | Same path. Body as under "The request form". Returns the whole report with 201 |
| intake | `clarifyReport` | `POST /reports/{id}/clarify` | Not in the API |
| intake | `answerClarifications` | `POST /reports/{id}/clarify/answers` | Not in the API |
| intake | `resolveEconomyNames` | `GET /resolve/economies?names=` | `GET /lookup/economies?q=`, one name per call. Ten matches with `code`, `name`, `score`, `is_group` |
| intake | `resolveIndicatorNames` | `GET /resolve/indicators?names=` | `GET /lookup/indicators?q=&economy=`. Ten matches with `database`, `id`, `name`, `years`, `available` |
| reports | `getReport` | `GET /reports/{id}` | Same path. `report-outline.json`, `report-draft.json` |
| reports | `listReports` | `GET /reports` | Same path. An array of `{id, title, status, updated_at, verified}` |
| reports | `deleteReport` | `DELETE /reports/{id}` | Not in the API |
| reports | `patchReportLayout` | `PATCH /reports/{id}/layout` | A widget moves with `PATCH /pages/{id}/layout` on the page it goes to. Reordering pages is not in the API |
| reports | `listVersions` | `GET /{kind}/{id}/versions` | `GET /reports/{id}/versions`. Reports only. `versions.json` |
| reports | `finalise` | `POST /{kind}/{id}/finalise` | `POST /reports/{id}/finalise`, no body. Reports only. Returns the new version |
| reports | `generateReport` | `POST /reports/{id}/generate` | Same path. 409 unless the status is `outline` |
| reports | `regenerateReport` | `POST /reports/{id}/regenerate` | Not in the API. One widget at a time with `POST /widgets/{id}/regenerate` |
| pages | `getPage` | `GET /pages/{id}` | Not in the API. A page comes with `GET /reports/{id}` |
| pages | `addPage` | `POST /reports/{id}/pages` | Same path. Body `{title, columns}`, both optional. Returns the page with 201 |
| pages | `patchPageLayout` | `PATCH /pages/{id}/layout` | Same path. Body `{title, columns, widgets: [{id, width}]}` with the widgets in their order. `layout-request.json` |
| pages | `deletePage` | `DELETE /pages/{id}` | Not in the API |
| pages | `addWidget` | `POST /pages/{id}/widgets` | `POST /widgets` with `{page_id, type}` and optionally `title`, `width`, `by_hand`, `indicator`, `instruction`. Returns `{widget, job_id}` with 201 |
| pages | `deleteWidget` | `DELETE /pages/{id}/widgets/{wid}` | Same path. 204. The widget is gone for good |
| pages | `restoreWidget` | `POST /pages/{id}/widgets/{wid}/restore` | Not in the API. A widget that should come back is hidden instead of deleted |
| widgets | `getWidget` | `GET /widgets/{id}` | `GET /widgets/{id}/draft` |
| widgets | `getWidgetDraft` | `GET /widgets/{id}/draft` | Same path. Returns the widget as it is in the report |
| widgets | `saveWidgetDraft` | `PATCH /widgets/{id}/draft` | Same path. Body `{row_version}` and what changed: `title`, `content`, `state`, `insight`. `patch-draft-request.json`, `patch-draft-reply.json` |
| widgets | `patchWidget` | `PATCH /widgets/{id}` | `PATCH /widgets/{id}/draft` with `state` |
| widgets | `regenerateWidget` | `POST /widgets/{id}/regenerate` | Same path |
| widgets | `assistWidget` | `POST /widgets/{id}/assist` | Same path and body. Returns 202 and a job. The proposal is in the widget's `proposal` once the job has `succeeded` |
| widgets | `listProposals` | `GET /widgets/{id}/proposals` | Same path |
| widgets | `acceptProposal` | `POST /proposals/{id}/accept` | Same path. Returns the widget |
| widgets | `rejectProposal` | `POST /proposals/{id}/reject` | Same path |
| versions | `getVersion` | `GET /versions/{id}` | Not in the API. Versions come with `GET /reports/{id}/versions` |
| versions | `openVersion` | `POST /versions/{id}/open` | Not in the API |
| versions | `getVersionCost` | `GET /versions/{id}/cost` | `GET /reports/{id}/usage`: calls and tokens of the report. No amount in money |
| versions | `startExport` | `POST /versions/{id}/exports` | Same path. Returns `{job_id, export_id}` |
| versions | `getExport` | `GET /exports/{id}` | Not in the API. The export is followed through its job |
| versions | `downloadExport` | `GET /exports/{id}/file` | `GET /exports/{id}/download`. The PDF itself. 409 until the job has `succeeded` |
| jobs | `getJob` | `GET /jobs/{id}` | Same path. `job-running.json` |
| jobs | `cancelJob` | `POST /jobs/{id}/cancel` | Not in the API |
| jobs | `subscribeJobEvents` | `GET /jobs/{id}/events` | Same path |
| admin | `getKillSwitch` | `GET /admin/kill-switch` | `GET /admin/ai-work`: `{stopped, reason, changed_by, changed_at}` |
| admin | `setKillSwitch` | `PUT /admin/kill-switch` | `PUT /admin/ai-work` with `{stopped, reason}`. Needs the role `product_owner`. Jobs that run are not cancelled |
| usage | `getMyUsage` | `GET /usage/me` | Same path. `{calls, tokens, day, cap, ai_work_stopped}` |
| evidence | `getClaim` | `GET /claims/{id}` | Same path. `claim.json` |
| evidence | `getClaimsSummary` | `GET /versions/{id}/claims/summary` | Not in the API. The count is `verified` on the report and on each version |

## In the API and not in the client

| Call | What it is for |
|---|---|
| `POST /reports/{id}/outline` | Starts the plan job |
| `PUT /reports/{id}/outline` | Saves the outline after a reorder or a removal |
| `GET /lookup/economies`, `GET /lookup/indicators` | The pickers of the request form. Both take `source` |
| `GET /sources` | The data sources, for a picker once there is more than one |
| `POST /reports/{id}/suggestions`, `GET /reports/{id}/suggestions` | Widgets the AI model suggests adding to a draft, each with a reason. The first starts a job, the second lists up to three as `suggestions.json`. One is taken by sending its `type` and `indicator` to `POST /widgets` |
| `POST /widgets` | Adds a widget |
| `GET /exports/{id}/download` | The PDF |
| `GET /reports/{id}/usage` | Calls and tokens of one report |
| `POST /versions/{vid}/grace`, `GET /grace-runs/{id}` | The governance checks of a version and their findings |
| `GET /admin/ai-work`, `PUT /admin/ai-work` | The switch that stops AI work |

## Open

The client has these and the API does not. Each needs an agreement before either side builds it:

- The clarification round before a report is planned.
- Deleting a report or a page, and reordering pages.
- Cancelling a job.
- Bringing back a deleted widget.
- Generating a whole report again.
- Opening an earlier version for editing.
- Cost as an amount in money.
- Positions on a free-form canvas.
- Scatter and pie charts.
