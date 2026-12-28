# Data and requests

The numbers behind every chart, and the reading of a request typed in words.

[All groups](README.md)

### `POST /data/compute`

**Works out new figures from values of the source: add, subtract, average, minimum, maximum, growth, share or rank.**

Every result has a claim of its own, which names the claims it came from. A missing value is never counted as zero: what is left out is
listed. What would have no meaning, such as adding two units, is answered with 422, and reason says why.

**Request body** (`application/json`)

| Field | Type | Required | What it is |
|---|---|---|---|
| `operation` | text | yes | What to work out. There is a fixed list, and no formula can be sent.; one of `add`, `subtract`, `average`, `minimum`, `maximum`, `growth`, `share`, `rank` |
| `claim_ids` | list of text or null | no | The values to work from: claims of your reports, or of your data queries. Send these or query. |
| `query` | DataQuery or null | no | A data query whose values are read and then worked with. |
| `query.indicators` | list of IndicatorKey | yes | The indicators to read, each as a database and an indicator ID (see GET /lookup/indicators). |
| `query.indicators[].database_id` | text | yes | max length `60`; pattern `^[A-Za-z0-9_.\-]{2,60}$` |
| `query.indicators[].indicator_id` | text | yes | max length `100`; pattern `^[A-Za-z0-9_.\-]{2,100}$` |
| `query.economies` | list of text | yes | Economy codes (ISO 3166 alpha-3 such as KEN, or a group code such as LIC). Name each once. |
| `query.period` | Period | yes | The first and the last year, both included. from_month and to_month narrow it to months, for the indicators that have monthly values. |
| `query.period.from` | integer | yes |  |
| `query.period.to` | integer | yes |  |
| `query.period.from_month` | integer or null | no |  |
| `query.period.to_month` | integer or null | no |  |
| `query.filters` | object or null | no | One value of a dimension, for example {"SEX": "_T"}. Left out, the totals. The values: GET /indicators/{database_id}/{indicator_id}/dimensions. |
| `query.latest_only` | true or false | no | true gives the last year with a value for each economy, for a key figure. |
| `across` | text or null | no |  |
| `over` | text or null | no |  |
| `order` | text or null | no |  |
| `first` | text or null | no |  |
| `second` | text or null | no |  |
| `chart` | text or null | no |  |

**Answer** `200` Successful Response

| Field | Type | Required | What it is |
|---|---|---|---|
| `id` | text | yes | The same for the same operation on the same values. |
| `type` | text | yes |  |
| `operation` | text | yes | one of `add`, `subtract`, `average`, `minimum`, `maximum`, `growth`, `share`, `rank` |
| `across` | text | yes | one of `series`, `periods` |
| `over` | text or null | yes |  |
| `order` | text or null | yes |  |
| `first` | Named or null | yes |  |
| `first.id` | text | yes |  |
| `first.name` | text | yes |  |
| `second` | Named or null | yes |  |
| `second.id` | text | yes |  |
| `second.name` | text | yes |  |
| `chart` | text or null | yes |  |
| `unit` | Coded | yes | The unit of the results. Growth of percentages is in percentage points. |
| `unit.code` | text | yes |  |
| `unit.name` | text | yes |  |
| `method` | text | yes | How a figure was worked out, in words. |
| `of` | list of Named | yes |  |
| `of[].id` | text | yes |  |
| `of[].name` | text | yes |  |
| `periods` | list of text | yes |  |
| `series` | list of ComputedSeries | yes |  |
| `series[].id` | text | yes |  |
| `series[].name` | text or null | yes |  |
| `series[].economy` | Coded or null | yes |  |
| `series[].economy.code` | text | yes |  |
| `series[].economy.name` | text | yes |  |
| `series[].points` | list of ComputedPoint | yes |  |
| `series[].points[].year` | integer | yes |  |
| `series[].points[].period` | text | yes |  |
| `series[].points[].value` | number | yes |  |
| `series[].points[].claim` | text | yes |  |
| `series[].points[].display` | text | yes |  |
| `series[].points[].verified` | true or false | yes |  |
| `missing` | list of LeftOut | yes | What was left out, and why: no-value, base-not-positive, or covers-less for a result that is given but covers fewer values. |
| `missing[].period` | text | yes |  |
| `missing[].series` | list of text | yes |  |
| `missing[].reason` | text | yes | one of `no-value`, `covers-less`, `base-not-positive` |
| `notes` | list of Note | yes |  |
| `notes[].code` | text | yes | one of `rates-added`, `includes-group` |
| `notes[].text` | text | yes |  |
| `inputs` | list of text | yes | Every claim that went into it. The claim of a result names its own inputs. |
| `citation` | text | yes |  |

