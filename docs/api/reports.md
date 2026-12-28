# Reports

Create a report, its request and plan, generate it, finalise it.

[All groups](README.md)

### `GET /reports`

**List Reports.**

**Answer** `200` Successful Response

A list of:

| Field | Type | Required | What it is |
|---|---|---|---|
| `id` | text | yes |  |
| `title` | text | yes |  |
| `status` | text | yes | one of `intake`, `planning`, `outline`, `generating`, `draft`, `finalised` |
| `updated_at` | text | yes |  |
| `verified` | Verified or null | no |  |
| `verified.n` | integer | yes |  |
| `verified.m` | integer | yes |  |

**Example**

```sh
curl -X GET 'http://localhost:8000/api/v1/reports'
```

Answer `200`:

```json
[
  {
    "id": "rep_b4f888517f36",
    "title": "Inflation in Kenya and Uganda",
    "status": "intake",
    "updated_at": "2026-12-25T02:20:43Z",
    "verified": null
  }
]
```

**Errors**

- `503`: Data360 or the AI model gave no answer.

---

### `POST /reports`

**Create Report.**

**Request body** (`application/json`)

| Field | Type | Required | What it is |
|---|---|---|---|
| `title` | text or null | no |  |
| `intake` | Intake | yes | The request of a report as it is sent: the checks that a new or changed request must pass. |
| `intake.request` | text | yes | What the author asked for, in words.; min length `1`; max length `2000` |
| `intake.report_type` | text | yes | An ID of GET /config/report-types. A hyphen is read as an underscore. |
| `intake.persona` | PersonaRef | yes | The preset (audience, tone, length) of GET /config/personas. |
| `intake.persona.id` | text | yes |  |
| `intake.persona.version` | integer | yes |  |
| `intake.role` | text or null | no |  |
| `intake.audience` | text | yes |  |
| `intake.tone` | text | yes |  |
| `intake.length` | text | yes |  |
| `intake.economies` | list of text | yes | Economy codes. At least one, each once. |
| `intake.indicators` | list of IndicatorRef | yes | The indicators of the report: source, database and indicator ID. |
| `intake.indicators[].source` | text | no |  |
| `intake.indicators[].database` | text | yes |  |
| `intake.indicators[].id` | text | yes |  |
| `intake.period` | Period | yes | The first and the last year of the report, and its months when it names any. |
| `intake.period.from` | integer | yes |  |
| `intake.period.to` | integer | yes |  |
| `intake.period.from_month` | integer or null | no |  |
| `intake.period.to_month` | integer or null | no |  |
| `intake.sources` | list of text | no | The source chips chosen (GET /config/sources). |
| `intake.external_publishing` | true or false | no | true when the report is meant to leave the organisation. An internal source cannot then be chosen. |
| `intake.pages` | list of PageChoice or PageOfWidgets or null | no | The pages of the guided form: each a template (GET /config/page-templates) or the widgets the author built. null: the plan follows the report type. |
| `intake.sections` | list of SectionChoice or null | no | The sections written around the widgets, in order (GET /config/report-sections), with findings for the place of the widgets. Left out: the report is its widgets alone. |
| `intake.sections.id` | text | yes | An ID of GET /config/report-sections, findings, or own- and an ID you make for a section of the author's own.; pattern `^[a-z0-9-]{1,40}$` |
| `intake.sections.title` | text or null | no |  |
| `intake.sections.about` | text or null | no | What the section should cover, in the author's words. |

**Answer** `201` Successful Response

| Field | Type | Required | What it is |
|---|---|---|---|
| `id` | text | yes |  |
| `title` | text | yes |  |
| `status` | text | yes | intake, planning, outline, generating, draft or finalised.; one of `intake`, `planning`, `outline`, `generating`, `draft`, `finalised` |
| `row_version` | integer | yes | Send it back with an edit. A stale one answers 409. |
| `created_at` | text | yes |  |
| `updated_at` | text | yes |  |
| `owner` | Owner | yes |  |
| `owner.id` | text | yes |  |
| `owner.name` | text | yes |  |
| `intake` | IntakeBase | yes | The request of a report as it is stored and read. A cleared request has no economy, so nothing is required of it here. |
| `intake.request` | text | yes | min length `1`; max length `2000` |
| `intake.report_type` | text | yes |  |
| `intake.persona` | PersonaRef | yes |  |
| `intake.persona.id` | text | yes |  |
| `intake.persona.version` | integer | yes |  |
| `intake.role` | text or null | no |  |
| `intake.audience` | text | yes |  |
| `intake.tone` | text | yes |  |
| `intake.length` | text | yes |  |
| `intake.economies` | list of text | yes |  |
| `intake.indicators` | list of IndicatorRef | yes |  |
| `intake.indicators[].source` | text | no |  |
| `intake.indicators[].database` | text | yes |  |
| `intake.indicators[].id` | text | yes |  |
| `intake.period` | Period | yes |  |
| `intake.period.from` | integer | yes |  |
| `intake.period.to` | integer | yes |  |
| `intake.period.from_month` | integer or null | no |  |
| `intake.period.to_month` | integer or null | no |  |
| `intake.sources` | list of text | no |  |
| `intake.external_publishing` | true or false | no |  |
| `intake.pages` | list of PageChoice or PageOfWidgets or null | no |  |
| `intake.sections` | list of SectionChoice or null | no |  |
| `intake.sections.id` | text | yes | An ID of GET /config/report-sections, findings, or own- and an ID you make for a section of the author's own.; pattern `^[a-z0-9-]{1,40}$` |
| `intake.sections.title` | text or null | no |  |
| `intake.sections.about` | text or null | no | What the section should cover, in the author's words. |
| `verified` | Verified or null | no | n numbers match their claim, of m numbers on show. null before anything is filled in. |
| `verified.n` | integer | yes |  |
| `verified.m` | integer | yes |  |
| `current_version` | VersionRef or null | no |  |
| `current_version.id` | text | yes |  |
| `current_version.number` | integer | yes |  |
| `current_version.event` | text | yes |  |
| `pages` | list of Page | no |  |
| `pages[].id` | text | yes |  |
| `pages[].title` | text | yes |  |
| `pages[].columns` | integer | yes |  |
| `pages[].widgets` | list of Widget | yes |  |
| `pages[].widgets[].id` | text | yes |  |
| `pages[].widgets[].type` | text | yes | kpi (key figures), narrative (text), chart, table, map, image or combined (several elements in one widget).; one of `kpi`, `narrative`, `chart`, `table`, `map`, `image`, `combined` |
| `pages[].widgets[].title` | text | yes |  |
| `pages[].widgets[].state` | text | yes | planned (no data yet), generating, failed, draft, finalised or hidden.; one of `planned`, `generating`, `failed`, `draft`, `finalised`, `hidden` |
| `pages[].widgets[].width` | text | yes | full, half or third of the page.; one of `full`, `half`, `third` |
| `pages[].widgets[].row_version` | integer | yes | Send it back with an edit. A stale one answers 409. |
| `pages[].widgets[].schema_version` | integer | yes |  |
| `pages[].widgets[].source_line` | text or null | no | Where the numbers come from and when they were fetched. |
| `pages[].widgets[].verified` | Verified or null | no | n numbers match their claim, of m numbers shown. |
| `pages[].widgets[].failure` | object or null | no | Why the widget could not be built, and whether another try may help. |
| `pages[].widgets[].plan` | BuiltPlan or WidgetPlan or null | no | The indicator, the economies and the years the widget shows. |
| `pages[].widgets[].content` | object or null | no | What the widget shows. Its shape depends on the type. |
| `pages[].widgets[].insight` | object or null | no | What stands out, in a sentence or two, and who wrote it. |
| `pages[].widgets[].proposal` | Proposal or null | no | A change the AI model proposed that waits for a yes or a no. |
| `pages[].widgets[].layout` | object or null | no | width_px, height_px, page_break_before, row_break_before and sections. Layout only: it makes no new version. |
| `pages[].widgets[].section` | SectionOfReport or null | no | Which section of the report this text is, such as the introduction. Its heading is the title. Left out for any other widget. |
| `pages[].widgets[].computations` | list of WidgetComputation or null | no | What the widget shows in place of the figures of an element, set with PUT /widgets/{id}/computation. |
| `claims` | Claims | no | Each claim in short, enough to label a number without another call. |
| `places` | object or null | no | The IDs of the page and the section of the canvas each widget is on, by the ID of the widget. null until the editor saved them. |
| `page_paths` | object or null | no | The address of each page of the canvas inside the application, by the ID of the page. |
| `settings` | AppSettings or null | no | What the author chose for the application the report is published as. null until something was chosen. |
| `settings.theme` | AppTheme or null | no |  |
| `settings.theme.name` | text | yes | one of `ocean`, `forest`, `plum` |
| `settings.theme.mode` | text | yes | one of `light`, `dark` |
| `settings.language` | text or null | no |  |
| `settings.start_page` | text or null | no |  |
| `settings.data` | text or null | no |  |

**Example**

```sh
curl -X POST 'http://localhost:8000/api/v1/reports' \
  -H 'content-type: application/json' \
  -d '{"title": "Inflation in Kenya and Uganda", "intake": {"request": "Compare inflation in Kenya and Uganda", "report_type": "comparative-analysis", "persona": {"id": "researcher", "version": 1}, "audience": "Economists and analysts", "tone": "Analytical", "length": "Medium", "economies": ["KEN", "UGA"], "indicators": [{"source": "data360", "database": "WB_WDI", "id": "WB_WDI_FP_CPI_TOTL_ZG"}], "period": {"from": 2015, "to": 2020}, "sources": ["data360", "wdi"], "external_publishing": false, "pages": [{"template": "header-charts", "layout": "two-columns"}, {"template": "data-table", "layout": "one-column"}, "…"]}}'
```

Answer `201`:

```json
{
  "id": "rep_b4f888517f36",
  "title": "Inflation in Kenya and Uganda",
  "status": "intake",
  "row_version": 1,
  "created_at": "2026-12-25T02:20:43Z",
  "updated_at": "2026-12-25T02:20:43Z",
  "owner": {
    "id": "usr_dev",
    "name": "Dev Author"
  },
  "intake": {
    "request": "Compare inflation in Kenya and Uganda",
    "report_type": "comparative_analysis",
    "persona": {
      "id": "researcher",
      "version": 1
    },
    "audience": "Economists and analysts",
    "tone": "Analytical",
    "length": "Medium",
    "economies": [
      "KEN",
      "UGA"
    ],
    "indicators": [
      {
        "source": "data360",
        "database": "WB_WDI",
        "id": "WB_WDI_FP_CPI_TOTL_ZG"
      }
    ],
    "period": {
      "from": 2015,
      "to": 2020
    },
    "sources": [
      "data360",
      "wdi"
    ],
    "external_publishing": false,
    "pages": [
      {
        "template": "header-charts",
        "layout": "two-columns"
      },
      {
        "template": "data-table",
        "layout": "one-column"
      },
      "…"
    ]
  },
  "verified": null,
  "current_version": null,
  "pages": [],
  "claims": {},
  "places": null,
  "page_paths": null,
  "…": "1 more"
}
```

**Errors**

- `422`: The request is not valid. `errors` names each field.
- `503`: Data360 or the AI model gave no answer.

---

### `DELETE /reports/{id}`

**Takes the report off the list.**

It is kept, so that POST /reports/{id}/restore brings it back (Undo).

**Parameters**

| Name | Type (where) | Required | What it is |
|---|---|---|---|
| `id` | text (path) | yes |  |

**Answer** `204` Successful Response

**Example**

```sh
curl -X DELETE 'http://localhost:8000/api/v1/reports/<id>'
```

Answer `204`:

```json
null
```

**Errors**

- `404`: The ID names nothing, or it belongs to another author.
- `422`: The request is not valid. `errors` names each field.
- `409`: The state does not allow it, or the row version is stale.
- `503`: Data360 or the AI model gave no answer.

---

### `GET /reports/{id}`

**Read Report.**

**Parameters**

| Name | Type (where) | Required | What it is |
|---|---|---|---|
| `id` | text (path) | yes |  |

