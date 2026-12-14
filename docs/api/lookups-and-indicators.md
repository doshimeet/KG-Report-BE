# Lookups and indicators

Economies and indicators of Data360: search, details, dimensions and coverage.

[All groups](README.md)

### `GET /indicators/{database_id}/{indicator_id}`

**What Data360 says about one indicator: unit, definition, methodology, source, licence and how to cite it.**

**Parameters**

| Name | Type (where) | Required | What it is |
|---|---|---|---|
| `database_id` | text (path) | yes |  |
| `indicator_id` | text (path) | yes |  |

**Answer** `200` Successful Response

| Field | Type | Required | What it is |
|---|---|---|---|
| `database` | Named | yes |  |
| `database.id` | text | yes |  |
| `database.name` | text | yes |  |
| `id` | text | yes |  |
| `name` | text | yes |  |
| `unit` | text or null | yes | The unit of measurement. |
| `definition` | text or null | yes |  |
| `methodology` | text or null | yes |  |
| `source_organisation` | text or null | yes |  |
| `citation` | text | yes | How to cite the indicator. |
| `source_url` | text | yes |  |
| `license` | text or null | yes |  |
| `last_updated` | text or null | yes |  |
| `stale` | true or false | yes | true when Data360 answered from its snapshot, so the text may be out of date. |

**Example**

```sh
curl -X GET 'http://localhost:8000/api/v1/indicators/<database_id>/<indicator_id>'
```

Answer `200`:

```json
{
  "database": {
    "id": "WB_WDI",
    "name": "World Development Indicators (WDI)"
  },
  "id": "WB_WDI_FP_CPI_TOTL_ZG",
  "name": "Inflation, consumer prices (annual % growth)",
  "unit": "%",
  "definition": "Inflation as measured by the consumer price index reflects the annual percentage change in the cost to the average consumer of acquiring a basket of goods an…",
  "methodology": "Consumer Prices Indices are compiled in accordance with international standards: Consumer Price Index Manual, 2020 or 2004 version. Specific information on h…",
  "source_organisation": "International Monetary Fund (IMF)",
  "citation": "World Bank, World Development Indicators (2026) Inflation, consumer prices (annual % growth).",
  "source_url": "https://data360.worldbank.org/en/indicator/WB_WDI_FP_CPI_TOTL_ZG",
  "license": "CC BY-4.0",
  "last_updated": "2026-07-01",
  "stale": false
}
```

**Errors**

- `404`: The ID names nothing, or it belongs to another author.
- `422`: The request is not valid. `errors` names each field.
- `503`: Data360 or the AI model gave no answer.

---

### `GET /indicators/{database_id}/{indicator_id}/coverage`

**The first and the last year with a value, for each economy named (codes, separated by commas).**

**Parameters**

| Name | Type (where) | Required | What it is |
|---|---|---|---|
| `database_id` | text (path) | yes |  |
| `indicator_id` | text (path) | yes |  |
| `economies` | text (query) | yes |  |

**Answer** `200` Successful Response

| Field | Type | Required | What it is |
|---|---|---|---|
| `coverage` | list of EconomyCoverage | yes |  |
| `coverage[].economy` | text | yes |  |
| `coverage[].from` | integer | yes |  |
| `coverage[].to` | integer | yes |  |

**Example**

```sh
curl -X GET 'http://localhost:8000/api/v1/indicators/<database_id>/<indicator_id>/coverage?economies=KEN,UGA'
```

Answer `200`:

```json
{
  "coverage": [
    {
      "economy": "KEN",
      "from": 1960,
      "to": 2024
    },
    {
      "economy": "UGA",
      "from": 1994,
      "to": 2024
    }
  ]
}
```

**Errors**

- `404`: The ID names nothing, or it belongs to another author.
- `422`: The request is not valid. `errors` names each field.
- `503`: Data360 or the AI model gave no answer.

---

### `GET /indicators/{database_id}/{indicator_id}/dimensions`

**The dimensions an indicator is split by, and the values of each.**

A value goes into the filters of a data query.

**Parameters**

| Name | Type (where) | Required | What it is |
|---|---|---|---|
| `database_id` | text (path) | yes |  |
| `indicator_id` | text (path) | yes |  |

**Answer** `200` Successful Response

A list of:

| Field | Type | Required | What it is |
|---|---|---|---|
| `field_name` | text | yes |  |
| `label_name` | text or null | no |  |
| `count` | integer or null | no |  |
| `sample` | list of text or null | no |  |
| `field_value` | list of text or null | no |  |

