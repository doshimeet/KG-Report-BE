# Pages and widgets

The canvas: pages, widgets, their layout, edits by hand and the proposals of the AI model.

[All groups](README.md)

### `PATCH /pages/{id}`

**Renames a page, sets its columns or moves it to another place in the report.**

**Parameters**

| Name | Type (where) | Required | What it is |
|---|---|---|---|
| `id` | text (path) | yes |  |

**Request body** (`application/json`)

| Field | Type | Required | What it is |
|---|---|---|---|
| `title` | text or null | no |  |
| `columns` | integer or null | no |  |
| `position` | integer or null | no | Where the page goes in the report, counted from 0. |

**Answer** `200` Successful Response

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

**Example**

```sh
curl -X PATCH 'http://localhost:8000/api/v1/pages/<id>' \
  -H 'content-type: application/json' \
  -d '{"title": "Annex A"}'
```

Answer `200`:

```json
{
  "id": "pg_b5b2d31567a9",
  "title": "Annex A",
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

### `PATCH /pages/{id}/layout`

**Saves the title and the columns of a page, and the order and the widths of its widgets.**

widgets is the whole page in its new order. A widget of another page of the report moves to this one.

**Parameters**

| Name | Type (where) | Required | What it is |
|---|---|---|---|
| `id` | text (path) | yes |  |

**Request body** (`application/json`)

| Field | Type | Required | What it is |
|---|---|---|---|
| `title` | text or null | no |  |
| `columns` | integer or null | no |  |
| `widgets` | list of Placed or null | no |  |
| `widgets.id` | text | yes |  |
| `widgets.width` | text or null | no |  |
| `widgets.layout` | WidgetLayout or null | no |  |
| `widgets.layout.width_px` | integer or null | no | Width in canvas units (304 to 960 in the editor). |
| `widgets.layout.height_px` | integer or null | no | Height in canvas units (240 to 784 in the editor). |
| `widgets.layout.page_break_before` | true or false or null | no |  |
| `widgets.layout.row_break_before` | true or false or null | no |  |
| `widgets.layout.sections` | list of text or null | no | The order of the parts of a widget: title, description, content, source. |

**Answer** `200` Successful Response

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

**Example**

```sh
curl -X PATCH 'http://localhost:8000/api/v1/pages/<id>/layout' \
  -H 'content-type: application/json' \
  -d '{"title": "Header and charts", "columns": 2, "widgets": [{"id": "wid_38076420a32f", "width": "full"}]}'