**Example**

```sh
curl -X POST 'http://localhost:8000/api/v1/data/compute' \
  -H 'content-type: application/json' \
  -d '{"operation": "average", "claim_ids": ["clm_86b3f3650cfd", "clm_49cfed58c4d2", "…"]}'
```

Answer `200`:

```json
{
  "id": "cmp_bce9fb3a3b52",
  "type": "computation",
  "operation": "average",
  "across": "series",
  "over": null,
  "order": null,
  "first": null,
  "second": null,
  "chart": null,
  "unit": {
    "code": "PC_A",
    "name": "Percentage change per annum"
  },
  "method": "Mean of the values of the economies: their sum divided by how many there are.",
  "of": [
    {
      "id": "WB_WDI_FP_CPI_TOTL_ZG|KEN",
      "name": "Kenya"
    },
    {
      "id": "WB_WDI_FP_CPI_TOTL_ZG|UGA",
      "name": "Uganda"
    }
  ],
  "periods": [
    "2015",
    "2016",
    "…"
  ],
  "series": [
    {
      "id": "ser_8bf9fd591594",
      "name": null,
      "economy": null,
      "points": [
        {
          "year": 2015,
          "period": "2015",
          "value": 6.08592,
          "claim": "clm_aec03f412522",
          "display": "6.09",
          "verified": true
        },
        {
          "year": 2016,
          "period": "2016",
          "value": 6.0018125,
          "claim": "clm_3eb6e1814d05",
          "display": "6.00",
          "verified": true
        },
        "…"
      ]
    }
  ],
  "…": "4 more"
}
```

**Errors**

- `422`: The request is not valid. `errors` names each field.
- `503`: Data360 or the AI model gave no answer.

---

### `POST /data/estimate`

**About how many values a data query reads and how long that takes, without reading them.**

**Request body** (`application/json`)

| Field | Type | Required | What it is |
|---|---|---|---|
| `indicators` | list of IndicatorKey | yes | The indicators to read, each as a database and an indicator ID (see GET /lookup/indicators). |
| `indicators[].database_id` | text | yes | max length `60`; pattern `^[A-Za-z0-9_.\-]{2,60}$` |
| `indicators[].indicator_id` | text | yes | max length `100`; pattern `^[A-Za-z0-9_.\-]{2,100}$` |
| `economies` | list of text | yes | Economy codes (ISO 3166 alpha-3 such as KEN, or a group code such as LIC). Name each once. |
| `period` | Period | yes | The first and the last year, both included. from_month and to_month narrow it to months, for the indicators that have monthly values. |
| `period.from` | integer | yes |  |
| `period.to` | integer | yes |  |
| `period.from_month` | integer or null | no |  |
| `period.to_month` | integer or null | no |  |
| `filters` | object or null | no | One value of a dimension, for example {"SEX": "_T"}. Left out, the totals. The values: GET /indicators/{database_id}/{indicator_id}/dimensions. |
| `latest_only` | true or false | no | true gives the last year with a value for each economy, for a key figure. |

**Answer** `200` Successful Response

| Field | Type | Required | What it is |
|---|---|---|---|
| `indicators` | list of IndicatorEstimate | yes |  |
| `indicators[].database_id` | text | yes | max length `60`; pattern `^[A-Za-z0-9_.\-]{2,60}$` |
| `indicators[].indicator_id` | text | yes | max length `100`; pattern `^[A-Za-z0-9_.\-]{2,100}$` |
| `indicators[].values` | integer | yes | At most about this many values. Data360 does not say how many it holds, so the real number is often lower. |
| `indicators[].seconds` | integer | yes | About how long reading them takes, when none of them is kept from before. |
| `indicators[].background` | true or false | yes | true when it is too large to wait for. A report still reads it while it is made. |
| `indicators[].too_large` | true or false | yes | true when a report cannot hold that many. Ask for fewer economies or years. |
| `most_values` | integer | yes | The most values of one indicator a report can hold. |

**Example**

