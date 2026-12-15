# Aligning the front-end client with the API

The API client of the front end is `frontend/src/atlas/services/` in `Report-FE`. This note sets it, as of commit `f0fb4e8` on `dev`, beside the API in this repository and says what changes in the client.

The API is the fixed side. Its paths, fields and status values stay as `api-endpoints.md` and `examples/` give them, and the client changes to match. Where the client has something the API does not have, "Not in the API" says what the client does in its place.

The client has 46 calls. 24 are paths the API has, 22 are not. The API has 39 calls, and 15 of them are not in the client yet.

`api-endpoints.md` and `examples/` stay the reference. Where this note and they disagree, they win.

## What changes in the client

In this order. Each line has a section below.

1. Every call: field names, the row version, lists, job status and errors.
2. The request form: the body of `POST /reports`.
3. The order of calls: the plan job comes before generate.
4. Widgets: types, states and content.
5. The editor: the pages of the report in place of free positions and sizes, and the drawer, the header and the Reports screen read from the API.
6. Calls to add: 15 that the client lacks.
7. Not in the API: what the client leaves out, and what it does in its place.
8. The look: chart colors and the logo.
9. Editor changes: the AI box in the Properties panel, pickers in the request form, tooltips, pages that fold in the outline with the history of AI requests under them, and room around Delete page.

## Running the two together

The back end starts with the commands under "Run" in the README of this repository. The API is then at `http://localhost:8000/api/v1` and lists every call at `http://localhost:8000/api/v1/docs`.

In the front end:

```
NEXT_PUBLIC_API_BASE_URL=http://localhost:8000/api/v1
NEXT_PUBLIC_API_LIVE=auth
NEXT_PUBLIC_AUTH_BYPASS=true
```

`NEXT_PUBLIC_API_LIVE` takes a comma-separated list of services, such as `auth,catalog,reports`, or `all`, so the client can move over one service at a time. `auth` works today. The name in the app bar and in the editor's account menu falls back to the local user until `displayName` is read from `name`.

Sign-in with Entra ID is not built in the API. It runs with `AUTH_MODE=dev`, answers every call as one fixed user and ignores a bearer token. CORS allows `http://localhost:3000`, and the preflight lets through the headers the client sends.

## Already the same

- The base path and 24 paths.
- Errors are problem details, and every reply carries `X-Correlation-ID`, which the browser may read.
- The reader in `apiStream` works on `GET /jobs/{id}/events` as it is. Each event is named `job` and its data is the job. The line that keeps a quiet stream open carries no data, so the reader skips it.
- The preset widget widths, `third`, `half` and `full`, which the client keeps in `size`.
- `POST /widgets/{id}/assist` takes `{"instruction": "..."}`.
- The color tokens in `frontend/src/styles/globals.css`.

## Every call

| Topic | Client today | Change to |
|---|---|---|
| Field names | camelCase: `rowVersion`, `jobId`, `createdAt` | snake_case: `row_version`, `job_id`, `created_at` |
| Row version of an edit | `If-Match` header | `row_version` in the body. The header is not read |
| A stale edit | 409 with the current content | 409 with `current_row_version`. The client then loads the report again |
| Error code | `code` | The last part of `type`, for example `https://atlas.example/problems/stale-write` |
| Correlation ID in an error | `correlationId` | `correlation_id` |
| Field errors on 422 | A map of field to messages | A list of `{"field", "message"}`. See `problem-422.json` |
| AI work stopped | `code` equal to `kill_switch` | 503 with type `ai-work-stopped`. The daily cap is 429 with type `usage-cap-reached` |
| Repeat of a request | `Idempotency-Key` header | Not sent. A second start of the plan job or the generate job on the same report answers 409 |
| Lists | `{items, nextCursor}` | A plain array, no cursor |
| Start of a job | `{jobId}`, and `{id}` for an export | `{"job_id"}` with 202, `{"job_id", "export_id"}` for an export, and `{"widget", "job_id"}` with 201 for a new widget |
| Job status | `queued`, `running`, `done`, `failed`, `cancelled` | `queued`, `running`, `succeeded`, `failed`, `cancelled` |

The types of every request and reply can be generated from `http://localhost:8000/api/v1/openapi.json`. It holds the schemas of the API, among them `Report`, `Page`, `Widget`, `Job`, `Claim` and `Version`.

## The request form

The client sends `{fields}` with `request`, `reportTypeId` and `personaId` (its own ids, such as `country-profile`, `from-scratch` and `policy-specialist`), `audience`, `toneLength`, `economies` as text and `period` as text. The API takes `create-report-request.json`:

| Field | What the API takes |
|---|---|
| `title` | Optional |
| `intake.request` | The sentence, up to 2,000 characters |
| `intake.report_type` | `country_profile`, `comparative_analysis`, `thematic_brief` or `scratch`, from `GET /config/report-types`. The label is `name` |
| `intake.persona` | `{"id", "version"}` from `GET /config/personas`: `researcher`, `economist`, `policy_specialist`, `data_analyst`, `custom` |
| `intake.audience`, `intake.tone`, `intake.length` | Three texts. A persona gives a value for each |
| `intake.economies` | Codes such as `KEN`, from `GET /lookup/economies?q=kenya`. At least one, and at least `min_economies` of the report type. Each code once: one sent twice answers 422 |
| `intake.indicators` | `{"source", "database", "id"}`, taken from a match of `GET /lookup/indicators?q=gdp+per+capita&economy=KEN`: its `database.id` and its `id`. `source` is an `id` from `GET /sources` and may be left out, which means `data360`. Each indicator once: the same one twice answers 422. May be empty for `scratch` |
| `intake.period` | `{"from": 2019, "to": 2023}`, as numbers |