```

Answer `422`:

```json
{
  "type": "https://atlas.example/problems/validation",
  "title": "The request is not valid",
  "status": 422,
  "code": "validation",
  "detail": "One field needs a change.",
  "correlation_id": "6d671bcf267c",
  "errors": [
    {
      "field": "widgets",
      "message": "The page also holds wid_623e90c8ac71, wid_cd98a6d1ca8e, wid_e5b1391b23ac, wid_9d7701b99598. Send every widget of the page."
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
  "correlation_id": "6d671bcf267c",
  "errors": [
    {
      "field": "widgets",
      "message": "The page also holds wid_623e90c8ac71, wid_cd98a6d1ca8e, wid_e5b1391b23ac, wid_9d7701b99598. Send every widget of the page."
    }
  ]
}
```

---

### `DELETE /pages/{id}/widgets/{widget_id}`

**Takes a widget off its page for good.**

Hiding it, with a save of state hidden, keeps it.

**Parameters**

| Name | Type (where) | Required | What it is |
|---|---|---|---|
| `id` | text (path) | yes |  |
| `widget_id` | text (path) | yes |  |

**Answer** `204` Successful Response

**Example**

```sh
curl -X DELETE 'http://localhost:8000/api/v1/pages/<id>/widgets/<widget_id>'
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

### `POST /pages/{id}/widgets/{widget_id}/restore`

**Puts a widget back that DELETE /pages/{id}/widgets/{widget_id} took off, at the place it had.**

**Parameters**

| Name | Type (where) | Required | What it is |
|---|---|---|---|
| `id` | text (path) | yes |  |
| `widget_id` | text (path) | yes |  |

**Answer** `201` Successful Response

| Field | Type | Required | What it is |
|---|---|---|---|
| `id` | text | yes |  |
| `type` | text | yes | kpi (key figures), narrative (text), chart, table, map, image or combined (several elements in one widget).; one of `kpi`, `narrative`, `chart`, `table`, `map`, `image`, `combined` |
| `title` | text | yes |  |
| `state` | text | yes | planned (no data yet), generating, failed, draft, finalised or hidden.; one of `planned`, `generating`, `failed`, `draft`, `finalised`, `hidden` |
| `width` | text | yes | full, half or third of the page.; one of `full`, `half`, `third` |
| `row_version` | integer | yes | Send it back with an edit. A stale one answers 409. |
| `schema_version` | integer | yes |  |
| `source_line` | text or null | no | Where the numbers come from and when they were fetched. |
| `verified` | Verified or null | no | n numbers match their claim, of m numbers shown. |
| `verified.n` | integer | yes |  |
| `verified.m` | integer | yes |  |
| `failure` | object or null | no | Why the widget could not be built, and whether another try may help. |
| `plan` | BuiltPlan or WidgetPlan or null | no | The indicator, the economies and the years the widget shows. |
| `plan.indicator` | IndicatorPlan | yes |  |
| `plan.indicator.source` | text | no |  |
| `plan.indicator.database` | text | yes |  |
| `plan.indicator.id` | text | yes |  |
| `plan.indicator.name` | text | yes |  |
| `plan.economies` | list of text | yes |  |
| `plan.period` | Period | yes |  |
| `plan.period.from` | integer | yes |  |
| `plan.period.to` | integer | yes |  |
| `plan.period.from_month` | integer or null | no |  |
| `plan.period.to_month` | integer or null | no |  |
| `plan.elements` | list of PlannedElement | yes |  |
| `plan.elements[].type` | text | yes | one of `kpi`, `narrative`, `chart`, `table`, `map`, `image` |
| `plan.elements[].chart_type` | text or null | no |  |
| `plan.elements[].figures` | text or null | no |  |
| `plan.elements[].topic` | text or null | no |  |
| `plan.elements[].beside` | true or false or null | no |  |
| `plan.elements[].indicator` | IndicatorPlan or null | no |  |
| `content` | object or null | no | What the widget shows. Its shape depends on the type. |
| `insight` | object or null | no | What stands out, in a sentence or two, and who wrote it. |
| `proposal` | Proposal or null | no | A change the AI model proposed that waits for a yes or a no. |
| `proposal.id` | text | yes |  |
| `proposal.widget_id` | text | yes |  |
| `proposal.instruction` | text | yes |  |
| `proposal.status` | text | yes | one of `pending`, `accepted`, `rejected` |
| `proposal.title` | text or null | yes |  |
| `proposal.content` | object or null | yes |  |
| `proposal.insight` | object or null | yes |  |
| `proposal.verified` | Verified or null | yes |  |
| `proposal.verified.n` | integer | yes |  |
| `proposal.verified.m` | integer | yes |  |
| `proposal.created_at` | text | yes |  |
| `proposal.decided_at` | text or null | yes |  |
| `layout` | object or null | no | width_px, height_px, page_break_before, row_break_before and sections. Layout only: it makes no new version. |
| `section` | SectionOfReport or null | no | Which section of the report this text is, such as the introduction. Its heading is the title. Left out for any other widget. |
| `section.id` | text | yes |  |
| `section.title` | text | yes |  |
| `section.about` | text or null | no |  |
| `section.covers` | text or null | no | What the editor step asked the writer of the section to cover. |
| `section.from` | list of text or null | no | The widgets on show when the section was written. Others on show now: its text is older than the report. null: not written yet. |

**Example**

```sh
curl -X POST 'http://localhost:8000/api/v1/pages/<id>/widgets/<widget_id>/restore'
```

Answer `201`:

```json
{
  "id": "wid_e5b1391b23ac",
  "type": "combined",
  "title": "Notes",
  "state": "draft",
  "width": "half",
  "row_version": 2,
  "schema_version": 1,
  "source_line": null,
  "verified": {
    "n": 0,
    "m": 0
  },
  "failure": null,
  "plan": null,
  "content": {
    "elements": [
      {
        "type": "narrative",
        "content": {
          "blocks": []
        }
      },
      {
        "type": "narrative",
        "content": {
          "blocks": []
        },
        "beside": true
      }
    ]
  },
  "insight": null,
  "proposal": null,
  "…": "1 more"
}
```

**Errors**

- `404`: The ID names nothing, or it belongs to another author.
- `422`: The request is not valid. `errors` names each field.
- `409`: The state does not allow it, or the row version is stale.
- `503`: Data360 or the AI model gave no answer.

---

### `POST /proposals/{id}/accept`

**Puts what the proposal holds in place of the widget's own, and runs the check again.**

**Parameters**

| Name | Type (where) | Required | What it is |
|---|---|---|---|
| `id` | text (path) | yes |  |

**Answer** `200` Successful Response

| Field | Type | Required | What it is |
|---|---|---|---|
| `id` | text | yes |  |
| `type` | text | yes | kpi (key figures), narrative (text), chart, table, map, image or combined (several elements in one widget).; one of `kpi`, `narrative`, `chart`, `table`, `map`, `image`, `combined` |
| `title` | text | yes |  |
| `state` | text | yes | planned (no data yet), generating, failed, draft, finalised or hidden.; one of `planned`, `generating`, `failed`, `draft`, `finalised`, `hidden` |
| `width` | text | yes | full, half or third of the page.; one of `full`, `half`, `third` |
| `row_version` | integer | yes | Send it back with an edit. A stale one answers 409. |
| `schema_version` | integer | yes |  |
| `source_line` | text or null | no | Where the numbers come from and when they were fetched. |
| `verified` | Verified or null | no | n numbers match their claim, of m numbers shown. |
| `verified.n` | integer | yes |  |
| `verified.m` | integer | yes |  |
| `failure` | object or null | no | Why the widget could not be built, and whether another try may help. |
| `plan` | BuiltPlan or WidgetPlan or null | no | The indicator, the economies and the years the widget shows. |
| `plan.indicator` | IndicatorPlan | yes |  |
| `plan.indicator.source` | text | no |  |
| `plan.indicator.database` | text | yes |  |
| `plan.indicator.id` | text | yes |  |
| `plan.indicator.name` | text | yes |  |
| `plan.economies` | list of text | yes |  |
| `plan.period` | Period | yes |  |
| `plan.period.from` | integer | yes |  |
| `plan.period.to` | integer | yes |  |
| `plan.period.from_month` | integer or null | no |  |
| `plan.period.to_month` | integer or null | no |  |
| `plan.elements` | list of PlannedElement | yes |  |
| `plan.elements[].type` | text | yes | one of `kpi`, `narrative`, `chart`, `table`, `map`, `image` |
| `plan.elements[].chart_type` | text or null | no |  |
| `plan.elements[].figures` | text or null | no |  |
| `plan.elements[].topic` | text or null | no |  |
| `plan.elements[].beside` | true or false or null | no |  |
| `plan.elements[].indicator` | IndicatorPlan or null | no |  |
| `content` | object or null | no | What the widget shows. Its shape depends on the type. |
| `insight` | object or null | no | What stands out, in a sentence or two, and who wrote it. |
| `proposal` | Proposal or null | no | A change the AI model proposed that waits for a yes or a no. |
| `proposal.id` | text | yes |  |
| `proposal.widget_id` | text | yes |  |
| `proposal.instruction` | text | yes |  |
| `proposal.status` | text | yes | one of `pending`, `accepted`, `rejected` |
| `proposal.title` | text or null | yes |  |
| `proposal.content` | object or null | yes |  |
| `proposal.insight` | object or null | yes |  |
| `proposal.verified` | Verified or null | yes |  |
| `proposal.verified.n` | integer | yes |  |
| `proposal.verified.m` | integer | yes |  |
| `proposal.created_at` | text | yes |  |
| `proposal.decided_at` | text or null | yes |  |
| `layout` | object or null | no | width_px, height_px, page_break_before, row_break_before and sections. Layout only: it makes no new version. |
| `section` | SectionOfReport or null | no | Which section of the report this text is, such as the introduction. Its heading is the title. Left out for any other widget. |
| `section.id` | text | yes |  |
| `section.title` | text | yes |  |
| `section.about` | text or null | no |  |
| `section.covers` | text or null | no | What the editor step asked the writer of the section to cover. |
| `section.from` | list of text or null | no | The widgets on show when the section was written. Others on show now: its text is older than the report. null: not written yet. |

**Example**

```sh
curl -X POST 'http://localhost:8000/api/v1/proposals/<id>/accept'
```

Answer `404`:

```json
{
  "type": "https://atlas.example/problems/not-found",
  "title": "Proposal not found",
  "status": 404,
  "code": "not_found",
  "detail": "No proposal has this ID.",
  "correlation_id": "f02ed717a2e7"
}
```

**Errors**

- `404`: The ID names nothing, or it belongs to another author.
- `422`: The request is not valid. `errors` names each field.
- `409`: The state does not allow it, or the row version is stale.
- `503`: Data360 or the AI model gave no answer.

Example of `404`:

```json
{
  "type": "https://atlas.example/problems/not-found",
  "title": "Proposal not found",
  "status": 404,
  "code": "not_found",
  "detail": "No proposal has this ID.",
  "correlation_id": "f02ed717a2e7"
}
```

---

### `POST /proposals/{id}/reject`

**Leaves the widget as it is.**

The proposal stays in the widget's history.

**Parameters**

| Name | Type (where) | Required | What it is |
|---|---|---|---|
| `id` | text (path) | yes |  |

**Answer** `200` Successful Response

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
curl -X POST 'http://localhost:8000/api/v1/proposals/<id>/reject'
```

Answer `404`:

```json
{
  "type": "https://atlas.example/problems/not-found",
  "title": "Proposal not found",
  "status": 404,
  "code": "not_found",
  "detail": "No proposal has this ID.",
  "correlation_id": "4565dab9f280"
}
```

**Errors**

- `404`: The ID names nothing, or it belongs to another author.
- `422`: The request is not valid. `errors` names each field.
- `409`: The state does not allow it, or the row version is stale.
- `503`: Data360 or the AI model gave no answer.

Example of `404`:

```json
{
  "type": "https://atlas.example/problems/not-found",
  "title": "Proposal not found",
  "status": 404,
  "code": "not_found",
  "detail": "No proposal has this ID.",
  "correlation_id": "4565dab9f280"
}
```

---

### `POST /widgets`

**Adds a widget at the end of a page: an empty text to write in, or one that a job fills from the data.**

**Request body** (`application/json`)

| Field | Type | Required | What it is |
|---|---|---|---|
| `page_id` | text | yes |  |
| `type` | text | yes | one of `kpi`, `narrative`, `chart`, `table`, `map`, `image`, `combined` |
| `elements` | list of Element or null | no | What a combined widget is made of. Send it with type combined, and only then. |
| `elements.type` | text | yes | one of `kpi`, `narrative`, `chart`, `table`, `map`, `image` |
| `elements.chart_type` | text or null | no | The style of a chart: line, bar, area, pie or scatter. |
| `elements.figures` | text or null | no | one shows the first key figure, all one for each economy. |
| `elements.topic` | text or null | no |  |
| `elements.beside` | true or false or null | no |  |
| `elements.indicator` | IndicatorRef or null | no | What this element shows, when it is not the indicator of the widget. One of the request; a widget can mix several. |
| `elements.indicator.source` | text | no |  |
| `elements.indicator.database` | text | yes |  |
| `elements.indicator.id` | text | yes |  |
| `title` | text or null | no |  |
| `width` | text | no | one of `full`, `half`, `third` |
| `by_hand` | true or false | no | true makes an empty text for the author to write in. No job runs. |
| `indicator` | IndicatorRef or null | no |  |
| `indicator.source` | text | no |  |
| `indicator.database` | text | yes |  |
| `indicator.id` | text | yes |  |
| `instruction` | text or null | no | What the AI model should make of the widget. Needs a model. |
| `content` | object or null | no | An image widget: image_id, alt (the text alternative) and fit (contain or cover). |
| `layout` | WidgetLayout or null | no |  |
| `layout.width_px` | integer or null | no | Width in canvas units (304 to 960 in the editor). |
| `layout.height_px` | integer or null | no | Height in canvas units (240 to 784 in the editor). |
| `layout.page_break_before` | true or false or null | no |  |
| `layout.row_break_before` | true or false or null | no |  |
| `layout.sections` | list of text or null | no | The order of the parts of a widget: title, description, content, source. |

**Answer** `201` Successful Response

| Field | Type | Required | What it is |
|---|---|---|---|
| `widget` | Widget | yes |  |
| `widget.id` | text | yes |  |
| `widget.type` | text | yes | kpi (key figures), narrative (text), chart, table, map, image or combined (several elements in one widget).; one of `kpi`, `narrative`, `chart`, `table`, `map`, `image`, `combined` |
| `widget.title` | text | yes |  |
| `widget.state` | text | yes | planned (no data yet), generating, failed, draft, finalised or hidden.; one of `planned`, `generating`, `failed`, `draft`, `finalised`, `hidden` |
| `widget.width` | text | yes | full, half or third of the page.; one of `full`, `half`, `third` |
| `widget.row_version` | integer | yes | Send it back with an edit. A stale one answers 409. |
| `widget.schema_version` | integer | yes |  |
| `widget.source_line` | text or null | no | Where the numbers come from and when they were fetched. |
| `widget.verified` | Verified or null | no | n numbers match their claim, of m numbers shown. |
| `widget.verified.n` | integer | yes |  |
| `widget.verified.m` | integer | yes |  |
| `widget.failure` | object or null | no | Why the widget could not be built, and whether another try may help. |
| `widget.plan` | BuiltPlan or WidgetPlan or null | no | The indicator, the economies and the years the widget shows. |
| `widget.plan.indicator` | IndicatorPlan | yes |  |
| `widget.plan.economies` | list of text | yes |  |
| `widget.plan.period` | Period | yes |  |
| `widget.plan.elements` | list of PlannedElement | yes |  |
| `widget.content` | object or null | no | What the widget shows. Its shape depends on the type. |
| `widget.insight` | object or null | no | What stands out, in a sentence or two, and who wrote it. |
| `widget.proposal` | Proposal or null | no | A change the AI model proposed that waits for a yes or a no. |
| `widget.proposal.id` | text | yes |  |
| `widget.proposal.widget_id` | text | yes |  |
| `widget.proposal.instruction` | text | yes |  |
| `widget.proposal.status` | text | yes | one of `pending`, `accepted`, `rejected` |
| `widget.proposal.title` | text or null | yes |  |
| `widget.proposal.content` | object or null | yes |  |
| `widget.proposal.insight` | object or null | yes |  |
| `widget.proposal.verified` | Verified or null | yes |  |
| `widget.proposal.created_at` | text | yes |  |
| `widget.proposal.decided_at` | text or null | yes |  |
| `widget.layout` | object or null | no | width_px, height_px, page_break_before, row_break_before and sections. Layout only: it makes no new version. |
| `widget.section` | SectionOfReport or null | no | Which section of the report this text is, such as the introduction. Its heading is the title. Left out for any other widget. |
| `widget.section.id` | text | yes |  |
| `widget.section.title` | text | yes |  |
| `widget.section.about` | text or null | no |  |
| `widget.section.covers` | text or null | no | What the editor step asked the writer of the section to cover. |
| `widget.section.from` | list of text or null | no | The widgets on show when the section was written. Others on show now: its text is older than the report. null: not written yet. |
| `job_id` | text or null | yes |  |

**Example**

```sh
curl -X POST 'http://localhost:8000/api/v1/widgets' \
  -H 'content-type: application/json' \
  -d '{"page_id": "pg_4ffdcb965bd1", "type": "narrative", "by_hand": true, "title": "Notes"}'
```

Answer `201`:

```json
{
  "widget": {
    "id": "wid_e5b1391b23ac",
    "type": "narrative",
    "title": "Notes",
    "state": "draft",
    "width": "half",
    "row_version": 1,
    "schema_version": 1,
    "source_line": null,
    "verified": {
      "n": 0,
      "m": 0
    },
    "failure": null,
    "plan": null,
    "content": {
      "blocks": []
    },
    "insight": null,
    "proposal": null,
    "…": "1 more"
  },
  "job_id": null
}
```

**Errors**

- `422`: The request is not valid. `errors` names each field.
- `503`: Data360 or the AI model gave no answer.

---

### `PATCH /widgets/{id}`

**Changes the title, the width or the layout of a widget.**

The content stays, so no new version of the widget is made.

**Parameters**

| Name | Type (where) | Required | What it is |
|---|---|---|---|
| `id` | text (path) | yes |  |

**Request body** (`application/json`)

| Field | Type | Required | What it is |
|---|---|---|---|
| `title` | text or null | no |  |
| `width` | text or null | no |  |
| `layout` | WidgetLayout or null | no | Merged into the layout the widget has. A value of null takes it away. |
| `layout.width_px` | integer or null | no | Width in canvas units (304 to 960 in the editor). |
| `layout.height_px` | integer or null | no | Height in canvas units (240 to 784 in the editor). |
| `layout.page_break_before` | true or false or null | no |  |
| `layout.row_break_before` | true or false or null | no |  |
| `layout.sections` | list of text or null | no | The order of the parts of a widget: title, description, content, source. |

**Answer** `200` Successful Response

| Field | Type | Required | What it is |
|---|---|---|---|
| `id` | text | yes |  |
| `type` | text | yes | kpi (key figures), narrative (text), chart, table, map, image or combined (several elements in one widget).; one of `kpi`, `narrative`, `chart`, `table`, `map`, `image`, `combined` |
| `title` | text | yes |  |
| `state` | text | yes | planned (no data yet), generating, failed, draft, finalised or hidden.; one of `planned`, `generating`, `failed`, `draft`, `finalised`, `hidden` |
| `width` | text | yes | full, half or third of the page.; one of `full`, `half`, `third` |
| `row_version` | integer | yes | Send it back with an edit. A stale one answers 409. |
| `schema_version` | integer | yes |  |
| `source_line` | text or null | no | Where the numbers come from and when they were fetched. |
| `verified` | Verified or null | no | n numbers match their claim, of m numbers shown. |
| `verified.n` | integer | yes |  |
| `verified.m` | integer | yes |  |
| `failure` | object or null | no | Why the widget could not be built, and whether another try may help. |
| `plan` | BuiltPlan or WidgetPlan or null | no | The indicator, the economies and the years the widget shows. |
| `plan.indicator` | IndicatorPlan | yes |  |
| `plan.indicator.source` | text | no |  |
| `plan.indicator.database` | text | yes |  |
| `plan.indicator.id` | text | yes |  |
| `plan.indicator.name` | text | yes |  |
| `plan.economies` | list of text | yes |  |
| `plan.period` | Period | yes |  |
| `plan.period.from` | integer | yes |  |
| `plan.period.to` | integer | yes |  |
| `plan.period.from_month` | integer or null | no |  |
| `plan.period.to_month` | integer or null | no |  |
| `plan.elements` | list of PlannedElement | yes |  |
| `plan.elements[].type` | text | yes | one of `kpi`, `narrative`, `chart`, `table`, `map`, `image` |
| `plan.elements[].chart_type` | text or null | no |  |
| `plan.elements[].figures` | text or null | no |  |
| `plan.elements[].topic` | text or null | no |  |
| `plan.elements[].beside` | true or false or null | no |  |
| `plan.elements[].indicator` | IndicatorPlan or null | no |  |
| `content` | object or null | no | What the widget shows. Its shape depends on the type. |
| `insight` | object or null | no | What stands out, in a sentence or two, and who wrote it. |
| `proposal` | Proposal or null | no | A change the AI model proposed that waits for a yes or a no. |
| `proposal.id` | text | yes |  |
| `proposal.widget_id` | text | yes |  |
| `proposal.instruction` | text | yes |  |
| `proposal.status` | text | yes | one of `pending`, `accepted`, `rejected` |
| `proposal.title` | text or null | yes |  |
| `proposal.content` | object or null | yes |  |
| `proposal.insight` | object or null | yes |  |
| `proposal.verified` | Verified or null | yes |  |
| `proposal.verified.n` | integer | yes |  |
| `proposal.verified.m` | integer | yes |  |
| `proposal.created_at` | text | yes |  |
| `proposal.decided_at` | text or null | yes |  |
| `layout` | object or null | no | width_px, height_px, page_break_before, row_break_before and sections. Layout only: it makes no new version. |
| `section` | SectionOfReport or null | no | Which section of the report this text is, such as the introduction. Its heading is the title. Left out for any other widget. |
| `section.id` | text | yes |  |
| `section.title` | text | yes |  |
| `section.about` | text or null | no |  |
| `section.covers` | text or null | no | What the editor step asked the writer of the section to cover. |
| `section.from` | list of text or null | no | The widgets on show when the section was written. Others on show now: its text is older than the report. null: not written yet. |

**Example**

```sh
curl -X PATCH 'http://localhost:8000/api/v1/widgets/<id>' \
  -H 'content-type: application/json' \
  -d '{"layout": {"width_px": 468, "height_px": 240, "page_break_before": false}}'
```

Answer `200`:

```json
{
  "id": "wid_cd98a6d1ca8e",
  "type": "chart",
  "title": "Inflation, consumer prices growth, 2015 to 2020",
  "state": "draft",
  "width": "half",
  "row_version": 1,
  "schema_version": 1,
  "source_line": "Source: World Development Indicators (WDI), World Bank. Retrieved December 24, 2026.",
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
            "claim": "clm_09f095760096",
            "display": "6.58",
            "verified": true
          },
          {
            "x": "2016",
            "y": 6.29725,
            "claim": "clm_8357ae2b3737",
            "display": "6.30",
            "verified": true
          },
          "…"
        ]
      },
      {
        "name": "Uganda",
        "economy": "UGA",
        "points": [
          {
            "x": "2015",
            "y": 5.589686,
            "claim": "clm_a87a35048df9",
            "display": "5.59",
            "verified": true
          },
          {
            "x": "2016",
            "y": 5.706375,
            "claim": "clm_b215a1320825",
            "display": "5.71",
            "verified": true
          },
          "…"
        ]
      }
    ],
    "description": "Line chart of Inflation, consumer prices growth in Kenya, Uganda from 2015 to 2020."
  },
  "insight": null,
  "proposal": null,
  "…": "1 more"
}
```

**Errors**

- `404`: The ID names nothing, or it belongs to another author.
- `422`: The request is not valid. `errors` names each field.
- `409`: The state does not allow it, or the row version is stale.
- `503`: Data360 or the AI model gave no answer.

---

### `POST /widgets/{id}/assist`

**Asks the AI model to change one widget.**

The job ends with a proposal on the widget.

**Parameters**

| Name | Type (where) | Required | What it is |
|---|---|---|---|
| `id` | text (path) | yes |  |

**Request body** (`application/json`)

| Field | Type | Required | What it is |
|---|---|---|---|
| `instruction` | text | yes | min length `1`; max length `1000` |

**Answer** `202` Successful Response

| Field | Type | Required | What it is |
|---|---|---|---|
| `job_id` | text | yes |  |

**Example**

```sh
curl -X POST 'http://localhost:8000/api/v1/widgets/<id>/assist' \
  -H 'content-type: application/json' \
  -d '{"instruction": "Make it a bar chart."}'