**Answer** `200` Successful Response

| Field | Type | Required | What it is |
|---|---|---|---|
| `id` | text | yes |  |
| `title` | text | yes |  |
| `status` | text | yes | intake, planning, outline, generating, draft or finalised.; one of `intake`, `planning`, `outline`, `generating`, `draft`, `finalised` |
| `row_version` | integer | yes | Send it back with an edit. A stale one answers 409. |
| `created_at` | text | yes |  |
| `updated_at` | text | yes |  |
| `owner` | Owner | yes |  |
| `owner.id` | text | yes |  |
| `owner.name` | text | yes |  |
| `intake` | IntakeBase | yes | The request of a report as it is stored and read. A cleared request has no economy, so nothing is required of it here. |
| `intake.request` | text | yes | min length `1`; max length `2000` |
| `intake.report_type` | text | yes |  |
| `intake.persona` | PersonaRef | yes |  |
| `intake.persona.id` | text | yes |  |
| `intake.persona.version` | integer | yes |  |
| `intake.role` | text or null | no |  |
| `intake.audience` | text | yes |  |
| `intake.tone` | text | yes |  |
| `intake.length` | text | yes |  |
| `intake.economies` | list of text | yes |  |
| `intake.indicators` | list of IndicatorRef | yes |  |
| `intake.indicators[].source` | text | no |  |
| `intake.indicators[].database` | text | yes |  |
| `intake.indicators[].id` | text | yes |  |
| `intake.period` | Period | yes |  |
| `intake.period.from` | integer | yes |  |
| `intake.period.to` | integer | yes |  |
| `intake.period.from_month` | integer or null | no |  |
| `intake.period.to_month` | integer or null | no |  |
| `intake.sources` | list of text | no |  |
| `intake.external_publishing` | true or false | no |  |
| `intake.pages` | list of PageChoice or PageOfWidgets or null | no |  |
| `intake.sections` | list of SectionChoice or null | no |  |
| `intake.sections.id` | text | yes | An ID of GET /config/report-sections, findings, or own- and an ID you make for a section of the author's own.; pattern `^[a-z0-9-]{1,40}$` |
| `intake.sections.title` | text or null | no |  |
| `intake.sections.about` | text or null | no | What the section should cover, in the author's words. |
| `verified` | Verified or null | no | n numbers match their claim, of m numbers on show. null before anything is filled in. |
| `verified.n` | integer | yes |  |
| `verified.m` | integer | yes |  |
| `current_version` | VersionRef or null | no |  |
| `current_version.id` | text | yes |  |
| `current_version.number` | integer | yes |  |
| `current_version.event` | text | yes |  |
| `pages` | list of Page | no |  |
| `pages[].id` | text | yes |  |
| `pages[].title` | text | yes |  |
| `pages[].columns` | integer | yes |  |
| `pages[].widgets` | list of Widget | yes |  |
| `pages[].widgets[].id` | text | yes |  |
| `pages[].widgets[].type` | text | yes | kpi (key figures), narrative (text), chart, table, map, image or combined (several elements in one widget).; one of `kpi`, `narrative`, `chart`, `table`, `map`, `image`, `combined` |
| `pages[].widgets[].title` | text | yes |  |
| `pages[].widgets[].state` | text | yes | planned (no data yet), generating, failed, draft, finalised or hidden.; one of `planned`, `generating`, `failed`, `draft`, `finalised`, `hidden` |
| `pages[].widgets[].width` | text | yes | full, half or third of the page.; one of `full`, `half`, `third` |
| `pages[].widgets[].row_version` | integer | yes | Send it back with an edit. A stale one answers 409. |
| `pages[].widgets[].schema_version` | integer | yes |  |
| `pages[].widgets[].source_line` | text or null | no | Where the numbers come from and when they were fetched. |
| `pages[].widgets[].verified` | Verified or null | no | n numbers match their claim, of m numbers shown. |
| `pages[].widgets[].failure` | object or null | no | Why the widget could not be built, and whether another try may help. |
| `pages[].widgets[].plan` | BuiltPlan or WidgetPlan or null | no | The indicator, the economies and the years the widget shows. |
| `pages[].widgets[].content` | object or null | no | What the widget shows. Its shape depends on the type. |
| `pages[].widgets[].insight` | object or null | no | What stands out, in a sentence or two, and who wrote it. |
| `pages[].widgets[].proposal` | Proposal or null | no | A change the AI model proposed that waits for a yes or a no. |
| `pages[].widgets[].layout` | object or null | no | width_px, height_px, page_break_before, row_break_before and sections. Layout only: it makes no new version. |
| `pages[].widgets[].section` | SectionOfReport or null | no | Which section of the report this text is, such as the introduction. Its heading is the title. Left out for any other widget. |
| `pages[].widgets[].computations` | list of WidgetComputation or null | no | What the widget shows in place of the figures of an element, set with PUT /widgets/{id}/computation. |
| `claims` | Claims | no | Each claim in short, enough to label a number without another call. |
| `places` | object or null | no | The IDs of the page and the section of the canvas each widget is on, by the ID of the widget. null until the editor saved them. |
| `page_paths` | object or null | no | The address of each page of the canvas inside the application, by the ID of the page. |
| `settings` | AppSettings or null | no | What the author chose for the application the report is published as. null until something was chosen. |
| `settings.theme` | AppTheme or null | no |  |
| `settings.theme.name` | text | yes | one of `ocean`, `forest`, `plum` |
| `settings.theme.mode` | text | yes | one of `light`, `dark` |
| `settings.language` | text or null | no |  |
| `settings.start_page` | text or null | no |  |
| `settings.data` | text or null | no |  |

**Example**

```sh
curl -X GET 'http://localhost:8000/api/v1/reports/<id>'
```

Answer `200`:

```json
{
  "id": "rep_b4f888517f36",
  "title": "Inflation in Kenya",
  "status": "intake",
  "row_version": 2,
  "created_at": "2026-12-25T02:20:43Z",
  "updated_at": "2026-12-25T02:20:43Z",
  "owner": {
    "id": "usr_dev",
    "name": "Dev Author"
  },
  "intake": {
    "request": "Compare inflation in Kenya and Uganda",
    "report_type": "comparative_analysis",
    "persona": {
      "id": "researcher",
      "version": 1
    },
    "audience": "Economists and analysts",
    "tone": "Analytical",
    "length": "Medium",
    "economies": [
      "KEN",
      "UGA"
    ],
    "indicators": [
      {
        "source": "data360",
        "database": "WB_WDI",
        "id": "WB_WDI_FP_CPI_TOTL_ZG"
      }
    ],
    "period": {
      "from": 2015,
      "to": 2020
    },
    "sources": [
      "data360",
      "wdi"
    ],
    "external_publishing": false,
    "pages": [
      {
        "template": "header-charts",
        "layout": "two-columns"
      },
      {
        "template": "data-table",
        "layout": "one-column"
      },
      "…"
    ]
  },
  "verified": null,
  "current_version": null,
  "pages": [],
  "claims": {},
  "places": null,
  "page_paths": null,
  "…": "1 more"
}
```

**Errors**

- `404`: The ID names nothing, or it belongs to another author.
- `422`: The request is not valid. `errors` names each field.
- `503`: Data360 or the AI model gave no answer.

---

### `PATCH /reports/{id}`

**Gives the report another title.**

A finalised report keeps the one it was finalised with.

**Parameters**

| Name | Type (where) | Required | What it is |
|---|---|---|---|
| `id` | text (path) | yes |  |

**Request body** (`application/json`)

| Field | Type | Required | What it is |
|---|---|---|---|
| `title` | text | yes | min length `1`; max length `200` |

**Answer** `200` Successful Response

| Field | Type | Required | What it is |
|---|---|---|---|
| `id` | text | yes |  |
| `title` | text | yes |  |
| `status` | text | yes | intake, planning, outline, generating, draft or finalised.; one of `intake`, `planning`, `outline`, `generating`, `draft`, `finalised` |
| `row_version` | integer | yes | Send it back with an edit. A stale one answers 409. |
| `created_at` | text | yes |  |
| `updated_at` | text | yes |  |
| `owner` | Owner | yes |  |
| `owner.id` | text | yes |  |
| `owner.name` | text | yes |  |
| `intake` | IntakeBase | yes | The request of a report as it is stored and read. A cleared request has no economy, so nothing is required of it here. |
| `intake.request` | text | yes | min length `1`; max length `2000` |
| `intake.report_type` | text | yes |  |
| `intake.persona` | PersonaRef | yes |  |
| `intake.persona.id` | text | yes |  |
| `intake.persona.version` | integer | yes |  |
| `intake.role` | text or null | no |  |
| `intake.audience` | text | yes |  |
| `intake.tone` | text | yes |  |
| `intake.length` | text | yes |  |
| `intake.economies` | list of text | yes |  |
| `intake.indicators` | list of IndicatorRef | yes |  |
| `intake.indicators[].source` | text | no |  |
| `intake.indicators[].database` | text | yes |  |
| `intake.indicators[].id` | text | yes |  |
| `intake.period` | Period | yes |  |
| `intake.period.from` | integer | yes |  |
| `intake.period.to` | integer | yes |  |
| `intake.period.from_month` | integer or null | no |  |
| `intake.period.to_month` | integer or null | no |  |
| `intake.sources` | list of text | no |  |
| `intake.external_publishing` | true or false | no |  |
| `intake.pages` | list of PageChoice or PageOfWidgets or null | no |  |
| `intake.sections` | list of SectionChoice or null | no |  |
| `intake.sections.id` | text | yes | An ID of GET /config/report-sections, findings, or own- and an ID you make for a section of the author's own.; pattern `^[a-z0-9-]{1,40}$` |
| `intake.sections.title` | text or null | no |  |
| `intake.sections.about` | text or null | no | What the section should cover, in the author's words. |
| `verified` | Verified or null | no | n numbers match their claim, of m numbers on show. null before anything is filled in. |
| `verified.n` | integer | yes |  |
| `verified.m` | integer | yes |  |
| `current_version` | VersionRef or null | no |  |
| `current_version.id` | text | yes |  |
| `current_version.number` | integer | yes |  |
| `current_version.event` | text | yes |  |
| `pages` | list of Page | no |  |
| `pages[].id` | text | yes |  |
| `pages[].title` | text | yes |  |
| `pages[].columns` | integer | yes |  |
| `pages[].widgets` | list of Widget | yes |  |
| `pages[].widgets[].id` | text | yes |  |
| `pages[].widgets[].type` | text | yes | kpi (key figures), narrative (text), chart, table, map, image or combined (several elements in one widget).; one of `kpi`, `narrative`, `chart`, `table`, `map`, `image`, `combined` |
| `pages[].widgets[].title` | text | yes |  |
| `pages[].widgets[].state` | text | yes | planned (no data yet), generating, failed, draft, finalised or hidden.; one of `planned`, `generating`, `failed`, `draft`, `finalised`, `hidden` |
| `pages[].widgets[].width` | text | yes | full, half or third of the page.; one of `full`, `half`, `third` |
| `pages[].widgets[].row_version` | integer | yes | Send it back with an edit. A stale one answers 409. |
| `pages[].widgets[].schema_version` | integer | yes |  |
| `pages[].widgets[].source_line` | text or null | no | Where the numbers come from and when they were fetched. |
| `pages[].widgets[].verified` | Verified or null | no | n numbers match their claim, of m numbers shown. |
| `pages[].widgets[].failure` | object or null | no | Why the widget could not be built, and whether another try may help. |
| `pages[].widgets[].plan` | BuiltPlan or WidgetPlan or null | no | The indicator, the economies and the years the widget shows. |
| `pages[].widgets[].content` | object or null | no | What the widget shows. Its shape depends on the type. |
| `pages[].widgets[].insight` | object or null | no | What stands out, in a sentence or two, and who wrote it. |
| `pages[].widgets[].proposal` | Proposal or null | no | A change the AI model proposed that waits for a yes or a no. |
| `pages[].widgets[].layout` | object or null | no | width_px, height_px, page_break_before, row_break_before and sections. Layout only: it makes no new version. |
| `pages[].widgets[].section` | SectionOfReport or null | no | Which section of the report this text is, such as the introduction. Its heading is the title. Left out for any other widget. |
| `pages[].widgets[].computations` | list of WidgetComputation or null | no | What the widget shows in place of the figures of an element, set with PUT /widgets/{id}/computation. |
| `claims` | Claims | no | Each claim in short, enough to label a number without another call. |
| `places` | object or null | no | The IDs of the page and the section of the canvas each widget is on, by the ID of the widget. null until the editor saved them. |
| `page_paths` | object or null | no | The address of each page of the canvas inside the application, by the ID of the page. |
| `settings` | AppSettings or null | no | What the author chose for the application the report is published as. null until something was chosen. |
| `settings.theme` | AppTheme or null | no |  |
| `settings.theme.name` | text | yes | one of `ocean`, `forest`, `plum` |
| `settings.theme.mode` | text | yes | one of `light`, `dark` |
| `settings.language` | text or null | no |  |
| `settings.start_page` | text or null | no |  |
| `settings.data` | text or null | no |  |