**Example**

```sh
curl -X GET 'http://localhost:8000/api/v1/indicators/<database_id>/<indicator_id>/dimensions'
```

Answer `200`:

```json
[
  {
    "field_name": "REF_AREA",
    "label_name": "REF_AREA",
    "count": 241,
    "sample": [
      "ABW",
      "AFE",
      "…"
    ],
    "field_value": null
  },
  {
    "field_name": "UNIT_MEASURE",
    "label_name": "UNIT_MEASURE",
    "count": null,
    "sample": null,
    "field_value": [
      "PC_A"
    ]
  },
  "…"
]
```

**Errors**

- `404`: The ID names nothing, or it belongs to another author.
- `422`: The request is not valid. `errors` names each field.
- `503`: Data360 or the AI model gave no answer.

---

### `GET /lookup/economies`

**Find Economies.**

**Parameters**

| Name | Type (where) | Required | What it is |
|---|---|---|---|
| `q` | text (query) | yes |  |
| `source` | text or null (query) | no |  |

**Answer** `200` Successful Response

A list of:

| Field | Type | Required | What it is |
|---|---|---|---|
| `code` | text | yes |  |
| `name` | text | yes |  |
| `is_group` | true or false | yes |  |
| `score` | integer | yes |  |
| `members` | list of Coded or null | no | The economies of a group. null for an economy and for a group Data360 did not expand. |
| `members.code` | text | yes |  |
| `members.name` | text | yes |  |

**Example**

```sh
curl -X GET 'http://localhost:8000/api/v1/lookup/economies?q=kenya'
```

Answer `200`:

```json
[
  {
    "code": "KEN",
    "name": "Kenya",
    "is_group": false,
    "score": 100,
    "members": null
  },
  {
    "code": "KenyaPow",
    "name": "Kenya Power and Lighting Company (Kenya Pow)",
    "is_group": false,
    "score": 95,
    "members": null
  },
  "…"
]
```

**Errors**

- `422`: The request is not valid. `errors` names each field.
- `503`: Data360 or the AI model gave no answer.

---

### `GET /lookup/indicators`

**Find Indicators.**

**Parameters**

| Name | Type (where) | Required | What it is |
|---|---|---|---|
| `q` | text (query) | yes |  |
| `economy` | text or null (query) | no |  |
| `source` | text or null (query) | no |  |

**Answer** `200` Successful Response

A list of:

| Field | Type | Required | What it is |
|---|---|---|---|
| `database` | Named | yes |  |
| `database.id` | text | yes |  |
| `database.name` | text | yes |  |
| `id` | text | yes |  |
| `name` | text | yes |  |
| `description` | text or null | no |  |
| `unit` | text or null | no | null in a search. See GET /indicators/{database_id}/{indicator_id}. |
| `periodicity` | text or null | yes |  |
| `years` | text or null | yes |  |
| `available` | true or false or null | yes | Whether the economy asked about has values. null when no economy was named. |
| `available_years` | YearSpan or null | no | The years that economy has values for. |
| `available_years.from` | integer | yes |  |
| `available_years.to` | integer | yes |  |
| `dimensions` | list of text or null | no |  |

**Example**

```sh
curl -X GET 'http://localhost:8000/api/v1/lookup/indicators?q=inflation&economy=KEN'
```

Answer `200`:

```json
[
  {
    "database": {
      "id": "WB_MPO",
      "name": "Macro Poverty Outlook"
    },
    "id": "FPCPITOTL",
    "name": "Inflation Rate",
    "description": "Please refer to: https://mtimodelling.worldbank.org/resources/MTI_Macro_Econometric_Model.pdf",
    "unit": null,
    "periodicity": "Annual",
    "years": "1981-2028",
    "available": true,
    "available_years": {
      "from": 1981,
      "to": 2028
    },
    "dimensions": null
  },
  {
    "database": {
      "id": "FAO_CP",
      "name": "Consumer Price Indices"
    },
    "id": "FAO_CP_23014",
    "name": "Food price inflation",
    "description": "Inflation is measured in terms of the annual growth rate and in index, 2015 base year.",
    "unit": null,
    "periodicity": "Monthly",
    "years": "2001-01-2026-03",
    "available": true,
    "available_years": null,
    "dimensions": null
  },
  "…"
]
```

**Errors**

- `422`: The request is not valid. `errors` names each field.
- `503`: Data360 or the AI model gave no answer.
