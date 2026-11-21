"""Suggestions: the AI model picks widgets worth adding to a draft, from a list that code makes."""
import pytest

from app import data360
from app.errors import Failure

POPULATION = {"database": {"id": "WB_WDI", "name": "World Development Indicators (WDI)"}, "id": "WB_WDI_SP_POP_TOTL",
              "name": "Population, total", "periodicity": "Annual", "years": "1960-2024", "available": True}


def pick(marker, type="chart", reason="It sets income beside the prices of today."):
    return {"indicator": marker, "type": type, "reason": reason}


@pytest.fixture
def suggest(client, draft, run_jobs, answers):
    """suggest(pick, ...) has the model answer with those picks and returns what the report then lists."""
    def run(*picks):
        answers({"suggestions": list(picks)})
        started = client.post(f"/reports/{draft['id']}/suggestions")
        assert started.status_code == 202, started.json()
        run_jobs()
        run.job = client.get(f"/jobs/{started.json()['job_id']}").json()
        return client.get(f"/reports/{draft['id']}/suggestions").json()
    return run


def test_the_model_picks_from_a_list_and_the_report_lists_its_picks(client, draft, suggest, answers, example):
    listed = suggest(pick("I2"), pick("[I5]", "kpi", "Growth says in one figure how fast income moves."))
    assert listed == example("suggestions")
    assert (suggest.job["kind"], suggest.job["status"], suggest.job["progress"]) == ("suggest", "succeeded", {"done": 1, "total": 1})
    assert client.get(f"/reports/{draft['id']}").json()["status"] == "draft"
    asked = answers.asked[0]
    for line in ("The author's request: Kenya since 2019: income per person and what has changed",
                 "Audience: Economists and analysts. Tone: Analytical.", "- kpi: GDP per capita in 2023",
                 "[I1] GDP per capita (constant 2015 US$)", "[I2] GDP per capita (current US$)", "[I10] GNI per capita (constant 2015 US$)"):
        assert line in asked.split("\n"), line
    assert "[I11]" not in asked


def test_a_pick_that_cannot_be_used_is_dropped_and_three_are_kept(suggest):
    listed = suggest(pick("I2"), pick("I99"), pick("I2", "pie"), pick("I3", "narrative"), pick("I1", "chart"),
                     pick("I3", reason="Up 5 percent."), pick("I3", reason=" "), pick("I3", reason="x" * 301), "I3",
                     pick(["I3"]), pick("I2"), pick("I3", "table"), pick("I4"), pick("I6"))
    assert [(item["type"], item["indicator"]["id"][-7:]) for item in listed] == [
        ("chart", "PCAP_CD"), ("table", "PCAP_KN"), ("chart", "PCAP_CN")]


@pytest.mark.parametrize("reply", [{"text": "Nothing to add."}, {"suggestions": "I2"}, {"suggestions": 5}, {"suggestions": []}])
def test_an_answer_with_no_picks_gives_an_empty_list(client, draft, answers, run_jobs, reply):
    answers(reply)
    job = client.post(f"/reports/{draft['id']}/suggestions").json()["job_id"]
    run_jobs()
    assert client.get(f"/jobs/{job}").json()["status"] == "succeeded"
    assert client.get(f"/reports/{draft['id']}/suggestions").json() == []


def test_a_suggestion_is_added_with_the_call_that_adds_a_widget(client, draft, suggest, answers, run_jobs, monkeypatch):
    monkeypatch.setattr(data360, "indicators", lambda text, economy=None: [POPULATION])
    item = suggest(pick("I2", "kpi", "The number of people puts income per person in scale."))[0]
    assert item["name"] == "Population, total"
    answers({"text": "It reached [C5]."})
    made = client.post("/widgets", json={"page_id": draft["pages"][0]["id"], "type": item["type"], "indicator": item["indicator"]})
    assert made.status_code == 201 and made.json()["widget"]["title"] == "Population, total in 2023"
    run_jobs()
    now = client.get(f"/reports/{draft['id']}").json()
    added = now["pages"][0]["widgets"][-1]
    assert (added["state"], added["content"]["items"][0]["value"]["display"]) == ("draft", "55,339,003.00")
    assert now["verified"]["n"] == now["verified"]["m"] == 16
    # What is on the report now is no longer suggested.
    assert client.get(f"/reports/{draft['id']}/suggestions").json() == []