**Example**

```sh
curl -X PATCH 'http://localhost:8000/api/v1/reports/<id>' \
  -H 'content-type: application/json' \
  -d '{"title": "Inflation in Kenya"}'
```

Answer `200`:

```json
{
  "id": "rep_b4f888517f36",
  "title": "Inflation in Kenya",
  "status": "intake",
  "row_version": 2,
  "created_at": "2026-12-25T02:20:43Z",
  "updated_at": "2026-12-25T02:20:43Z",
  "owner": {
    "id": "usr_dev",
    "name": "Dev Author"
  },
  "intake": {
    "request": "Compare inflation in Kenya and Uganda",
    "report_type": "comparative_analysis",
    "persona": {
      "id": "researcher",
      "version": 1
    },
    "audience": "Economists and analysts",
    "tone": "Analytical",
    "length": "Medium",
    "economies": [
      "KEN",
      "UGA"
    ],
    "indicators": [
      {
        "source": "data360",
        "database": "WB_WDI",
        "id": "WB_WDI_FP_CPI_TOTL_ZG"
      }
    ],
    "period": {
      "from": 2015,
      "to": 2020
    },
    "sources": [
      "data360",
      "wdi"
    ],
    "external_publishing": false,
    "pages": [
      {
        "template": "header-charts",
        "layout": "two-columns"
      },
      {
        "template": "data-table",
        "layout": "one-column"
      },
      "…"
    ]
  },
  "verified": null,
  "current_version": null,
  "pages": [],
  "claims": {},
  "places": null,
  "page_paths": null,
  "…": "1 more"
}
```

**Errors**

- `404`: The ID names nothing, or it belongs to another author.
- `422`: The request is not valid. `errors` names each field.
- `409`: The state does not allow it, or the row version is stale.
- `503`: Data360 or the AI model gave no answer.

---

### `POST /reports/{id}/finalise`

**Closes the report: a version that never changes, and no more edits.**

**Parameters**

| Name | Type (where) | Required | What it is |
|---|---|---|---|
| `id` | text (path) | yes |  |

**Answer** `200` Successful Response

| Field | Type | Required | What it is |
|---|---|---|---|
| `id` | text | yes |  |
| `number` | integer | yes |  |
| `event` | text | yes |  |
| `created_at` | text | yes |  |
| `verified` | Verified or null | yes |  |
| `verified.n` | integer | yes |  |
| `verified.m` | integer | yes |  |
| `checks` | CheckSummary or null | no |  |
| `checks.run_id` | text | yes |  |
| `checks.decision` | text | yes | one of `pass`, `fail` |
| `checks.blocking` | integer | yes |  |
| `checks.warn` | integer | yes |  |
| `checks.info` | integer | yes |  |

**Example**

```sh
curl -X POST 'http://localhost:8000/api/v1/reports/<id>/finalise'
```

Answer `200`:

```json
{
  "id": "ver_5c77d3035eba",
  "number": 2,
  "event": "finalised",
  "created_at": "2026-12-25T02:20:43Z",
  "verified": {
    "n": 30,
    "m": 30
  },
  "checks": {
    "run_id": "chk_a30332a3a190",
    "decision": "pass",
    "blocking": 0,
    "warn": 0,
    "info": 0
  }
}
```

**Errors**

- `404`: The ID names nothing, or it belongs to another author.
- `422`: The request is not valid. `errors` names each field.
- `409`: The state does not allow it, or the row version is stale.
- `503`: Data360 or the AI model gave no answer.

---

### `POST /reports/{id}/generate`

**Start Generate Job.**

**Parameters**

| Name | Type (where) | Required | What it is |
|---|---|---|---|
| `id` | text (path) | yes |  |

**Answer** `202` Successful Response

| Field | Type | Required | What it is |
|---|---|---|---|
| `job_id` | text | yes |  |

**Example**

```sh
curl -X POST 'http://localhost:8000/api/v1/reports/<id>/generate'
```

Answer `202`:

```json
{
  "job_id": "job_304f9bc29169"
}
```

**Errors**

- `404`: The ID names nothing, or it belongs to another author.
- `422`: The request is not valid. `errors` names each field.
- `409`: The state does not allow it, or the row version is stale.
- `503`: Data360 or the AI model gave no answer.

---

### `PATCH /reports/{id}/layout`

**Puts the pages in the order sent.**

Every page of the report must be named once.

**Parameters**

| Name | Type (where) | Required | What it is |
|---|---|---|---|
| `id` | text (path) | yes |  |

**Request body** (`application/json`)

| Field | Type | Required | What it is |
|---|---|---|---|
| `pages` | list of WidgetRef | yes |  |
| `pages[].id` | text | yes |  |

**Answer** `200` Successful Response

| Field | Type | Required | What it is |
|---|---|---|---|
| `id` | text | yes |  |
| `title` | text | yes |  |
| `status` | text | yes | intake, planning, outline, generating, draft or finalised.; one of `intake`, `planning`, `outline`, `generating`, `draft`, `finalised` |
| `row_version` | integer | yes | Send it back with an edit. A stale one answers 409. |
| `created_at` | text | yes |  |
| `updated_at` | text | yes |  |
| `owner` | Owner | yes |  |
| `owner.id` | text | yes |  |
| `owner.name` | text | yes |  |
| `intake` | IntakeBase | yes | The request of a report as it is stored and read. A cleared request has no economy, so nothing is required of it here. |
| `intake.request` | text | yes | min length `1`; max length `2000` |
| `intake.report_type` | text | yes |  |
| `intake.persona` | PersonaRef | yes |  |
| `intake.persona.id` | text | yes |  |
| `intake.persona.version` | integer | yes |  |
| `intake.role` | text or null | no |  |
| `intake.audience` | text | yes |  |
| `intake.tone` | text | yes |  |
| `intake.length` | text | yes |  |
| `intake.economies` | list of text | yes |  |
| `intake.indicators` | list of IndicatorRef | yes |  |
| `intake.indicators[].source` | text | no |  |
| `intake.indicators[].database` | text | yes |  |
| `intake.indicators[].id` | text | yes |  |
| `intake.period` | Period | yes |  |
| `intake.period.from` | integer | yes |  |
| `intake.period.to` | integer | yes |  |
| `intake.period.from_month` | integer or null | no |  |
| `intake.period.to_month` | integer or null | no |  |
| `intake.sources` | list of text | no |  |
| `intake.external_publishing` | true or false | no |  |
| `intake.pages` | list of PageChoice or PageOfWidgets or null | no |  |
| `intake.sections` | list of SectionChoice or null | no |  |
| `intake.sections.id` | text | yes | An ID of GET /config/report-sections, findings, or own- and an ID you make for a section of the author's own.; pattern `^[a-z0-9-]{1,40}$` |
| `intake.sections.title` | text or null | no |  |
| `intake.sections.about` | text or null | no | What the section should cover, in the author's words. |
| `verified` | Verified or null | no | n numbers match their claim, of m numbers on show. null before anything is filled in. |
| `verified.n` | integer | yes |  |
| `verified.m` | integer | yes |  |
| `current_version` | VersionRef or null | no |  |
| `current_version.id` | text | yes |  |
| `current_version.number` | integer | yes |  |
| `current_version.event` | text | yes |  |
| `pages` | list of Page | no |  |
| `pages[].id` | text | yes |  |
| `pages[].title` | text | yes |  |
| `pages[].columns` | integer | yes |  |
| `pages[].widgets` | list of Widget | yes |  |
| `pages[].widgets[].id` | text | yes |  |
| `pages[].widgets[].type` | text | yes | kpi (key figures), narrative (text), chart, table, map, image or combined (several elements in one widget).; one of `kpi`, `narrative`, `chart`, `table`, `map`, `image`, `combined` |
| `pages[].widgets[].title` | text | yes |  |
| `pages[].widgets[].state` | text | yes | planned (no data yet), generating, failed, draft, finalised or hidden.; one of `planned`, `generating`, `failed`, `draft`, `finalised`, `hidden` |
| `pages[].widgets[].width` | text | yes | full, half or third of the page.; one of `full`, `half`, `third` |
| `pages[].widgets[].row_version` | integer | yes | Send it back with an edit. A stale one answers 409. |
| `pages[].widgets[].schema_version` | integer | yes |  |
| `pages[].widgets[].source_line` | text or null | no | Where the numbers come from and when they were fetched. |
| `pages[].widgets[].verified` | Verified or null | no | n numbers match their claim, of m numbers shown. |
| `pages[].widgets[].failure` | object or null | no | Why the widget could not be built, and whether another try may help. |
| `pages[].widgets[].plan` | BuiltPlan or WidgetPlan or null | no | The indicator, the economies and the years the widget shows. |
| `pages[].widgets[].content` | object or null | no | What the widget shows. Its shape depends on the type. |
| `pages[].widgets[].insight` | object or null | no | What stands out, in a sentence or two, and who wrote it. |
| `pages[].widgets[].proposal` | Proposal or null | no | A change the AI model proposed that waits for a yes or a no. |
| `pages[].widgets[].layout` | object or null | no | width_px, height_px, page_break_before, row_break_before and sections. Layout only: it makes no new version. |
| `pages[].widgets[].section` | SectionOfReport or null | no | Which section of the report this text is, such as the introduction. Its heading is the title. Left out for any other widget. |
| `pages[].widgets[].computations` | list of WidgetComputation or null | no | What the widget shows in place of the figures of an element, set with PUT /widgets/{id}/computation. |
| `claims` | Claims | no | Each claim in short, enough to label a number without another call. |
| `places` | object or null | no | The IDs of the page and the section of the canvas each widget is on, by the ID of the widget. null until the editor saved them. |
| `page_paths` | object or null | no | The address of each page of the canvas inside the application, by the ID of the page. |
| `settings` | AppSettings or null | no | What the author chose for the application the report is published as. null until something was chosen. |
| `settings.theme` | AppTheme or null | no |  |
| `settings.theme.name` | text | yes | one of `ocean`, `forest`, `plum` |
| `settings.theme.mode` | text | yes | one of `light`, `dark` |
| `settings.language` | text or null | no |  |
| `settings.start_page` | text or null | no |  |
| `settings.data` | text or null | no |  |

**Example**

```sh
curl -X PATCH 'http://localhost:8000/api/v1/reports/<id>/layout' \
  -H 'content-type: application/json' \
  -d '{"pages": [{"id": "pg_487b19b83a1b"}, {"id": "pg_9bd70e21ff9e"}, "…"]}'
```

Answer `422`:

```json
{
  "type": "https://atlas.example/problems/validation",
  "title": "The request is not valid",
  "status": 422,
  "code": "validation",
  "detail": "One field needs a change.",
  "correlation_id": "c5cfb465e7ad",
  "errors": [
    {
      "field": "pages",
      "message": "Send every page of the report once, in the order you want."
    }
  ]
}
```

**Errors**

- `404`: The ID names nothing, or it belongs to another author.
- `422`: The request is not valid. `errors` names each field.
- `409`: The state does not allow it, or the row version is stale.
- `503`: Data360 or the AI model gave no answer.

