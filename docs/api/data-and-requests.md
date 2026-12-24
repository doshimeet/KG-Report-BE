# Data and requests

The numbers behind every chart, and the reading of a request typed in words.

[All groups](README.md)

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
          "claim_id": "clm_b2af646c1f85"
        },
        {
          "year": 2016,
          "period": "2016",
          "value": 6.29725,
          "claim_id": "clm_2e064b683e99"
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
          "claim_id": "clm_571b95bbf4f6"
        },
        {
          "year": 2016,
          "period": "2016",
          "value": 5.706375,
          "claim_id": "clm_e3d34494870a"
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
  "retrieved_at": "2026-12-24T06:32:06Z",
  "query_id": "qry_75505d145238",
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
| `unresolved[].kind` | text | yes | one of `economy`, `indicator` |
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
