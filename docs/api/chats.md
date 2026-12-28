# Chats

A conversation that asks for data. Replies stream. The widgets of a reply go to a report.

[All groups](README.md)

### `GET /chats`

**The chats of the caller, newest first.**

archived=true lists the archived ones.

**Parameters**

| Name | Type (where) | Required | What it is |
|---|---|---|---|
| `archived` | true or false (query) | no |  |
| `cursor` | text or null (query) | no |  |

**Answer** `200` Successful Response

| Field | Type | Required | What it is |
|---|---|---|---|
| `items` | list of ChatOut | yes |  |
| `items[].id` | text | yes |  |
| `items[].title` | text | yes | Empty until the first message, which gives the chat its title. |
| `items[].updated_at` | text | yes |  |
| `items[].archived` | true or false | yes | true when the chat is in the archive. |
| `items[].report_id` | text or null | yes |  |
| `items[].document_id` | text or null | yes |  |
| `next_cursor` | text or null | yes |  |

**Example**

```sh
curl -X GET 'http://localhost:8000/api/v1/chats'
```

Answer `200`:

```json
{
  "items": [
    {
      "id": "cht_a3cd70c65198",
      "title": "Compare inflation in Kenya and Uganda",
      "updated_at": "2026-12-25T02:20:44Z",
      "archived": false,
      "report_id": null,
      "document_id": null
    }
  ],
  "next_cursor": null
}
```

**Errors**

- `422`: The request is not valid. `errors` names each field.
- `503`: Data360 or the AI model gave no answer.

---

### `POST /chats`

**A new chat.**

It has no title until the first message, which gives it one.

introduce: true starts it with the request of its report and what was made from it, ready for changes.

**Request body** (`application/json`)

| Field | Type | Required | What it is |
|---|---|---|---|
| `report_id` | text or null | no |  |
| `document_id` | text or null | no |  |
| `introduce` | true or false | no |  |

**Answer** `201` Successful Response

| Field | Type | Required | What it is |
|---|---|---|---|
| `id` | text | yes |  |
| `title` | text | yes | Empty until the first message, which gives the chat its title. |
| `updated_at` | text | yes |  |
| `archived` | true or false | yes | true when the chat is in the archive. |
| `report_id` | text or null | yes |  |
| `document_id` | text or null | yes |  |

**Example**

```sh
curl -X POST 'http://localhost:8000/api/v1/chats'
```

Answer `201`:

```json
{
  "id": "cht_a3cd70c65198",
  "title": "",
  "updated_at": "2026-12-25T02:20:43Z",
  "archived": false,
  "report_id": null,
  "document_id": null
}
```

**Errors**

- `422`: The request is not valid. `errors` names each field.
- `503`: Data360 or the AI model gave no answer.

---

### `DELETE /chats/{id}`

**Takes the chat off the list.**

It is kept, so that POST /chats/{id}/restore can bring it back (Undo).

**Parameters**

| Name | Type (where) | Required | What it is |
|---|---|---|---|
| `id` | text (path) | yes |  |

**Answer** `204` Successful Response

**Example**

```sh
curl -X DELETE 'http://localhost:8000/api/v1/chats/<id>'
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

### `PATCH /chats/{id}`

**Renames, archives or restores a chat, or gives it a document.**

**Parameters**

| Name | Type (where) | Required | What it is |
|---|---|---|---|
| `id` | text (path) | yes |  |

**Request body** (`application/json`)

| Field | Type | Required | What it is |
|---|---|---|---|
| `title` | text or null | no |  |
| `archived` | true or false or null | no |  |
| `document_id` | text or null | no |  |

**Answer** `200` Successful Response

| Field | Type | Required | What it is |
|---|---|---|---|
| `id` | text | yes |  |
| `title` | text | yes | Empty until the first message, which gives the chat its title. |
| `updated_at` | text | yes |  |
| `archived` | true or false | yes | true when the chat is in the archive. |
| `report_id` | text or null | yes |  |
| `document_id` | text or null | yes |  |

**Example**

```sh
curl -X PATCH 'http://localhost:8000/api/v1/chats/<id>' \
  -H 'content-type: application/json' \
  -d '{"title": "Inflation in East Africa"}'