Data360 finds nothing for a search that holds a comma, and many indicator names hold one. So `q` of `GET /lookup/indicators` carries the words without commas, for example `q=population+total` for "Population, total", and the match whose `name` is the one wanted is taken from the list.

## The order of calls for one report

1. `POST /reports` returns the whole report with status `intake`.
2. `POST /reports/{id}/outline` starts the plan job. The client has no function for it yet. It takes the place of the structure that `createProposal` builds in the browser.
3. The job is followed on `GET /jobs/{id}/events` or `GET /jobs/{id}`. When it has `succeeded`, `GET /reports/{id}` returns the pages with widgets in state `planned`. The canvas opens on these pages.
4. `PUT /reports/{id}/outline` saves a reorder or a removal of widgets, and a new order of pages. Optional, and also not in the client yet. It carries the report's `row_version`. A layout save and an added page each raise that number by one, though neither reads it, so after either the client takes `row_version` from a fresh `GET /reports/{id}`, not from the reply of an earlier outline save.
5. `POST /reports/{id}/generate` starts the generate job. `GET /reports/{id}` then returns the draft. A generate job that succeeds also stores version 1, with the event `generation_complete`.
6. An edit is `PATCH /widgets/{id}/draft` with the `row_version` it was based on. The reply carries the new count of verified numbers: `patch-draft-reply.json`.
7. The evidence behind a number is `GET /claims/{id}`, with the `claim` of the piece that was clicked.
8. `POST /reports/{id}/suggestions` starts a job, and `GET /reports/{id}/suggestions` then lists up to three widgets worth adding. One is taken with `POST /widgets`. Without an AI model the first call answers 503.
9. `POST /reports/{id}/finalise` closes the report and returns the new version. After that every edit, add, delete, regenerate, assist and layout save answers 409, and no call opens the report again.
10. `POST /versions/{id}/exports` starts the export. When its job has `succeeded`, `GET /exports/{id}/download` returns the PDF. Any version can be exported, version 1 included.

A report of type `scratch` has nothing to generate. After step 3 it is a `draft` with one empty page, and widgets are added with `POST /widgets`.

The stream closes by itself after 200 seconds. When it closes and the job is not finished, the client opens it again.

## Widgets

| Topic | Client today | Change to |
|---|---|---|
| Kind | `kind`: `text`, `bar`, `scatter`, `pie` | `type`: `narrative`, `kpi`, `chart`, `table`. A chart has `chart_type` `line` or `bar` |
| Size | `size`, and a free `width` and `height` in canvas units | `width`: `full`, `half` or `third`. The client's numeric `width` and `height` have no field in the API and are not sent |
| Progress | `stage`: `queued`, `loading`, `writing`, `done`, `failed` | `state` on the widget: `planned`, `generating`, `failed`, `draft`, `finalised`, `hidden`. While a widget is `generating`, its `stage` (`claims` or `write`) is in the job's `widgets` list, `{widget_id, state, stage}`, from `GET /jobs/{id}` and each `job` event. The widget in `GET /reports/{id}` has no `stage` |
| Hidden | `hidden: true`, saved with `PATCH /widgets/{id}` | `state: "hidden"`, saved with `PATCH /widgets/{id}/draft`. `state: "draft"` shows it again |
| Text | `{kind: "text", body}` | `content.blocks`, each `{"type": "paragraph", "children": [...]}` (`heading` is accepted too), each child being `{"text"}` or a number `{"claim", "display", "verified"}`. The API writes only paragraphs |
| Data | An array of label and value, edited in the browser | Made by the API from claims and not typed in. See the `content` of each widget in `report-draft.json` |
| Verified count | `verifiedCount`, `claimCount` | `verified: {"n", "m"}` on the widget, the report and each version |
| A failure | `failureCode` | `failure: {"reason", "retryable", "correlation_id"}` |
| Description and citation | A free `description` under the title and a `citation`, both editable. The citation is hidden while the widget is proposed | No description. A filled widget of a draft has `insight`, whose text and number pieces are edited with `PATCH /widgets/{id}/draft` as `{"children": [...]}`, after which its `origin` is `author`. The source line is `source_line`, written by the generate job from the claims and read-only. Neither shows while the widget is `planned`. A chart's `content.description` is a sentence the API writes, read-only too. `PATCH /widgets/{id}/draft` takes only `row_version`, `title`, `state`, `content` and `insight`, and answers 422 for any other field |
| Evidence | A "Verified" badge on every widget whose run is done. It opens a panel built from the widget, always marked "Verified" | The badge reads "n of m verified" from the widget's `verified`. The panel opens from the number that was clicked, with its `claim`, and shows `verdict.status`, which can be `failed`, the first eight hex digits of `fingerprint` after `sha256:`, `license` and `evidence_url` |

A mapping of `state` and `stage` onto the client. `planned` in a report in status `outline` is a proposed widget (`proposed: true`, no stage, the "no data yet" body). `planned` while the report is in status `generating` is `queued`, and so is `generating` with no `stage` yet. `generating` with `claims` is `loading`, and `generating` with `write` is `writing`. `draft` and `finalised` are `done` and end `proposed`. `failed` is `failed`. The state is read from `GET /reports/{id}` and the job, not from a timer. The client's `proposed` is not the API's `proposal`, which holds the answer to an assist request.

A number is shown as `display` gives it. One whose `verified` is `false` gets a mark on screen. The PDF puts a star after it.

## The editor

