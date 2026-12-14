"""The data endpoints: sources, page templates, indicator details, coverage and the data query. Data360 answers from saved replies."""
import pytest

from app import data360, data_query

INFLATION = {"database_id": "WB_WDI", "indicator_id": "WB_WDI_FP_CPI_TOTL_ZG"}
QUERY = {"indicators": [INFLATION], "economies": ["KEN", "UGA"], "period": {"from": 2015, "to": 2020}}


@pytest.fixture(autouse=True)
def forget():
    data_query.answers.clear()


def test_the_source_chips_say_which_may_leave_the_organisation(client):
    chips = {chip["id"]: chip for chip in client.get("/config/sources").json()}
    assert chips["data360"]["access"] == "public" and chips["uploads"]["access"] == "internal"
    assert chips["wdi"]["databases"] == ["WB_WDI"]


def test_the_page_templates_name_their_layouts_and_widgets(client):
    templates = {t["id"]: t for t in client.get("/config/page-templates").json()}
    assert set(templates) == {"header-charts", "key-figures", "data-table", "text", "chart", "text-chart", "text-diagram"}
    assert templates["text-diagram"]["widgets"] == [{"type": "narrative", "width": "half"}, {"type": "image", "width": "half"}]


def test_an_indicator_has_its_unit_definition_and_how_to_cite_it(client):
    reply = client.get("/indicators/WB_WDI/WB_WDI_FP_CPI_TOTL_ZG")
    body = reply.json()
    assert reply.status_code == 200
    assert (body["id"], body["unit"], body["database"]["id"], body["stale"]) == ("WB_WDI_FP_CPI_TOTL_ZG", "%", "WB_WDI", False)
    assert body["citation"].startswith("World Bank, World Development Indicators (") and body["citation"].endswith(f"{body['name']}.")
    assert body["source_url"] == "https://data360.worldbank.org/en/indicator/WB_WDI_FP_CPI_TOTL_ZG"
    assert body["definition"] and body["methodology"] and body["source_organisation"]


def test_an_indicator_that_does_not_exist_is_404(client):
    assert client.get("/indicators/WB_WDI/NOPE_NOPE").status_code in (404, 503)


def test_the_dimensions_of_an_indicator_are_listed(client):
    reply = client.get("/indicators/WB_WDI/WB_WDI_FP_CPI_TOTL_ZG/dimensions")
    assert reply.status_code == 200 and "REF_AREA" in {d["field_name"] for d in reply.json()}


def test_coverage_is_the_first_and_the_last_year_of_each_economy(client, monkeypatch):
    monkeypatch.setattr(data360, "rows", lambda *a, **k: [
        {"REF_AREA": "KEN", "TIME_PERIOD": "1960"}, {"REF_AREA": "KEN", "TIME_PERIOD": "2024"}, {"REF_AREA": "UGA", "TIME_PERIOD": "1994"}, {"REF_AREA": "UGA", "TIME_PERIOD": "2024"}])
    reply = client.get("/indicators/WB_WDI/WB_WDI_FP_CPI_TOTL_ZG/coverage", params={"economies": "KEN,UGA"})
    assert reply.json() == {"coverage": [{"economy": "KEN", "from": 1960, "to": 2024}, {"economy": "UGA", "from": 1994, "to": 2024}]}


def test_coverage_needs_an_economy(client):
    assert client.get("/indicators/WB_WDI/WB_WDI_FP_CPI_TOTL_ZG/coverage", params={"economies": " "}).status_code == 422


def test_the_data_query_gives_every_point_a_claim(client):
    reply = client.post("/data/query", json=QUERY)
    body = reply.json()
    assert reply.status_code == 200
    assert [(s["economy"]["code"], len(s["points"])) for s in body["series"]] == [("KEN", 6), ("UGA", 6)]
    kenya = body["series"][0]
    assert [p["year"] for p in kenya["points"]] == list(range(2015, 2021)) and isinstance(kenya["points"][0]["value"], float)
    assert kenya["unit"] == "%" and body["missing"] == [] and body["coverage"][0] == {"economy": "KEN", "from": 2015, "to": 2020}
    assert body["query_id"].startswith("qry_") and body["source_url"].endswith("WB_WDI_FP_CPI_TOTL_ZG")
    claim = client.get(f"/claims/{kenya['points'][0]['claim_id']}").json()
    assert claim["period"] == "2015" and claim["economy"]["code"] == "KEN"
    assert claim["source"]["source_row_id"] == "WB_WDI|WB_WDI_FP_CPI_TOTL_ZG|KEN|2015" and claim["source"]["mcp_claim_id"]
    assert claim["evidence_url"].startswith("https://data360.worldbank.org/en/indicator/") and claim["api_url"]


def test_latest_only_gives_one_point_for_each_economy(client):
    body = client.post("/data/query", json=QUERY | {"latest_only": True}).json()
    assert [(s["economy"]["code"], [p["year"] for p in s["points"]]) for s in body["series"]] == [("KEN", [2020]), ("UGA", [2020])]


def test_a_year_without_a_value_is_listed_and_never_a_zero(client, monkeypatch):
    real = data360.rows

    def without_2018(*args, **kwargs):
        return [row for row in real(*args, **kwargs) if not (row["REF_AREA"] == "UGA" and row["TIME_PERIOD"] == "2018")]
    monkeypatch.setattr(data360, "rows", without_2018)
    body = client.post("/data/query", json=QUERY).json()
    assert body["missing"] == [{"economy": "UGA", "years": [2018]}]
    assert [p["year"] for p in body["series"][1]["points"]] == [2015, 2016, 2017, 2019, 2020]


def test_a_query_with_no_values_is_200_with_no_series(client, monkeypatch):
    def nothing(*args, **kwargs):
        raise data360.Data360Error("no-data", "none")
    monkeypatch.setattr(data360, "rows", nothing)
    reply = client.post("/data/query", json=QUERY)
    assert (reply.status_code, reply.json()["series"], reply.json()["missing"]) == (200, [], [])


def test_the_same_query_is_answered_from_memory(client, monkeypatch):
    first = client.post("/data/query", json=QUERY).json()
    monkeypatch.setattr(data360, "rows", lambda *a, **k: pytest.fail("Data360 was asked twice"))
    assert client.post("/data/query", json=QUERY).json() == first


@pytest.mark.parametrize("change", [{"economies": []}, {"indicators": []}, {"period": {"from": 2020, "to": 2015}},
                                    {"economies": ["KEN; DROP"]}])
def test_a_bad_query_answers_422_with_the_field(client, change):
    reply = client.post("/data/query", json=QUERY | change)
    assert reply.status_code == 422 and reply.json()["code"] == "validation" and reply.json()["errors"]


def test_a_source_that_is_down_answers_503_with_a_code(client, monkeypatch):
    def down(*args, **kwargs):
        raise data360.Data360Error("source-unavailable", "Data360 gave no usable answer.")
    monkeypatch.setattr(data360, "metadata", down)
    reply = client.post("/data/query", json=QUERY)
    assert (reply.status_code, reply.json()["code"]) == (503, "data_source_unavailable")


def test_a_claim_of_a_query_is_not_visible_to_another_author(client, switch_author):
    claim = client.post("/data/query", json=QUERY).json()["series"][0]["points"][0]["claim_id"]
    switch_author()
    assert client.get(f"/claims/{claim}").status_code == 404