Example of `422`:

```json
{
  "type": "https://atlas.example/problems/validation",
  "title": "The request is not valid",
  "status": 422,
  "code": "validation",
  "detail": "One field needs a change.",
  "correlation_id": "c5cfb465e7ad",
  "errors": [
    {
      "field": "pages",
      "message": "Send every page of the report once, in the order you want."
    }
  ]
}
```

---

### `POST /reports/{id}/outline`

**Start Plan Job.**

**Parameters**

| Name | Type (where) | Required | What it is |
|---|---|---|---|
| `id` | text (path) | yes |  |

**Answer** `202` Successful Response

| Field | Type | Required | What it is |
|---|---|---|---|
| `job_id` | text | yes |  |

**Example**

```sh
curl -X POST 'http://localhost:8000/api/v1/reports/<id>/outline'
```

Answer `202`:

```json
{
  "job_id": "job_ba53c6f326e8"
}
```

**Errors**

- `404`: The ID names nothing, or it belongs to another author.
- `422`: The request is not valid. `errors` names each field.
- `409`: The state does not allow it, or the row version is stale.
- `503`: Data360 or the AI model gave no answer.

---

### `PUT /reports/{id}/outline`

**Save Outline.**

**Parameters**

| Name | Type (where) | Required | What it is |
|---|---|---|---|
| `id` | text (path) | yes |  |

**Request body** (`application/json`)

| Field | Type | Required | What it is |
|---|---|---|---|
| `row_version` | integer | yes |  |
| `pages` | list of PageRef | yes |  |
| `pages[].id` | text | yes |  |
| `pages[].widgets` | list of WidgetRef | yes |  |
| `pages[].widgets[].id` | text | yes |  |

**Answer** `200` Successful Response

| Field | Type | Required | What it is |
|---|---|---|---|
| `id` | text | yes |  |
| `title` | text | yes |  |
| `status` | text | yes | intake, planning, outline, generating, draft or finalised.; one of `intake`, `planning`, `outline`, `generating`, `draft`, `finalised` |
| `row_version` | integer | yes | Send it back with an edit. A stale one answers 409. |
| `created_at` | text | yes |  |
| `updated_at` | text | yes |  |
| `owner` | Owner | yes |  |
| `owner.id` | text | yes |  |
| `owner.name` | text | yes |  |
| `intake` | IntakeBase | yes | The request of a report as it is stored and read. A cleared request has no economy, so nothing is required of it here. |
| `intake.request` | text | yes | min length `1`; max length `2000` |
| `intake.report_type` | text | yes |  |
| `intake.persona` | PersonaRef | yes |  |
| `intake.persona.id` | text | yes |  |
| `intake.persona.version` | integer | yes |  |
| `intake.role` | text or null | no |  |
| `intake.audience` | text | yes |  |
| `intake.tone` | text | yes |  |
| `intake.length` | text | yes |  |
| `intake.economies` | list of text | yes |  |
| `intake.indicators` | list of IndicatorRef | yes |  |
| `intake.indicators[].source` | text | no |  |
| `intake.indicators[].database` | text | yes |  |
| `intake.indicators[].id` | text | yes |  |
| `intake.period` | Period | yes |  |
| `intake.period.from` | integer | yes |  |
| `intake.period.to` | integer | yes |  |
| `intake.period.from_month` | integer or null | no |  |
| `intake.period.to_month` | integer or null | no |  |
| `intake.sources` | list of text | no |  |
| `intake.external_publishing` | true or false | no |  |
| `intake.pages` | list of PageChoice or PageOfWidgets or null | no |  |
| `intake.sections` | list of SectionChoice or null | no |  |
| `intake.sections.id` | text | yes | An ID of GET /config/report-sections, findings, or own- and an ID you make for a section of the author's own.; pattern `^[a-z0-9-]{1,40}$` |
| `intake.sections.title` | text or null | no |  |
| `intake.sections.about` | text or null | no | What the section should cover, in the author's words. |
| `verified` | Verified or null | no | n numbers match their claim, of m numbers on show. null before anything is filled in. |
| `verified.n` | integer | yes |  |
| `verified.m` | integer | yes |  |
| `current_version` | VersionRef or null | no |  |
| `current_version.id` | text | yes |  |
| `current_version.number` | integer | yes |  |
| `current_version.event` | text | yes |  |
| `pages` | list of Page | no |  |
| `pages[].id` | text | yes |  |
| `pages[].title` | text | yes |  |
| `pages[].columns` | integer | yes |  |
| `pages[].widgets` | list of Widget | yes |  |
| `pages[].widgets[].id` | text | yes |  |
| `pages[].widgets[].type` | text | yes | kpi (key figures), narrative (text), chart, table, map, image or combined (several elements in one widget).; one of `kpi`, `narrative`, `chart`, `table`, `map`, `image`, `combined` |
| `pages[].widgets[].title` | text | yes |  |
| `pages[].widgets[].state` | text | yes | planned (no data yet), generating, failed, draft, finalised or hidden.; one of `planned`, `generating`, `failed`, `draft`, `finalised`, `hidden` |
| `pages[].widgets[].width` | text | yes | full, half or third of the page.; one of `full`, `half`, `third` |
| `pages[].widgets[].row_version` | integer | yes | Send it back with an edit. A stale one answers 409. |
| `pages[].widgets[].schema_version` | integer | yes |  |
| `pages[].widgets[].source_line` | text or null | no | Where the numbers come from and when they were fetched. |
| `pages[].widgets[].verified` | Verified or null | no | n numbers match their claim, of m numbers shown. |
| `pages[].widgets[].failure` | object or null | no | Why the widget could not be built, and whether another try may help. |
| `pages[].widgets[].plan` | BuiltPlan or WidgetPlan or null | no | The indicator, the economies and the years the widget shows. |
| `pages[].widgets[].content` | object or null | no | What the widget shows. Its shape depends on the type. |
| `pages[].widgets[].insight` | object or null | no | What stands out, in a sentence or two, and who wrote it. |
| `pages[].widgets[].proposal` | Proposal or null | no | A change the AI model proposed that waits for a yes or a no. |
| `pages[].widgets[].layout` | object or null | no | width_px, height_px, page_break_before, row_break_before and sections. Layout only: it makes no new version. |
| `pages[].widgets[].section` | SectionOfReport or null | no | Which section of the report this text is, such as the introduction. Its heading is the title. Left out for any other widget. |
| `pages[].widgets[].computations` | list of WidgetComputation or null | no | What the widget shows in place of the figures of an element, set with PUT /widgets/{id}/computation. |
| `claims` | Claims | no | Each claim in short, enough to label a number without another call. |
| `places` | object or null | no | The IDs of the page and the section of the canvas each widget is on, by the ID of the widget. null until the editor saved them. |
| `page_paths` | object or null | no | The address of each page of the canvas inside the application, by the ID of the page. |
| `settings` | AppSettings or null | no | What the author chose for the application the report is published as. null until something was chosen. |
| `settings.theme` | AppTheme or null | no |  |
| `settings.theme.name` | text | yes | one of `ocean`, `forest`, `plum` |
| `settings.theme.mode` | text | yes | one of `light`, `dark` |
| `settings.language` | text or null | no |  |
| `settings.start_page` | text or null | no |  |
| `settings.data` | text or null | no |  |

**Example**

```sh
curl -X PUT 'http://localhost:8000/api/v1/reports/<id>/outline' \
  -H 'content-type: application/json' \
  -d '{"row_version": 4, "pages": [{"id": "pg_9bd70e21ff9e", "widgets": [{"id": "wid_e1e39999e613"}, {"id": "wid_9ce9f68babff"}]}, {"id": "pg_3b6bfbb13e84", "widgets": [{"id": "wid_d9df48325e5c"}]}, "…"]}'
```

Answer `200`:

```json
{
  "id": "rep_b4f888517f36",
  "title": "Inflation in Kenya",
  "status": "outline",
  "row_version": 5,
  "created_at": "2026-12-25T02:20:43Z",
  "updated_at": "2026-12-25T02:20:43Z",
  "owner": {
    "id": "usr_dev",
    "name": "Dev Author"
  },
  "intake": {
    "request": "Compare inflation in Kenya and Uganda",
    "report_type": "comparative_analysis",
    "persona": {
      "id": "researcher",
      "version": 1
    },
    "audience": "Economists and analysts",
    "tone": "Neutral",
    "length": "Medium",
    "economies": [
      "KEN",
      "UGA"
    ],
    "indicators": [
      {
        "source": "data360",
        "database": "WB_WDI",
        "id": "WB_WDI_FP_CPI_TOTL_ZG"
      }
    ],
    "period": {
      "from": 2015,
      "to": 2020
    },
    "sources": [
      "data360",
      "wdi"
    ],
    "external_publishing": false,
    "pages": [
      {
        "template": "header-charts",
        "layout": "two-columns"
      },
      {
        "template": "data-table",
        "layout": "one-column"
      },
      "…"
    ]
  },
  "verified": {
    "n": 0,
    "m": 0
  },
  "current_version": null,
  "pages": [
    {
      "id": "pg_9bd70e21ff9e",
      "title": "Header and charts",
      "columns": 2,
      "widgets": [
        {
          "id": "wid_e1e39999e613",
          "type": "narrative",
          "title": "Text",
          "state": "planned",
          "width": "full",
          "row_version": 1,
          "schema_version": 1,
          "source_line": null,
          "verified": null,
          "failure": null,
          "plan": null,
          "content": null,
          "insight": null,
          "proposal": null,
          "…": "1 more"
        },
        {
          "id": "wid_9ce9f68babff",
          "type": "chart",
          "title": "Inflation, consumer prices growth, 2015 to 2020",
          "state": "planned",
          "width": "half",
          "row_version": 1,
          "schema_version": 1,
          "source_line": null,
          "verified": null,
          "failure": null,
          "plan": {
            "indicator": {
              "source": "data360",
              "database": "WB_WDI",
              "id": "WB_WDI_FP_CPI_TOTL_ZG",
              "name": "Inflation, consumer prices (annual % growth)"
            },
            "economies": [
              "KEN",
              "UGA"
            ],
            "period": {
              "from": 2015,
              "to": 2020
            }
          },
          "content": null,
          "insight": null,
          "proposal": null,
          "…": "1 more"
        }
      ]
    },
    {
      "id": "pg_3b6bfbb13e84",
      "title": "Data table",
      "columns": 1,
      "widgets": [
        {
          "id": "wid_d9df48325e5c",
          "type": "table",
          "title": "Inflation, consumer prices growth by year",
          "state": "planned",
          "width": "full",
          "row_version": 1,
          "schema_version": 1,
          "source_line": null,
          "verified": null,
          "failure": null,
          "plan": {
            "indicator": {
              "source": "data360",
              "database": "WB_WDI",
              "id": "WB_WDI_FP_CPI_TOTL_ZG",
              "name": "Inflation, consumer prices (annual % growth)"
            },
            "economies": [
              "KEN",
              "UGA"
            ],
            "period": {
              "from": 2015,
              "to": 2020
            }
          },
          "content": null,
          "insight": null,
          "proposal": null,
          "…": "1 more"
        }
      ]
    },
    "…"
  ],
  "claims": {},
  "places": null,
  "page_paths": null,
  "…": "1 more"
}
```

**Errors**

- `404`: The ID names nothing, or it belongs to another author.
- `422`: The request is not valid. `errors` names each field.
- `409`: The state does not allow it, or the row version is stale.
- `503`: Data360 or the AI model gave no answer.

---

### `POST /reports/{id}/pages`

**Adds an empty page before the page named in before, or after the last one.**

**Parameters**

| Name | Type (where) | Required | What it is |
|---|---|---|---|
| `id` | text (path) | yes |  |

**Request body** (`application/json`)

| Field | Type | Required | What it is |
|---|---|---|---|
| `title` | text | no | min length `1`; max length `200` |
| `columns` | integer | no | min `1.0`; max `3.0` |
| `before` | text or null | no | The ID of the page it goes before. Without it, the page goes after the last one. |

