# Images

The pictures of image widgets.

[All groups](README.md)

### `POST /images`

**Stores a PNG, JPEG, WebP or GIF of at most 10 MB.**

It is made at most 1600 px on its long side and loses its metadata.

**Request body** (`multipart/form-data`)

| Field | Type | Required | What it is |
|---|---|---|---|
| `file` | text | yes |  |

**Answer** `201` Successful Response

| Field | Type | Required | What it is |
|---|---|---|---|
| `id` | text | yes |  |
| `type` | text | yes |  |
| `width` | integer | yes |  |
| `height` | integer | yes |  |
| `size_bytes` | integer | yes |  |
| `created_at` | text | yes |  |

**Example**

```sh
curl -X POST 'http://localhost:8000/api/v1/images' \
  -F file=@port.png
```

Answer `201`:

```json
{
  "id": "img_1271649a521a",
  "type": "image/png",
  "width": 1200,
  "height": 600,
  "size_bytes": 4290,
  "created_at": "2026-12-23T20:34:26Z"
}
```

**Errors**

- `422`: The request is not valid. `errors` names each field.
- `503`: Data360 or the AI model gave no answer.

---

### `DELETE /images/{id}`

**Takes the picture away, but keeps it, so that an Undo works.**

**Parameters**

| Name | Type (where) | Required | What it is |
|---|---|---|---|
| `id` | text (path) | yes |  |

**Answer** `204` Successful Response

**Example**

```sh
curl -X DELETE 'http://localhost:8000/api/v1/images/<id>'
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

### `GET /images/{id}`

**The picture.**

The ID changes when the picture does, so it may be kept for a long time.

**Parameters**

| Name | Type (where) | Required | What it is |
|---|---|---|---|
| `id` | text (path) | yes |  |

**Answer** `200` Successful Response

**Example**

```sh
curl -X GET 'http://localhost:8000/api/v1/images/<id>'
```

Answer `200`:

```json
{
  "_file": "image/png",
  "bytes": 4290
}
```

**Errors**

- `404`: The ID names nothing, or it belongs to another author.
- `422`: The request is not valid. `errors` names each field.
- `503`: Data360 or the AI model gave no answer.