def test_the_newest_run_is_the_one_listed(suggest):
    suggest(pick("I2"))
    assert [item["indicator"]["id"] for item in suggest(pick("I3", "table"))] == ["WB_WDI_NY_GDP_PCAP_KN"]


def test_when_the_search_fails_the_indicators_of_the_report_are_still_offered(client, draft, suggest, answers, monkeypatch):
    def down(text, economy=None):
        raise data360.Data360Error("source-unavailable", "Data360 gave no usable answer.")
    monkeypatch.setattr(data360, "indicators", down)
    table = next(widget for widget in draft["pages"][0]["widgets"] if widget["type"] == "table")
    client.delete(f"/pages/{draft['pages'][0]['id']}/widgets/{table['id']}")
    listed = suggest(pick("I1", "table", "The values by year let a reader check the chart."), pick("I2"))
    assert [(item["type"], item["name"]) for item in listed] == [("table", "GDP per capita (constant 2015 US$)")]
    assert "[I2]" not in answers.asked[0]


def test_suggesting_needs_a_draft_a_model_and_a_report_of_ones_own(client, planned, run_jobs, answers, switch_author):
    assert client.post(f"/reports/{planned['id']}/suggestions").status_code == 409
    client.post(f"/reports/{planned['id']}/generate")
    run_jobs()
    refused = client.post(f"/reports/{planned['id']}/suggestions")
    assert refused.status_code == 503 and refused.json()["type"].endswith("/model-unavailable")
    answers({"suggestions": []})
    switch_author()
    assert client.post(f"/reports/{planned['id']}/suggestions").status_code == 404
    assert client.get(f"/reports/{planned['id']}/suggestions").status_code == 404


def test_a_model_that_gives_no_answer_fails_the_job_and_leaves_the_report_a_draft(client, draft, answers, run_jobs):
    answers(Failure("model-unavailable", "The AI model gave no usable answer."))
    job = client.post(f"/reports/{draft['id']}/suggestions").json()["job_id"]
    run_jobs()
    assert client.get(f"/jobs/{job}").json()["error"]["code"] == "model-unavailable"
    assert client.get(f"/reports/{draft['id']}").json()["status"] == "draft"
    assert client.get(f"/reports/{draft['id']}/suggestions").json() == []


def test_a_run_that_waited_in_the_queue_fails_once_ai_work_is_stopped(client, draft, answers, run_jobs):
    answers({"suggestions": [pick("I2")]})
    job = client.post(f"/reports/{draft['id']}/suggestions").json()["job_id"]
    client.put("/admin/ai-work", json={"stopped": True, "reason": "Spending is being looked into."})
    run_jobs()
    assert client.get(f"/jobs/{job}").json()["error"]["code"] == "ai-work-stopped" and not answers.asked


def test_the_call_to_the_model_is_in_the_ledger(client, draft, suggest):
    suggest(pick("I2"))
    assert client.get(f"/reports/{draft['id']}/usage").json()["calls"] == 1


def test_a_widget_can_show_an_indicator_the_request_did_not_name(client, draft, run_jobs):
    page = draft["pages"][0]["id"]
    made = client.post("/widgets", json={"page_id": page, "type": "chart", "indicator": {"database": "WB_WDI", "id": "WB_WDI_SP_POP_TOTL"}})
    assert made.status_code == 201
    run_jobs()
    assert client.get(f"/widgets/{made.json()['widget']['id']}/draft").json()["verified"] == {"n": 5, "m": 5}
    unknown = client.post("/widgets", json={"page_id": page, "type": "chart", "indicator": {"database": "WB_WDI", "id": "WB_WDI_NOT_A_REAL_CODE"}})
    assert unknown.status_code == 422 and unknown.json()["errors"][0]["field"] == "indicator"
    elsewhere = client.post("/widgets", json={"page_id": page, "type": "chart", "indicator": {"source": "moon", "database": "X", "id": "Y"}})
    assert elsewhere.status_code == 422 and elsewhere.json()["errors"][0]["field"] == "indicator"
    # No saved reply stands for a source that does not answer.
    silent = client.post("/widgets", json={"page_id": page, "type": "chart", "indicator": {"database": "WB_WDI", "id": "WB_WDI_SP_URB_TOTL"}})
    assert silent.status_code == 502