**Answer** `201` Successful Response

| Field | Type | Required | What it is |
|---|---|---|---|
| `id` | text | yes |  |
| `title` | text | yes |  |
| `columns` | integer | yes |  |
| `widgets` | list of Widget | yes |  |
| `widgets[].id` | text | yes |  |
| `widgets[].type` | text | yes | kpi (key figures), narrative (text), chart, table, map, image or combined (several elements in one widget).; one of `kpi`, `narrative`, `chart`, `table`, `map`, `image`, `combined` |
| `widgets[].title` | text | yes |  |
| `widgets[].state` | text | yes | planned (no data yet), generating, failed, draft, finalised or hidden.; one of `planned`, `generating`, `failed`, `draft`, `finalised`, `hidden` |
| `widgets[].width` | text | yes | full, half or third of the page.; one of `full`, `half`, `third` |
| `widgets[].row_version` | integer | yes | Send it back with an edit. A stale one answers 409. |
| `widgets[].schema_version` | integer | yes |  |
| `widgets[].source_line` | text or null | no | Where the numbers come from and when they were fetched. |
| `widgets[].verified` | Verified or null | no | n numbers match their claim, of m numbers shown. |
| `widgets[].verified.n` | integer | yes |  |
| `widgets[].verified.m` | integer | yes |  |
| `widgets[].failure` | object or null | no | Why the widget could not be built, and whether another try may help. |
| `widgets[].plan` | BuiltPlan or WidgetPlan or null | no | The indicator, the economies and the years the widget shows. |
| `widgets[].plan.indicator` | IndicatorPlan | yes |  |
| `widgets[].plan.economies` | list of text | yes |  |
| `widgets[].plan.period` | Period | yes |  |
| `widgets[].plan.elements` | list of PlannedElement | yes |  |
| `widgets[].content` | object or null | no | What the widget shows. Its shape depends on the type. |
| `widgets[].insight` | object or null | no | What stands out, in a sentence or two, and who wrote it. |
| `widgets[].proposal` | Proposal or null | no | A change the AI model proposed that waits for a yes or a no. |
| `widgets[].proposal.id` | text | yes |  |
| `widgets[].proposal.widget_id` | text | yes |  |
| `widgets[].proposal.instruction` | text | yes |  |
| `widgets[].proposal.status` | text | yes | one of `pending`, `accepted`, `rejected` |
| `widgets[].proposal.title` | text or null | yes |  |
| `widgets[].proposal.content` | object or null | yes |  |
| `widgets[].proposal.insight` | object or null | yes |  |
| `widgets[].proposal.verified` | Verified or null | yes |  |
| `widgets[].proposal.created_at` | text | yes |  |
| `widgets[].proposal.decided_at` | text or null | yes |  |
| `widgets[].layout` | object or null | no | width_px, height_px, page_break_before, row_break_before and sections. Layout only: it makes no new version. |
| `widgets[].section` | SectionOfReport or null | no | Which section of the report this text is, such as the introduction. Its heading is the title. Left out for any other widget. |
| `widgets[].section.id` | text | yes |  |
| `widgets[].section.title` | text | yes |  |
| `widgets[].section.about` | text or null | no |  |
| `widgets[].section.covers` | text or null | no | What the editor step asked the writer of the section to cover. |
| `widgets[].section.from` | list of text or null | no | The widgets on show when the section was written. Others on show now: its text is older than the report. null: not written yet. |
| `widgets[].computations` | list of WidgetComputation or null | no | What the widget shows in place of the figures of an element, set with PUT /widgets/{id}/computation. |
| `widgets[].computations.id` | text | yes |  |
| `widgets[].computations.type` | text | yes |  |
| `widgets[].computations.operation` | text | yes | one of `add`, `subtract`, `average`, `minimum`, `maximum`, `growth`, `share`, `rank` |
| `widgets[].computations.across` | text | yes | one of `series`, `periods` |
| `widgets[].computations.over` | text or null | yes |  |
| `widgets[].computations.order` | text or null | yes |  |
| `widgets[].computations.first` | Named or null | yes |  |
| `widgets[].computations.second` | Named or null | yes |  |
| `widgets[].computations.chart` | text or null | yes |  |
| `widgets[].computations.unit` | Coded | yes |  |
| `widgets[].computations.method` | text | yes |  |
| `widgets[].computations.of` | list of Named | yes |  |
| `widgets[].computations.periods` | list of text | yes |  |
| `widgets[].computations.series` | list of ComputedSeries | yes |  |
| `widgets[].computations.missing` | list of LeftOut | yes |  |
| `widgets[].computations.notes` | list of Note | yes |  |
| `widgets[].computations.inputs` | list of text | yes |  |
| `widgets[].computations.citation` | text | yes |  |
| `widgets[].computations.element_id` | text | yes |  |

**Example**

```sh
curl -X POST 'http://localhost:8000/api/v1/reports/<id>/pages' \
  -H 'content-type: application/json' \
  -d '{"title": "Annex", "columns": 2}'
```

Answer `201`:

```json
{
  "id": "pg_487b19b83a1b",
  "title": "Annex",
  "columns": 2,
  "widgets": []
}
```

**Errors**

- `404`: The ID names nothing, or it belongs to another author.
- `422`: The request is not valid. `errors` names each field.
- `409`: The state does not allow it, or the row version is stale.
- `503`: Data360 or the AI model gave no answer.

---

### `PUT /reports/{id}/places`

**Keeps the IDs of the pages and the sections of the canvas, by widget, and the address of each page.**

It changes
nothing the author wrote, so row_version and updated_at stay as they are.

**Parameters**

| Name | Type (where) | Required | What it is |
|---|---|---|---|
| `id` | text (path) | yes |  |

**Request body** (`application/json`)

| Field | Type | Required | What it is |
|---|---|---|---|
| `places` | Places | yes |  |
| `page_paths` | object or null | no |  |

**Answer** `200` Successful Response

| Field | Type | Required | What it is |
|---|---|---|---|
| `places` | Places | yes |  |
| `page_paths` | object or null | no |  |

**Example**

```sh
curl -X PUT 'http://localhost:8000/api/v1/reports/<id>/places' \
  -H 'content-type: application/json' \
  -d '{"places": {"wid_9ce9f68babff": {"page_id": "pag_3f2a9c1b7d40", "section_id": "sec_3f2a9c1b7d40"}}, "page_paths": {"pag_3f2a9c1b7d40": "/gdp-per-capita"}}'
```

Answer `200`:

```json
{
  "places": {
    "wid_9ce9f68babff": {
      "page_id": "pag_3f2a9c1b7d40",
      "section_id": "sec_3f2a9c1b7d40"
    }
  },
  "page_paths": {
    "pag_3f2a9c1b7d40": "/gdp-per-capita"
  }
}
```

**Errors**

- `404`: The ID names nothing, or it belongs to another author.
- `422`: The request is not valid. `errors` names each field.
- `409`: The state does not allow it, or the row version is stale.
- `503`: Data360 or the AI model gave no answer.

---

### `POST /reports/{id}/plan`

**Proposes the pages and the widgets of the report from its request.**

The same as POST /reports/{id}/outline.

The widgets arrive planned, with no data yet: read the report once the job has finished.

**Parameters**

| Name | Type (where) | Required | What it is |
|---|---|---|---|
| `id` | text (path) | yes |  |

**Answer** `202` Successful Response

| Field | Type | Required | What it is |
|---|---|---|---|
| `job_id` | text | yes |  |

**Example**

```sh
curl -X POST 'http://localhost:8000/api/v1/reports/<id>/plan'
```

Answer `202`:

```json
{
  "job_id": "job_b4fbc583d41b"
}
```

**Errors**

- `404`: The ID names nothing, or it belongs to another author.
- `422`: The request is not valid. `errors` names each field.
- `409`: The state does not allow it, or the row version is stale.
- `503`: Data360 or the AI model gave no answer.

---

### `GET /reports/{id}/proposals`

**Every proposal made in the report, newest first.**

A widget removed for good takes its own with it.

**Parameters**

| Name | Type (where) | Required | What it is |
|---|---|---|---|
| `id` | text (path) | yes |  |

**Answer** `200` Successful Response

A list of:

| Field | Type | Required | What it is |
|---|---|---|---|
| `id` | text | yes |  |
| `widget_id` | text | yes |  |
| `instruction` | text | yes |  |
| `status` | text | yes | one of `pending`, `accepted`, `rejected` |
| `title` | text or null | yes |  |
| `content` | object or null | yes |  |
| `insight` | object or null | yes |  |
| `verified` | Verified or null | yes |  |
| `verified.n` | integer | yes |  |
| `verified.m` | integer | yes |  |
| `created_at` | text | yes |  |
| `decided_at` | text or null | yes |  |

**Example**

```sh
curl -X GET 'http://localhost:8000/api/v1/reports/<id>/proposals'
```

Answer `200`:

```json
[]
```

**Errors**

- `404`: The ID names nothing, or it belongs to another author.
- `422`: The request is not valid. `errors` names each field.
- `503`: Data360 or the AI model gave no answer.

---

### `PATCH /reports/{id}/request`

**Changes any part of the request of a report, or puts the defaults back (clear: true).**

The widgets stay as they are.

**Parameters**

| Name | Type (where) | Required | What it is |
|---|---|---|---|
| `id` | text (path) | yes |  |

**Request body** (`application/json`)

| Field | Type | Required | What it is |
|---|---|---|---|
| `request` | text or null | no |  |
| `report_type` | text or null | no |  |
| `persona` | PersonaRef or null | no |  |
| `persona.id` | text | yes |  |
| `persona.version` | integer | yes |  |
| `role` | text or null | no |  |
| `audience` | text or null | no |  |
| `tone` | text or null | no |  |
| `length` | text or null | no |  |
| `economies` | list of text or null | no |  |
| `indicators` | list of IndicatorRef or null | no |  |
| `indicators.source` | text | no |  |
| `indicators.database` | text | yes |  |
| `indicators.id` | text | yes |  |
| `period` | Period or null | no |  |
| `period.from` | integer | yes |  |
| `period.to` | integer | yes |  |
| `period.from_month` | integer or null | no |  |
| `period.to_month` | integer or null | no |  |
| `sources` | list of text or null | no |  |
| `external_publishing` | true or false or null | no |  |
| `pages` | list of PageChoice or null | no |  |
| `pages.template` | text | yes |  |
| `pages.layout` | text | no |  |
| `sections` | list of SectionChoice or null | no |  |
| `sections.id` | text | yes | An ID of GET /config/report-sections, findings, or own- and an ID you make for a section of the author's own.; pattern `^[a-z0-9-]{1,40}$` |
| `sections.title` | text or null | no |  |
| `sections.about` | text or null | no | What the section should cover, in the author's words. |
| `row_version` | integer or null | no | The version of the report the edit is based on. |
| `clear` | true or false | no | true puts the defaults back. The widgets stay. |

**Answer** `200` Successful Response

