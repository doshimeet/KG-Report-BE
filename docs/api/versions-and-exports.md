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
  "id": "exp_c2b5b25fb261",
  "version_id": "ver_7f9686da18ff",
  "status": "ready",
  "format": "pdf",
  "file_name": "Inflation in Kenya v2.pdf",
  "size_bytes": 24784,
  "created_at": "2026-12-21T15:56:07Z"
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
  "bytes": 24784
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
  "id": "ver_7f9686da18ff",
  "number": 2,
  "event": "finalised",
  "created_at": "2026-12-21T15:56:07Z",
  "verified": {
    "n": 30,
    "m": 30
  },
  "checks": {
    "run_id": "chk_6b250e55fed9",
    "decision": "pass",
    "blocking": 0,
    "warn": 0,
    "info": 0
  },
  "report": {
    "id": "rep_101d4ad07e79",
    "title": "Inflation in Kenya",
    "status": "finalised",
    "row_version": 20,
    "created_at": "2026-12-21T15:56:07Z",
    "updated_at": "2026-12-21T15:56:07Z",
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
      "n": 30,
      "m": 30
    },
    "current_version": {
      "id": "ver_7f9686da18ff",
      "number": 2,
      "event": "finalised"
    },
    "pages": [
      {
        "id": "pg_863a6c9b1e86",
        "title": "Annex A",
        "columns": 2,
        "widgets": []
      },
      {
        "id": "pg_ebd0e4facef3",
        "title": "Header and charts",
        "columns": 2,
        "widgets": [
          {
            "id": "wid_cc978afa3076",
            "type": "narrative",
            "title": "Summary of the findings",
            "state": "finalised",
            "width": "full",
            "row_version": 3,
            "schema_version": 1,
            "source_line": "Source: World Development Indicators (WDI), World Bank. Retrieved December 21, 2026.",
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
                      "claim": "clm_fcd0db3f2601",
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
                      "claim": "clm_6f411ce956af",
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
            "id": "wid_eb66ad02eba6",
            "type": "chart",
            "title": "Inflation, consumer prices growth, 2015 to 2020",
            "state": "finalised",
            "width": "half",
            "row_version": 2,
            "schema_version": 1,
            "source_line": "Source: World Development Indicators (WDI), World Bank. Retrieved December 21, 2026.",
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
                      "claim": "clm_1086d54a9f63",
                      "display": "6.58",
                      "verified": true
                    },
                    {
                      "x": "2016",
                      "y": 6.29725,
                      "claim": "clm_1ed4e7f79469",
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
                      "claim": "clm_b20c22d5a4b4",
                      "display": "5.59",
                      "verified": true
                    },
                    {
                      "x": "2016",
                      "y": 5.706375,
                      "claim": "clm_9064b5551937",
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
          },
          "…"
        ]
      },
      "…"
    ],
    "claims": {
      "clm_1086d54a9f63": {
        "id": "clm_1086d54a9f63",
        "value": "6.582154",
        "unit": "Percentage change per annum",
        "indicator": "Inflation, consumer prices (annual % growth)",
        "economy": "Kenya",
        "period": "2015",
        "source": "Data360, public MCP endpoint"
      },
      "clm_1ed4e7f79469": {
        "id": "clm_1ed4e7f79469",
        "value": "6.29725",
        "unit": "Percentage change per annum",
        "indicator": "Inflation, consumer prices (annual % growth)",
        "economy": "Kenya",
        "period": "2016",
        "source": "Data360, public MCP endpoint"
      },
      "clm_e38715df6039": {
        "id": "clm_e38715df6039",
        "value": "8.00565",
        "unit": "Percentage change per annum",
        "indicator": "Inflation, consumer prices (annual % growth)",
        "economy": "Kenya",
        "period": "2017",
        "source": "Data360, public MCP endpoint"
      },
      "clm_ed555067d69c": {
        "id": "clm_ed555067d69c",
        "value": "4.689806",
        "unit": "Percentage change per annum",
        "indicator": "Inflation, consumer prices (annual % growth)",
        "economy": "Kenya",
        "period": "2018",
        "source": "Data360, public MCP endpoint"
      },
      "clm_3e68744eb3f0": {
        "id": "clm_3e68744eb3f0",
        "value": "5.239638",
        "unit": "Percentage change per annum",
        "indicator": "Inflation, consumer prices (annual % growth)",
        "economy": "Kenya",
        "period": "2019",
        "source": "Data360, public MCP endpoint"
      },
      "clm_fcd0db3f2601": {
        "id": "clm_fcd0db3f2601",
        "value": "5.405162",
        "unit": "Percentage change per annum",
        "indicator": "Inflation, consumer prices (annual % growth)",
        "economy": "Kenya",
        "period": "2020",
        "source": "Data360, public MCP endpoint"
      },
      "clm_b20c22d5a4b4": {
        "id": "clm_b20c22d5a4b4",
        "value": "5.589686",
        "unit": "Percentage change per annum",
        "indicator": "Inflation, consumer prices (annual % growth)",
        "economy": "Uganda",
        "period": "2015",
        "source": "Data360, public MCP endpoint"
      },
      "clm_9064b5551937": {
        "id": "clm_9064b5551937",
        "value": "5.706375",
        "unit": "Percentage change per annum",
        "indicator": "Inflation, consumer prices (annual % growth)",
        "economy": "Uganda",
        "period": "2016",
        "source": "Data360, public MCP endpoint"
      },
      "clm_38b572aab13b": {
        "id": "clm_38b572aab13b",
        "value": "5.209717",
        "unit": "Percentage change per annum",
        "indicator": "Inflation, consumer prices (annual % growth)",
        "economy": "Uganda",
        "period": "2017",
        "source": "Data360, public MCP endpoint"
      },
      "clm_c1b5ac4f0277": {
        "id": "clm_c1b5ac4f0277",
        "value": "2.616012",
        "unit": "Percentage change per annum",
        "indicator": "Inflation, consumer prices (annual % growth)",
        "economy": "Uganda",
        "period": "2018",
        "source": "Data360, public MCP endpoint"
      },
      "clm_6f837f553e4b": {
        "id": "clm_6f837f553e4b",
        "value": "2.867588",
        "unit": "Percentage change per annum",
        "indicator": "Inflation, consumer prices (annual % growth)",
        "economy": "Uganda",
        "period": "2019",
        "source": "Data360, public MCP endpoint"
      },
      "clm_6f411ce956af": {
        "id": "clm_6f411ce956af",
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
      "id": "clm_1086d54a9f63",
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
      "retrieved_at": "2026-12-21T15:56:07Z",
      "…": "6 more"
    },
    {
      "id": "clm_1ed4e7f79469",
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
      "retrieved_at": "2026-12-21T15:56:07Z",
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
  "job_id": "job_897032526b5f",
  "export_id": "exp_c2b5b25fb261"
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
  "id": "rep_101d4ad07e79",
  "title": "Inflation in Kenya",
  "status": "finalised",
  "row_version": 20,
  "created_at": "2026-12-21T15:56:07Z",
  "updated_at": "2026-12-21T15:56:07Z",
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
    "n": 30,
    "m": 30
  },
  "current_version": {
    "id": "ver_7f9686da18ff",
    "number": 2,
    "event": "finalised"
  },
  "pages": [
    {
      "id": "pg_863a6c9b1e86",
      "title": "Annex A",
      "columns": 2,
      "widgets": []
    },
    {
      "id": "pg_ebd0e4facef3",
      "title": "Header and charts",
      "columns": 2,
      "widgets": [
        {
          "id": "wid_cc978afa3076",
          "type": "narrative",
          "title": "Summary of the findings",
          "state": "finalised",
          "width": "full",
          "row_version": 3,
          "schema_version": 1,
          "source_line": "Source: World Development Indicators (WDI), World Bank. Retrieved December 21, 2026.",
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
                    "claim": "clm_fcd0db3f2601",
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
                    "claim": "clm_6f411ce956af",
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
          "id": "wid_eb66ad02eba6",
          "type": "chart",
          "title": "Inflation, consumer prices growth, 2015 to 2020",
          "state": "finalised",
          "width": "half",
          "row_version": 2,
          "schema_version": 1,
          "source_line": "Source: World Development Indicators (WDI), World Bank. Retrieved December 21, 2026.",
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
                    "claim": "clm_1086d54a9f63",
                    "display": "6.58",
                    "verified": true
                  },
                  {
                    "x": "2016",
                    "y": 6.29725,
                    "claim": "clm_1ed4e7f79469",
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
                    "claim": "clm_b20c22d5a4b4",
                    "display": "5.59",
                    "verified": true
                  },
                  {
                    "x": "2016",
                    "y": 5.706375,
                    "claim": "clm_9064b5551937",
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
        },
        "…"
      ]
    },
    "…"
  ],
  "claims": {
    "clm_1086d54a9f63": {
      "id": "clm_1086d54a9f63",
      "value": "6.582154",
      "unit": "Percentage change per annum",
      "indicator": "Inflation, consumer prices (annual % growth)",
      "economy": "Kenya",
      "period": "2015",
      "source": "Data360, public MCP endpoint"
    },
    "clm_1ed4e7f79469": {
      "id": "clm_1ed4e7f79469",
      "value": "6.29725",
      "unit": "Percentage change per annum",
      "indicator": "Inflation, consumer prices (annual % growth)",
      "economy": "Kenya",
      "period": "2016",
      "source": "Data360, public MCP endpoint"
    },
    "clm_e38715df6039": {
      "id": "clm_e38715df6039",
      "value": "8.00565",
      "unit": "Percentage change per annum",
      "indicator": "Inflation, consumer prices (annual % growth)",
      "economy": "Kenya",
      "period": "2017",
      "source": "Data360, public MCP endpoint"
    },
    "clm_ed555067d69c": {
      "id": "clm_ed555067d69c",
      "value": "4.689806",
      "unit": "Percentage change per annum",
      "indicator": "Inflation, consumer prices (annual % growth)",
      "economy": "Kenya",
      "period": "2018",
      "source": "Data360, public MCP endpoint"
    },
    "clm_3e68744eb3f0": {
      "id": "clm_3e68744eb3f0",
      "value": "5.239638",
      "unit": "Percentage change per annum",
      "indicator": "Inflation, consumer prices (annual % growth)",
      "economy": "Kenya",
      "period": "2019",
      "source": "Data360, public MCP endpoint"
    },
    "clm_fcd0db3f2601": {
      "id": "clm_fcd0db3f2601",
      "value": "5.405162",
      "unit": "Percentage change per annum",
      "indicator": "Inflation, consumer prices (annual % growth)",
      "economy": "Kenya",
      "period": "2020",
      "source": "Data360, public MCP endpoint"
    },
    "clm_b20c22d5a4b4": {
      "id": "clm_b20c22d5a4b4",
      "value": "5.589686",
      "unit": "Percentage change per annum",
      "indicator": "Inflation, consumer prices (annual % growth)",
      "economy": "Uganda",
      "period": "2015",
      "source": "Data360, public MCP endpoint"
    },
    "clm_9064b5551937": {
      "id": "clm_9064b5551937",
      "value": "5.706375",
      "unit": "Percentage change per annum",
      "indicator": "Inflation, consumer prices (annual % growth)",
      "economy": "Uganda",
      "period": "2016",
      "source": "Data360, public MCP endpoint"
    },
    "clm_38b572aab13b": {
      "id": "clm_38b572aab13b",
      "value": "5.209717",
      "unit": "Percentage change per annum",
      "indicator": "Inflation, consumer prices (annual % growth)",
      "economy": "Uganda",
      "period": "2017",
      "source": "Data360, public MCP endpoint"
    },
    "clm_c1b5ac4f0277": {
      "id": "clm_c1b5ac4f0277",
      "value": "2.616012",
      "unit": "Percentage change per annum",
      "indicator": "Inflation, consumer prices (annual % growth)",
      "economy": "Uganda",
      "period": "2018",
      "source": "Data360, public MCP endpoint"
    },
    "clm_6f837f553e4b": {
      "id": "clm_6f837f553e4b",
      "value": "2.867588",
      "unit": "Percentage change per annum",
      "indicator": "Inflation, consumer prices (annual % growth)",
      "economy": "Uganda",
      "period": "2019",
      "source": "Data360, public MCP endpoint"
    },
    "clm_6f411ce956af": {
      "id": "clm_6f411ce956af",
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
      "id": "ver_062c8c0f1845",
      "number": 1,
      "event": "generation_complete"
    },
    "created_at": "2026-12-21T15:56:07Z",
    "widget": {
      "id": "wid_eb66ad02eba6",
      "type": "chart",
      "title": "Inflation, consumer prices growth, 2015 to 2020",
      "state": "draft",
      "width": "half",
      "row_version": 1,
      "schema_version": 1,
      "source_line": "Source: World Development Indicators (WDI), World Bank. Retrieved December 21, 2026.",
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
                "claim": "clm_1086d54a9f63",
                "display": "6.58",
                "verified": true
              },
              {
                "x": "2016",
                "y": 6.29725,
                "claim": "clm_1ed4e7f79469",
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
                "claim": "clm_b20c22d5a4b4",
                "display": "5.59",
                "verified": true
              },
              {
                "x": "2016",
                "y": 5.706375,
                "claim": "clm_9064b5551937",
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
  }
]
```

**Errors**

- `404`: The ID names nothing, or it belongs to another author.
- `422`: The request is not valid. `errors` names each field.
- `503`: Data360 or the AI model gave no answer.