```sh
curl -X POST 'http://localhost:8000/api/v1/data/estimate' \
  -H 'content-type: application/json' \
  -d '{"indicators": [{"database_id": "WB_WDI", "indicator_id": "WB_WDI_FP_CPI_TOTL_ZG"}], "economies": ["KEN", "UGA"], "period": {"from": 2015, "to": 2020}}'
```

Answer `200`:

```json
{
  "indicators": [
    {
      "database_id": "WB_WDI",
      "indicator_id": "WB_WDI_FP_CPI_TOTL_ZG",
      "values": 12,
      "seconds": 1,
      "background": false,
      "too_large": false
    }
  ],
  "most_values": 5000
}
```

**Errors**

- `422`: The request is not valid. `errors` names each field.
- `503`: Data360 or the AI model gave no answer.

---

### `POST /data/query`

**The values of one or more indicators for some economies and years.**

Every point carries a claim ID.

A request with no values at all is answered with 200 and series: [].

**Request body** (`application/json`)

| Field | Type | Required | What it is |
|---|---|---|---|
| `indicators` | list of IndicatorKey | yes | The indicators to read, each as a database and an indicator ID (see GET /lookup/indicators). |
| `indicators[].database_id` | text | yes | max length `60`; pattern `^[A-Za-z0-9_.\-]{2,60}$` |
| `indicators[].indicator_id` | text | yes | max length `100`; pattern `^[A-Za-z0-9_.\-]{2,100}$` |
| `economies` | list of text | yes | Economy codes (ISO 3166 alpha-3 such as KEN, or a group code such as LIC). Name each once. |
| `period` | Period | yes | The first and the last year, both included. from_month and to_month narrow it to months, for the indicators that have monthly values. |
| `period.from` | integer | yes |  |
| `period.to` | integer | yes |  |
| `period.from_month` | integer or null | no |  |
| `period.to_month` | integer or null | no |  |
| `filters` | object or null | no | One value of a dimension, for example {"SEX": "_T"}. Left out, the totals. The values: GET /indicators/{database_id}/{indicator_id}/dimensions. |
| `latest_only` | true or false | no | true gives the last year with a value for each economy, for a key figure. |

**Answer** `200` Successful Response

| Field | Type | Required | What it is |
|---|---|---|---|
| `series` | list of DataSeries | yes | One series for each indicator and economy that has values. Every point carries a claim ID. |
| `series[].indicator` | DataIndicator | yes |  |
| `series[].indicator.database_id` | text | yes |  |
| `series[].indicator.id` | text | yes |  |
| `series[].indicator.name` | text | yes |  |
| `series[].economy` | Coded | yes |  |
| `series[].economy.code` | text | yes |  |
| `series[].economy.name` | text | yes |  |
| `series[].unit` | text or null | yes |  |
| `series[].points` | list of DataPoint | yes |  |
| `series[].points[].year` | integer | yes | The year of the value. |
| `series[].points[].period` | text | yes | The period as the source has it: 2023, 2023-Q4 or 2023-12. |
| `series[].points[].value` | number | yes | The value as a number, multiplied by its unit multiplier. |
| `series[].points[].claim_id` | text | yes | The claim of this value: GET /claims/{id} gives its source, the date it was fetched and the method. |
| `coverage` | list of EconomyCoverage | yes | The first and the last year with a value inside the period, for each economy that has one. |
| `coverage[].economy` | text | yes |  |
| `coverage[].from` | integer | yes |  |
| `coverage[].to` | integer | yes |  |
| `missing` | list of MissingYears | yes | The years of the period without a value. A gap is never drawn as zero. |
| `missing[].economy` | text | yes |  |
| `missing[].years` | list of integer | yes |  |
| `citation` | text | yes | How to cite the database. |
| `source_url` | text | yes | The Data360 page of the first indicator. |
| `retrieved_at` | text | yes | When the newest value was fetched from Data360. |
| `query_id` | text | yes | Names this query. The claims of its points belong to it. |
| `stale` | true or false | no | true when Data360 answered from its snapshot, so the values may be out of date. |

**Example**

```sh
curl -X POST 'http://localhost:8000/api/v1/data/query' \
  -H 'content-type: application/json' \
  -d '{"indicators": [{"database_id": "WB_WDI", "indicator_id": "WB_WDI_FP_CPI_TOTL_ZG"}], "economies": ["KEN", "UGA"], "period": {"from": 2015, "to": 2020}}'
```

Answer `200`:

```json
{
  "series": [
    {
      "indicator": {
        "database_id": "WB_WDI",
        "id": "WB_WDI_FP_CPI_TOTL_ZG",
        "name": "Inflation, consumer prices (annual % growth)"
      },
      "economy": {
        "code": "KEN",
        "name": "Kenya"
      },
      "unit": "%",
      "points": [
        {
          "year": 2015,
          "period": "2015",
          "value": 6.582154,
          "claim_id": "clm_86b3f3650cfd"
        },
        {
          "year": 2016,
          "period": "2016",
          "value": 6.29725,
          "claim_id": "clm_49cfed58c4d2"
        },
        "…"
      ]
    },
    {
      "indicator": {
        "database_id": "WB_WDI",
        "id": "WB_WDI_FP_CPI_TOTL_ZG",
        "name": "Inflation, consumer prices (annual % growth)"
      },
      "economy": {
        "code": "UGA",
        "name": "Uganda"
      },
      "unit": "%",
      "points": [
        {
          "year": 2015,
          "period": "2015",
          "value": 5.589686,
          "claim_id": "clm_ae557a3adb2a"
        },
        {
          "year": 2016,
          "period": "2016",
          "value": 5.706375,
          "claim_id": "clm_4238c5362f48"
        },
        "…"
      ]
    }
  ],
  "coverage": [
    {
      "economy": "KEN",
      "from": 2015,
      "to": 2020
    },
    {
      "economy": "UGA",
      "from": 2015,
      "to": 2020
    }
  ],
  "missing": [],
  "citation": "World Bank, World Development Indicators (2026).",
  "source_url": "https://data360.worldbank.org/en/indicator/WB_WDI_FP_CPI_TOTL_ZG",
  "retrieved_at": "2026-12-25T02:20:43Z",
  "query_id": "qry_ffd6744b0dd1",
  "stale": false
}
```

**Errors**

- `422`: The request is not valid. `errors` names each field.
- `503`: Data360 or the AI model gave no answer.

---

### `POST /requests/correct`

**Has the AI model correct the spelling of what was typed into the text boxes of a request.**

available is false when no model is set up, AI work is stopped, the allowance is used up or the model gave no answer.
The texts then come back as they were sent, and the author goes on with them. on_topic is false when the text named request
asks for something other than a data report, and null when nothing was judged.
report_type is the type that suits the request, or null.

**Request body** (`application/json`)

| Field | Type | Required | What it is |
|---|---|---|---|
| `texts` | Texts | yes |  |

**Answer** `200` Successful Response

| Field | Type | Required | What it is |
|---|---|---|---|
| `available` | true or false | yes |  |
| `texts` | Texts | yes |  |
| `on_topic` | true or false or null | no |  |
| `report_type` | text or null | no |  |

**Example**

```sh
curl -X POST 'http://localhost:8000/api/v1/requests/correct' \
  -H 'content-type: application/json' \
  -d '{"texts": {"request": "Compair inflation in Kenya and Uganda", "audience": "Policy peers"}}'
```

Answer `200`:

```json
{
  "available": false,
  "texts": {
    "request": "Compair inflation in Kenya and Uganda",
    "audience": "Policy peers"
  },
  "on_topic": null,
  "report_type": null
}
```

**Errors**

- `422`: The request is not valid. `errors` names each field.
- `503`: Data360 or the AI model gave no answer.

---

### `POST /requests/parse`

**Turns the conversation so far into the fields of a request, or says what is still missing.**

It asks for the economies first, then the indicators, then the years. A name that matches nothing is listed as unresolved
and never guessed. The words are matched against Data360's own lists, and no AI model reads them.

**Request body** (`application/json`)

| Field | Type | Required | What it is |
|---|---|---|---|
| `messages` | list of ChatLine | yes | The conversation so far, oldest first. Later answers fill the gaps the first message left. |
| `messages[].role` | text | yes | one of `user`, `assistant` |
| `messages[].text` | text | yes | max length `4000` |
| `context` | ParseContext or null | no | The report the chat sits beside. Its economies and years hold until the person names others. |
| `context.economies` | list of text | no |  |
| `context.period` | Period or null | no |  |
| `context.period.from` | integer | yes |  |
| `context.period.to` | integer | yes |  |
| `context.period.from_month` | integer or null | no |  |
| `context.period.to_month` | integer or null | no |  |

**Answer** `200` Successful Response