```

Answer `200`:

```json
{
  "id": "cht_a3cd70c65198",
  "title": "Inflation in East Africa",
  "updated_at": "2026-12-25T02:20:44Z",
  "archived": false,
  "report_id": "rep_e62c28582942",
  "document_id": null
}
```

**Errors**

- `404`: The ID names nothing, or it belongs to another author.
- `422`: The request is not valid. `errors` names each field.
- `409`: The state does not allow it, or the row version is stale.
- `503`: Data360 or the AI model gave no answer.

---

### `GET /chats/{id}/export`

**The chat as a file: md (text/markdown) or txt (text/plain).**

**Parameters**

| Name | Type (where) | Required | What it is |
|---|---|---|---|
| `id` | text (path) | yes |  |
| `format` | text (query) | no |  |

**Answer** `200` Successful Response

**Example**

```sh
curl -X GET 'http://localhost:8000/api/v1/chats/<id>/export?format=md'
```

Answer `200`:

```json
{
  "_file": "text/markdown",
  "bytes": 618
}
```

**Errors**

- `404`: The ID names nothing, or it belongs to another author.
- `422`: The request is not valid. `errors` names each field.
- `503`: Data360 or the AI model gave no answer.

---

### `DELETE /chats/{id}/messages`

**Clears the chat and keeps it in the list.**

The messages cannot be brought back.

**Parameters**

| Name | Type (where) | Required | What it is |
|---|---|---|---|
| `id` | text (path) | yes |  |

**Answer** `204` Successful Response

**Example**

```sh
curl -X DELETE 'http://localhost:8000/api/v1/chats/<id>/messages'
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

### `GET /chats/{id}/messages`

**List Messages.**

**Parameters**

| Name | Type (where) | Required | What it is |
|---|---|---|---|
| `id` | text (path) | yes |  |

**Answer** `200` Successful Response

A list of:

| Field | Type | Required | What it is |
|---|---|---|---|
| `id` | text | yes |  |
| `role` | text | yes | one of `user`, `assistant` |
| `at` | text | yes |  |
| `text` | text | yes |  |
| `status` | text or null | no | streaming while the reply is made, then done, stopped or failed. |
| `agent` | text or null | no |  |
| `model` | text or null | no |  |
| `model_note` | text or null | no |  |
| `quotes` | list of Quote | no | Sentences of the document, word for word. |
| `quotes[].document_id` | text | yes |  |
| `quotes[].source` | text | yes |  |
| `quotes[].text` | text | yes |  |
| `quotes[].page` | integer or null | no |  |
| `quotes[].verdict` | text or null | no | verified: the text is word for word in the document. |
| `question` | object or null | no | The question of the parser while the request is incomplete: topic, suggestions, unclear. |
| `request` | object or null | no | The request the reply was made for: economies, indicators and period. |
| `widgets` | list of object | no | Widgets in the shape of the canvas, so that one moves to a report unchanged. |
| `added` | Added | no | Which reports each widget went to, so that "Added to ..." survives a reload. |
| `steps` | list of Step | no |  |
| `steps[].id` | integer | yes |  |
| `steps[].type` | text | yes | one of `understand`, `source`, `plan`, `build`, `write`, `check` |
| `steps[].status` | text | yes | one of `running`, `done`, `failed` |
| `steps[].tool` | text or null | no |  |
| `steps[].subject` | text or null | no |  |
| `steps[].by` | text or null | no |  |
| `steps[].source` | text or null | no |  |
| `steps[].count` | integer or null | no |  |
| `steps[].at` | text | yes |  |
| `steps[].ms` | integer or null | no |  |
| `changes` | list of object | no |  |
| `closing` | text or null | no | The last paragraph of text, when it closes a reply with data. null when the reply has none. |
| `suggestions` | list of text | no |  |
| `error` | object or null | no |  |

**Example**

```sh
curl -X GET 'http://localhost:8000/api/v1/chats/<id>/messages'
```

Answer `200`:

```json
[
  {
    "id": "msg_d63431bd8c7d",
    "role": "user",
    "at": "2026-12-25T02:20:43Z",
    "text": "Compare inflation in Kenya and Uganda",
    "status": null,
    "agent": null,
    "model": null,
    "model_note": null,
    "quotes": [],
    "question": null,
    "request": null,
    "widgets": [],
    "added": {},
    "steps": [],
    "…": "4 more"
  },
  {
    "id": "msg_d7e41e63903f",
    "role": "assistant",
    "at": "2026-12-25T02:20:43Z",
    "text": "Which years should the data cover?",
    "status": "done",
    "agent": "data-assistant",
    "model": "rules",
    "model_note": "not_set_up",
    "quotes": [],
    "question": {
      "topic": "period",
      "suggestions": [
        "2016 to 2025",
        "Last 10 years",
        "…"
      ],
      "unclear": false
    },
    "request": {
      "economies": [
        {
          "code": "KEN",
          "name": "Kenya"
        },
        {
          "code": "UGA",
          "name": "Uganda"
        }
      ],
      "indicators": [
        {
          "database_id": "WB_WDI",
          "id": "WB_WDI_FP_CPI_TOTL_ZG",
          "name": "Inflation, consumer prices (annual % growth)"
        }
      ],
      "period": null
    },
    "widgets": [],
    "added": {},
    "steps": [
      {
        "id": 1,
        "type": "source",
        "status": "done",
        "tool": "data360_find_codelist_value",
        "subject": "Kenya",
        "by": null,
        "source": "kept",
        "count": 6,
        "at": "2026-12-25T02:20:43Z",
        "ms": 0
      },
      {
        "id": 2,
        "type": "source",
        "status": "done",
        "tool": "data360_find_codelist_value",
        "subject": "Uganda",
        "by": null,
        "source": "kept",
        "count": 4,
        "at": "2026-12-25T02:20:44Z",
        "ms": 0
      },
      "…"
    ],
    "…": "4 more"
  },
  "…"
]
```

**Errors**

- `404`: The ID names nothing, or it belongs to another author.
- `422`: The request is not valid. `errors` names each field.
- `503`: Data360 or the AI model gave no answer.

---

### `POST /chats/{id}/messages`

**Sends a message.**

The reply is made at once and read from GET /chats/{id}/messages/{message_id}/events as it grows.

**Parameters**

| Name | Type (where) | Required | What it is |
|---|---|---|---|
| `id` | text (path) | yes |  |

**Request body** (`application/json`)

| Field | Type | Required | What it is |
|---|---|---|---|
| `text` | text | yes | min length `1`; max length `4000` |
| `document_id` | text or null | no | A document to search for quotes. Left out, the chat keeps the one it has. |

**Answer** `202` Successful Response

| Field | Type | Required | What it is |
|---|---|---|---|
| `message_id` | text | yes |  |

**Example**

```sh
curl -X POST 'http://localhost:8000/api/v1/chats/<id>/messages' \
  -H 'content-type: application/json' \
  -d '{"text": "Compare inflation in Kenya and Uganda"}'
```

Answer `202`:

```json
{
  "message_id": "msg_d7e41e63903f"
}
```

**Errors**

- `404`: The ID names nothing, or it belongs to another author.
- `422`: The request is not valid. `errors` names each field.
- `409`: The state does not allow it, or the row version is stale.
- `503`: Data360 or the AI model gave no answer.

---

### `GET /chats/{id}/messages/{message_id}/events`

**The reply as server-sent events: steps (all so far, each time one starts or ends), token, question, quotes, widgets, done (the whole message) or error.**

**Parameters**

| Name | Type (where) | Required | What it is |
|---|---|---|---|
| `id` | text (path) | yes |  |
| `message_id` | text (path) | yes |  |

**Answer** `200` Successful Response

**Example**

```sh
curl -X GET 'http://localhost:8000/api/v1/chats/<id>/messages/<message_id>/events'
```

Answer `200`:

```json
{
  "_event_stream": "event: steps\ndata: [{\"id\": 1, \"type\": \"source\", \"status\": \"done\", \"at\": \"2026-12-25T02:20:43Z\", \"tool\": \"data360_find_codelist_value\", \"subject\": \"Kenya\", \"by\": null, \"source\": \"kept\", \"count\": 6, \"ms\": 0}, {\"id\": 2, \"type\": \"source\", \"status\": \"done\", \"at\": \"2026-12-25T02:20:44Z\", \"tool\": \"data360_find_codelist_value\", \"subject\": \"Uganda\", \"by\": null, \"source\": \"kept\", \"count\": 4, \"ms\": 0}]\n\nevent: token\ndata: {\"text\": \"Which years should \"}\n\nevent: token\ndata: {\"text\": \"the data cover?\"}\n\nevent: question\ndata: {\"topic\": \"period\", \"suggestions\": [\"2016 to 2025\", \"Last 10 years\", \"Latest year\"], \"unclear\": false}\n\nevent: done\ndata: {\"id\": \"msg_d7e41e63903f\", \"role\": \"assistant\", \"at\": \"2026-"
}
```

**Errors**

