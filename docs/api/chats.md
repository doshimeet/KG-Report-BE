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
      "id": "cht_4ebbc98c03f2",
      "title": "Compare inflation in Kenya and Uganda",
      "updated_at": "2026-12-14T02:08:43Z",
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

**Request body** (`application/json`)

| Field | Type | Required | What it is |
|---|---|---|---|
| `report_id` | text or null | no |  |
| `document_id` | text or null | no |  |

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
  "id": "cht_4ebbc98c03f2",
  "title": "",
  "updated_at": "2026-12-14T02:08:43Z",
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
  "id": "cht_4ebbc98c03f2",
  "title": "Inflation in East Africa",
  "updated_at": "2026-12-14T02:08:43Z",
  "archived": false,
  "report_id": null,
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
  "bytes": 289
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
| `error` | object or null | no |  |

**Example**

```sh
curl -X GET 'http://localhost:8000/api/v1/chats/<id>/messages'
```

Answer `200`:

```json
[
  {
    "id": "msg_4dbd2a673be8",
    "role": "user",
    "at": "2026-12-14T02:08:43Z",
    "text": "Compare inflation in Kenya and Uganda",
    "status": null,
    "agent": null,
    "model": null,
    "quotes": [],
    "question": null,
    "request": null,
    "widgets": [],
    "added": {},
    "error": null
  },
  {
    "id": "msg_1089ad0c939e",
    "role": "assistant",
    "at": "2026-12-14T02:08:43Z",
    "text": "Which years should the data cover?",
    "status": "done",
    "agent": "data-assistant",
    "model": "rules",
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
    "error": null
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
  "message_id": "msg_1089ad0c939e"
}
```

**Errors**

- `404`: The ID names nothing, or it belongs to another author.
- `422`: The request is not valid. `errors` names each field.
- `409`: The state does not allow it, or the row version is stale.
- `503`: Data360 or the AI model gave no answer.

---

### `GET /chats/{id}/messages/{message_id}/events`

**The reply as server-sent events: token, question, quotes, widgets, done (the whole message) or error.**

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
  "_event_stream": "event: token\ndata: {\"text\": \"Which years should \"}\n\nevent: token\ndata: {\"text\": \"the data cover?\"}\n\nevent: question\ndata: {\"topic\": \"period\", \"suggestions\": [\"2016 to 2025\", \"Last 10 years\", \"Latest year\"], \"unclear\": false}\n\nevent: done\ndata: {\"id\": \"msg_1089ad0c939e\", \"role\": \"assistant\", \"at\": \"2026-12-14T02:08:43Z\", \"text\": \"Which years should the data cover?\", \"status\": \"done\", \"agent\": \"data-assistant\", \"model\": \"rules\", \"quotes\": [], \"question\": {\"topic\": \"period\", \"suggestions\": [\"2016 to 2025\", \"Last 10 years\", \"Latest year\"], \"unclear\": false}, \"request\": {\"economies\": [{\"code\": \"KEN\", \"name\": \"Kenya\"}, {\"code\": \"UGA\", \"name\": \"Uganda\"}], \"indicators\": [{\"database_id\": \"WB_WDI\", \"i"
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
| `error` | object or null | no |  |

**Example**

```sh
curl -X POST 'http://localhost:8000/api/v1/chats/<id>/messages/<message_id>/stop'
```

Answer `200`:

```json
{
  "id": "msg_cae48be26156",
  "role": "assistant",
  "at": "2026-12-14T02:08:43Z",
  "text": "Here is the data you asked for: Inflation, consumer prices (annual % growth) in Kenya and Uganda, 2015 to 2020, shown in 3 widgets.",
  "status": "done",
  "agent": "data-assistant",
  "model": "rules",
  "quotes": [],
  "question": null,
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
    "period": {
      "from": 2015,
      "to": 2020
    }
  },
  "widgets": [
    {
      "id": "cw_1e4af7950fe5",
      "type": "chart",
      "title": "Inflation, consumer prices: bar chart",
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
                "claim": "clm_56234e4f8808",
                "display": "6.58",
                "verified": false
              },
              {
                "x": "2016",
                "y": 6.29725,
                "claim": "clm_8d936bda6b5e",
                "display": "6.30",
                "verified": false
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
                "claim": "clm_ce20e1e9b3ee",
                "display": "5.59",
                "verified": false
              },
              {
                "x": "2016",
                "y": 5.706375,
                "claim": "clm_7a9fb3428676",
                "display": "5.71",
                "verified": false
              },
              "…"
            ]
          }
        ],
        "description": "Line chart of Inflation, consumer prices in Kenya, Uganda from 2015 to 2020."
      },
      "query_id": "qry_6330f36f68d5",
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
      }
    },
    {
      "id": "cw_1291995640fd",
      "type": "kpi",
      "title": "Inflation, consumer prices: key figures",
      "content": {
        "items": [
          {
            "label": "Kenya, 2020",
            "value": {
              "claim": "clm_2c5db1cb0252",
              "display": "5.41",
              "verified": false
            },
            "unit": "%",
            "period": "2020"
          },
          {
            "label": "Uganda, 2020",
            "value": {
              "claim": "clm_6fb7862868ac",
              "display": "3.31",
              "verified": false
            },
            "unit": "%",
            "period": "2020"
          }
        ]
      },
      "query_id": "qry_6330f36f68d5",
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
      }
    },
    "…"
  ],
  "added": {},
  "error": null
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
  "id": "cht_4ebbc98c03f2",
  "title": "Inflation in East Africa",
  "updated_at": "2026-12-14T02:08:43Z",
  "archived": false,
  "report_id": null,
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

**Answer** `201` Successful Response

| Field | Type | Required | What it is |
|---|---|---|---|
| `report_id` | text | yes |  |
| `widgets` | list of object | yes |  |

**Example**

```sh
curl -X POST 'http://localhost:8000/api/v1/reports/<id>/widgets/from-chat' \
  -H 'content-type: application/json' \
  -d '{"chat_id": "cht_4ebbc98c03f2", "message_id": "msg_883e1e1449b1", "widget_ids": ["cw_85980803b634", "cw_c661a1d45177", "…"]}'
```

Answer `201`:

```json
{
  "report_id": "rep_d71463315f20",
  "widgets": [
    {
      "id": "wid_da42bf808420",
      "type": "chart",
      "title": "Inflation, consumer prices: bar chart",
      "state": "draft",
      "width": "full",
      "row_version": 1,
      "schema_version": 1,
      "source_line": "Source: World Development Indicators (WDI), World Bank. Retrieved December 14, 2026.",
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
                "claim": "clm_56234e4f8808",
                "display": "6.58",
                "verified": true
              },
              {
                "x": "2016",
                "y": 6.29725,
                "claim": "clm_8d936bda6b5e",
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
                "claim": "clm_ce20e1e9b3ee",
                "display": "5.59",
                "verified": true
              },
              {
                "x": "2016",
                "y": 5.706375,
                "claim": "clm_7a9fb3428676",
                "display": "5.71",
                "verified": true
              },
              "…"
            ]
          }
        ],
        "description": "Line chart of Inflation, consumer prices in Kenya, Uganda from 2015 to 2020."
      },
      "insight": null,
      "proposal": null,
      "…": "1 more"
    },
    {
      "id": "wid_df5b841718c2",
      "type": "kpi",
      "title": "Inflation, consumer prices: key figures",
      "state": "draft",
      "width": "half",
      "row_version": 1,
      "schema_version": 1,
      "source_line": "Source: World Development Indicators (WDI), World Bank. Retrieved December 14, 2026.",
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
              "claim": "clm_2c5db1cb0252",
              "display": "5.41",
              "verified": true
            },
            "unit": "%",
            "period": "2020"
          },
          {
            "label": "Uganda, 2020",
            "value": {
              "claim": "clm_6fb7862868ac",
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
