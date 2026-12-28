# Claims and checks

The evidence behind a number, and the governance checks of a version.

[All groups](README.md)

### `GET /claims/{id}`

**One claim: a value of a widget, or a value that a data query gave (POST /data/query).**

A figure that was calculated has calculation, with the IDs of the claims it was worked out from.

**Parameters**

| Name | Type (where) | Required | What it is |
|---|---|---|---|
| `id` | text (path) | yes |  |

**Answer** `200` Successful Response

| Field | Type | Required | What it is |
|---|---|---|---|
| `id` | text | yes |  |
| `origin` | text | yes |  |
| `type` | text | yes |  |
| `value` | text | yes | The value as Data360 sent it, as text. |
| `unit` | Coded | yes |  |
| `unit.code` | text | yes |  |
| `unit.name` | text | yes |  |
| `multiplier` | integer | yes | The power of ten Data360 gives the value (UNIT_MULT). |
| `observation_status` | text or null | yes |  |
| `indicator` | Named | yes |  |
| `indicator.id` | text | yes |  |
| `indicator.name` | text | yes |  |
| `database` | Named | yes |  |
| `database.id` | text | yes |  |
| `database.name` | text | yes |  |
| `economy` | Coded | yes |  |
| `economy.code` | text | yes |  |
| `economy.name` | text | yes |  |
| `period` | text | yes |  |
| `disaggregations` | Disaggregations | yes |  |
| `source` | ClaimSource | yes |  |
| `source.id` | text | yes |  |
| `source.name` | text | yes |  |
| `source.version` | text or null | yes |  |
| `source.source_row_id` | text | yes | database\|indicator\|economy\|period. |
| `source.mcp_claim_id` | text or null | no | The short hash Data360 gave the row. |
| `retrieved_at` | text | yes |  |
| `fingerprint` | text | yes | A hash of the row as Data360 sent it. It changes when the source revises the value. |
| `evidence_url` | text | yes | The page of Data360 that shows the value. |
| `api_url` | text or null | no | The address of the data call that returns the same rows. |
| `methodology` | text or null | yes |  |
| `license` | text or null | yes |  |
| `verdict` | Verdict or null | no | What the verifier found when it compared the number a widget shows with this claim. |
| `verdict.status` | text | yes |  |
| `verdict.policy` | Policy | yes |  |
| `verdict.verifier` | Verifier | yes |  |
| `verdict.checked_at` | text | yes |  |
| `calculation` | ClaimCalculation or null | no |  |
| `calculation.computation_id` | text | yes |  |
| `calculation.operation` | text | yes | one of `add`, `subtract`, `average`, `minimum`, `maximum`, `growth`, `share`, `rank` |
| `calculation.inputs` | list of text | yes |  |

**Example**

```sh
curl -X GET 'http://localhost:8000/api/v1/claims/<id>'
```

Answer `200`:

```json
{
  "id": "clm_86b3f3650cfd",
  "origin": "platform_from_source",
  "type": "observed",
  "value": "6.582154",
  "unit": {
    "code": "PC_A",
    "name": "Percentage change per annum"
  },
  "multiplier": 0,
  "observation_status": null,
  "indicator": {
    "id": "WB_WDI_FP_CPI_TOTL_ZG",
    "name": "Inflation, consumer prices (annual % growth)"
  },
  "database": {
    "id": "WB_WDI",
    "name": "World Development Indicators (WDI)"
  },
  "economy": {
    "code": "KEN",
    "name": "Kenya"
  },
  "period": "2015",
  "disaggregations": {},
  "source": {
    "id": "data360",
    "name": "Data360, public MCP endpoint",
    "version": null,
    "source_row_id": "WB_WDI|WB_WDI_FP_CPI_TOTL_ZG|KEN|2015",
    "mcp_claim_id": "2779a71b"
  },
  "retrieved_at": "2026-12-25T02:20:43Z",
  "…": "6 more"
}
```

**Errors**

- `404`: The ID names nothing, or it belongs to another author.
- `422`: The request is not valid. `errors` names each field.
- `503`: Data360 or the AI model gave no answer.

---

### `GET /grace-runs/{id}`