| Field | Type | Required | What it is |
|---|---|---|---|
| `complete` | true or false | yes | true when the economies, the indicators and the years are all known. |
| `fields` | ParseFields | yes |  |
| `fields.economies` | list of ParseEconomy | yes |  |
| `fields.economies[].code` | text | yes |  |
| `fields.economies[].name` | text | yes |  |
| `fields.indicators` | list of ParseIndicator | yes |  |
| `fields.indicators[].database_id` | text | yes |  |
| `fields.indicators[].id` | text | yes |  |
| `fields.indicators[].name` | text | yes |  |
| `fields.period` | Period or null | yes |  |
| `fields.period.from` | integer | yes |  |
| `fields.period.to` | integer | yes |  |
| `fields.period.from_month` | integer or null | no |  |
| `fields.period.to_month` | integer or null | no |  |
| `question` | ParseQuestion or null | no | What to ask next while the request is incomplete: economies first, then indicators, then years. |
| `question.topic` | text | yes | one of `economies`, `indicators`, `period` |
| `question.suggestions` | list of text | yes |  |
| `question.unclear` | true or false | yes | true when the last message added nothing readable, so the same question is asked again. |
| `assumed` | list of text | no | The topics the person left to the assistant ("you choose"). |
| `from_report` | list of text | no | The topics taken from the report the chat sits beside. |
| `limited` | true or false | no | true when the years were cut to those the indicators have values for. |
| `unresolved` | list of Unresolved | no | Names that matched nothing in Data360. They are never guessed. |
| `unresolved[].type` | text | yes | one of `economy`, `indicator` |
| `unresolved[].name` | text | yes |  |

**Example**

```sh
curl -X POST 'http://localhost:8000/api/v1/requests/parse' \
  -H 'content-type: application/json' \
  -d '{"messages": [{"role": "user", "text": "Compare inflation in Kenya and Uganda"}]}'
```

Answer `200`:

```json
{
  "complete": false,
  "fields": {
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
  "question": {
    "topic": "period",
    "suggestions": [
      "2016 to 2025",
      "Last 10 years",
      "…"
    ],
    "unclear": false
  },
  "assumed": [],
  "from_report": [],
  "limited": false,
  "unresolved": []
}
```

**Errors**

- `422`: The request is not valid. `errors` names each field.
- `503`: Data360 or the AI model gave no answer.

---

### `POST /requests/suggestions`

**Suggests widgets for a request from what it asks and how much data each indicator has.**

For the Widgets step of the guided form.

Each is of one theme: figures with tables, several texts, or a map with its values. available is false when the AI model cannot be
used or gave no usable answer. Nothing is stored.

**Request body** (`application/json`)

| Field | Type | Required | What it is |
|---|---|---|---|
| `request` | text | no | max length `2000` |
| `audience` | text | no | max length `300` |
| `economies` | list of text | yes |  |
| `period` | Period or null | no |  |
| `period.from` | integer | yes |  |
| `period.to` | integer | yes |  |
| `period.from_month` | integer or null | no |  |
| `period.to_month` | integer or null | no |  |
| `data` | list of DataHeld | yes |  |
| `data[].indicator` | text | yes | min length `1`; max length `300` |
| `data[].values` | integer | yes | min `0.0` |
| `data[].economies` | integer | yes | min `0.0` |
| `data[].years` | integer | yes | min `0.0` |

**Answer** `200` Successful Response

| Field | Type | Required | What it is |
|---|---|---|---|
| `available` | true or false | yes |  |
| `widgets` | list of FormSuggestion | yes |  |
| `widgets[].theme` | text | yes | one of `figures`, `text`, `map` |
| `widgets[].title` | text | yes |  |
| `widgets[].elements` | list of FormElement | yes |  |
| `widgets[].elements[].type` | text | yes | one of `kpi`, `narrative`, `chart`, `table`, `map`, `image` |
| `widgets[].elements[].chart_type` | text or null | no |  |
| `widgets[].elements[].figures` | text or null | no |  |
| `widgets[].elements[].topic` | text or null | no |  |
| `widgets[].elements[].indicator` | text or null | no |  |

**Example**

```sh
curl -X POST 'http://localhost:8000/api/v1/requests/suggestions' \
  -H 'content-type: application/json' \
  -d '{"request": "Inflation in Kenya and Uganda", "audience": "Policy peers", "economies": ["Kenya", "Uganda"], "period": {"from": 2015, "to": 2020}, "data": [{"indicator": "Inflation", "values": 12, "economies": 2, "years": 6}]}'
```

