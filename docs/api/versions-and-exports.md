# Versions and exports

A report as it was at one moment, and the files made of it (pdf, html, docx, pptx).

[All groups](README.md)

### `GET /exports/{id}`

**The state of one export: queued, ready or failed.**

**Parameters**

| Name | Type (where) | Required | What it is |
|---|---|---|---|
| `id` | text (path) | yes |  |

**Answer** `200` Successful Response

| Field | Type | Required | What it is |
|---|---|---|---|
| `id` | text | yes |  |
| `version_id` | text | yes |  |
| `status` | text | yes | queued, ready or failed.; one of `queued`, `ready`, `failed` |
| `format` | text | yes | one of `pdf`, `html`, `docx`, `pptx` |
| `file_name` | text | yes |  |
| `size_bytes` | integer or null | yes |  |
| `created_at` | text | yes |  |

**Example**

```sh
curl -X GET 'http://localhost:8000/api/v1/exports/<id>'
```

Answer `200`:

```json
{
  "id": "exp_f0c71a382d89",
  "version_id": "ver_47ed48527034",
  "status": "ready",
  "format": "pdf",
  "file_name": "Inflation in Kenya and Uganda v2.pdf",
  "size_bytes": 26164,
  "created_at": "2026-12-14T02:56:24Z"
}
```

**Errors**

- `404`: The ID names nothing, or it belongs to another author.
- `422`: The request is not valid. `errors` names each field.
- `503`: Data360 or the AI model gave no answer.

---

### `GET /exports/{id}/download`

**Download.**

**Parameters**

| Name | Type (where) | Required | What it is |
|---|---|---|---|
| `id` | text (path) | yes |  |

**Answer** `200` Successful Response

**Example**

```sh
curl -X GET 'http://localhost:8000/api/v1/exports/<id>/download'
```

Answer `200`:

```json
{
  "_file": "application/pdf",
  "bytes": 26164
}
```

**Errors**

- `404`: The ID names nothing, or it belongs to another author.
- `422`: The request is not valid. `errors` names each field.
- `503`: Data360 or the AI model gave no answer.

---

### `GET /versions/{id}`

**One version with the report as it was and the claims it was written from.**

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
| `report` | Report | yes |  |
| `claims` | list of object | yes |  |

**Example**

```sh
curl -X GET 'http://localhost:8000/api/v1/versions/<id>'
```

Answer `200`:

```json
{
  "id": "ver_47ed48527034",
  "number": 2,
  "event": "finalised",
  "created_at": "2026-12-14T02:56:24Z",
  "verified": {
    "n": 48,
    "m": 48
  },
  "checks": {
    "run_id": "chk_2eece1ed5af1",
    "decision": "pass",
    "blocking": 0,
    "warn": 0,
    "info": 0
  },
  "report": {
    "id": "rep_af8b59dc75a5",
    "title": "Inflation in Kenya and Uganda",
    "status": "finalised",
    "row_version": 18,
    "created_at": "2026-12-14T02:56:24Z",
    "updated_at": "2026-12-14T02:56:24Z",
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
      "n": 48,
      "m": 48
    },
    "current_version": {
      "id": "ver_47ed48527034",
      "number": 2,
      "event": "finalised"
    },
    "pages": [
      {
        "id": "pg_04129caf885b",
        "title": "Annex A",
        "columns": 2,
        "widgets": []
      },
      {
        "id": "pg_7cd33bb26ffd",
        "title": "Header and charts",
        "columns": 2,
        "widgets": [
          {
            "id": "wid_8d757b027978",
            "type": "narrative",
            "title": "Text",
            "state": "finalised",
            "width": "full",
            "row_version": 1,
            "schema_version": 1,
            "source_line": "Source: World Development Indicators (WDI), World Bank. Retrieved December 14, 2026.",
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
                      "claim": "clm_ee7d644bb99e",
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
                      "claim": "clm_15f695076693",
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
            "id": "wid_c1b2f1ca20ec",
            "type": "chart",
            "title": "Inflation, consumer prices, 2015 to 2020",
            "state": "finalised",
            "width": "half",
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
                      "claim": "clm_e5d688399f6c",
                      "display": "6.58",
                      "verified": true
                    },
                    {
                      "x": "2016",
                      "y": 6.29725,
                      "claim": "clm_8a4068e6652b",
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
                      "claim": "clm_a1054bbc1d65",
                      "display": "5.59",
                      "verified": true
                    },
                    {
                      "x": "2016",
                      "y": 5.706375,
                      "claim": "clm_47a64e6b7fac",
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
          "…"
        ]
      },
      "…"
    ],
    "claims": {
      "clm_e5d688399f6c": {
        "id": "clm_e5d688399f6c",
        "value": "6.582154",
        "unit": "Percentage change per annum",
        "indicator": "Inflation, consumer prices (annual % growth)",
        "economy": "Kenya",
        "period": "2015",
        "source": "Data360, public MCP endpoint"
      },
      "clm_8a4068e6652b": {
        "id": "clm_8a4068e6652b",
        "value": "6.29725",
        "unit": "Percentage change per annum",
        "indicator": "Inflation, consumer prices (annual % growth)",
        "economy": "Kenya",
        "period": "2016",
        "source": "Data360, public MCP endpoint"
      },
      "clm_264d684ee1c1": {
        "id": "clm_264d684ee1c1",
        "value": "8.00565",
        "unit": "Percentage change per annum",
        "indicator": "Inflation, consumer prices (annual % growth)",
        "economy": "Kenya",
        "period": "2017",
        "source": "Data360, public MCP endpoint"
      },
      "clm_cc306790e6d0": {
        "id": "clm_cc306790e6d0",
        "value": "4.689806",
        "unit": "Percentage change per annum",
        "indicator": "Inflation, consumer prices (annual % growth)",
        "economy": "Kenya",
        "period": "2018",
        "source": "Data360, public MCP endpoint"
      },
      "clm_530616aa80a9": {
        "id": "clm_530616aa80a9",
        "value": "5.239638",
        "unit": "Percentage change per annum",
        "indicator": "Inflation, consumer prices (annual % growth)",
        "economy": "Kenya",
        "period": "2019",
        "source": "Data360, public MCP endpoint"
      },
      "clm_ee7d644bb99e": {
        "id": "clm_ee7d644bb99e",
        "value": "5.405162",
        "unit": "Percentage change per annum",
        "indicator": "Inflation, consumer prices (annual % growth)",
        "economy": "Kenya",
        "period": "2020",
        "source": "Data360, public MCP endpoint"
      },
      "clm_a1054bbc1d65": {
        "id": "clm_a1054bbc1d65",
        "value": "5.589686",
        "unit": "Percentage change per annum",
        "indicator": "Inflation, consumer prices (annual % growth)",
        "economy": "Uganda",
        "period": "2015",
        "source": "Data360, public MCP endpoint"
      },
      "clm_47a64e6b7fac": {
        "id": "clm_47a64e6b7fac",
        "value": "5.706375",
        "unit": "Percentage change per annum",
        "indicator": "Inflation, consumer prices (annual % growth)",
        "economy": "Uganda",
        "period": "2016",
        "source": "Data360, public MCP endpoint"
      },
      "clm_3e95d840a923": {
        "id": "clm_3e95d840a923",
        "value": "5.209717",
        "unit": "Percentage change per annum",
        "indicator": "Inflation, consumer prices (annual % growth)",
        "economy": "Uganda",
        "period": "2017",
        "source": "Data360, public MCP endpoint"
      },
      "clm_d9ee4f5d84c1": {
        "id": "clm_d9ee4f5d84c1",
        "value": "2.616012",
        "unit": "Percentage change per annum",
        "indicator": "Inflation, consumer prices (annual % growth)",
        "economy": "Uganda",
        "period": "2018",
        "source": "Data360, public MCP endpoint"
      },
      "clm_85698095c02e": {
        "id": "clm_85698095c02e",
        "value": "2.867588",
        "unit": "Percentage change per annum",
        "indicator": "Inflation, consumer prices (annual % growth)",
        "economy": "Uganda",
        "period": "2019",
        "source": "Data360, public MCP endpoint"
      },
      "clm_15f695076693": {
        "id": "clm_15f695076693",
        "value": "3.313323",
        "unit": "Percentage change per annum",
        "indicator": "Inflation, consumer prices (annual % growth)",
        "economy": "Uganda",
        "period": "2020",
        "source": "Data360, public MCP endpoint"
      }
    }
  },
  "claims": [
    {
      "id": "clm_e5d688399f6c",
      "origin": "platform_from_source",
      "kind": "observed",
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
      "retrieved_at": "2026-12-14T02:56:24Z",
      "…": "6 more"
    },
    {
      "id": "clm_8a4068e6652b",
      "origin": "platform_from_source",
      "kind": "observed",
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
      "retrieved_at": "2026-12-14T02:56:24Z",
      "…": "6 more"
    },
    "…"
  ]
}
```

**Errors**

- `404`: The ID names nothing, or it belongs to another author.
- `422`: The request is not valid. `errors` names each field.
- `503`: Data360 or the AI model gave no answer.

---

### `GET /versions/{id}/cost`