| Field | Type | Required | What it is |
|---|---|---|---|
| `id` | text | yes |  |
| `title` | text | yes |  |
| `status` | text | yes | intake, planning, outline, generating, draft or finalised.; one of `intake`, `planning`, `outline`, `generating`, `draft`, `finalised` |
| `row_version` | integer | yes | Send it back with an edit. A stale one answers 409. |
| `created_at` | text | yes |  |
| `updated_at` | text | yes |  |
| `owner` | Owner | yes |  |
| `owner.id` | text | yes |  |
| `owner.name` | text | yes |  |
| `intake` | IntakeBase | yes | The request of a report as it is stored and read. A cleared request has no economy, so nothing is required of it here. |
| `intake.request` | text | yes | min length `1`; max length `2000` |
| `intake.report_type` | text | yes |  |
| `intake.persona` | PersonaRef | yes |  |
| `intake.persona.id` | text | yes |  |
| `intake.persona.version` | integer | yes |  |
| `intake.role` | text or null | no |  |
| `intake.audience` | text | yes |  |
| `intake.tone` | text | yes |  |
| `intake.length` | text | yes |  |
| `intake.economies` | list of text | yes |  |
| `intake.indicators` | list of IndicatorRef | yes |  |
| `intake.indicators[].source` | text | no |  |
| `intake.indicators[].database` | text | yes |  |
| `intake.indicators[].id` | text | yes |  |
| `intake.period` | Period | yes |  |
| `intake.period.from` | integer | yes |  |
| `intake.period.to` | integer | yes |  |
| `intake.period.from_month` | integer or null | no |  |
| `intake.period.to_month` | integer or null | no |  |
| `intake.sources` | list of text | no |  |
| `intake.external_publishing` | true or false | no |  |
| `intake.pages` | list of PageChoice or PageOfWidgets or null | no |  |
| `intake.sections` | list of SectionChoice or null | no |  |
| `intake.sections.id` | text | yes | An ID of GET /config/report-sections, findings, or own- and an ID you make for a section of the author's own.; pattern `^[a-z0-9-]{1,40}$` |
| `intake.sections.title` | text or null | no |  |
| `intake.sections.about` | text or null | no | What the section should cover, in the author's words. |
| `verified` | Verified or null | no | n numbers match their claim, of m numbers on show. null before anything is filled in. |
| `verified.n` | integer | yes |  |
| `verified.m` | integer | yes |  |
| `current_version` | VersionRef or null | no |  |
| `current_version.id` | text | yes |  |
| `current_version.number` | integer | yes |  |
| `current_version.event` | text | yes |  |
| `pages` | list of Page | no |  |
| `pages[].id` | text | yes |  |
| `pages[].title` | text | yes |  |
| `pages[].columns` | integer | yes |  |
| `pages[].widgets` | list of Widget | yes |  |
| `pages[].widgets[].id` | text | yes |  |
| `pages[].widgets[].type` | text | yes | kpi (key figures), narrative (text), chart, table, map, image or combined (several elements in one widget).; one of `kpi`, `narrative`, `chart`, `table`, `map`, `image`, `combined` |
| `pages[].widgets[].title` | text | yes |  |
| `pages[].widgets[].state` | text | yes | planned (no data yet), generating, failed, draft, finalised or hidden.; one of `planned`, `generating`, `failed`, `draft`, `finalised`, `hidden` |
| `pages[].widgets[].width` | text | yes | full, half or third of the page.; one of `full`, `half`, `third` |
| `pages[].widgets[].row_version` | integer | yes | Send it back with an edit. A stale one answers 409. |
| `pages[].widgets[].schema_version` | integer | yes |  |
| `pages[].widgets[].source_line` | text or null | no | Where the numbers come from and when they were fetched. |
| `pages[].widgets[].verified` | Verified or null | no | n numbers match their claim, of m numbers shown. |
| `pages[].widgets[].failure` | object or null | no | Why the widget could not be built, and whether another try may help. |
| `pages[].widgets[].plan` | BuiltPlan or WidgetPlan or null | no | The indicator, the economies and the years the widget shows. |
| `pages[].widgets[].content` | object or null | no | What the widget shows. Its shape depends on the type. |
| `pages[].widgets[].insight` | object or null | no | What stands out, in a sentence or two, and who wrote it. |
| `pages[].widgets[].proposal` | Proposal or null | no | A change the AI model proposed that waits for a yes or a no. |
| `pages[].widgets[].layout` | object or null | no | width_px, height_px, page_break_before, row_break_before and sections. Layout only: it makes no new version. |
| `pages[].widgets[].section` | SectionOfReport or null | no | Which section of the report this text is, such as the introduction. Its heading is the title. Left out for any other widget. |
| `pages[].widgets[].computations` | list of WidgetComputation or null | no | What the widget shows in place of the figures of an element, set with PUT /widgets/{id}/computation. |
| `claims` | Claims | no | Each claim in short, enough to label a number without another call. |
| `places` | object or null | no | The IDs of the page and the section of the canvas each widget is on, by the ID of the widget. null until the editor saved them. |
| `page_paths` | object or null | no | The address of each page of the canvas inside the application, by the ID of the page. |
| `settings` | AppSettings or null | no | What the author chose for the application the report is published as. null until something was chosen. |
| `settings.theme` | AppTheme or null | no |  |
| `settings.theme.name` | text | yes | one of `ocean`, `forest`, `plum` |
| `settings.theme.mode` | text | yes | one of `light`, `dark` |
| `settings.language` | text or null | no |  |
| `settings.start_page` | text or null | no |  |
| `settings.data` | text or null | no |  |

**Example**

```sh
curl -X PATCH 'http://localhost:8000/api/v1/reports/<id>/request' \
  -H 'content-type: application/json' \
  -d '{"tone": "Neutral", "row_version": 2}'
```

Answer `200`:

```json
{
  "id": "rep_b4f888517f36",
  "title": "Inflation in Kenya",
  "status": "intake",
  "row_version": 3,
  "created_at": "2026-12-25T02:20:43Z",
  "updated_at": "2026-12-25T02:20:43Z",
  "owner": {
    "id": "usr_dev",
    "name": "Dev Author"
  },
  "intake": {
    "request": "Compare inflation in Kenya and Uganda",
    "report_type": "comparative_analysis",
    "persona": {
      "id": "researcher",
      "version": 1
    },
    "audience": "Economists and analysts",
    "tone": "Neutral",
    "length": "Medium",
    "economies": [
      "KEN",
      "UGA"
    ],
    "indicators": [
      {
        "source": "data360",
        "database": "WB_WDI",
        "id": "WB_WDI_FP_CPI_TOTL_ZG"
      }
    ],
    "period": {
      "from": 2015,
      "to": 2020
    },
    "sources": [
      "data360",
      "wdi"
    ],
    "external_publishing": false,
    "pages": [
      {
        "template": "header-charts",
        "layout": "two-columns"
      },
      {
        "template": "data-table",
        "layout": "one-column"
      },
      "…"
    ]
  },
  "verified": null,
  "current_version": null,
  "pages": [],
  "claims": {},
  "places": null,
  "page_paths": null,
  "…": "1 more"
}
```

**Errors**

- `404`: The ID names nothing, or it belongs to another author.
- `422`: The request is not valid. `errors` names each field.
- `409`: The state does not allow it, or the row version is stale.
- `503`: Data360 or the AI model gave no answer.

---

### `POST /reports/{id}/restore`

**Restore Report.**

**Parameters**

| Name | Type (where) | Required | What it is |
|---|---|---|---|
| `id` | text (path) | yes |  |

**Answer** `200` Successful Response

| Field | Type | Required | What it is |
|---|---|---|---|
| `id` | text | yes |  |
| `title` | text | yes |  |
| `status` | text | yes | intake, planning, outline, generating, draft or finalised.; one of `intake`, `planning`, `outline`, `generating`, `draft`, `finalised` |
| `row_version` | integer | yes | Send it back with an edit. A stale one answers 409. |
| `created_at` | text | yes |  |
| `updated_at` | text | yes |  |
| `owner` | Owner | yes |  |
| `owner.id` | text | yes |  |
| `owner.name` | text | yes |  |
| `intake` | IntakeBase | yes | The request of a report as it is stored and read. A cleared request has no economy, so nothing is required of it here. |
| `intake.request` | text | yes | min length `1`; max length `2000` |
| `intake.report_type` | text | yes |  |
| `intake.persona` | PersonaRef | yes |  |
| `intake.persona.id` | text | yes |  |
| `intake.persona.version` | integer | yes |  |
| `intake.role` | text or null | no |  |
| `intake.audience` | text | yes |  |
| `intake.tone` | text | yes |  |
| `intake.length` | text | yes |  |
| `intake.economies` | list of text | yes |  |
| `intake.indicators` | list of IndicatorRef | yes |  |
| `intake.indicators[].source` | text | no |  |
| `intake.indicators[].database` | text | yes |  |
| `intake.indicators[].id` | text | yes |  |
| `intake.period` | Period | yes |  |
| `intake.period.from` | integer | yes |  |
| `intake.period.to` | integer | yes |  |
| `intake.period.from_month` | integer or null | no |  |
| `intake.period.to_month` | integer or null | no |  |
| `intake.sources` | list of text | no |  |
| `intake.external_publishing` | true or false | no |  |
| `intake.pages` | list of PageChoice or PageOfWidgets or null | no |  |
| `intake.sections` | list of SectionChoice or null | no |  |
| `intake.sections.id` | text | yes | An ID of GET /config/report-sections, findings, or own- and an ID you make for a section of the author's own.; pattern `^[a-z0-9-]{1,40}$` |
| `intake.sections.title` | text or null | no |  |
| `intake.sections.about` | text or null | no | What the section should cover, in the author's words. |
| `verified` | Verified or null | no | n numbers match their claim, of m numbers on show. null before anything is filled in. |
| `verified.n` | integer | yes |  |
| `verified.m` | integer | yes |  |
| `current_version` | VersionRef or null | no |  |
| `current_version.id` | text | yes |  |
| `current_version.number` | integer | yes |  |
| `current_version.event` | text | yes |  |
| `pages` | list of Page | no |  |
| `pages[].id` | text | yes |  |
| `pages[].title` | text | yes |  |
| `pages[].columns` | integer | yes |  |
| `pages[].widgets` | list of Widget | yes |  |
| `pages[].widgets[].id` | text | yes |  |
| `pages[].widgets[].type` | text | yes | kpi (key figures), narrative (text), chart, table, map, image or combined (several elements in one widget).; one of `kpi`, `narrative`, `chart`, `table`, `map`, `image`, `combined` |
| `pages[].widgets[].title` | text | yes |  |
| `pages[].widgets[].state` | text | yes | planned (no data yet), generating, failed, draft, finalised or hidden.; one of `planned`, `generating`, `failed`, `draft`, `finalised`, `hidden` |
| `pages[].widgets[].width` | text | yes | full, half or third of the page.; one of `full`, `half`, `third` |
| `pages[].widgets[].row_version` | integer | yes | Send it back with an edit. A stale one answers 409. |
| `pages[].widgets[].schema_version` | integer | yes |  |
| `pages[].widgets[].source_line` | text or null | no | Where the numbers come from and when they were fetched. |
| `pages[].widgets[].verified` | Verified or null | no | n numbers match their claim, of m numbers shown. |
| `pages[].widgets[].failure` | object or null | no | Why the widget could not be built, and whether another try may help. |
| `pages[].widgets[].plan` | BuiltPlan or WidgetPlan or null | no | The indicator, the economies and the years the widget shows. |
| `pages[].widgets[].content` | object or null | no | What the widget shows. Its shape depends on the type. |
| `pages[].widgets[].insight` | object or null | no | What stands out, in a sentence or two, and who wrote it. |
| `pages[].widgets[].proposal` | Proposal or null | no | A change the AI model proposed that waits for a yes or a no. |
| `pages[].widgets[].layout` | object or null | no | width_px, height_px, page_break_before, row_break_before and sections. Layout only: it makes no new version. |
| `pages[].widgets[].section` | SectionOfReport or null | no | Which section of the report this text is, such as the introduction. Its heading is the title. Left out for any other widget. |
| `pages[].widgets[].computations` | list of WidgetComputation or null | no | What the widget shows in place of the figures of an element, set with PUT /widgets/{id}/computation. |
| `claims` | Claims | no | Each claim in short, enough to label a number without another call. |
| `places` | object or null | no | The IDs of the page and the section of the canvas each widget is on, by the ID of the widget. null until the editor saved them. |
| `page_paths` | object or null | no | The address of each page of the canvas inside the application, by the ID of the page. |
| `settings` | AppSettings or null | no | What the author chose for the application the report is published as. null until something was chosen. |
| `settings.theme` | AppTheme or null | no |  |
| `settings.theme.name` | text | yes | one of `ocean`, `forest`, `plum` |
| `settings.theme.mode` | text | yes | one of `light`, `dark` |
| `settings.language` | text or null | no |  |
| `settings.start_page` | text or null | no |  |
| `settings.data` | text or null | no |  |

**Example**

```sh
curl -X POST 'http://localhost:8000/api/v1/reports/<id>/restore'
```