```

Answer `503`:

```json
{
  "type": "https://atlas.example/problems/model-unavailable",
  "title": "No AI model is set up",
  "status": 503,
  "code": "model_unavailable",
  "detail": "This request needs the AI model.",
  "correlation_id": "8167fe121ecc"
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
  "correlation_id": "8167fe121ecc"
}
```

---

### `GET /widgets/{id}/draft`

**Read Widget.**

**Parameters**

| Name | Type (where) | Required | What it is |
|---|---|---|---|
| `id` | text (path) | yes |  |

**Answer** `200` Successful Response

| Field | Type | Required | What it is |
|---|---|---|---|
| `id` | text | yes |  |
| `type` | text | yes | kpi (key figures), narrative (text), chart, table, map, image or combined (several elements in one widget).; one of `kpi`, `narrative`, `chart`, `table`, `map`, `image`, `combined` |
| `title` | text | yes |  |
| `state` | text | yes | planned (no data yet), generating, failed, draft, finalised or hidden.; one of `planned`, `generating`, `failed`, `draft`, `finalised`, `hidden` |
| `width` | text | yes | full, half or third of the page.; one of `full`, `half`, `third` |
| `row_version` | integer | yes | Send it back with an edit. A stale one answers 409. |
| `schema_version` | integer | yes |  |
| `source_line` | text or null | no | Where the numbers come from and when they were fetched. |
| `verified` | Verified or null | no | n numbers match their claim, of m numbers shown. |
| `verified.n` | integer | yes |  |
| `verified.m` | integer | yes |  |
| `failure` | object or null | no | Why the widget could not be built, and whether another try may help. |
| `plan` | BuiltPlan or WidgetPlan or null | no | The indicator, the economies and the years the widget shows. |
| `plan.indicator` | IndicatorPlan | yes |  |
| `plan.indicator.source` | text | no |  |
| `plan.indicator.database` | text | yes |  |
| `plan.indicator.id` | text | yes |  |
| `plan.indicator.name` | text | yes |  |
| `plan.economies` | list of text | yes |  |
| `plan.period` | Period | yes |  |
| `plan.period.from` | integer | yes |  |
| `plan.period.to` | integer | yes |  |
| `plan.period.from_month` | integer or null | no |  |
| `plan.period.to_month` | integer or null | no |  |
| `plan.elements` | list of PlannedElement | yes |  |
| `plan.elements[].type` | text | yes | one of `kpi`, `narrative`, `chart`, `table`, `map`, `image` |
| `plan.elements[].chart_type` | text or null | no |  |
| `plan.elements[].figures` | text or null | no |  |
| `plan.elements[].topic` | text or null | no |  |
| `plan.elements[].beside` | true or false or null | no |  |
| `plan.elements[].indicator` | IndicatorPlan or null | no |  |
| `content` | object or null | no | What the widget shows. Its shape depends on the type. |
| `insight` | object or null | no | What stands out, in a sentence or two, and who wrote it. |
| `proposal` | Proposal or null | no | A change the AI model proposed that waits for a yes or a no. |
| `proposal.id` | text | yes |  |
| `proposal.widget_id` | text | yes |  |
| `proposal.instruction` | text | yes |  |
| `proposal.status` | text | yes | one of `pending`, `accepted`, `rejected` |
| `proposal.title` | text or null | yes |  |
| `proposal.content` | object or null | yes |  |
| `proposal.insight` | object or null | yes |  |
| `proposal.verified` | Verified or null | yes |  |
| `proposal.verified.n` | integer | yes |  |
| `proposal.verified.m` | integer | yes |  |
| `proposal.created_at` | text | yes |  |
| `proposal.decided_at` | text or null | yes |  |
| `layout` | object or null | no | width_px, height_px, page_break_before, row_break_before and sections. Layout only: it makes no new version. |
| `section` | SectionOfReport or null | no | Which section of the report this text is, such as the introduction. Its heading is the title. Left out for any other widget. |
| `section.id` | text | yes |  |
| `section.title` | text | yes |  |
| `section.about` | text or null | no |  |
| `section.covers` | text or null | no | What the editor step asked the writer of the section to cover. |
| `section.from` | list of text or null | no | The widgets on show when the section was written. Others on show now: its text is older than the report. null: not written yet. |

**Example**

```sh
curl -X GET 'http://localhost:8000/api/v1/widgets/<id>/draft'
```

Answer `200`:

```json
{
  "id": "wid_623e90c8ac71",
  "type": "narrative",
  "title": "Text",
  "state": "draft",
  "width": "full",
  "row_version": 1,
  "schema_version": 1,
  "source_line": "Source: World Development Indicators (WDI), World Bank. Retrieved December 24, 2026.",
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
            "claim": "clm_c0e5db6aa6c0",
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
            "claim": "clm_f4cafd004dd2",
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
}
```

**Errors**

- `404`: The ID names nothing, or it belongs to another author.
- `422`: The request is not valid. `errors` names each field.
- `503`: Data360 or the AI model gave no answer.

---

### `PATCH /widgets/{id}/draft`

**Save Edit.**

**Parameters**

| Name | Type (where) | Required | What it is |
|---|---|---|---|
| `id` | text (path) | yes |  |

**Request body** (`application/json`)

| Field | Type | Required | What it is |
|---|---|---|---|
| `row_version` | integer | yes | The version of the widget the edit is based on. |
| `title` | text or null | no |  |
| `state` | text or null | no |  |
| `content` | object or null | no | Text: {blocks}. Chart: {chart_type}. Image: {image_id, alt, fit}; image_id must be one of the author's own uploads, or the call answers 404. Checked against the type. |
| `insight` | Insight or null | no |  |
| `insight.children` | list of Number or Text | yes |  |

**Answer** `200` Successful Response

| Field | Type | Required | What it is |
|---|---|---|---|
| `id` | text | yes |  |
| `type` | text | yes | kpi (key figures), narrative (text), chart, table, map, image or combined (several elements in one widget).; one of `kpi`, `narrative`, `chart`, `table`, `map`, `image`, `combined` |
| `title` | text | yes |  |
| `state` | text | yes | planned (no data yet), generating, failed, draft, finalised or hidden.; one of `planned`, `generating`, `failed`, `draft`, `finalised`, `hidden` |
| `width` | text | yes | full, half or third of the page.; one of `full`, `half`, `third` |
| `row_version` | integer | yes | Send it back with an edit. A stale one answers 409. |
| `schema_version` | integer | yes |  |
| `source_line` | text or null | no | Where the numbers come from and when they were fetched. |
| `verified` | Verified or null | no | n numbers match their claim, of m numbers shown. |
| `verified.n` | integer | yes |  |
| `verified.m` | integer | yes |  |
| `failure` | object or null | no | Why the widget could not be built, and whether another try may help. |
| `plan` | BuiltPlan or WidgetPlan or null | no | The indicator, the economies and the years the widget shows. |
| `plan.indicator` | IndicatorPlan | yes |  |
| `plan.indicator.source` | text | no |  |
| `plan.indicator.database` | text | yes |  |
| `plan.indicator.id` | text | yes |  |
| `plan.indicator.name` | text | yes |  |
| `plan.economies` | list of text | yes |  |
| `plan.period` | Period | yes |  |
| `plan.period.from` | integer | yes |  |
| `plan.period.to` | integer | yes |  |
| `plan.period.from_month` | integer or null | no |  |
| `plan.period.to_month` | integer or null | no |  |
| `plan.elements` | list of PlannedElement | yes |  |
| `plan.elements[].type` | text | yes | one of `kpi`, `narrative`, `chart`, `table`, `map`, `image` |
| `plan.elements[].chart_type` | text or null | no |  |
| `plan.elements[].figures` | text or null | no |  |
| `plan.elements[].topic` | text or null | no |  |
| `plan.elements[].beside` | true or false or null | no |  |
| `plan.elements[].indicator` | IndicatorPlan or null | no |  |
| `content` | object or null | no | What the widget shows. Its shape depends on the type. |
| `insight` | object or null | no | What stands out, in a sentence or two, and who wrote it. |
| `proposal` | Proposal or null | no | A change the AI model proposed that waits for a yes or a no. |
| `proposal.id` | text | yes |  |
| `proposal.widget_id` | text | yes |  |
| `proposal.instruction` | text | yes |  |
| `proposal.status` | text | yes | one of `pending`, `accepted`, `rejected` |
| `proposal.title` | text or null | yes |  |
| `proposal.content` | object or null | yes |  |
| `proposal.insight` | object or null | yes |  |
| `proposal.verified` | Verified or null | yes |  |
| `proposal.verified.n` | integer | yes |  |
| `proposal.verified.m` | integer | yes |  |
| `proposal.created_at` | text | yes |  |
| `proposal.decided_at` | text or null | yes |  |
| `layout` | object or null | no | width_px, height_px, page_break_before, row_break_before and sections. Layout only: it makes no new version. |
| `section` | SectionOfReport or null | no | Which section of the report this text is, such as the introduction. Its heading is the title. Left out for any other widget. |
| `section.id` | text | yes |  |
| `section.title` | text | yes |  |
| `section.about` | text or null | no |  |
| `section.covers` | text or null | no | What the editor step asked the writer of the section to cover. |
| `section.from` | list of text or null | no | The widgets on show when the section was written. Others on show now: its text is older than the report. null: not written yet. |

**Example**

```sh
curl -X PATCH 'http://localhost:8000/api/v1/widgets/<id>/draft' \
  -H 'content-type: application/json' \
  -d '{"row_version": 1, "title": "Summary"}'