**What the AI model was used for on the report up to this version.**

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
curl -X GET 'http://localhost:8000/api/v1/versions/<id>/cost'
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

### `POST /versions/{id}/exports`

**Starts the job that makes a file of one version: pdf (the default), html, docx or pptx.**

**Parameters**

| Name | Type (where) | Required | What it is |
|---|---|---|---|
| `id` | text (path) | yes |  |

**Request body** (`application/json`)

**Answer** `202` Successful Response

| Field | Type | Required | What it is |
|---|---|---|---|
| `job_id` | text | yes |  |
| `export_id` | text | yes |  |

**Example**

```sh
curl -X POST 'http://localhost:8000/api/v1/versions/<id>/exports' \
  -H 'content-type: application/json' \
  -d '{"format": "pdf"}'
```

Answer `202`:

```json
{
  "job_id": "job_9355ce5b7d57",
  "export_id": "exp_f0c71a382d89"
}
```

**Errors**

- `404`: The ID names nothing, or it belongs to another author.
- `422`: The request is not valid. `errors` names each field.
- `409`: The state does not allow it, or the row version is stale.
- `503`: Data360 or the AI model gave no answer.

---

### `POST /versions/{id}/open`

**The report as it was in this version, to look at.**

It changes nothing: the report keeps its own state.

**Parameters**

| Name | Type (where) | Required | What it is |
|---|---|---|---|
| `id` | text (path) | yes |  |

**Answer** `200` Successful Response

**Example**

```sh
curl -X POST 'http://localhost:8000/api/v1/versions/<id>/open'
```

Answer `200`:

```json
{
  "id": "rep_af8b59dc75a5",
  "title": "Inflation in Kenya and Uganda",
  "status": "finalised",
  "row_version": 18,
  "created_at": "2026-12-14T02:56:24Z",
  "updated_at": "2026-12-14T02:56:24Z",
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
    "n": 48,
    "m": 48
  },
  "current_version": {
    "id": "ver_47ed48527034",
    "number": 2,
    "event": "finalised"
  },
  "pages": [
    {
      "id": "pg_04129caf885b",
      "title": "Annex A",
      "columns": 2,
      "widgets": []
    },
    {
      "id": "pg_7cd33bb26ffd",
      "title": "Header and charts",
      "columns": 2,
      "widgets": [
        {
          "id": "wid_8d757b027978",
          "type": "narrative",
          "title": "Text",
          "state": "finalised",
          "width": "full",
          "row_version": 1,
          "schema_version": 1,
          "source_line": "Source: World Development Indicators (WDI), World Bank. Retrieved December 14, 2026.",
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
                    "claim": "clm_ee7d644bb99e",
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
                    "claim": "clm_15f695076693",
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
          "id": "wid_c1b2f1ca20ec",
          "type": "chart",
          "title": "Inflation, consumer prices, 2015 to 2020",
          "state": "finalised",
          "width": "half",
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
                    "claim": "clm_e5d688399f6c",
                    "display": "6.58",
                    "verified": true
                  },
                  {
                    "x": "2016",
                    "y": 6.29725,
                    "claim": "clm_8a4068e6652b",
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
                    "claim": "clm_a1054bbc1d65",
                    "display": "5.59",
                    "verified": true
                  },
                  {
                    "x": "2016",
                    "y": 5.706375,
                    "claim": "clm_47a64e6b7fac",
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
        "…"
      ]
    },
    "…"
  ],
  "claims": {
    "clm_e5d688399f6c": {
      "id": "clm_e5d688399f6c",
      "value": "6.582154",
      "unit": "Percentage change per annum",
      "indicator": "Inflation, consumer prices (annual % growth)",
      "economy": "Kenya",
      "period": "2015",
      "source": "Data360, public MCP endpoint"
    },
    "clm_8a4068e6652b": {
      "id": "clm_8a4068e6652b",
      "value": "6.29725",
      "unit": "Percentage change per annum",
      "indicator": "Inflation, consumer prices (annual % growth)",
      "economy": "Kenya",
      "period": "2016",
      "source": "Data360, public MCP endpoint"
    },
    "clm_264d684ee1c1": {
      "id": "clm_264d684ee1c1",
      "value": "8.00565",
      "unit": "Percentage change per annum",
      "indicator": "Inflation, consumer prices (annual % growth)",
      "economy": "Kenya",
      "period": "2017",
      "source": "Data360, public MCP endpoint"
    },
    "clm_cc306790e6d0": {
      "id": "clm_cc306790e6d0",
      "value": "4.689806",
      "unit": "Percentage change per annum",
      "indicator": "Inflation, consumer prices (annual % growth)",
      "economy": "Kenya",
      "period": "2018",
      "source": "Data360, public MCP endpoint"
    },
    "clm_530616aa80a9": {
      "id": "clm_530616aa80a9",
      "value": "5.239638",
      "unit": "Percentage change per annum",
      "indicator": "Inflation, consumer prices (annual % growth)",
      "economy": "Kenya",
      "period": "2019",
      "source": "Data360, public MCP endpoint"
    },
    "clm_ee7d644bb99e": {
      "id": "clm_ee7d644bb99e",
      "value": "5.405162",
      "unit": "Percentage change per annum",
      "indicator": "Inflation, consumer prices (annual % growth)",
      "economy": "Kenya",
      "period": "2020",
      "source": "Data360, public MCP endpoint"
    },
    "clm_a1054bbc1d65": {
      "id": "clm_a1054bbc1d65",
      "value": "5.589686",
      "unit": "Percentage change per annum",
      "indicator": "Inflation, consumer prices (annual % growth)",
      "economy": "Uganda",
      "period": "2015",
      "source": "Data360, public MCP endpoint"
    },
    "clm_47a64e6b7fac": {
      "id": "clm_47a64e6b7fac",
      "value": "5.706375",
      "unit": "Percentage change per annum",
      "indicator": "Inflation, consumer prices (annual % growth)",
      "economy": "Uganda",
      "period": "2016",
      "source": "Data360, public MCP endpoint"
    },
    "clm_3e95d840a923": {
      "id": "clm_3e95d840a923",
      "value": "5.209717",
      "unit": "Percentage change per annum",
      "indicator": "Inflation, consumer prices (annual % growth)",
      "economy": "Uganda",
      "period": "2017",
      "source": "Data360, public MCP endpoint"
    },
    "clm_d9ee4f5d84c1": {
      "id": "clm_d9ee4f5d84c1",
      "value": "2.616012",
      "unit": "Percentage change per annum",
      "indicator": "Inflation, consumer prices (annual % growth)",
      "economy": "Uganda",
      "period": "2018",
      "source": "Data360, public MCP endpoint"
    },
    "clm_85698095c02e": {
      "id": "clm_85698095c02e",
      "value": "2.867588",
      "unit": "Percentage change per annum",
      "indicator": "Inflation, consumer prices (annual % growth)",
      "economy": "Uganda",
      "period": "2019",
      "source": "Data360, public MCP endpoint"
    },
    "clm_15f695076693": {
      "id": "clm_15f695076693",
      "value": "3.313323",
      "unit": "Percentage change per annum",
      "indicator": "Inflation, consumer prices (annual % growth)",
      "economy": "Uganda",
      "period": "2020",
      "source": "Data360, public MCP endpoint"
    }
  }
}
```