The API stores a report as pages. A page has `columns`, 1 to 3, and its widgets in order, each with a `width`. The editor shows that. A new page is `POST /reports/{id}/pages`, whether it comes from Add New Page, Blank page, a page template or a page break. A move, by drag or by the outline's arrows, is a layout save of the page the widget goes to (`PATCH /pages/{id}/layout`, with every widget of that page in its new order). A drop changes the order only and never pins a widget at a free spot.

The API stores no `x` and `y`, no free width or height and no page orientation. The `freeform` mode is switched off. So are the free places in the page modes (`placement`: set by a drop, by a page layout or a page template applied to a selected page, or by a page move, and undone by Return to automatic placement), the free resize, and the Horizontal and Vertical toggle. On a page the widgets flow in their order. A new report already opens in `multi` (Multi-Page Report). `freeform` also leaves the header's mode pill, the sub-bar's mode select and the view store's default.

Pages and the layout:

| Topic | Client today | Change to |
|---|---|---|
| Pages | Worked out from the order of the widgets, with no page record. Widgets are packed into rows, and a page takes 2 or 3 rows by orientation, or the rows of a preset. A row that does not fit starts a new page, so turning the pages, a resize, a preset or a pin can move widgets to another page. Frames are `page-<index>` | One frame for each entry of `pages` in `GET /reports/{id}`, keyed by `page.id` and holding `page.widgets` in that order. A frame grows with its widgets. No widget moves to another page because it does not fit |
| Page names | "Page n" in the header of a page on the canvas and on its outline card | `page.title`, with the number beside it if wanted. The plan job takes it from the report type, and a page added without a title is "New page". It is renamed with `PATCH /pages/{id}/layout` and `{"title": "..."}`, 1 to 200 characters |
| Selecting a page | A zero-based index in the view store. The preset last applied to a page is kept by index in `pageLayoutIds`, and wiped when pages move or turn | The page `id`, kept as view state and never sent. The active preset, if shown, is read from the page's `columns` and widths |
| Adding a page | Add New Page in the Outline tab and Blank page in the templates raise `minPages`, and blank frames are drawn after the last page | `POST /reports/{id}/pages` with `{}` or `{"title": "..."}`. The returned page joins the frames, or the report is loaded again, and it is selected by its `id`. `minPages` goes. The control shows only while the report is in `outline` or `draft` |
| Moving pages | The grip and the arrows on an outline card pin every widget of every page where it is drawn, with the page's new index. No call is made | In `outline`, `PUT /reports/{id}/outline` with the current `row_version` and every page in the new order, each with all its widget ids in order. A page left out keeps its old position, so every page is sent. The client draws the report the call returns, and loads it again on 409. In a `draft` no call reorders pages, so the grip and the arrows are hidden. Nothing is pinned |
| Deleting a page | Delete page on the frame and the trash on the outline card delete every widget of the page at once, with Undo. A blank last page goes by lowering `minPages` | No call deletes one page. Both controls stay and empty the page, as on the branch `backend-connection`: in a draft each filled widget is hidden with `PATCH /widgets/{id}/draft` and `state: "hidden"`, so Undo shows it again with `state: "draft"`, and a `failed` widget, which cannot be hidden, is removed for good with `DELETE /pages/{id}/widgets/{wid}`. Both answer 409 while the widget is `generating`. A hidden widget keeps its AI requests in `GET /reports/{id}/proposals`, and a removed one takes them along. In an outline the widgets are left out of `PUT /reports/{id}/outline`, which must name at least one widget. The emptied page stays and is left out of the PDF |
| Moving a widget | A drop pins the widget at the nearest free spot on an 8-unit grid. With no room, it goes before or after the nearest widget in the draft array, depending on which side of it the drop lands on, and page-start flags are handed on. The outline's arrows swap neighbours and unpin | The drop gives a page and an index among its widgets, before or after the nearest one as `reorderTarget` works it out. It is saved with `PATCH /pages/{id}/layout` on that page, with all its widget ids in the new order. The report is then loaded again, so the page the widget left is current. An outline arrow inside a page is a layout save of that page, and past its first or last widget a layout save of the page before or after. No pin and no page-start flag |
| Width and height | Besides `third`, `half` and `full`, any width from 304 to 960 and any height from 240 to 784, set by dragging the right edge, the bottom edge or the corner, or in the Width and Height fields. A row is as tall as its tallest widget, so fewer rows fit on a page | The three widths of the Size control only. The right-edge handle may stay if it snaps to `third`, `half` or `full`. A new width, from the Size control or the handle, saves with `PATCH /pages/{id}/layout` on the widget's page, every widget in order and the new width on this one. The bottom and corner handles, the Width and Height fields and the custom numbers go. All widgets have one height on screen |
| Free places | A dropped widget is pinned at `placement`, x across the page and y down the pages. Once one is pinned, the whole report switches to a free layout. A page move, a page layout on a selected page and a template on a selected empty page pin widgets too. The Properties pane has Return to automatic placement | `placement`, the free layout (`computeFreeLayout`, the `place` result of `dropPlan`, `pinnedSizeFits`) and the button go. A drop is saved as under "Moving a widget". `placement` is never sent: the layout, add-page and outline calls drop a field they do not know with no error, and `POST /widgets` and `PATCH /widgets/{id}/draft` answer 422 when it is sent |
| Orientation | The Horizontal and Vertical toggle turns every page: 2 rows on a 1024 by 896 frame, or 3 rows on 1024 by 1300. It is kept in the draft store and sets the printed sheet. A pinned widget keeps its page and spot, or is unpinned when it no longer fits, and the flowing widgets repaginate, so widgets can change page | No orientation is stored, and the PDF is A4 portrait. The toggle goes. A screen preference that is not saved and never moves a widget to another page may take its place, starting vertical |
| Page layouts | With a page selected, a preset gives the page's widgets the sizes of its slots, clears custom sizes and pins each one in a grid. Widgets past the page's height flow on, perhaps onto another page. With no page selected, the preset is kept for the whole report (`pageLayoutId`), its slot sizes cycle over all widgets, and every placement and custom size is cleared. Empty slots are drawn as placeholders | One `PATCH /pages/{id}/layout` for the selected page: `columns` from the preset (1, 2 or 3, the most widgets in one of its rows) and every widget of the page in its order, each with the width of its slot. Nothing is pinned and no widget leaves the page. A preset for the whole report is one such call for each page. `pageLayoutId` and the empty slots stay screen aids |
| Page templates | With an empty page selected, a template makes `text`, `bar`, `scatter` and `pie` widgets with sample copy, all proposed and pinned in a grid on that page. Otherwise it adds them at the end, proposed as well, the first one starting a new page. No call is made | In a draft only, one `POST /widgets` for each slot, in slot order, with the page's `page_id`, the slot's `width` and the type: `text` as a `narrative` with `by_hand: true`, `bar` as a `chart`, and no `scatter` or `pie`. A chart starts as a line chart, and once filled it is switched to `bar` with `PATCH /widgets/{id}/draft` and `content: {"chart_type": "bar"}`. A chart takes the first indicator of the request unless one is sent. With neither, the call answers 422, and it answers 502 when the source does not answer. Each returned `job_id` is followed. A template that needs a new page first creates it with `POST /reports/{id}/pages`. A page that holds widgets can take a template too, and the new widgets go at its end. No sample copy and no pin. Templates are not offered in an outline |
| Modes | The header's pill and the sub-bar's select offer `freeform`, `single` and `multi`. Page selection, orientation and the page actions work only in the page modes. `single` draws every widget on one page | `freeform` goes, as above. In `single` the one frame mixes several pages of the API, so page actions are not offered there |