```

Answer `200`:

```json
{
  "id": "wid_623e90c8ac71",
  "type": "narrative",
  "title": "Summary",
  "state": "draft",
  "width": "full",
  "row_version": 2,
  "schema_version": 1,
  "source_line": "Source: World Development Indicators (WDI), World Bank. Retrieved December 24, 2026.",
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
            "claim": "clm_c0e5db6aa6c0",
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
            "claim": "clm_f4cafd004dd2",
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
}
```

**Errors**

- `404`: The ID names nothing, or it belongs to another author.
- `422`: The request is not valid. `errors` names each field.
- `409`: The state does not allow it, or the row version is stale.
- `503`: Data360 or the AI model gave no answer.

---

### `PUT /widgets/{id}/draft`

**The same as PATCH /widgets/{id}/draft: saves what the author changed in the content of the widget.**

**Parameters**

| Name | Type (where) | Required | What it is |
|---|---|---|---|
| `id` | text (path) | yes |  |

**Request body** (`application/json`)

| Field | Type | Required | What it is |
|---|---|---|---|
| `row_version` | integer | yes | The version of the widget the edit is based on. |
| `title` | text or null | no |  |
| `state` | text or null | no |  |
| `content` | object or null | no | Text: {blocks}. Chart: {chart_type}. Image: {image_id, alt, fit}; image_id must be one of the author's own uploads, or the call answers 404. Checked against the type. |
| `insight` | Insight or null | no |  |
| `insight.children` | list of Number or Text | yes |  |

**Answer** `200` Successful Response

| Field | Type | Required | What it is |
|---|---|---|---|
| `id` | text | yes |  |
| `type` | text | yes | kpi (key figures), narrative (text), chart, table, map, image or combined (several elements in one widget).; one of `kpi`, `narrative`, `chart`, `table`, `map`, `image`, `combined` |
| `title` | text | yes |  |
| `state` | text | yes | planned (no data yet), generating, failed, draft, finalised or hidden.; one of `planned`, `generating`, `failed`, `draft`, `finalised`, `hidden` |
| `width` | text | yes | full, half or third of the page.; one of `full`, `half`, `third` |
| `row_version` | integer | yes | Send it back with an edit. A stale one answers 409. |
| `schema_version` | integer | yes |  |
| `source_line` | text or null | no | Where the numbers come from and when they were fetched. |
| `verified` | Verified or null | no | n numbers match their claim, of m numbers shown. |
| `verified.n` | integer | yes |  |
| `verified.m` | integer | yes |  |
| `failure` | object or null | no | Why the widget could not be built, and whether another try may help. |
| `plan` | BuiltPlan or WidgetPlan or null | no | The indicator, the economies and the years the widget shows. |
| `plan.indicator` | IndicatorPlan | yes |  |
| `plan.indicator.source` | text | no |  |
| `plan.indicator.database` | text | yes |  |
| `plan.indicator.id` | text | yes |  |
| `plan.indicator.name` | text | yes |  |
| `plan.economies` | list of text | yes |  |
| `plan.period` | Period | yes |  |
| `plan.period.from` | integer | yes |  |
| `plan.period.to` | integer | yes |  |
| `plan.period.from_month` | integer or null | no |  |
| `plan.period.to_month` | integer or null | no |  |
| `plan.elements` | list of PlannedElement | yes |  |
| `plan.elements[].type` | text | yes | one of `kpi`, `narrative`, `chart`, `table`, `map`, `image` |
| `plan.elements[].chart_type` | text or null | no |  |
| `plan.elements[].figures` | text or null | no |  |
| `plan.elements[].topic` | text or null | no |  |
| `plan.elements[].beside` | true or false or null | no |  |
| `plan.elements[].indicator` | IndicatorPlan or null | no |  |
| `content` | object or null | no | What the widget shows. Its shape depends on the type. |
| `insight` | object or null | no | What stands out, in a sentence or two, and who wrote it. |
| `proposal` | Proposal or null | no | A change the AI model proposed that waits for a yes or a no. |
| `proposal.id` | text | yes |  |
| `proposal.widget_id` | text | yes |  |
| `proposal.instruction` | text | yes |  |
| `proposal.status` | text | yes | one of `pending`, `accepted`, `rejected` |
| `proposal.title` | text or null | yes |  |
| `proposal.content` | object or null | yes |  |
| `proposal.insight` | object or null | yes |  |
| `proposal.verified` | Verified or null | yes |  |
| `proposal.verified.n` | integer | yes |  |
| `proposal.verified.m` | integer | yes |  |
| `proposal.created_at` | text | yes |  |
| `proposal.decided_at` | text or null | yes |  |
| `layout` | object or null | no | width_px, height_px, page_break_before, row_break_before and sections. Layout only: it makes no new version. |
| `section` | SectionOfReport or null | no | Which section of the report this text is, such as the introduction. Its heading is the title. Left out for any other widget. |
| `section.id` | text | yes |  |
| `section.title` | text | yes |  |
| `section.about` | text or null | no |  |
| `section.covers` | text or null | no | What the editor step asked the writer of the section to cover. |
| `section.from` | list of text or null | no | The widgets on show when the section was written. Others on show now: its text is older than the report. null: not written yet. |

**Example**

```sh
curl -X PUT 'http://localhost:8000/api/v1/widgets/<id>/draft' \
  -H 'content-type: application/json' \
  -d '{"row_version": 2, "title": "Summary of the findings"}'
