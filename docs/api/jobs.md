# Jobs

The progress of slow work.

[All groups](README.md)

### `GET /jobs/{id}`

**Read Job.**

**Parameters**

| Name | Type (where) | Required | What it is |
|---|---|---|---|
| `id` | text (path) | yes |  |

**Answer** `200` Successful Response

| Field | Type | Required | What it is |
|---|---|---|---|
| `id` | text | yes |  |
| `kind` | text | yes | plan, generate, sections, assist, suggest or export.; one of `plan`, `generate`, `sections`, `assist`, `suggest`, `export` |
| `status` | text | yes | queued, running, succeeded, failed or cancelled.; one of `queued`, `running`, `succeeded`, `failed`, `cancelled` |
| `report_id` | text | yes |  |
| `widget_id` | text or null | no |  |
| `export_id` | text or null | no |  |
| `progress` | Progress | yes | done of total steps. |
| `progress.done` | integer | yes |  |
| `progress.total` | integer | yes |  |
| `widgets` | list of JobWidget | no |  |
| `widgets[].widget_id` | text | yes |  |
| `widgets[].state` | text | yes |  |
| `widgets[].stage` | text or null | yes |  |
| `error` | JobError or null | no | Why it failed: a code and a message. |
| `error.code` | text | yes |  |
| `error.message` | text | yes |  |
| `steps` | list of Step | no |  |
| `steps[].id` | integer | yes |  |
| `steps[].kind` | text | yes | one of `understand`, `source`, `plan`, `build`, `write`, `check` |
| `steps[].status` | text | yes | one of `running`, `done`, `failed` |
| `steps[].tool` | text or null | no |  |
| `steps[].subject` | text or null | no |  |
| `steps[].by` | text or null | no |  |
| `steps[].source` | text or null | no |  |
| `steps[].count` | integer or null | no |  |
| `steps[].at` | text | yes |  |
| `steps[].ms` | integer or null | no |  |
| `created_at` | text | yes |  |
| `updated_at` | text | yes |  |

**Example**

```sh
curl -X GET 'http://localhost:8000/api/v1/jobs/<id>'
```

Answer `200`:

```json
{
  "id": "job_90060f1c48b6",
  "kind": "plan",
  "status": "queued",
  "report_id": "rep_7e2d194d6331",
  "widget_id": null,
  "export_id": null,
  "progress": {
    "done": 0,
    "total": 1
  },
  "widgets": [],
  "error": null,
  "steps": [],
  "created_at": "2026-12-24T06:32:06Z",
  "updated_at": "2026-12-24T06:32:06Z"
}
```

**Errors**

- `404`: The ID names nothing, or it belongs to another author.
- `422`: The request is not valid. `errors` names each field.
- `503`: Data360 or the AI model gave no answer.

---

### `POST /jobs/{id}/cancel`

**Stops a job.**

A job that waits never starts. One that runs stops before the next widget, and keeps what it finished.

The report goes back to the status it had before the job.

**Parameters**

| Name | Type (where) | Required | What it is |
|---|---|---|---|
| `id` | text (path) | yes |  |

**Answer** `200` Successful Response

| Field | Type | Required | What it is |
|---|---|---|---|
| `id` | text | yes |  |
| `kind` | text | yes | plan, generate, sections, assist, suggest or export.; one of `plan`, `generate`, `sections`, `assist`, `suggest`, `export` |
| `status` | text | yes | queued, running, succeeded, failed or cancelled.; one of `queued`, `running`, `succeeded`, `failed`, `cancelled` |
| `report_id` | text | yes |  |
| `widget_id` | text or null | no |  |
| `export_id` | text or null | no |  |
| `progress` | Progress | yes | done of total steps. |
| `progress.done` | integer | yes |  |
| `progress.total` | integer | yes |  |
| `widgets` | list of JobWidget | no |  |
| `widgets[].widget_id` | text | yes |  |
| `widgets[].state` | text | yes |  |
| `widgets[].stage` | text or null | yes |  |
| `error` | JobError or null | no | Why it failed: a code and a message. |
| `error.code` | text | yes |  |
| `error.message` | text | yes |  |
| `steps` | list of Step | no |  |
| `steps[].id` | integer | yes |  |
| `steps[].kind` | text | yes | one of `understand`, `source`, `plan`, `build`, `write`, `check` |
| `steps[].status` | text | yes | one of `running`, `done`, `failed` |
| `steps[].tool` | text or null | no |  |
| `steps[].subject` | text or null | no |  |
| `steps[].by` | text or null | no |  |
| `steps[].source` | text or null | no |  |
| `steps[].count` | integer or null | no |  |
| `steps[].at` | text | yes |  |
| `steps[].ms` | integer or null | no |  |
| `created_at` | text | yes |  |
| `updated_at` | text | yes |  |

**Example**

```sh
curl -X POST 'http://localhost:8000/api/v1/jobs/<id>/cancel'
```

Answer `200`:

```json
{
  "id": "job_90060f1c48b6",
  "kind": "plan",
  "status": "cancelled",
  "report_id": "rep_7e2d194d6331",
  "widget_id": null,
  "export_id": null,
  "progress": {
    "done": 0,
    "total": 1
  },
  "widgets": [],
  "error": null,
  "steps": [],
  "created_at": "2026-12-24T06:32:06Z",
  "updated_at": "2026-12-24T06:32:06Z"
}
```

**Errors**

- `404`: The ID names nothing, or it belongs to another author.
- `422`: The request is not valid. `errors` names each field.
- `409`: The state does not allow it, or the row version is stale.
- `503`: Data360 or the AI model gave no answer.

---

### `GET /jobs/{id}/events`

**The same progress as server-sent events: one event named job each time the job changes, until it is finished.**

**Parameters**

| Name | Type (where) | Required | What it is |
|---|---|---|---|
| `id` | text (path) | yes |  |

**Answer** `200` Successful Response

**Example**

```sh
curl -X GET 'http://localhost:8000/api/v1/jobs/<id>/events'
```

Answer `200`:

```json
{
  "_event_stream": "event: job\ndata: {\"id\":\"job_9c133e6434bc\",\"kind\":\"plan\",\"status\":\"succeeded\",\"report_id\":\"rep_7e2d194d6331\",\"widget_id\":null,\"export_id\":null,\"progress\":{\"done\":1,\"total\":1},\"widgets\":[{\"widget_id\":\"wid_206bd64ef964\",\"state\":\"planned\",\"stage\":null},{\"widget_id\":\"wid_8fe30148877c\",\"state\":\"planned\",\"stage\":null},{\"widget_id\":\"wid_3d1de0ec94d8\",\"state\":\"planned\",\"stage\":null},{\"widget_id\":\"wid_821d922f4781\",\"state\":\"draft\",\"stage\":null}],\"error\":null,\"steps\":[{\"id\":1,\"kind\":\"plan\",\"status\":\"done\",\"tool\":null,\"subject\":null,\"by\":null,\"source\":null,\"count\":4,\"at\":\"2026-12-24T06:32:06Z\",\"ms\":2},{\"id\":2,\"kind\":\"source\",\"status\":\"done\",\"tool\":\"data360_get_metadata\",\"subject\":\"Inflation, consumer pr"
}
```

**Errors**

- `404`: The ID names nothing, or it belongs to another author.
- `422`: The request is not valid. `errors` names each field.
- `503`: Data360 or the AI model gave no answer.