The structure and its widgets:

| Topic | Client today | Change to |
|---|---|---|
| The opening structure | Once the questions are confirmed, `createProposal` builds the pages from a table keyed by the client's own type ids: three template pages for each type, 10 or 11 widgets of `text`, `bar`, `scatter` and `pie` with placeholder titles and text, and no page for `from-scratch`. The pages have no titles, and the count does not follow the request. With the API's ids every type gets the default, a text page and a chart page | `createProposal` and its table go, and the canvas opens on the pages of `GET /reports/{id}` after the plan job. `country_profile` gives one page, "Overview", in 2 columns: a key figure, a chart and a table for each indicator of the request, and one text. Each page shows `page.title` and `page.columns`, and each widget its `type`, `width`, `title` and state, with no `scatter`, no `pie` and no placeholder text. The proposed body shows `plan.indicator.name`, `plan.economies` and `plan.period`, which is what the widget will hold. A text has `plan` null, and its body says that it is written from the data after Generate. `GET /config/report-types` has the same pages, for a preview in the request form |
| Changes before Generate | The title, description, size, width and height of a proposed widget can be changed, and it can be moved, resized or deleted | In an outline: the order, the page and one of the three widths of a widget, the title and the columns of a page (`PATCH /pages/{id}/layout`), removal through `PUT /reports/{id}/outline`, and empty pages. The widget title stays read-only until the report is a draft: `PATCH /widgets/{id}/draft` answers 409 in an outline, and the outline save ignores a title. The description field goes |
| Adding a widget | Add in the dock or the palette puts a proposed widget at the end of the whole report, in any state, to wait for Generate. In the page modes the drop point and a selected page are not used | `POST /widgets` with the `page_id` of the selected page, or of the last page when none is selected, the `type` and the `width`. Only in a draft, so Add is disabled otherwise. The returned `job_id` is followed. No widget waits for Generate |
| Start from scratch | `from-scratch` proposes no page and the canvas stays empty. Generate, which is also the only way into the drawer, shows once a widget is added | After the plan job the report is a `draft` with one empty page, "Page 1", and `POST /reports/{id}/generate` answers 409, so Generate is not offered. Add widget sends `POST /widgets` with that `page_id`: a text written by hand, or a key figure, a chart or a table with an indicator. A dock button opens the drawer without a run, so Finalise, the versions and the PDF are reached in a draft |
| Clear | Clear in the dock removes every widget at once without asking, forgets the run and offers Undo | Stays, and empties the canvas as under "Deleting a page", as on the branch `backend-connection`: in a draft each filled widget is hidden with `PATCH /widgets/{id}/draft` and `state: "hidden"`, so Undo shows it again with `state: "draft"`, and a `failed` widget is removed for good with `DELETE /pages/{id}/widgets/{wid}`. In an outline `PUT /reports/{id}/outline` saves the widgets left on the canvas and must name at least one, so an outline cannot be cleared whole |

The drawer, the header and the Reports screen:

| Topic | Client today | Change to |
|---|---|---|
| Generate in the dock | Shows only while the canvas has widgets. With no run in the browser and the switch off, the first press starts one and opens the drawer, and later presses open and close it. A spinner, then a dot: red for a failed widget, amber for a stale version, green when ready | Driven by `report.status`, since a report opened again from the Reports screen has no run in the browser. In `outline` the first press sends `POST /reports/{id}/generate` and opens the drawer. While `generating` the spinner shows. In a `draft` the press opens and closes the drawer. A red dot when any widget is `failed`, a green one for a draft with none failed, and no amber. When the job failed, the report is back in `outline` and the drawer shows `job.error.message` |
| Generate again | After a run the drawer's button runs every visible widget again, also after finalising | Shown only when the report is back in `outline` after a failed job, and it sends `POST /reports/{id}/generate`. In a draft it goes, and the drawer lists the failed widgets, each with a Retry that sends `POST /widgets/{id}/regenerate` when `failure.retryable` is true |
| Progress | "Generating: n of m widgets done", a bar valued at done plus failed, a failure note and a "Simulated run" line | The bar is `progress.done` out of `progress.total`, and `done` already counts a failed widget. Failures are counted from `widgets[].state == "failed"`. A `queued` job shows as waiting. Each widget shows Loading or Writing from its `stage`. A job with `widget_id` set shows on that widget, not as a run in the drawer. The "Simulated run" line goes |
| Finalise | Shown after a run until a version exists, then only in the stale warning. Enabled once the run has finished with a widget done, while nothing runs and the switch is off | Shown while `report.status` is `draft`. The generate job already stores version 1, so "until a version exists" would hide it right after the run. Disabled, with the reason, while a widget is `generating` or a proposal waits. Not blocked by the stop switch or by the number of widgets done |
| Version card | A pill `vN`, "Version N finalised" and "n of m values verified" counted from the widgets done, a list of widgets marked Verified or Not verified, and a "Simulated" line | Filled from `GET /reports/{id}/versions`. Each version is labelled by its `event`: Generated for `generation_complete`, Finalised for `finalised`. The first finalise after a run is version 2. The pill shows only for a finalised version, or with its event. "n of m numbers verified" comes from `version.verified`. In place of the list: the `decision` and counts of `checks`, and the findings from `GET /grace-runs/{checks.run_id}`. `checks` is null until finalise has run the checks. The "Simulated" line goes |
| After finalising | The canvas stays editable. A change makes the version stale, turns the dot amber and shows a warning with its own Finalise button | The report is closed, and no call opens it again. The editor is read-only, with no edit, hide, delete, add, move, resize, template or Generate, and says that the report is closed. The stale state, the amber dot and the second Finalise button go. A report that needs changes is made again with `POST /reports` |
| Download PDF | In the header and on the version card, enabled only for a current finalised version. Both call `window.print()` on a print copy that takes the orientation, the free sizes and the free places | Both export the latest version from `GET /reports/{id}/versions`, or only a finalised one if that is the product's choice: `POST /versions/{id}/exports`, its job, then `GET /exports/{id}/download`. They are enabled when such a version exists, not from a signature held in the browser, and the hint text changes. The `window.print()` copy goes. The PDF is A4 portrait and flows: each page title is a heading, the widgets on show follow one under another at the text width, and no sheet break falls between pages. Widths, columns and places play no part, and empty pages and hidden widgets are left out. A preview, if one stays, shows the pages as sections in order on vertical sheets |
| Cost | "Cost of this report" on the version card, from fixed rates for each kind of widget, and a cost on each version in the Reports list | A usage line in the drawer for the whole report: calls and tokens from `GET /reports/{id}/usage`, and the tokens of the day against the cap from `GET /usage/me`. Only calls to an AI model count, so with none set up both stay at 0. No cost on a version |
| Stop switch | "Stop all generation" at the foot of the drawer once a version exists, for anyone. It sets a flag in this browser, blocks Generate and Finalise and ends a run | Shown only when the roles from `GET /me` include `product_owner`, with or without a version. Its state comes from `GET /admin/ai-work`, or `ai_work_stopped` in `GET /usage/me`, and it is set with `PUT /admin/ai-work` and a reason. It blocks neither Finalise nor export and ends no run. A call that answers 503 `ai-work-stopped` shows that message |
| Title and request in the header | The title is the summary line of the form, and its popover lists the form fields | The title is `report.title`. The popover reads `report.intake` of `GET /reports/{id}`: the type and persona names from the config lists, the request, audience, tone, length, the economies, the indicators by name, and the period from and to |
| Edit request | Reopens the request form. Confirming it again leaves the canvas as it was | The popover is read-only, since the request of a report does not change after `POST /reports`. Edit request becomes "New report from this request", which opens the form filled in and sends `POST /reports` and `POST /reports/{id}/outline` for a new report |
| Reports screen | One "Current draft" from this browser tab, and the versions kept in the browser with their request line, count, cost and time. Open puts a version back on the canvas as a draft, and Continue editing opens `/canvas` with no report id | `GET /reports`, with each report's `status`, such as `outline`, `draft` or `finalised`, and its `verified` count. A report opens in the editor by its `id`, with `GET /reports/{id}`. Its versions come from `GET /reports/{id}/versions`, each with its `event` and a PDF link. No local draft and no cost on a version |

## Call by call

