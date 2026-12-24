# Account and configuration

Who is signed in, and the lists that fill the forms.

[All groups](README.md)

### `GET /admin/ai-work`

**Read Switch.**

**Answer** `200` Successful Response

| Field | Type | Required | What it is |
|---|---|---|---|
| `stopped` | true or false | yes |  |
| `reason` | text or null | yes |  |
| `changed_by` | text or null | yes |  |
| `changed_at` | text or null | yes |  |

**Example**

```sh
curl -X GET 'http://localhost:8000/api/v1/admin/ai-work'
```

Answer `200`:

```json
{
  "stopped": false,
  "reason": null,
  "changed_by": null,
  "changed_at": null
}
```

**Errors**

- `503`: Data360 or the AI model gave no answer.

---

### `PUT /admin/ai-work`

**Stops new AI work, or lets it start again.**

Every change is kept with who made it and why.

**Request body** (`application/json`)

| Field | Type | Required | What it is |
|---|---|---|---|
| `stopped` | true or false | yes |  |
| `reason` | text or null | no |  |

**Answer** `200` Successful Response

| Field | Type | Required | What it is |
|---|---|---|---|
| `stopped` | true or false | yes |  |
| `reason` | text or null | yes |  |
| `changed_by` | text or null | yes |  |
| `changed_at` | text or null | yes |  |

**Example**

```sh
curl -X PUT 'http://localhost:8000/api/v1/admin/ai-work' \
  -H 'content-type: application/json' \
  -d '{"stopped": false, "reason": "Checked by the tour"}'
```

Answer `200`:

```json
{
  "stopped": false,
  "reason": "Checked by the tour",
  "changed_by": "usr_dev",
  "changed_at": "2026-12-24T06:32:06Z"
}
```

**Errors**

- `422`: The request is not valid. `errors` names each field.
- `503`: Data360 or the AI model gave no answer.

---

### `GET /config/page-templates`

**The page templates of the guided form: the widgets each one starts with, and the layouts it allows.**

**Answer** `200` Successful Response

A list of:

| Field | Type | Required | What it is |
|---|---|---|---|
| `id` | text | yes |  |
| `label` | text | yes |  |
| `layouts` | list of text | yes |  |
| `widgets` | list of WidgetRecipe | yes |  |
| `widgets[].type` | text | yes | one of `kpi`, `narrative`, `chart`, `table`, `map`, `image` |
| `widgets[].width` | text | yes | one of `full`, `half`, `third` |

**Example**

```sh
curl -X GET 'http://localhost:8000/api/v1/config/page-templates'
```

Answer `200`:

```json
[
  {
    "id": "header-charts",
    "label": "Header and charts",
    "layouts": [
      "one-column",
      "two-columns"
    ],
    "widgets": [
      {
        "type": "narrative",
        "width": "full"
      },
      {
        "type": "chart",
        "width": "half"
      },
      "…"
    ]
  },
  {
    "id": "key-figures",
    "label": "Key figures",
    "layouts": [
      "three-columns"
    ],
    "widgets": [
      {
        "type": "kpi",
        "width": "third"
      },
      {
        "type": "kpi",
        "width": "third"
      },
      "…"
    ]
  },
  "…"
]
```

**Errors**

- `503`: Data360 or the AI model gave no answer.

---

### `GET /config/personas`

**Personas.**

**Answer** `200` Successful Response

A list of:

| Field | Type | Required | What it is |
|---|---|---|---|
| `id` | text | yes |  |
| `version` | integer | yes |  |
| `name` | text | yes |  |
| `audience` | text | yes |  |
| `tone` | text | yes |  |
| `length` | text | yes |  |
| `outline` | list of text | yes |  |

**Example**

```sh
curl -X GET 'http://localhost:8000/api/v1/config/personas'
```

Answer `200`:

```json
[
  {
    "id": "researcher",
    "version": 1,
    "name": "Researcher",
    "audience": "Research peers",
    "tone": "Neutral and precise",
    "length": "Long",
    "outline": [
      "Overview",
      "Data and methodology",
      "…"
    ]
  },
  {
    "id": "economist",
    "version": 1,
    "name": "Economist",
    "audience": "Economists and analysts",
    "tone": "Analytical",
    "length": "Medium to long",
    "outline": [
      "Summary",
      "Key indicators",
      "…"
    ]
  },
  "…"
]
```

**Errors**

- `503`: Data360 or the AI model gave no answer.

---

### `GET /config/report-sections`

**The sections a report can have around its widgets, in their usual order.**

The author can add others of their own.

**Answer** `200` Successful Response

A list of:

| Field | Type | Required | What it is |
|---|---|---|---|
| `id` | text | yes |  |
| `title` | text | yes |  |
| `about` | text | yes |  |
| `place` | text | yes | one of `front`, `back` |
| `suggested` | true or false | yes |  |

**Example**

```sh
curl -X GET 'http://localhost:8000/api/v1/config/report-sections'
```

Answer `200`:

```json
[
  {
    "id": "contents",
    "title": "Table of contents",
    "about": "The parts of the report and the page each starts on.",
    "place": "front",
    "suggested": false
  },
  {
    "id": "introduction",
    "title": "Introduction",
    "about": "What the report is about, what it covers and how it is set out.",
    "place": "front",
    "suggested": true
  },
  "…"
]
```

**Errors**

- `503`: Data360 or the AI model gave no answer.

---

### `GET /config/report-types`

**Report Types.**

**Answer** `200` Successful Response

A list of:

| Field | Type | Required | What it is |
|---|---|---|---|
| `id` | text | yes |  |
| `name` | text | yes |  |
| `enabled` | true or false | yes |  |
| `min_economies` | integer | no | min `1.0` |
| `pages` | list of PageRecipe | yes |  |
| `pages[].title` | text | yes | min length `1`; max length `200` |
| `pages[].columns` | integer | yes | min `1.0`; max `3.0` |
| `pages[].widgets` | list of WidgetRecipe | yes |  |
| `pages[].widgets[].type` | text | yes | one of `kpi`, `narrative`, `chart`, `table`, `map`, `image` |
| `pages[].widgets[].width` | text | yes | one of `full`, `half`, `third` |

**Example**

```sh
curl -X GET 'http://localhost:8000/api/v1/config/report-types'
```

Answer `200`:

```json
[
  {
    "id": "country_profile",
    "name": "Country profile",
    "enabled": true,
    "min_economies": 1,
    "pages": [
      {
        "title": "Overview",
        "columns": 2,
        "widgets": [
          {
            "type": "kpi",
            "width": "third"
          },
          {
            "type": "narrative",
            "width": "full"
          },
          "…"
        ]
      }
    ]
  },
  {
    "id": "comparative_analysis",
    "name": "Comparative analysis",
    "enabled": true,
    "min_economies": 2,
    "pages": [
      {
        "title": "Comparison",
        "columns": 2,
        "widgets": [
          {
            "type": "chart",
            "width": "full"
          },
          {
            "type": "narrative",
            "width": "full"
          },
          "…"
        ]
      }
    ]
  },
  "…"
]
```

**Errors**

- `503`: Data360 or the AI model gave no answer.

---

### `GET /config/sources`

**The sources a report can draw on, and whether each may leave the organisation.**

**Answer** `200` Successful Response

A list of:

| Field | Type | Required | What it is |
|---|---|---|---|
| `id` | text | yes |  |
| `label` | text | yes |  |
| `access` | text | yes | public: the content may leave the organisation. internal: it may not. |
| `databases` | list of text | yes | The databases a search may return when the chip is chosen. Empty: no limit. |

**Example**

```sh
curl -X GET 'http://localhost:8000/api/v1/config/sources'
```

Answer `200`:

```json
[
  {
    "id": "data360",
    "label": "Data360",
    "access": "public",
    "databases": []
  },
  {
    "id": "wdi",
    "label": "World Development Indicators",
    "access": "public",
    "databases": [
      "WB_WDI"
    ]
  },
  "…"
]
```

**Errors**

- `503`: Data360 or the AI model gave no answer.

---

### `GET /me`

**Me.**

**Answer** `200` Successful Response

| Field | Type | Required | What it is |
|---|---|---|---|
| `id` | text | yes |  |
| `name` | text | yes |  |
| `email` | text | yes |  |
| `roles` | list of text | yes |  |

**Example**

```sh
curl -X GET 'http://localhost:8000/api/v1/me'
```

Answer `200`:

```json
{
  "id": "usr_dev",
  "name": "Dev Author",
  "email": "dev.author@example.org",
  "roles": [
    "author",
    "product_owner"
  ]
}
```

**Errors**

- `503`: Data360 or the AI model gave no answer.

---

### `GET /sources`

**List Sources.**

**Answer** `200` Successful Response

A list of:

| Field | Type | Required | What it is |
|---|---|---|---|
| `id` | text | yes |  |
| `name` | text | yes |  |

**Example**

```sh
curl -X GET 'http://localhost:8000/api/v1/sources'
```

Answer `200`:

```json
[
  {
    "id": "data360",
    "name": "Data360"
  }
]
```

**Errors**

- `503`: Data360 or the AI model gave no answer.

---

### `GET /usage/me`

**What the caller used today, the cap, and whether AI work is stopped.**

**Answer** `200` Successful Response

| Field | Type | Required | What it is |
|---|---|---|---|
| `calls` | integer | yes |  |
| `tokens` | integer | yes |  |
| `day` | text | yes |  |
| `cap` | integer | yes |  |
| `ai_work_stopped` | true or false | yes |  |

**Example**

```sh
curl -X GET 'http://localhost:8000/api/v1/usage/me'
```

Answer `200`:

```json
{
  "calls": 0,
  "tokens": 0,
  "day": "2026-12-24",
  "cap": 200000,
  "ai_work_stopped": false
}
```

**Errors**

- `503`: Data360 or the AI model gave no answer.