- `404`: The ID names nothing, or it belongs to another author.
- `422`: The request is not valid. `errors` names each field.
- `503`: Data360 or the AI model gave no answer.

---

### `POST /chats/{id}/messages/{message_id}/stop`

**Ends a reply that is still being made.**

The message is kept as it is, with status stopped.

**Parameters**

| Name | Type (where) | Required | What it is |
|---|---|---|---|
| `id` | text (path) | yes |  |
| `message_id` | text (path) | yes |  |

**Answer** `200` Successful Response

| Field | Type | Required | What it is |
|---|---|---|---|
| `id` | text | yes |  |
| `role` | text | yes | one of `user`, `assistant` |
| `at` | text | yes |  |
| `text` | text | yes |  |
| `status` | text or null | no | streaming while the reply is made, then done, stopped or failed. |
| `agent` | text or null | no |  |
| `model` | text or null | no |  |
| `model_note` | text or null | no |  |
| `quotes` | list of Quote | no | Sentences of the document, word for word. |
| `quotes[].document_id` | text | yes |  |
| `quotes[].source` | text | yes |  |
| `quotes[].text` | text | yes |  |
| `quotes[].page` | integer or null | no |  |
| `quotes[].verdict` | text or null | no | verified: the text is word for word in the document. |
| `question` | object or null | no | The question of the parser while the request is incomplete: topic, suggestions, unclear. |
| `request` | object or null | no | The request the reply was made for: economies, indicators and period. |
| `widgets` | list of object | no | Widgets in the shape of the canvas, so that one moves to a report unchanged. |
| `added` | Added | no | Which reports each widget went to, so that "Added to ..." survives a reload. |
| `steps` | list of Step | no |  |
| `steps[].id` | integer | yes |  |
| `steps[].type` | text | yes | one of `understand`, `source`, `plan`, `build`, `write`, `check` |
| `steps[].status` | text | yes | one of `running`, `done`, `failed` |
| `steps[].tool` | text or null | no |  |
| `steps[].subject` | text or null | no |  |
| `steps[].by` | text or null | no |  |
| `steps[].source` | text or null | no |  |
| `steps[].count` | integer or null | no |  |
| `steps[].at` | text | yes |  |
| `steps[].ms` | integer or null | no |  |
| `changes` | list of object | no |  |
| `closing` | text or null | no | The last paragraph of text, when it closes a reply with data. null when the reply has none. |
| `suggestions` | list of text | no |  |
| `error` | object or null | no |  |

**Example**

```sh
curl -X POST 'http://localhost:8000/api/v1/chats/<id>/messages/<message_id>/stop'
```

Answer `200`:

```json
{
  "id": "msg_9dfcf7796ae9",
  "role": "assistant",
  "at": "2026-12-25T02:20:44Z",
  "text": "",
  "status": "stopped",
  "agent": null,
  "model": null,
  "model_note": null,
  "quotes": [],
  "question": null,
  "request": null,
  "widgets": [],
  "added": {},
  "steps": [
    {
      "id": 1,
      "type": "understand",
      "status": "done",
      "tool": null,
      "subject": null,
      "by": "rules",
      "source": null,
      "count": null,
      "at": "2026-12-25T02:20:44Z",
      "ms": 1
    },
    {
      "id": 2,
      "type": "source",
      "status": "done",
      "tool": "data360_find_codelist_value",
      "subject": "Kenya",
      "by": null,
      "source": "kept",
      "count": 6,
      "at": "2026-12-25T02:20:44Z",
      "ms": 0
    },
    "…"
  ],
  "…": "4 more"
}
```

**Errors**

- `404`: The ID names nothing, or it belongs to another author.
- `422`: The request is not valid. `errors` names each field.
- `409`: The state does not allow it, or the row version is stale.
- `503`: Data360 or the AI model gave no answer.

---

### `POST /chats/{id}/restore`

**Restore Chat.**

**Parameters**

| Name | Type (where) | Required | What it is |
|---|---|---|---|
| `id` | text (path) | yes |  |

**Answer** `200` Successful Response

| Field | Type | Required | What it is |
|---|---|---|---|
| `id` | text | yes |  |
| `title` | text | yes | Empty until the first message, which gives the chat its title. |
| `updated_at` | text | yes |  |
| `archived` | true or false | yes | true when the chat is in the archive. |
| `report_id` | text or null | yes |  |
| `document_id` | text or null | yes |  |

**Example**