```

Answer `200`:

```json
{
  "id": "wid_623e90c8ac71",
  "type": "narrative",
  "title": "Summary of the findings",
  "state": "draft",
  "width": "full",
  "row_version": 3,
  "schema_version": 1,
  "source_line": "Source: World Development Indicators (WDI), World Bank. Retrieved December 24, 2026.",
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
            "claim": "clm_c0e5db6aa6c0",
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
            "claim": "clm_f4cafd004dd2",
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
}
```

**Errors**

- `404`: The ID names nothing, or it belongs to another author.
- `422`: The request is not valid. `errors` names each field.
- `409`: The state does not allow it, or the row version is stale.
- `503`: Data360 or the AI model gave no answer.

---

### `PUT /widgets/{id}/elements`

**Adds, moves and takes out the elements of a widget.**

An element that is kept keeps what it shows, a new text is
empty to write in, and a new element with data is filled by a job from the indicator of the widget.

**Parameters**

| Name | Type (where) | Required | What it is |
|---|---|---|---|
| `id` | text (path) | yes |  |

**Request body** (`application/json`)

| Field | Type | Required | What it is |
|---|---|---|---|
| `row_version` | integer | yes |  |
| `elements` | list of ElementSlot | yes |  |
| `elements[].type` | text | yes | one of `kpi`, `narrative`, `chart`, `table`, `map`, `image` |
| `elements[].chart_type` | text or null | no |  |
| `elements[].figures` | text or null | no |  |
| `elements[].topic` | text or null | no |  |
| `elements[].beside` | true or false or null | no |  |
| `elements[].indicator` | IndicatorRef or null | no |  |
| `elements[].indicator.source` | text | no |  |
| `elements[].indicator.database` | text | yes |  |
| `elements[].indicator.id` | text | yes |  |
| `elements[].index` | integer or null | no |  |

**Answer** `200` Successful Response

| Field | Type | Required | What it is |
|---|---|---|---|
| `widget` | Widget | yes |  |
| `widget.id` | text | yes |  |
| `widget.type` | text | yes | kpi (key figures), narrative (text), chart, table, map, image or combined (several elements in one widget).; one of `kpi`, `narrative`, `chart`, `table`, `map`, `image`, `combined` |
| `widget.title` | text | yes |  |
| `widget.state` | text | yes | planned (no data yet), generating, failed, draft, finalised or hidden.; one of `planned`, `generating`, `failed`, `draft`, `finalised`, `hidden` |
| `widget.width` | text | yes | full, half or third of the page.; one of `full`, `half`, `third` |
| `widget.row_version` | integer | yes | Send it back with an edit. A stale one answers 409. |
| `widget.schema_version` | integer | yes |  |
| `widget.source_line` | text or null | no | Where the numbers come from and when they were fetched. |
| `widget.verified` | Verified or null | no | n numbers match their claim, of m numbers shown. |
| `widget.verified.n` | integer | yes |  |
| `widget.verified.m` | integer | yes |  |
| `widget.failure` | object or null | no | Why the widget could not be built, and whether another try may help. |
| `widget.plan` | BuiltPlan or WidgetPlan or null | no | The indicator, the economies and the years the widget shows. |
| `widget.plan.indicator` | IndicatorPlan | yes |  |
| `widget.plan.economies` | list of text | yes |  |
| `widget.plan.period` | Period | yes |  |
| `widget.plan.elements` | list of PlannedElement | yes |  |
| `widget.content` | object or null | no | What the widget shows. Its shape depends on the type. |
| `widget.insight` | object or null | no | What stands out, in a sentence or two, and who wrote it. |
| `widget.proposal` | Proposal or null | no | A change the AI model proposed that waits for a yes or a no. |
| `widget.proposal.id` | text | yes |  |
| `widget.proposal.widget_id` | text | yes |  |
| `widget.proposal.instruction` | text | yes |  |
| `widget.proposal.status` | text | yes | one of `pending`, `accepted`, `rejected` |
| `widget.proposal.title` | text or null | yes |  |
| `widget.proposal.content` | object or null | yes |  |
| `widget.proposal.insight` | object or null | yes |  |
| `widget.proposal.verified` | Verified or null | yes |  |
| `widget.proposal.created_at` | text | yes |  |
| `widget.proposal.decided_at` | text or null | yes |  |
| `widget.layout` | object or null | no | width_px, height_px, page_break_before, row_break_before and sections. Layout only: it makes no new version. |
| `widget.section` | SectionOfReport or null | no | Which section of the report this text is, such as the introduction. Its heading is the title. Left out for any other widget. |
| `widget.section.id` | text | yes |  |
| `widget.section.title` | text | yes |  |
| `widget.section.about` | text or null | no |  |
| `widget.section.covers` | text or null | no | What the editor step asked the writer of the section to cover. |
| `widget.section.from` | list of text or null | no | The widgets on show when the section was written. Others on show now: its text is older than the report. null: not written yet. |
| `job_id` | text or null | no |  |

**Example**

```sh
curl -X PUT 'http://localhost:8000/api/v1/widgets/<id>/elements' \
  -H 'content-type: application/json' \
  -d '{"row_version": 1, "elements": [{"index": 0, "type": "narrative"}, {"type": "narrative", "beside": true}]}'