**Read Run.**

**Parameters**

| Name | Type (where) | Required | What it is |
|---|---|---|---|
| `id` | text (path) | yes |  |

**Answer** `200` Successful Response

| Field | Type | Required | What it is |
|---|---|---|---|
| `id` | text | yes |  |
| `version_id` | text | yes |  |
| `rules_version` | integer | yes |  |
| `enforced` | true or false | yes |  |
| `decision` | text | yes | one of `pass`, `fail` |
| `created_at` | text | yes |  |
| `counts` | Counts | yes |  |
| `findings` | list of Finding | yes |  |
| `findings[].rule` | text | yes |  |
| `findings[].severity` | text | yes | one of `info`, `warn`, `blocking` |
| `findings[].message` | text | yes |  |
| `findings[].widget_id` | text or null | yes |  |
| `findings[].claim_id` | text or null | yes |  |

**Example**

```sh
curl -X GET 'http://localhost:8000/api/v1/grace-runs/<id>'
```

Answer `200`:

```json
{
  "id": "chk_4a16912853da",
  "version_id": "ver_5c77d3035eba",
  "rules_version": 1,
  "enforced": false,
  "decision": "pass",
  "created_at": "2026-12-25T02:20:43Z",
  "counts": {
    "blocking": 0,
    "warn": 0,
    "info": 0
  },
  "findings": []
}
```

**Errors**

- `404`: The ID names nothing, or it belongs to another author.
- `422`: The request is not valid. `errors` names each field.
- `503`: Data360 or the AI model gave no answer.

---

### `POST /versions/{id}/grace`

**Runs the checks on one version again.**

Earlier runs are kept.

**Parameters**

| Name | Type (where) | Required | What it is |
|---|---|---|---|
| `id` | text (path) | yes |  |

**Answer** `201` Successful Response

| Field | Type | Required | What it is |
|---|---|---|---|
| `id` | text | yes |  |
| `version_id` | text | yes |  |
| `rules_version` | integer | yes |  |
| `enforced` | true or false | yes |  |
| `decision` | text | yes | one of `pass`, `fail` |
| `created_at` | text | yes |  |
| `counts` | Counts | yes |  |
| `findings` | list of Finding | yes |  |
| `findings[].rule` | text | yes |  |
| `findings[].severity` | text | yes | one of `info`, `warn`, `blocking` |
| `findings[].message` | text | yes |  |
| `findings[].widget_id` | text or null | yes |  |
| `findings[].claim_id` | text or null | yes |  |

**Example**

```sh
curl -X POST 'http://localhost:8000/api/v1/versions/<id>/grace'
```

Answer `201`:

```json
{
  "id": "chk_4a16912853da",
  "version_id": "ver_5c77d3035eba",
  "rules_version": 1,
  "enforced": false,
  "decision": "pass",
  "created_at": "2026-12-25T02:20:43Z",
  "counts": {
    "blocking": 0,
    "warn": 0,
    "info": 0
  },
  "findings": []
}
```

**Errors**

- `404`: The ID names nothing, or it belongs to another author.
- `422`: The request is not valid. `errors` names each field.
- `409`: The state does not allow it, or the row version is stale.
- `503`: Data360 or the AI model gave no answer.

---

### `GET /widgets/{id}/claims`

**The claims of the numbers one widget shows, so the evidence panel needs no call for each number.**

**Parameters**

| Name | Type (where) | Required | What it is |
|---|---|---|---|
| `id` | text (path) | yes |  |

**Answer** `200` Successful Response

A list of:

| Field | Type | Required | What it is |
|---|---|---|---|
| `id` | text | yes |  |
| `origin` | text | yes |  |
| `type` | text | yes |  |
| `value` | text | yes | The value as Data360 sent it, as text. |
| `unit` | Coded | yes |  |
| `unit.code` | text | yes |  |
| `unit.name` | text | yes |  |
| `multiplier` | integer | yes | The power of ten Data360 gives the value (UNIT_MULT). |
| `observation_status` | text or null | yes |  |
| `indicator` | Named | yes |  |
| `indicator.id` | text | yes |  |
| `indicator.name` | text | yes |  |
| `database` | Named | yes |  |
| `database.id` | text | yes |  |
| `database.name` | text | yes |  |
| `economy` | Coded | yes |  |
| `economy.code` | text | yes |  |
| `economy.name` | text | yes |  |
| `period` | text | yes |  |
| `disaggregations` | Disaggregations | yes |  |
| `source` | ClaimSource | yes |  |
| `source.id` | text | yes |  |
| `source.name` | text | yes |  |
| `source.version` | text or null | yes |  |
| `source.source_row_id` | text | yes | database\|indicator\|economy\|period. |
| `source.mcp_claim_id` | text or null | no | The short hash Data360 gave the row. |
| `retrieved_at` | text | yes |  |
| `fingerprint` | text | yes | A hash of the row as Data360 sent it. It changes when the source revises the value. |
| `evidence_url` | text | yes | The page of Data360 that shows the value. |
| `api_url` | text or null | no | The address of the data call that returns the same rows. |
| `methodology` | text or null | yes |  |
| `license` | text or null | yes |  |
| `verdict` | Verdict or null | no | What the verifier found when it compared the number a widget shows with this claim. |
| `verdict.status` | text | yes |  |
| `verdict.policy` | Policy | yes |  |
| `verdict.verifier` | Verifier | yes |  |
| `verdict.checked_at` | text | yes |  |
| `calculation` | ClaimCalculation or null | no |  |
| `calculation.computation_id` | text | yes |  |
| `calculation.operation` | text | yes | one of `add`, `subtract`, `average`, `minimum`, `maximum`, `growth`, `share`, `rank` |
| `calculation.inputs` | list of text | yes |  |

**Example**

```sh
curl -X GET 'http://localhost:8000/api/v1/widgets/<id>/claims'
```

Answer `200`:

```json
[
  {
    "id": "clm_998f6f4a561a",
    "origin": "platform_from_source",
    "type": "observed",
    "value": "6.582154",
    "unit": {
      "code": "PC_A",
      "name": "Percentage change per annum"
    },
    "multiplier": 0,
    "observation_status": null,
    "indicator": {
      "id": "WB_WDI_FP_CPI_TOTL_ZG",
      "name": "Inflation, consumer prices (annual % growth)"
    },
    "database": {
      "id": "WB_WDI",
      "name": "World Development Indicators (WDI)"
    },
    "economy": {
      "code": "KEN",
      "name": "Kenya"
    },
    "period": "2015",
    "disaggregations": {},
    "source": {
      "id": "data360",
      "name": "Data360, public MCP endpoint",
      "version": null,
      "source_row_id": "WB_WDI|WB_WDI_FP_CPI_TOTL_ZG|KEN|2015",
      "mcp_claim_id": "2779a71b"
    },
    "retrieved_at": "2026-12-25T02:20:43Z",
    "…": "6 more"
  },
  {
    "id": "clm_8f948da926b3",
    "origin": "platform_from_source",
    "type": "observed",
    "value": "6.29725",
    "unit": {
      "code": "PC_A",
      "name": "Percentage change per annum"
    },
    "multiplier": 0,
    "observation_status": null,
    "indicator": {
      "id": "WB_WDI_FP_CPI_TOTL_ZG",
      "name": "Inflation, consumer prices (annual % growth)"
    },
    "database": {
      "id": "WB_WDI",
      "name": "World Development Indicators (WDI)"
    },
    "economy": {
      "code": "KEN",
      "name": "Kenya"
    },
    "period": "2016",
    "disaggregations": {},
    "source": {
      "id": "data360",
      "name": "Data360, public MCP endpoint",
      "version": null,
      "source_row_id": "WB_WDI|WB_WDI_FP_CPI_TOTL_ZG|KEN|2016",
      "mcp_claim_id": "b7340e31"
    },
    "retrieved_at": "2026-12-25T02:20:43Z",
    "…": "6 more"
  },
  "…"
]
```

**Errors**

- `404`: The ID names nothing, or it belongs to another author.
- `422`: The request is not valid. `errors` names each field.
- `503`: Data360 or the AI model gave no answer.