```sh
curl -X POST 'http://localhost:8000/api/v1/chats/<id>/restore'
```

Answer `200`:

```json
{
  "id": "cht_a3cd70c65198",
  "title": "Inflation in East Africa",
  "updated_at": "2026-12-25T02:20:44Z",
  "archived": false,
  "report_id": "rep_e62c28582942",
  "document_id": null
}
```

**Errors**

- `404`: The ID names nothing, or it belongs to another author.
- `422`: The request is not valid. `errors` names each field.
- `409`: The state does not allow it, or the row version is stale.
- `503`: Data360 or the AI model gave no answer.

---

### `POST /reports/{id}/widgets/from-chat`

**Adds widgets of a chat reply to a report (the Add to report button).**

id is new to make a report from the chat's request.

Nothing is fetched again: the claims of the numbers go with the widgets.

**Parameters**

| Name | Type (where) | Required | What it is |
|---|---|---|---|
| `id` | text (path) | yes |  |

**Request body** (`application/json`)

| Field | Type | Required | What it is |
|---|---|---|---|
| `chat_id` | text | yes |  |
| `message_id` | text | yes |  |
| `widget_ids` | list of text | yes | The widgets of the message to add. Their claims go with them and nothing is fetched again. |
| `page_id` | text or null | no |  |
| `organize` | true or false | no |  |

**Answer** `201` Successful Response

| Field | Type | Required | What it is |
|---|---|---|---|
| `report_id` | text | yes |  |
| `job_id` | text or null | no |  |
| `widgets` | list of object | yes |  |

**Example**

```sh
curl -X POST 'http://localhost:8000/api/v1/reports/<id>/widgets/from-chat' \
  -H 'content-type: application/json' \
  -d '{"chat_id": "cht_a3cd70c65198", "message_id": "msg_4aa8c8401056", "widget_ids": ["cw_6fb60f334e51", "cw_46b603579d8e", "…"]}'
```

Answer `201`:

```json
{
  "report_id": "rep_e62c28582942",
  "job_id": null,
  "widgets": [
    {
      "id": "wid_93f4ff59c75a",
      "type": "chart",
      "title": "Inflation, consumer prices growth: bar chart",
      "state": "draft",
      "width": "full",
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
        "chart_type": "bar",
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
                "claim": "clm_b47c86b8b9e0",
                "display": "6.58",
                "verified": true
              },
              {
                "x": "2016",
                "y": 6.29725,
                "claim": "clm_ee96c3ad0890",
                "display": "6.30",
                "verified": true
              },
              "…"
            ],
            "id": "ser_79a19a9e78d8"
          },
          {
            "name": "Uganda",
            "economy": "UGA",
            "points": [
              {
                "x": "2015",
                "y": 5.589686,
                "claim": "clm_efa62a5baec8",
                "display": "5.59",
                "verified": true
              },
              {
                "x": "2016",
                "y": 5.706375,
                "claim": "clm_36431b77106d",
                "display": "5.71",
                "verified": true
              },
              "…"
            ],
            "id": "ser_1f0f45dfd48a"
          }
        ],
        "description": "Line chart of Inflation, consumer prices growth in Kenya, Uganda from 2015 to 2020."
      },
      "insight": null,
      "proposal": null,
      "…": "1 more"
    },
    {
      "id": "wid_fd64050deb78",
      "type": "kpi",
      "title": "Inflation, consumer prices growth: key figures",
      "state": "draft",
      "width": "half",
      "row_version": 1,
      "schema_version": 1,
      "source_line": "Source: World Development Indicators (WDI), World Bank. Retrieved December 25, 2026.",
      "verified": {
        "n": 2,
        "m": 2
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
        "items": [
          {
            "label": "Kenya, 2020",
            "value": {
              "claim": "clm_816c95eab2e0",
              "display": "5.41",
              "verified": true
            },
            "unit": "%",
            "period": "2020"
          },
          {
            "label": "Uganda, 2020",
            "value": {
              "claim": "clm_ce055cdc2499",
              "display": "3.31",
              "verified": true
            },
            "unit": "%",
            "period": "2020"
          }
        ]
      },
      "insight": null,
      "proposal": null,
      "…": "1 more"
    },
    "…"
  ]
}
```

**Errors**

- `404`: The ID names nothing, or it belongs to another author.
- `422`: The request is not valid. `errors` names each field.
- `409`: The state does not allow it, or the row version is stale.
- `503`: Data360 or the AI model gave no answer.
