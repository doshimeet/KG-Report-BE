# Development DataWorkBench API reference

Every route of the API, with its request, its answer and a real example. Generated from the code by `python -m scripts.make_docs`: do not edit these files by hand. The same text is in Swagger UI at `/api/v1/docs`, and the machine-readable form is [openapi.json](openapi.json).

Base path `/api/v1`. Conventions, errors and where the numbers come from: see the start of any page, or Swagger UI.

## [Chats](chats.md)

A conversation that asks for data. Replies stream. The widgets of a reply go to a report.

| Route | What it does |
|---|---|
| [`GET /chats`](chats.md#get-chats) | The chats of the caller, newest first |
| [`POST /chats`](chats.md#post-chats) | A new chat |
| [`DELETE /chats/{id}`](chats.md#delete-chatsid) | Takes the chat off the list |
| [`PATCH /chats/{id}`](chats.md#patch-chatsid) | Renames, archives or restores a chat, or gives it a document |
| [`GET /chats/{id}/export`](chats.md#get-chatsidexport) | The chat as a file: md (text/markdown) or txt (text/plain) |
| [`DELETE /chats/{id}/messages`](chats.md#delete-chatsidmessages) | Clears the chat and keeps it in the list |
| [`GET /chats/{id}/messages`](chats.md#get-chatsidmessages) | List Messages |
| [`POST /chats/{id}/messages`](chats.md#post-chatsidmessages) | Sends a message |
| [`GET /chats/{id}/messages/{message_id}/events`](chats.md#get-chatsidmessagesmessage_idevents) | The reply as server-sent events: steps (all so far, each time one starts or ends), token, question, quotes, widgets, done (the whole message) or error |
| [`POST /chats/{id}/messages/{message_id}/stop`](chats.md#post-chatsidmessagesmessage_idstop) | Ends a reply that is still being made |
| [`POST /chats/{id}/restore`](chats.md#post-chatsidrestore) | Restore Chat |
| [`POST /reports/{id}/widgets/from-chat`](chats.md#post-reportsidwidgetsfrom-chat) | Adds widgets of a chat reply to a report (the Add to report button) |

## [Documents](documents.md)

Files the author uploads. Their text is searched here and never leaves the organisation.

| Route | What it does |
|---|---|
| [`GET /documents`](documents.md#get-documents) | List Documents |
| [`POST /documents`](documents.md#post-documents) | Uploads a txt, md, csv, json or pdf file of at most 2 MB |
| [`POST /documents/search`](documents.md#post-documentssearch) | The sentences of the documents that best answer the query, as quotes taken word for word from the text |
| [`DELETE /documents/{id}`](documents.md#delete-documentsid) | Takes the document off the list |
| [`GET /documents/{id}`](documents.md#get-documentsid) | Read Document |

## [Images](images.md)

The pictures of image widgets.

| Route | What it does |
|---|---|
| [`POST /images`](images.md#post-images) | Stores a PNG, JPEG, WebP or GIF of at most 10 MB |
| [`DELETE /images/{id}`](images.md#delete-imagesid) | Takes the picture away, but keeps it, so that an Undo works |
| [`GET /images/{id}`](images.md#get-imagesid) | The picture |

## [Data and requests](data-and-requests.md)

The numbers behind every chart, and the reading of a request typed in words.

| Route | What it does |
|---|---|
| [`POST /data/compute`](data-and-requests.md#post-datacompute) | Works out new figures from values of the source: add, subtract, average, minimum, maximum, growth, share or rank |
| [`POST /data/estimate`](data-and-requests.md#post-dataestimate) | About how many values a data query reads and how long that takes, without reading them |
| [`POST /data/query`](data-and-requests.md#post-dataquery) | The values of one or more indicators for some economies and years |
| [`POST /requests/correct`](data-and-requests.md#post-requestscorrect) | Has the AI model correct the spelling of what was typed into the text boxes of a request |
| [`POST /requests/parse`](data-and-requests.md#post-requestsparse) | Turns the conversation so far into the fields of a request, or says what is still missing |
| [`POST /requests/suggestions`](data-and-requests.md#post-requestssuggestions) | Suggests widgets for a request from what it asks and how much data each indicator has |
| [`POST /requests/widgets`](data-and-requests.md#post-requestswidgets) | Changes the widgets and the scope of a request as the author asks in words |

## [Lookups and indicators](lookups-and-indicators.md)

Economies and indicators of Data360: search, details, dimensions and coverage.

| Route | What it does |
|---|---|
| [`GET /indicators/{database_id}/{indicator_id}`](lookups-and-indicators.md#get-indicatorsdatabase_idindicator_id) | What Data360 says about one indicator: unit, definition, methodology, source, licence and how to cite it |
| [`GET /indicators/{database_id}/{indicator_id}/coverage`](lookups-and-indicators.md#get-indicatorsdatabase_idindicator_idcoverage) | The first and the last year with a value, for each economy named (codes, separated by commas) |
| [`GET /indicators/{database_id}/{indicator_id}/dimensions`](lookups-and-indicators.md#get-indicatorsdatabase_idindicator_iddimensions) | The dimensions an indicator is split by, and the values of each |
| [`GET /lookup/economies`](lookups-and-indicators.md#get-lookupeconomies) | Find Economies |
| [`GET /lookup/indicators`](lookups-and-indicators.md#get-lookupindicators) | Find Indicators |

## [Account and configuration](account-and-configuration.md)

Who is signed in, and the lists that fill the forms.

| Route | What it does |
|---|---|
| [`GET /admin/ai-work`](account-and-configuration.md#get-adminai-work) | Read Switch |
| [`PUT /admin/ai-work`](account-and-configuration.md#put-adminai-work) | Stops new AI work, or lets it start again |
| [`GET /config/page-templates`](account-and-configuration.md#get-configpage-templates) | The page templates of the guided form: the widgets each one starts with, and the layouts it allows |
| [`GET /config/personas`](account-and-configuration.md#get-configpersonas) | Personas |
| [`GET /config/report-sections`](account-and-configuration.md#get-configreport-sections) | The sections a report can have around its widgets, in their usual order |
| [`GET /config/report-types`](account-and-configuration.md#get-configreport-types) | Report Types |
| [`GET /config/sources`](account-and-configuration.md#get-configsources) | The sources a report can draw on, and whether each may leave the organisation |
| [`GET /me`](account-and-configuration.md#get-me) | Me |
| [`GET /sources`](account-and-configuration.md#get-sources) | List Sources |
| [`GET /usage/me`](account-and-configuration.md#get-usageme) | What the caller used today, the cap, and whether AI work is stopped |

## [Claims and checks](claims-and-checks.md)

The evidence behind a number, and the governance checks of a version.

| Route | What it does |
|---|---|
| [`GET /claims/{id}`](claims-and-checks.md#get-claimsid) | One claim: a value of a widget, or a value that a data query gave (POST /data/query) |
| [`GET /grace-runs/{id}`](claims-and-checks.md#get-grace-runsid) | Read Run |
| [`POST /versions/{id}/grace`](claims-and-checks.md#post-versionsidgrace) | Runs the checks on one version again |
| [`GET /widgets/{id}/claims`](claims-and-checks.md#get-widgetsidclaims) | The claims of the numbers one widget shows, so the evidence panel needs no call for each number |

## [Versions and exports](versions-and-exports.md)

A report as it was at one moment, and the files made of it (pdf, html, docx, pptx).

| Route | What it does |
|---|---|
| [`GET /exports/{id}`](versions-and-exports.md#get-exportsid) | The state of one export: queued, ready or failed |
| [`GET /exports/{id}/download`](versions-and-exports.md#get-exportsiddownload) | Download |
| [`GET /versions/{id}`](versions-and-exports.md#get-versionsid) | One version with the report as it was and the claims it was written from |
| [`GET /versions/{id}/cost`](versions-and-exports.md#get-versionsidcost) | What the AI model was used for on the report up to this version |
| [`POST /versions/{id}/exports`](versions-and-exports.md#post-versionsidexports) | Starts the job that makes a file of one version: pdf (the default), html, docx or pptx |
| [`POST /versions/{id}/open`](versions-and-exports.md#post-versionsidopen) | The report as it was in this version, to look at |
| [`GET /widgets/{id}/versions`](versions-and-exports.md#get-widgetsidversions) | The widget as it was in each version of its report, newest first |

## [Jobs](jobs.md)

The progress of slow work.

| Route | What it does |
|---|---|
| [`GET /jobs/{id}`](jobs.md#get-jobsid) | Read Job |
| [`POST /jobs/{id}/cancel`](jobs.md#post-jobsidcancel) | Stops a job |
| [`GET /jobs/{id}/events`](jobs.md#get-jobsidevents) | The same progress as server-sent events: one event named job each time the job changes, until it is finished |

## [Pages and widgets](pages-and-widgets.md)

The canvas: pages, widgets, their layout, edits by hand and the proposals of the AI model.

| Route | What it does |
|---|---|
| [`PATCH /pages/{id}`](pages-and-widgets.md#patch-pagesid) | Renames a page, sets its columns or moves it to another place in the report |
| [`PATCH /pages/{id}/layout`](pages-and-widgets.md#patch-pagesidlayout) | Saves the title and the columns of a page, and the order and the widths of its widgets |
| [`DELETE /pages/{id}/widgets/{widget_id}`](pages-and-widgets.md#delete-pagesidwidgetswidget_id) | Takes a widget off its page for good |
| [`POST /pages/{id}/widgets/{widget_id}/restore`](pages-and-widgets.md#post-pagesidwidgetswidget_idrestore) | Puts a widget back that DELETE /pages/{id}/widgets/{widget_id} took off, at the place it had |
| [`POST /proposals/{id}/accept`](pages-and-widgets.md#post-proposalsidaccept) | Puts what the proposal holds in place of the widget's own, and runs the check again |
| [`POST /proposals/{id}/reject`](pages-and-widgets.md#post-proposalsidreject) | Leaves the widget as it is |
| [`POST /widgets`](pages-and-widgets.md#post-widgets) | Adds a widget at the end of a page: an empty text to write in, or one that a job fills from the data |
| [`PATCH /widgets/{id}`](pages-and-widgets.md#patch-widgetsid) | Changes the title, the width or the layout of a widget |
| [`POST /widgets/{id}/assist`](pages-and-widgets.md#post-widgetsidassist) | Asks the AI model to change one widget |
| [`PUT /widgets/{id}/computation`](pages-and-widgets.md#put-widgetsidcomputation) | Has a widget show what is worked out from the figures of one element, or its own figures again |
| [`GET /widgets/{id}/draft`](pages-and-widgets.md#get-widgetsiddraft) | Read Widget |
| [`PATCH /widgets/{id}/draft`](pages-and-widgets.md#patch-widgetsiddraft) | Save Edit |
| [`PUT /widgets/{id}/draft`](pages-and-widgets.md#put-widgetsiddraft) | The same as PATCH /widgets/{id}/draft: saves what the author changed in the content of the widget |
| [`PUT /widgets/{id}/elements`](pages-and-widgets.md#put-widgetsidelements) | Adds, moves and takes out the elements of a widget |
| [`GET /widgets/{id}/proposals`](pages-and-widgets.md#get-widgetsidproposals) | Every proposal made for the widget, newest first, whatever became of it |
| [`POST /widgets/{id}/regenerate`](pages-and-widgets.md#post-widgetsidregenerate) | Builds one widget again from the source, whether it failed or is filled |

## [Reports](reports.md)

Create a report, its request and plan, generate it, finalise it.

| Route | What it does |
|---|---|
| [`GET /reports`](reports.md#get-reports) | List Reports |
| [`POST /reports`](reports.md#post-reports) | Create Report |
| [`DELETE /reports/{id}`](reports.md#delete-reportsid) | Takes the report off the list |
| [`GET /reports/{id}`](reports.md#get-reportsid) | Read Report |
| [`PATCH /reports/{id}`](reports.md#patch-reportsid) | Gives the report another title |
| [`POST /reports/{id}/finalise`](reports.md#post-reportsidfinalise) | Closes the report: a version that never changes, and no more edits |
| [`POST /reports/{id}/generate`](reports.md#post-reportsidgenerate) | Start Generate Job |
| [`PATCH /reports/{id}/layout`](reports.md#patch-reportsidlayout) | Puts the pages in the order sent |
| [`POST /reports/{id}/outline`](reports.md#post-reportsidoutline) | Start Plan Job |
| [`PUT /reports/{id}/outline`](reports.md#put-reportsidoutline) | Save Outline |
| [`POST /reports/{id}/pages`](reports.md#post-reportsidpages) | Adds an empty page before the page named in before, or after the last one |
| [`PUT /reports/{id}/places`](reports.md#put-reportsidplaces) | Keeps the IDs of the pages and the sections of the canvas, by widget, and the address of each page |
| [`POST /reports/{id}/plan`](reports.md#post-reportsidplan) | Proposes the pages and the widgets of the report from its request |
| [`GET /reports/{id}/proposals`](reports.md#get-reportsidproposals) | Every proposal made in the report, newest first |
| [`PATCH /reports/{id}/request`](reports.md#patch-reportsidrequest) | Changes any part of the request of a report, or puts the defaults back (clear: true) |
| [`POST /reports/{id}/restore`](reports.md#post-reportsidrestore) | Restore Report |
| [`PUT /reports/{id}/sections`](reports.md#put-reportsidsections) | Makes a draft an organized report: puts the sections around its widgets, in the order sent, and starts a job that writes them |
| [`PUT /reports/{id}/settings`](reports.md#put-reportsidsettings) | Saves the settings of the application the report is published as, all of them at once |
| [`GET /reports/{id}/suggestions`](reports.md#get-reportsidsuggestions) | What the last run suggested, without what the report has since taken |
| [`POST /reports/{id}/suggestions`](reports.md#post-reportsidsuggestions) | Asks the AI model which widgets are worth adding to a draft |
| [`GET /reports/{id}/usage`](reports.md#get-reportsidusage) | What the AI model was used for on one report, over its whole life |
| [`GET /reports/{id}/versions`](reports.md#get-reportsidversions) | List Versions |