**Errors**

- `404`: The ID names nothing, or it belongs to another author.
- `422`: The request is not valid. `errors` names each field.
- `409`: The state does not allow it, or the row version is stale.
- `503`: Data360 or the AI model gave no answer.

---

### `GET /widgets/{id}/versions`

**The widget as it was in each version of its report, newest first.**

**Parameters**

| Name | Type (where) | Required | What it is |
|---|---|---|---|
| `id` | text (path) | yes |  |

**Answer** `200` Successful Response

A list of:

| Field | Type | Required | What it is |
|---|---|---|---|
| `version` | VersionRef | yes |  |
| `version.id` | text | yes |  |
| `version.number` | integer | yes |  |
| `version.event` | text | yes |  |
| `created_at` | text | yes |  |
| `widget` | Widget | yes |  |

**Example**

```sh
curl -X GET 'http://localhost:8000/api/v1/widgets/<id>/versions'
```

Answer `200`:

```json
[
  {
    "version": {
      "id": "ver_c065f73e0667",
      "number": 1,
      "event": "generation_complete"
    },
    "created_at": "2026-12-14T02:56:24Z",
    "widget": {
      "id": "wid_93b9ea57d917",
      "type": "chart",
      "title": "Inflation, consumer prices, 2015 to 2020",
      "state": "draft",
      "width": "half",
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
                "claim": "clm_e5d688399f6c",
                "display": "6.58",
                "verified": true
              },
              {
                "x": "2016",
                "y": 6.29725,
                "claim": "clm_8a4068e6652b",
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
                "claim": "clm_a1054bbc1d65",
                "display": "5.59",
                "verified": true
              },
              {
                "x": "2016",
                "y": 5.706375,
                "claim": "clm_47a64e6b7fac",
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
    }
  }
]
```

**Errors**

- `404`: The ID names nothing, or it belongs to another author.
- `422`: The request is not valid. `errors` names each field.
- `503`: Data360 or the AI model gave no answer.