Answer `200`:

```json
{
  "available": false,
  "widgets": []
}
```

**Errors**

- `422`: The request is not valid. `errors` names each field.
- `503`: Data360 or the AI model gave no answer.

---

### `POST /requests/widgets`

**Changes the widgets and the scope of a request as the author asks in words.**

For the Widgets step of the guided form.

The answers of the form are sent as they are and come back changed, with what was done in text. Nothing is stored. The AI model
reads the words when it can be used (available is true then). Plain code reads the common requests otherwise.

**Request body** (`application/json`)

| Field | Type | Required | What it is |
|---|---|---|---|
| `economies` | list of ParseEconomy | yes |  |
| `economies[].code` | text | yes |  |
| `economies[].name` | text | yes |  |
| `indicators` | list of text | yes |  |
| `period` | Period or null | no |  |
| `period.from` | integer | yes |  |
| `period.to` | integer | yes |  |
| `period.from_month` | integer or null | no |  |
| `period.to_month` | integer or null | no |  |
| `widgets` | list of FormWidget | no |  |
| `widgets[].id` | text or null | no |  |
| `widgets[].title` | text | no | max length `200` |
| `widgets[].elements` | list of FormElement | no |  |
| `widgets[].elements[].type` | text | yes | one of `kpi`, `narrative`, `chart`, `table`, `map`, `image` |
| `widgets[].elements[].chart_type` | text or null | no |  |
| `widgets[].elements[].figures` | text or null | no |  |
| `widgets[].elements[].topic` | text or null | no |  |
| `widgets[].elements[].indicator` | text or null | no |  |
| `text` | text | yes | min length `1`; max length `1000` |
| `request` | text | no | max length `2000` |

**Answer** `200` Successful Response

| Field | Type | Required | What it is |
|---|---|---|---|
| `economies` | list of ParseEconomy | yes |  |
| `economies[].code` | text | yes |  |
| `economies[].name` | text | yes |  |
| `indicators` | list of text | yes |  |
| `period` | Period or null | no |  |
| `period.from` | integer | yes |  |
| `period.to` | integer | yes |  |
| `period.from_month` | integer or null | no |  |
| `period.to_month` | integer or null | no |  |
| `widgets` | list of FormWidget | no |  |
| `widgets[].id` | text or null | no |  |
| `widgets[].title` | text | no | max length `200` |
| `widgets[].elements` | list of FormElement | no |  |
| `widgets[].elements[].type` | text | yes | one of `kpi`, `narrative`, `chart`, `table`, `map`, `image` |
| `widgets[].elements[].chart_type` | text or null | no |  |
| `widgets[].elements[].figures` | text or null | no |  |
| `widgets[].elements[].topic` | text or null | no |  |
| `widgets[].elements[].indicator` | text or null | no |  |
| `available` | true or false | yes |  |
| `changed` | true or false | yes |  |
| `text` | text | yes |  |

**Example**

```sh
curl -X POST 'http://localhost:8000/api/v1/requests/widgets' \
  -H 'content-type: application/json' \
  -d '{"text": "Add a map of inflation", "request": "Inflation in Kenya and Uganda", "economies": [{"code": "KEN", "name": "Kenya"}, {"code": "UGA", "name": "Uganda"}], "indicators": ["Inflation"], "period": {"from": 2015, "to": 2020}, "widgets": [{"id": "a", "title": "", "elements": [{"type": "chart", "chart_type": "line", "indicator": "Inflation"}]}]}'
```

Answer `200`:

```json
{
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
    "Inflation"
  ],
  "period": {
    "from": 2015,
    "to": 2020
  },
  "widgets": [
    {
      "id": "a",
      "title": "",
      "elements": [
        {
          "type": "chart",
          "chart_type": "line",
          "figures": null,
          "topic": null,
          "indicator": "Inflation"
        }
      ]
    },
    {
      "id": null,
      "title": "",
      "elements": [
        {
          "type": "map",
          "chart_type": null,
          "figures": null,
          "topic": null,
          "indicator": "Inflation"
        }
      ]
    }
  ],
  "available": false,
  "changed": true,
  "text": "Added a widget with a map of Inflation."
}
```

**Errors**

- `422`: The request is not valid. `errors` names each field.
- `503`: Data360 or the AI model gave no answer.