| Service | Function | Client path | What the client calls |
|---|---|---|---|
| auth | `getMe` | `GET /me` | Same path. Returns `{id, name, email, roles}`. Whether AI work is stopped is `ai_work_stopped` in `GET /usage/me` |
| catalog | `getReportTypes` | `GET /config/report-types` | Same path. `{id, name, enabled, min_economies, pages}` |
| catalog | `getPersonas` | `GET /config/personas` | Same path. `{id, version, name, audience, tone, length, outline}` |
| intake | `createReport` | `POST /reports` | Same path. Body as under "The request form". Returns the whole report with 201 |
| intake | `clarifyReport` | `POST /reports/{id}/clarify` | Not in the API. Left out |
| intake | `answerClarifications` | `POST /reports/{id}/clarify/answers` | Not in the API. Left out |
| intake | `resolveEconomyNames` | `GET /resolve/economies?names=` | `GET /lookup/economies?q=`, one name per call. Ten matches with `code`, `name`, `score`, `is_group` |
| intake | `resolveIndicatorNames` | `GET /resolve/indicators?names=` | `GET /lookup/indicators?q=&economy=`. Ten matches with `database` (`{id, name}`), `id`, `name`, `periodicity`, `years`, `available` |
| reports | `getReport` | `GET /reports/{id}` | Same path. `report-outline.json`, `report-draft.json` |
| reports | `listReports` | `GET /reports` | Same path. An array of `{id, title, status, updated_at, verified}` |
| reports | `deleteReport` | `DELETE /reports/{id}` | Not in the API. Left out |
| reports | `patchReportLayout` | `PATCH /reports/{id}/layout` | A widget moves with `PATCH /pages/{id}/layout` on the page it goes to. Pages are reordered with `PUT /reports/{id}/outline` while the report is in `outline`, and not in a draft |
| reports | `listVersions` | `GET /{kind}/{id}/versions` | `GET /reports/{id}/versions`. Reports only. `versions.json` |
| reports | `finalise` | `POST /{kind}/{id}/finalise` | `POST /reports/{id}/finalise`, no body. Reports only. Returns the new version |
| reports | `generateReport` | `POST /reports/{id}/generate` | Same path. 409 unless the status is `outline` |
| reports | `regenerateReport` | `POST /reports/{id}/regenerate` | Not in the API. One widget at a time with `POST /widgets/{id}/regenerate` |
| pages | `getPage` | `GET /pages/{id}` | Not in the API. A page comes with `GET /reports/{id}` |
| pages | `addPage` | `POST /reports/{id}/pages` | Same path. A JSON body is required: `{}`, or `{title, columns}`, both optional ("New page" and 2 when left out). Without a body it answers 422. Returns the page with 201 |
| pages | `patchPageLayout` | `PATCH /pages/{id}/layout` | Same path. Body `{title, columns, widgets: [{id, width}]}` with the widgets in their order, and no row version. `layout-request.json` |
| pages | `deletePage` | `DELETE /pages/{id}` | Not in the API. Left out |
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
| versions | `openVersion` | `POST /versions/{id}/open` | Not in the API. Left out |
| versions | `getVersionCost` | `GET /versions/{id}/cost` | `GET /reports/{id}/usage`: calls and tokens of the report. No amount in money |
| versions | `startExport` | `POST /versions/{id}/exports` | Same path. Returns `{job_id, export_id}` |
| versions | `getExport` | `GET /exports/{id}` | Not in the API. The export is followed through its job |
| versions | `downloadExport` | `GET /exports/{id}/file` | `GET /exports/{id}/download`. The PDF itself. 409 until the job has `succeeded` |
| jobs | `getJob` | `GET /jobs/{id}` | Same path. `job-running.json` |
| jobs | `cancelJob` | `POST /jobs/{id}/cancel` | Not in the API. Left out |
| jobs | `subscribeJobEvents` | `GET /jobs/{id}/events` | Same path |
| admin | `getKillSwitch` | `GET /admin/kill-switch` | `GET /admin/ai-work`: `{stopped, reason, changed_by, changed_at}` |
| admin | `setKillSwitch` | `PUT /admin/kill-switch` | `PUT /admin/ai-work` with `{stopped, reason}`. Needs the role `product_owner`. Jobs that run are not cancelled |
| usage | `getMyUsage` | `GET /usage/me` | Same path. `{calls, tokens, day, cap, ai_work_stopped}` |
| evidence | `getClaim` | `GET /claims/{id}` | Same path. `claim.json` |
| evidence | `getClaimsSummary` | `GET /versions/{id}/claims/summary` | Not in the API. The count is `verified` on the report and on each version |

## Calls to add

| Call | What it is for |
|---|---|
| `POST /reports/{id}/outline` | Starts the plan job |
| `PUT /reports/{id}/outline` | Saves the outline after a reorder of widgets or pages, or a removal |
| `GET /lookup/economies`, `GET /lookup/indicators` | The pickers of the request form. Both take `source` |
| `GET /sources` | The data sources, for a picker once there is more than one |
| `POST /reports/{id}/suggestions`, `GET /reports/{id}/suggestions` | Widgets the AI model suggests adding to a draft, each with a reason. The first starts a job, the second lists up to three as `suggestions.json`. One is taken by sending its `type` and `indicator` to `POST /widgets` |
| `GET /reports/{id}/proposals` | The history of AI requests under the outline: every proposal of the report, newest first, each with its `widget_id`, as `proposals.json` |
| `POST /widgets` | Adds a widget |
| `GET /exports/{id}/download` | The PDF |
| `GET /reports/{id}/usage` | Calls and tokens of one report |
| `POST /versions/{vid}/grace`, `GET /grace-runs/{id}` | The governance checks of a version and their findings |
| `GET /admin/ai-work`, `PUT /admin/ai-work` | The switch that stops AI work |

## Not in the API

The client has these and the API does not. The API does not take them on. Each is left out of the client, or done with a call the API has:

| The client has | What it does in its place |
|---|---|
| The clarification round: `clarifyReport`, `answerClarifications`, `ClarifyStep.tsx`, and the chat in `ClarifyChat.tsx` | The step is left out. The request form leads to `POST /reports` and then `POST /reports/{id}/outline`. The outline is where the author changes the plan, before any data is fetched. The chat stays disabled as it is, since the API has no clarification round. "Editor changes" says what becomes of its button |
| Deleting a report: `deleteReport` | No delete control. A report stays in the list |
| Deleting a page: `deletePage` | No call deletes a page, so `deletePage` is left out. Delete page on a frame and the trash on an outline card stay and empty the page as under "The editor": a filled widget is hidden, a failed one removed. The emptied page stays in the API and is left out of the PDF |
| A layout save of the whole report, to reorder pages or move a widget between pages: `patchReportLayout` | Pages are reordered with `PUT /reports/{id}/outline` while the report is in `outline`, and not at all in a draft. A widget moves to another page with `PATCH /pages/{id}/layout` on the page it goes to |
| Cancelling a job: `cancelJob` | No cancel control. A job ends by itself as `succeeded` or `failed` |
| Bringing back a deleted widget: `restoreWidget`, and the Undo of Delete page and Clear | No restore call. On the branch `backend-connection` a filled widget taken off the canvas, by its own delete, Delete page or Clear, is hidden with `PATCH /widgets/{id}/draft` and `state: "hidden"`, so Undo shows it again with `state: "draft"`. A `failed` widget is removed for good with `DELETE /pages/{id}/widgets/{wid}` |
| Generating a whole report again: `regenerateReport`, and Generate again in the drawer | No such control in a draft. A report is generated once, from the status `outline`, and again only after a generate job failed and put it back in `outline`. After that one widget is built again with `POST /widgets/{id}/regenerate` |
| Opening an earlier version: `getVersion`, `openVersion` | Versions are listed with `GET /reports/{id}/versions` and are read-only. An earlier version is read as its PDF, through `POST /versions/{id}/exports` |
| Cost in money: `getVersionCost`, the cost on the version card and in the Reports list | Calls and tokens are shown: `GET /reports/{id}/usage` for a report, and `GET /usage/me` for the day against the cap. No cost on a version |
| Free positions and free sizes: the `freeform` mode, `placement` in the page modes, a free `width` and `height`, and the page orientation | Switched off, as under "The editor". A widget is `third`, `half` or `full` wide, and the PDF is A4 portrait |
| Page templates | Each slot is one `POST /widgets` in a draft, as under "The editor". `GET /config/templates` is a path only |
| A named page layout: `pageLayoutId` for the report, `pageLayoutIds` for each page | No name is stored. A preset is a layout save of each page it applies to, as under "The editor" |
| Scatter and pie charts | Taken out of the widget list and out of the page templates, where `text-chart` holds a scatter chart and `text-diagram` a pie chart, so no proposed structure has them either. A chart is `line` or `bar`, as `allowed_chart_types` in its content lists, and is switched with `PATCH /widgets/{id}/draft` and `content: {"chart_type": "bar"}` |
| Data typed into a chart: the data editors | Taken out. The values of a key figure, a chart and a table come from the source, and each number names its claim. A typed value answers 422 |
| A summary of claims: `getClaimsSummary` | The count is `verified: {"n", "m"}` on the report, each widget and each version |
| The state of an export: `getExport` | The export is followed through its job |
| A widget that waits for Generate: a widget added as proposed | `POST /widgets` fills a widget at once, or makes an empty text to write in, and only in a draft |
| A description under the title | Left out. A filled widget carries `insight`, as under "Widgets" |
| Changes after finalising, and finalising again | The report is closed and the editor read-only. A report that needs changes is a new report, through `POST /reports` |
| Changing the request of a report: Edit request | Left out. "New report from this request" sends `POST /reports` and `POST /reports/{id}/outline` |

## The look

The tokens in `frontend/src/styles/globals.css` already hold the colors the PDF of a report is drawn with. The tokens and `config/brand.json` both name Open Sans as the font, but no font file is in this repository, so the PDF is set in Helvetica until `OpenSans-Regular.ttf` and `OpenSans-Bold.ttf` are put in `config/fonts/`. Two things differ in the client.

**Chart colors.** `--chart-1` to `--chart-7` are not the colors of the PDF. With these nine, in this order, a series has the same color on screen and in the PDF:

`#106ca1`, `#b65f0c`, `#664ab6`, `#208383`, `#bb3b64`, `#081079`, `#0c7c68`, `#aa0000`, `#767712`

Grid lines are `#ced4de` and dashed, axis text is `#666666`, and bars start at zero. The PDF writes the name of each series in its color under the chart. The values are in `config/brand.json` of this repository.

**The logo.** `brand/world-bank-group-logo-white.svg` in this folder is the World Bank Group mark for dark backgrounds, 250 by 50. It goes straight onto the navy bar of `AppBar.tsx` (landing, reports and access screens), in place of `public/brand/world-bank-group-logo.png` on its white tile. It is at least 24 px tall, with clear space of half its height on every side, not recolored and not stretched. The name of the app follows it. The editor has its own header, `EditorHeader.tsx`, which is white and shows the PNG at 32 px with no tile. The white mark does not show there, so that header either turns navy to carry it, like the bar of the PDF, or keeps the PNG. The PNG is also in the hero of the landing page (`HeroMarks.tsx`). The PDF carries the same mark in its bar.

## Editor changes

These go on top of the branch `backend-connection` of `Report-FE` (pull request 1), so they work against the API. On that branch every call named here is in `frontend/src/atlas/services/` already, except the report's list of proposals and the two suggestion calls.

### The AI box in the Properties panel

A text box is pinned to the bottom of the Properties panel, so it stays in view while the fields above it scroll. The author describes a change to the selected widget and sends it with Enter, or adds a line with Shift and Enter. It takes up to 1,000 characters.