Answer `200`:

```json
{
  "id": "rep_8739e7120621",
  "title": "Inflation in Kenya and Uganda",
  "status": "outline",
  "row_version": 6,
  "created_at": "2026-12-25T02:20:43Z",
  "updated_at": "2026-12-25T02:20:43Z",
  "owner": {
    "id": "usr_dev",
    "name": "Dev Author"
  },
  "intake": {
    "request": "Compare inflation in Kenya and Uganda",
    "report_type": "comparative_analysis",
    "persona": {
      "id": "researcher",
      "version": 1
    },
    "audience": "Economists and analysts",
    "tone": "Analytical",
    "length": "Medium",
    "economies": [
      "KEN",
      "UGA"
    ],
    "indicators": [
      {
        "source": "data360",
        "database": "WB_WDI",
        "id": "WB_WDI_FP_CPI_TOTL_ZG"
      }
    ],
    "period": {
      "from": 2015,
      "to": 2020
    },
    "sources": [
      "data360",
      "wdi"
    ],
    "external_publishing": false,
    "pages": [
      {
        "template": "header-charts",
        "layout": "two-columns"
      },
      {
        "template": "data-table",
        "layout": "one-column"
      },
      "…"
    ]
  },
  "verified": {
    "n": 0,
    "m": 0
  },
  "current_version": null,
  "pages": [
    {
      "id": "pg_ec9288be50ae",
      "title": "Header and charts",
      "columns": 2,
      "widgets": [
        {
          "id": "wid_fd77efbb6946",
          "type": "narrative",
          "title": "Text",
          "state": "planned",
          "width": "full",
          "row_version": 1,
          "schema_version": 1,
          "source_line": null,
          "verified": null,
          "failure": null,
          "plan": null,
          "content": null,
          "insight": null,
          "proposal": null,
          "…": "1 more"
        },
        {
          "id": "wid_066f42043f54",
          "type": "chart",
          "title": "Inflation, consumer prices growth, 2015 to 2020",
          "state": "planned",
          "width": "half",
          "row_version": 1,
          "schema_version": 1,
          "source_line": null,
          "verified": null,
          "failure": null,
          "plan": {
            "indicator": {
              "source": "data360",
              "database": "WB_WDI",
              "id": "WB_WDI_FP_CPI_TOTL_ZG",
              "name": "Inflation, consumer prices (annual % growth)"
            },
            "economies": [
              "KEN",
              "UGA"
            ],
            "period": {
              "from": 2015,
              "to": 2020
            }
          },
          "content": null,
          "insight": null,
          "proposal": null,
          "…": "1 more"
        }
      ]
    },
    {
      "id": "pg_7ab473f92fae",
      "title": "Data table",
      "columns": 1,
      "widgets": [
        {
          "id": "wid_329d60b0f211",
          "type": "table",
          "title": "Inflation, consumer prices growth by year",
          "state": "planned",
          "width": "full",
          "row_version": 1,
          "schema_version": 1,
          "source_line": null,
          "verified": null,
          "failure": null,
          "plan": {
            "indicator": {
              "source": "data360",
              "database": "WB_WDI",
              "id": "WB_WDI_FP_CPI_TOTL_ZG",
              "name": "Inflation, consumer prices (annual % growth)"
            },
            "economies": [
              "KEN",
              "UGA"
            ],
            "period": {
              "from": 2015,
              "to": 2020
            }
          },
          "content": null,
          "insight": null,
          "proposal": null,
          "…": "1 more"
        }
      ]
    },
    "…"
  ],
  "claims": {},
  "places": null,
  "page_paths": null,
  "…": "1 more"
}
```

**Errors**

- `404`: The ID names nothing, or it belongs to another author.
- `422`: The request is not valid. `errors` names each field.
- `409`: The state does not allow it, or the row version is stale.
- `503`: Data360 or the AI model gave no answer.

---

### `PUT /reports/{id}/sections`

**Makes a draft an organized report: puts the sections around its widgets, in the order sent, and starts a job that writes them.**

Send all the sections the report is to have. findings marks the place of the widgets. One the report has keeps its text, unless rewrite is
true. One that is left out is removed with its text. The widgets are not changed.

**Parameters**

| Name | Type (where) | Required | What it is |
|---|---|---|---|
| `id` | text (path) | yes |  |

**Request body** (`application/json`)

| Field | Type | Required | What it is |
|---|---|---|---|
| `sections` | list of SectionChoice | yes | All the sections the report is to have, in order. One that is left out is removed. |
| `sections[].id` | text | yes | An ID of GET /config/report-sections, findings, or own- and an ID you make for a section of the author's own.; pattern `^[a-z0-9-]{1,40}$` |
| `sections[].title` | text or null | no |  |
| `sections[].about` | text or null | no | What the section should cover, in the author's words. |
| `rewrite` | true or false | no | true writes the sections the report has again, as after widgets were added. |

**Answer** `200` Successful Response

| Field | Type | Required | What it is |
|---|---|---|---|
| `report` | Report | yes |  |
| `report.id` | text | yes |  |
| `report.title` | text | yes |  |
| `report.status` | text | yes | intake, planning, outline, generating, draft or finalised.; one of `intake`, `planning`, `outline`, `generating`, `draft`, `finalised` |
| `report.row_version` | integer | yes | Send it back with an edit. A stale one answers 409. |
| `report.created_at` | text | yes |  |
| `report.updated_at` | text | yes |  |
| `report.owner` | Owner | yes |  |
| `report.owner.id` | text | yes |  |
| `report.owner.name` | text | yes |  |
| `report.intake` | IntakeBase | yes | The request of a report as it is stored and read. A cleared request has no economy, so nothing is required of it here. |
| `report.intake.request` | text | yes | min length `1`; max length `2000` |
| `report.intake.report_type` | text | yes |  |
| `report.intake.persona` | PersonaRef | yes |  |
| `report.intake.role` | text or null | no |  |
| `report.intake.audience` | text | yes |  |
| `report.intake.tone` | text | yes |  |
| `report.intake.length` | text | yes |  |
| `report.intake.economies` | list of text | yes |  |
| `report.intake.indicators` | list of IndicatorRef | yes |  |
| `report.intake.period` | Period | yes |  |
| `report.intake.sources` | list of text | no |  |
| `report.intake.external_publishing` | true or false | no |  |
| `report.intake.pages` | list of PageChoice or PageOfWidgets or null | no |  |
| `report.intake.sections` | list of SectionChoice or null | no |  |
| `report.verified` | Verified or null | no | n numbers match their claim, of m numbers on show. null before anything is filled in. |
| `report.verified.n` | integer | yes |  |
| `report.verified.m` | integer | yes |  |
| `report.current_version` | VersionRef or null | no |  |
| `report.current_version.id` | text | yes |  |
| `report.current_version.number` | integer | yes |  |
| `report.current_version.event` | text | yes |  |
| `report.pages` | list of Page | no |  |
| `report.pages[].id` | text | yes |  |
| `report.pages[].title` | text | yes |  |
| `report.pages[].columns` | integer | yes |  |
| `report.pages[].widgets` | list of Widget | yes |  |
| `report.claims` | Claims | no | Each claim in short, enough to label a number without another call. |
| `report.places` | object or null | no | The IDs of the page and the section of the canvas each widget is on, by the ID of the widget. null until the editor saved them. |
| `report.page_paths` | object or null | no | The address of each page of the canvas inside the application, by the ID of the page. |
| `report.settings` | AppSettings or null | no | What the author chose for the application the report is published as. null until something was chosen. |
| `report.settings.theme` | AppTheme or null | no |  |
| `report.settings.language` | text or null | no |  |
| `report.settings.start_page` | text or null | no |  |
| `report.settings.data` | text or null | no |  |
| `job_id` | text or null | yes |  |

**Example**

```sh
curl -X PUT 'http://localhost:8000/api/v1/reports/<id>/sections' \
  -H 'content-type: application/json' \
  -d '{"sections": [{"id": "introduction"}, {"id": "findings"}, "…"]}'
```

Answer `200`:

```json
{
  "report": {
    "id": "rep_b4f888517f36",
    "title": "Inflation in Kenya",
    "status": "draft",
    "row_version": 12,
    "created_at": "2026-12-25T02:20:43Z",
    "updated_at": "2026-12-25T02:20:43Z",
    "owner": {
      "id": "usr_dev",
      "name": "Dev Author"
    },
    "intake": {
      "request": "Compare inflation in Kenya and Uganda",
      "report_type": "comparative_analysis",
      "persona": {
        "id": "researcher",
        "version": 1
      },
      "audience": "Economists and analysts",
      "tone": "Neutral",
      "length": "Medium",
      "economies": [
        "KEN",
        "UGA"
      ],
      "indicators": [
        {
          "source": "data360",
          "database": "WB_WDI",
          "id": "WB_WDI_FP_CPI_TOTL_ZG"
        }
      ],
      "period": {
        "from": 2015,
        "to": 2020
      },
      "sources": [
        "data360",
        "wdi"
      ],
      "external_publishing": false,
      "pages": [
        {
          "template": "header-charts",
          "layout": "two-columns"
        },
        {
          "template": "data-table",
          "layout": "one-column"
        },
        "…"
      ],
      "sections": [
        {
          "id": "introduction",
          "title": null,
          "about": null
        },
        {
          "id": "findings",
          "title": null,
          "about": null
        },
        "…"
      ]
    },
    "verified": {
      "n": 30,
      "m": 30
    },
    "current_version": {
      "id": "ver_c8723db31019",
      "number": 1,
      "event": "generation_complete"
    },
    "pages": [
      {
        "id": "pg_09c5608c8f15",
        "title": "Opening",
        "columns": 1,
        "widgets": [
          {
            "id": "wid_d773f6d39b30",
            "type": "narrative",
            "title": "Introduction",
            "state": "generating",
            "width": "full",
            "row_version": 1,
            "schema_version": 1,
            "source_line": null,
            "verified": null,
            "failure": null,
            "plan": null,
            "content": null,
            "insight": null,
            "proposal": null,
            "…": "2 more"
          }
        ]
      },
      {
        "id": "pg_9bd70e21ff9e",
        "title": "Header and charts",
        "columns": 2,
        "widgets": [
          {
            "id": "wid_e1e39999e613",
            "type": "narrative",
            "title": "Summary of the findings",
            "state": "draft",
            "width": "full",
            "row_version": 3,
            "schema_version": 1,
            "source_line": "Source: World Development Indicators (WDI), World Bank. Retrieved December 25, 2026.",
            "verified": {
              "n": 6,
              "m": 6
            },
            "failure": null,
            "plan": null,
            "content": {
              "blocks": [
                {
                  "type": "paragraph",
                  "children": [
                    {
                      "text": "Inflation, consumer prices (annual % growth) in Kenya was "
                    },
                    {
                      "claim": "clm_837d411018e7",
                      "display": "5.41",
                      "verified": true
                    },
                    "…"
                  ]
                },
                {
                  "type": "paragraph",
                  "children": [
                    {
                      "text": "Inflation, consumer prices (annual % growth) in Uganda was "
                    },
                    {
                      "claim": "clm_4f7af10ef635",
                      "display": "3.31",
                      "verified": true
                    },
                    "…"
                  ]
                }
              ]
            },
            "insight": null,
            "proposal": null,
            "…": "1 more"
          },
          {
            "id": "wid_9ce9f68babff",
            "type": "chart",
            "title": "Inflation, consumer prices growth, 2015 to 2020",
            "state": "draft",
            "width": "half",
            "row_version": 1,
            "schema_version": 1,
            "source_line": "Source: World Development Indicators (WDI), World Bank. Retrieved December 25, 2026.",
            "verified": {
              "n": 12,
              "m": 12
            },
            "failure": null,
            "plan": {
              "indicator": {
                "source": "data360",
                "database": "WB_WDI",
                "id": "WB_WDI_FP_CPI_TOTL_ZG",
                "name": "Inflation, consumer prices (annual % growth)"
              },
              "economies": [
                "KEN",
                "UGA"
              ],
              "period": {
                "from": 2015,
                "to": 2020
              }
            },
            "content": {
              "chart_type": "line",
              "allowed_chart_types": [
                "line",
                "bar",
                "…"
              ],
              "x": {
                "title": "Year"
              },
              "y": {
                "title": "Inflation, consumer prices (annual % growth)",
                "unit": "%"
              },
              "series": [
                {
                  "name": "Kenya",
                  "economy": "KEN",
                  "points": [
                    {
                      "x": "2015",
                      "y": 6.582154,
                      "claim": "clm_998f6f4a561a",
                      "display": "6.58",
                      "verified": true
                    },
                    {
                      "x": "2016",
                      "y": 6.29725,
                      "claim": "clm_8f948da926b3",
                      "display": "6.30",
                      "verified": true
                    },
                    "…"
                  ],
                  "id": "ser_be70b3b875f6"
                },
                {
                  "name": "Uganda",
                  "economy": "UGA",
                  "points": [
                    {
                      "x": "2015",
                      "y": 5.589686,
                      "claim": "clm_57e3089a2770",
                      "display": "5.59",
                      "verified": true
                    },
                    {
                      "x": "2016",
                      "y": 5.706375,
                      "claim": "clm_4517bf3078de",
                      "display": "5.71",
                      "verified": true
                    },
                    "…"
                  ],
                  "id": "ser_ab1dde835062"
                }
              ],
              "description": "Line chart of Inflation, consumer prices growth in Kenya, Uganda from 2015 to 2020."
            },
            "insight": null,
            "proposal": null,
            "…": "2 more"
          }
        ]
      },
      "…"
    ],
    "claims": {
      "clm_998f6f4a561a": {
        "id": "clm_998f6f4a561a",
        "value": "6.582154",
        "unit": "Percentage change per annum",
        "indicator": "Inflation, consumer prices (annual % growth)",
        "economy": "Kenya",
        "period": "2015",
        "source": "Data360, public MCP endpoint"
      },
      "clm_8f948da926b3": {
        "id": "clm_8f948da926b3",
        "value": "6.29725",
        "unit": "Percentage change per annum",
        "indicator": "Inflation, consumer prices (annual % growth)",
        "economy": "Kenya",
        "period": "2016",
        "source": "Data360, public MCP endpoint"
      },
      "clm_a6d0ef4b8d72": {
        "id": "clm_a6d0ef4b8d72",
        "value": "8.00565",
        "unit": "Percentage change per annum",
        "indicator": "Inflation, consumer prices (annual % growth)",
        "economy": "Kenya",
        "period": "2017",
        "source": "Data360, public MCP endpoint"
      },
      "clm_e38a9b6d9fd6": {
        "id": "clm_e38a9b6d9fd6",
        "value": "4.689806",
        "unit": "Percentage change per annum",
        "indicator": "Inflation, consumer prices (annual % growth)",
        "economy": "Kenya",
        "period": "2018",
        "source": "Data360, public MCP endpoint"
      },
      "clm_e2facf8b170d": {
        "id": "clm_e2facf8b170d",
        "value": "5.239638",
        "unit": "Percentage change per annum",
        "indicator": "Inflation, consumer prices (annual % growth)",
        "economy": "Kenya",
        "period": "2019",
        "source": "Data360, public MCP endpoint"
      },
      "clm_837d411018e7": {
        "id": "clm_837d411018e7",
        "value": "5.405162",
        "unit": "Percentage change per annum",
        "indicator": "Inflation, consumer prices (annual % growth)",
        "economy": "Kenya",
        "period": "2020",
        "source": "Data360, public MCP endpoint"
      },
      "clm_57e3089a2770": {
        "id": "clm_57e3089a2770",
        "value": "5.589686",
        "unit": "Percentage change per annum",
        "indicator": "Inflation, consumer prices (annual % growth)",
        "economy": "Uganda",
        "period": "2015",
        "source": "Data360, public MCP endpoint"
      },
      "clm_4517bf3078de": {
        "id": "clm_4517bf3078de",
        "value": "5.706375",
        "unit": "Percentage change per annum",
        "indicator": "Inflation, consumer prices (annual % growth)",
        "economy": "Uganda",
        "period": "2016",
        "source": "Data360, public MCP endpoint"
      },
      "clm_5cc2ada6632c": {
        "id": "clm_5cc2ada6632c",
        "value": "5.209717",
        "unit": "Percentage change per annum",
        "indicator": "Inflation, consumer prices (annual % growth)",
        "economy": "Uganda",
        "period": "2017",
        "source": "Data360, public MCP endpoint"
      },
      "clm_e750fbe779dc": {
        "id": "clm_e750fbe779dc",
        "value": "2.616012",
        "unit": "Percentage change per annum",
        "indicator": "Inflation, consumer prices (annual % growth)",
        "economy": "Uganda",
        "period": "2018",
        "source": "Data360, public MCP endpoint"
      },
      "clm_1ac5f664b83b": {
        "id": "clm_1ac5f664b83b",
        "value": "2.867588",
        "unit": "Percentage change per annum",
        "indicator": "Inflation, consumer prices (annual % growth)",
        "economy": "Uganda",
        "period": "2019",
        "source": "Data360, public MCP endpoint"
      },
      "clm_4f7af10ef635": {
        "id": "clm_4f7af10ef635",
        "value": "3.313323",
        "unit": "Percentage change per annum",
        "indicator": "Inflation, consumer prices (annual % growth)",
        "economy": "Uganda",
        "period": "2020",
        "source": "Data360, public MCP endpoint"
      }
    },
    "places": null,
    "page_paths": null,
    "…": "1 more"
  },
  "job_id": "job_6a0ad4d82bee"
}
```

**Errors**

- `404`: The ID names nothing, or it belongs to another author.
- `422`: The request is not valid. `errors` names each field.
- `409`: The state does not allow it, or the row version is stale.
- `503`: Data360 or the AI model gave no answer.

---

### `PUT /reports/{id}/settings`

**Saves the settings of the application the report is published as, all of them at once.**

row_version stays as it is,
so an edit of a widget made meanwhile is still taken.

**Parameters**

| Name | Type (where) | Required | What it is |
|---|---|---|---|
| `id` | text (path) | yes |  |

**Request body** (`application/json`)

| Field | Type | Required | What it is |
|---|---|---|---|
| `theme` | AppTheme or null | no |  |
| `theme.name` | text | yes | one of `ocean`, `forest`, `plum` |
| `theme.mode` | text | yes | one of `light`, `dark` |
| `language` | text or null | no |  |
| `start_page` | text or null | no |  |
| `data` | text or null | no |  |

**Answer** `200` Successful Response

| Field | Type | Required | What it is |
|---|---|---|---|
| `theme` | AppTheme or null | no |  |
| `theme.name` | text | yes | one of `ocean`, `forest`, `plum` |
| `theme.mode` | text | yes | one of `light`, `dark` |
| `language` | text or null | no |  |
| `start_page` | text or null | no |  |
| `data` | text or null | no |  |

**Example**

```sh
curl -X PUT 'http://localhost:8000/api/v1/reports/<id>/settings' \
  -H 'content-type: application/json' \
  -d '{"theme": {"name": "forest", "mode": "light"}, "start_page": "pag_3f2a9c1b7d40"}'
```

Answer `200`:

```json
{
  "theme": {
    "name": "forest",
    "mode": "light"
  },
  "language": null,
  "start_page": "pag_3f2a9c1b7d40",
  "data": null
}
```

**Errors**

- `404`: The ID names nothing, or it belongs to another author.
- `422`: The request is not valid. `errors` names each field.
- `409`: The state does not allow it, or the row version is stale.
- `503`: Data360 or the AI model gave no answer.

---

### `GET /reports/{id}/suggestions`

**What the last run suggested, without what the report has since taken.**

**Parameters**

| Name | Type (where) | Required | What it is |
|---|---|---|---|
| `id` | text (path) | yes |  |

**Answer** `200` Successful Response

A list of:

| Field | Type | Required | What it is |
|---|---|---|---|
| `type` | text | yes | one of `kpi`, `chart`, `table` |
| `indicator` | IndicatorRef | yes |  |
| `indicator.source` | text | no |  |
| `indicator.database` | text | yes |  |
| `indicator.id` | text | yes |  |
| `name` | text | yes |  |
| `reason` | text | yes |  |

**Example**

```sh
curl -X GET 'http://localhost:8000/api/v1/reports/<id>/suggestions'
```

Answer `200`:

```json
[]
```

**Errors**

- `404`: The ID names nothing, or it belongs to another author.
- `422`: The request is not valid. `errors` names each field.
- `503`: Data360 or the AI model gave no answer.

---

### `POST /reports/{id}/suggestions`

**Asks the AI model which widgets are worth adding to a draft.**

The job ends with a list to read.

**Parameters**

| Name | Type (where) | Required | What it is |
|---|---|---|---|
| `id` | text (path) | yes |  |

**Answer** `202` Successful Response

| Field | Type | Required | What it is |
|---|---|---|---|
| `job_id` | text | yes |  |

**Example**

```sh
curl -X POST 'http://localhost:8000/api/v1/reports/<id>/suggestions'
```

Answer `503`:

```json
{
  "type": "https://atlas.example/problems/model-unavailable",
  "title": "No AI model is set up",
  "status": 503,
  "code": "model_unavailable",
  "detail": "This request needs the AI model.",
  "correlation_id": "e928510a3dd8"
}
```

**Errors**

- `404`: The ID names nothing, or it belongs to another author.
- `422`: The request is not valid. `errors` names each field.
- `409`: The state does not allow it, or the row version is stale.
- `503`: Data360 or the AI model gave no answer.

Example of `503`:

```json
{
  "type": "https://atlas.example/problems/model-unavailable",
  "title": "No AI model is set up",
  "status": 503,
  "code": "model_unavailable",
  "detail": "This request needs the AI model.",
  "correlation_id": "e928510a3dd8"
}
```

---

### `GET /reports/{id}/usage`

**What the AI model was used for on one report, over its whole life.**

**Parameters**

| Name | Type (where) | Required | What it is |
|---|---|---|---|
| `id` | text (path) | yes |  |

**Answer** `200` Successful Response

| Field | Type | Required | What it is |
|---|---|---|---|
| `calls` | integer | yes |  |
| `tokens` | integer | yes |  |

**Example**

```sh
curl -X GET 'http://localhost:8000/api/v1/reports/<id>/usage'
```

Answer `200`:

```json
{
  "calls": 0,
  "tokens": 0
}
```

**Errors**

- `404`: The ID names nothing, or it belongs to another author.
- `422`: The request is not valid. `errors` names each field.
- `503`: Data360 or the AI model gave no answer.

---

### `GET /reports/{id}/versions`

**List Versions.**

**Parameters**

| Name | Type (where) | Required | What it is |
|---|---|---|---|
| `id` | text (path) | yes |  |

**Answer** `200` Successful Response

A list of:

| Field | Type | Required | What it is |
|---|---|---|---|
| `id` | text | yes |  |
| `number` | integer | yes |  |
| `event` | text | yes |  |
| `created_at` | text | yes |  |
| `verified` | Verified or null | yes |  |
| `verified.n` | integer | yes |  |
| `verified.m` | integer | yes |  |
| `checks` | CheckSummary or null | no |  |
| `checks.run_id` | text | yes |  |
| `checks.decision` | text | yes | one of `pass`, `fail` |
| `checks.blocking` | integer | yes |  |
| `checks.warn` | integer | yes |  |
| `checks.info` | integer | yes |  |

**Example**

```sh
curl -X GET 'http://localhost:8000/api/v1/reports/<id>/versions'
```

Answer `200`:

```json
[
  {
    "id": "ver_c8723db31019",
    "number": 1,
    "event": "generation_complete",
    "created_at": "2026-12-25T02:20:43Z",
    "verified": {
      "n": 30,
      "m": 30
    },
    "checks": null
  }
]
```

**Errors**

- `404`: The ID names nothing, or it belongs to another author.
- `422`: The request is not valid. `errors` names each field.
- `503`: Data360 or the AI model gave no answer.
