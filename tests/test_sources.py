"""Sources: a report draws on the sources named in config/sources.json, and a second one plugs in beside Data360."""
import hashlib

import pytest

from app import catalog, data360, sources
from app.errors import Failure
from app.schemas import Source


class Rain:
    """A source with one indicator, as small as a source can be."""
    ABOUT = {"name": "Rainfall (mm)", "measurement_unit": "mm", "periodicity": "Annual"}

    @staticmethod
    def economies(text):
        return [{"code": "ATL", "name": "Atlantis", "is_group": False, "score": 100}]

    @staticmethod
    def indicators(text, economy=None):
        return [{"database": {"id": "WEATHER", "name": "Weather"}, "id": "RAIN", "name": "Rainfall (mm)",
                 "periodicity": "Annual", "years": "2019-2023", "available": None}]

    @staticmethod
    def indicator(database, id):
        if id != "RAIN":
            raise Failure("indicator-not-found", f"The weather source has no indicator {id}.")
        return Rain.ABOUT

    @staticmethod
    def claims(about, economies, first, last):
        return [{
            "id": f"clm_rain_{code}_{year}", "origin": "platform_from_source", "kind": "observed",
            "value": str(900 + year - first), "unit": {"code": "MM", "name": "mm"}, "multiplier": 0,
            "observation_status": None, "indicator": {"id": "RAIN", "name": about["name"]},
            "database": {"id": "WEATHER", "name": "Weather"}, "economy": {"code": code, "name": "Atlantis"},
            "period": str(year), "disaggregations": {},
            "source": {"id": "rain", "name": "Weather office", "version": None, "source_row_id": f"{code}-{year}"},
            "retrieved_at": "2026-11-21T10:00:00Z",
            "fingerprint": "sha256:" + hashlib.sha256(f"{code}{year}".encode()).hexdigest(),
            "evidence_url": "https://weather.example/rain", "methodology": "Gauges.", "license": None,
        } for code in economies for year in range(first, last + 1)]


@pytest.fixture
def rain(monkeypatch):
    """Plugs the second source in, the way an entry in the file and a module do."""
    entry = Source(id="rain", name="Weather office", module="tests.test_sources", enabled=True)
    monkeypatch.setattr(catalog, "SOURCES", catalog.SOURCES + [entry])
    monkeypatch.setitem(sources.MODULES, "rain", Rain)


def test_the_sources_equal_the_example(client, example):
    assert client.get("/sources").json() == example("sources")


def test_a_report_drawn_from_a_second_source(client, run_jobs, intake_request, rain):
    intake_request["intake"] |= {"economies": ["ATL"], "indicators": [{"source": "rain", "database": "WEATHER", "id": "RAIN"}]}
    report = client.post("/reports", json=intake_request).json()
    assert report["intake"]["indicators"] == [{"source": "rain", "database": "WEATHER", "id": "RAIN"}]
    for step in ("outline", "generate"):
        client.post(f"/reports/{report['id']}/{step}")
        run_jobs()
    report = client.get(f"/reports/{report['id']}").json()
    widgets = {widget["type"]: widget for widget in report["pages"][0]["widgets"]}
    assert {widget["state"] for widget in widgets.values()} == {"draft"}
    assert widgets["kpi"]["title"] == "Rainfall in 2023" and widgets["kpi"]["content"]["items"][0]["unit"] == "mm"
    assert widgets["kpi"]["content"]["items"][0]["value"]["display"] == "904.00"
    assert widgets["chart"]["plan"]["indicator"] == {"source": "rain", "database": "WEATHER", "id": "RAIN", "name": "Rainfall (mm)"}
    assert report["verified"]["n"] == report["verified"]["m"] > 0
    claim = client.get(f"/claims/{widgets['kpi']['content']['items'][0]['value']['claim']}").json()
    assert claim["source"]["id"] == "rain" and claim["verdict"]["status"] == "verified"


def test_a_lookup_goes_to_the_source_it_names(client, rain):
    assert client.get("/sources").json()[-1] == {"id": "rain", "name": "Weather office"}
    assert client.get("/lookup/economies", params={"q": "atl", "source": "rain"}).json()[0]["code"] == "ATL"
    assert client.get("/lookup/indicators", params={"q": "rain", "source": "rain"}).json()[0]["id"] == "RAIN"
    # With no source named, the first one of the file answers.
    assert client.get("/lookup/economies", params={"q": "kenya"}).json()[0]["code"] == "KEN"


def test_a_source_that_is_unknown_or_switched_off_is_refused(client, intake_request, rain, monkeypatch):
    refused = client.get("/lookup/economies", params={"q": "kenya", "source": "moon"})
    assert refused.status_code == 422 and refused.json()["errors"][0]["field"] == "source"
    intake_request["intake"]["indicators"] = [{"source": "moon", "database": "WEATHER", "id": "RAIN"}]
    refused = client.post("/reports", json=intake_request)
    assert refused.status_code == 422 and [error["field"] for error in refused.json()["errors"]] == ["intake.indicators"]
    off = [entry.model_copy(update={"enabled": entry.id != "rain"}) for entry in catalog.SOURCES]
    monkeypatch.setattr(catalog, "SOURCES", off)
    assert client.get("/sources").json() == [{"id": "data360", "name": "Data360"}]
    assert client.get("/lookup/economies", params={"q": "atl", "source": "rain"}).status_code == 422
    intake_request["intake"]["indicators"] = [{"source": "rain", "database": "WEATHER", "id": "RAIN"}]
    assert client.post("/reports", json=intake_request).status_code == 422


def test_an_indicator_stored_without_a_source_is_from_data360():
    assert sources.of({"database": "WB_WDI", "id": "WB_WDI_NY_GDP_PCAP_KD"}) is data360
    assert sources.of({"source": "data360", "database": "WB_WDI", "id": "X"}) is data360


def test_a_module_that_lacks_a_function_is_not_a_source():
    assert sources.load("app.data360") is data360
    with pytest.raises(RuntimeError, match="claims"):
        sources.load("app.claims")
