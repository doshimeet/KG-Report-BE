# Documents

Files the author uploads. Their text is searched here and never leaves the organisation.

[All groups](README.md)

### `GET /documents`

**List Documents.**

**Answer** `200` Successful Response

A list of:

| Field | Type | Required | What it is |
|---|---|---|---|
| `id` | text | yes |  |
| `name` | text | yes |  |
| `type` | text | yes |  |
| `size_bytes` | integer | yes |  |
| `status` | text | yes | processing, ready or failed.; one of `processing`, `ready`, `failed` |
| `failure_code` | text or null | no | unreadable, too_large or unsupported_type when the status is failed. |
| `created_at` | text | yes |  |

**Example**

```sh
curl -X GET 'http://localhost:8000/api/v1/documents'
```

Answer `200`:

```json
[
  {
    "id": "doc_0affdafb0a4c",
    "name": "kenya-notes.txt",
    "type": "txt",
    "size_bytes": 100,
    "status": "ready",
    "failure_code": null,
    "created_at": "2026-12-14T02:08:43Z"
  }
]
```

**Errors**

- `503`: Data360 or the AI model gave no answer.

---

### `POST /documents`

**Uploads a txt, md, csv, json or pdf file of at most 2 MB.**

Its text is extracted at once and kept in this database.

A file that fails is stored with status failed and a failure_code, so the list can say why.

**Request body** (`multipart/form-data`)

| Field | Type | Required | What it is |
|---|---|---|---|
| `file` | text | yes |  |

**Answer** `201` Successful Response

| Field | Type | Required | What it is |
|---|---|---|---|
| `id` | text | yes |  |
| `name` | text | yes |  |
| `type` | text | yes |  |
| `size_bytes` | integer | yes |  |
| `status` | text | yes | processing, ready or failed.; one of `processing`, `ready`, `failed` |
| `failure_code` | text or null | no | unreadable, too_large or unsupported_type when the status is failed. |
| `created_at` | text | yes |  |

**Example**

```sh
curl -X POST 'http://localhost:8000/api/v1/documents' \
  -F file=@kenya-notes.txt
```

Answer `201`:

```json
{
  "id": "doc_0affdafb0a4c",
  "name": "kenya-notes.txt",
  "type": "txt",
  "size_bytes": 100,
  "status": "ready",
  "failure_code": null,
  "created_at": "2026-12-14T02:08:43Z"
}
```

**Errors**

- `422`: The request is not valid. `errors` names each field.
- `503`: Data360 or the AI model gave no answer.

---

### `POST /documents/search`

**The sentences of the documents that best answer the query, as quotes taken word for word from the text.**

**Request body** (`application/json`)

| Field | Type | Required | What it is |
|---|---|---|---|
| `document_ids` | list of text | yes |  |
| `query` | text | yes | min length `1`; max length `500` |
| `limit` | integer | no | min `1.0`; max `10.0` |

**Answer** `200` Successful Response

A list of:

| Field | Type | Required | What it is |
|---|---|---|---|
| `document_id` | text | yes |  |
| `source` | text | yes |  |
| `text` | text | yes |  |
| `page` | integer or null | no |  |
| `verdict` | text or null | no | verified: the text is word for word in the document. |

**Example**

```sh
curl -X POST 'http://localhost:8000/api/v1/documents/search' \
  -H 'content-type: application/json' \
  -d '{"document_ids": ["doc_0affdafb0a4c"], "query": "inflation and food prices", "limit": 2}'
```

Answer `200`:

```json
[
  {
    "document_id": "doc_0affdafb0a4c",
    "source": "kenya-notes",
    "text": "Inflation eased as food prices fell during the year.",
    "page": null,
    "verdict": "verified"
  }
]
```

**Errors**

- `422`: The request is not valid. `errors` names each field.
- `503`: Data360 or the AI model gave no answer.

---

### `DELETE /documents/{id}`

**Takes the document off the list.**

Chats that used it keep their quotes.

**Parameters**

| Name | Type (where) | Required | What it is |
|---|---|---|---|
| `id` | text (path) | yes |  |

**Answer** `204` Successful Response

**Example**

```sh
curl -X DELETE 'http://localhost:8000/api/v1/documents/<id>'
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

### `GET /documents/{id}`

**Read Document.**

**Parameters**

| Name | Type (where) | Required | What it is |
|---|---|---|---|
| `id` | text (path) | yes |  |

**Answer** `200` Successful Response

| Field | Type | Required | What it is |
|---|---|---|---|
| `id` | text | yes |  |
| `name` | text | yes |  |
| `type` | text | yes |  |
| `size_bytes` | integer | yes |  |
| `status` | text | yes | processing, ready or failed.; one of `processing`, `ready`, `failed` |
| `failure_code` | text or null | no | unreadable, too_large or unsupported_type when the status is failed. |
| `created_at` | text | yes |  |

**Example**

```sh
curl -X GET 'http://localhost:8000/api/v1/documents/<id>'
```

Answer `200`:

```json
{
  "id": "doc_0affdafb0a4c",
  "name": "kenya-notes.txt",
  "type": "txt",
  "size_bytes": 100,
  "status": "ready",
  "failure_code": null,
  "created_at": "2026-12-14T02:08:43Z"
}
```

**Errors**

- `404`: The ID names nothing, or it belongs to another author.
- `422`: The request is not valid. `errors` names each field.
- `503`: Data360 or the AI model gave no answer.