- `assistWidget` sends it: `POST /widgets/{id}/assist`. The answer is `202` with a job, followed on `/jobs/{id}/events` the way Generate follows its job. The widget shows that it is working meanwhile.
- Once the job has `succeeded`, the widget's `proposal` holds the change and the widget itself is unchanged. The proposed version shows in place of the widget, with Apply and Discard. Apply is `acceptProposal` (`POST /proposals/{id}/accept`): it puts the change in, checks the numbers again and returns the widget. Discard is `rejectProposal`.
- The AI changes the wording and title of a text, the insight and title of a key figure, a chart or a table, and the type of a chart. It does not change the data (indicator, economies, years) and does not turn a widget into another type. The placeholder says so, for example "Ask for a shorter text, another angle or a bar chart".
- The box is on only while the report is a `draft`, the widget's `state` is `draft` (filled, not hidden, and no job on it) and its `proposal` is null. Otherwise it is off, with the reason in its tooltip: no content yet, hidden, working, a proposal waiting for Apply or Discard, or the report finalised. A `409` with the type `wrong-state` on sending means one of these changed meanwhile, and the client loads the widget again. A `503` (AI work is stopped, or no AI model is set up) and a `429` (the daily AI limit is reached) show the API's message.
- On Apply, a `409` with the type `stale-write` means the widget changed after the proposal was made: the author discards it and asks again. A `409` with the type `wrong-state` means the proposal was already answered or a job runs on the widget, and the client loads the widget again.
- Above the box are the requests made for this widget so far: `listProposals` returns them newest first, each with what became of it.
- Apply goes through the same write queue as the other edits (`inTurn` in `live/backend.ts`), so it never races an edit typed by hand.

### Pickers in the request form

Economies, Indicators and Period are typed today. On Continue a typed economy is quietly replaced by the first match the lookup returns, and a typed indicator by the match with exactly that name, else the first match with values, else the first match. The request fails only when nothing matches, so a report can be built for an economy or an indicator the author did not mean. A plain list is too long here, with a few hundred economies and groups and thousands of indicators. A searchable picker replaces each field: two letters or more, then a pick from the matches.

- Economies: `GET /lookup/economies?q=`. Several can be picked, shown as chips, with regions and income groups marked (`is_group`). Comparative analysis needs two or more (`min_economies` of the report type in `GET /config/report-types`), and the form says so before Continue.
- Indicators: `GET /lookup/indicators?q=&economy=`. Each match shows its database and the years it has values for. `available` says whether the economy in `economy` has values, and matches without values come last or are greyed out. The search text leaves out commas, since Data360 finds nothing for a search that holds one.
- Period: two year pickers, From and To, within the years the chosen indicators have, with To never before From. They start at the last five years that have values.
- Audience, and Tone and length: filled in from the chosen persona (`GET /config/personas` gives `audience`, `tone` and `length`) and still editable. Custom leaves them to the author.
- A call goes out about 300 ms after the last key, with a loading state meanwhile. A `502` (Data360 did not answer) shows inside the picker with a way to try again.
- `POST /reports` gets the codes that were picked, so Continue no longer looks names up.

With `DATA360_URL` empty the API answers only its saved searches, so the pickers are tried against an API with `DATA360_URL` set.

### Tooltips

`components/ui` has no tooltip. The shadcn Tooltip runs on the `radix-ui` package already installed. One `TooltipProvider` goes at the root, and tooltips go on:

- every button that shows only an icon, with the words of its `aria-label`: back, edit and delete on a widget, the trash icons and drag handles of the outline, zoom out and zoom in, the info button, the chat button, and the chevron of the Generate drawer
- every control that is off, saying why: Download PDF ("Finalise the report to export the PDF"), Finalise, Generate and the AI box
- the Verified chip and the check mark on a number: what it means, and that a click opens the source
- the Done chip and the Waiting line in the body of a widget: what the state means. Neither takes focus today, so each is made focusable for its tooltip to show on keyboard focus
- titles cut short in the outline, such as "GDP per capita, 2019 to ...", with the whole title

The help mark next to Document tree already shows the outline's instructions on hover and focus in a popup of its own. It moves to the same component and keeps that text.

Where a native `title` attribute serves as a hint, the same component replaces it, so every hint looks alike and also shows on keyboard focus. Tooltips come after a short delay, and nothing essential lives only in a tooltip, since a touch screen has no hover.

### Pages that fold in the outline, and the history of AI requests

- Each page of the document tree folds and unfolds with a chevron, and shows its widget count when folded ("Page 2, 2 widgets"). Collapse all and Expand all sit above the tree. A folded page can still be dragged. Selecting a widget on the canvas unfolds its page in the tree and scrolls to it. The chevron goes in the header of the page card in `OutlinePanel.tsx`, and what is folded is remembered in the browser for each report and page.
- Under the tree, a section that folds as well lists the AI requests of the report: for each, the widget's title, what was asked, when, and Applied, Discarded or Waiting. Selecting one selects the widget and opens it in the Properties panel. `GET /reports/{id}/proposals` returns them all at once, newest first, each with its `widget_id`: `proposals.json`. The client has no function for it yet, and one goes beside `listProposals` in `services/widgets.ts`. `PaneSection` fits this section.
- The round chat button opens the chat of the clarification step, which is switched off because the API has no clarification round ("Not in the API"). With the AI box and this history in place, the button goes, or opens the same history.

### Room around Delete page

`PageSheet.tsx` places Delete page 2 px above the bottom edge of the page (`insetBlockEnd: 2`), so it sits on the page border, right under the last widget. It gets a row of its own under the page content, with 12 to 16 px above and below, on the right and in line with the widget count on the left. It stays, and empties the page as under "The editor". It keeps `tabIndex={-1}`: the page frame is hidden from screen readers on purpose, and the trash on the outline card stays the way to the same action by keyboard.

### Two more that the API already has

- Suggestions in the Add tab: `POST /reports/{id}/suggestions` starts a job, and `GET /reports/{id}/suggestions` then lists up to three widgets worth adding, each with its reason. Adding one sends its `type` and `indicator` with the current page to `POST /widgets`. The client has no functions for these two calls yet.
- The AI used today, near the AI box: `GET /usage/me` returns what was used since midnight UTC and the cap, so the limit does not come as a surprise.