```

Answer `200`:

```json
{
  "widget": {
    "id": "wid_e5b1391b23ac",
    "type": "combined",
    "title": "Notes",
    "state": "draft",
    "width": "half",
    "row_version": 2,
    "schema_version": 1,
    "source_line": null,
    "verified": {
      "n": 0,
      "m": 0
    },
    "failure": null,
    "plan": null,
    "content": {
      "elements": [
        {
          "type": "narrative",
          "content": {
            "blocks": []
          }
        },
        {
          "type": "narrative",
          "content": {
            "blocks": []
          },
          "beside": true
        }
      ]
    },
    "insight": null,
    "proposal": null,
    "…": "1 more"
  },
  "job_id": null
}
```

**Errors**

- `404`: The ID names nothing, or it belongs to another author.
- `422`: The request is not valid. `errors` names each field.
- `409`: The state does not allow it, or the row version is stale.
- `503`: Data360 or the AI model gave no answer.

---

### `GET /widgets/{id}/proposals`

**Every proposal made for the widget, newest first, whatever became of it.**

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
curl -X GET 'http://localhost:8000/api/v1/widgets/<id>/proposals'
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

### `POST /widgets/{id}/regenerate`

**Builds one widget again from the source, whether it failed or is filled.**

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
curl -X POST 'http://localhost:8000/api/v1/widgets/<id>/regenerate'
```

Answer `202`:

```json
{
  "job_id": "job_b3476811b0ce"
}
```

**Errors**

- `404`: The ID names nothing, or it belongs to another author.
- `422`: The request is not valid. `errors` names each field.
- `409`: The state does not allow it, or the row version is stale.
- `503`: Data360 or the AI model gave no answer.
