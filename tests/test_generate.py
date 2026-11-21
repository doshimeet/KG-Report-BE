import pytest
from sqlalchemy import select

from app import builders, data360, db, worker


@pytest.fixture
def generated(client, planned, run_jobs):
    """The report after the generate job."""
    client.post(f"/reports/{planned['id']}/generate")
    run_jobs()
    return client.get(f"/reports/{planned['id']}").json()


def widgets(report):
    return {widget["type"]: widget for page in report["pages"] for widget in page["widgets"]}


def states(report):
    return {type: widget["state"] for type, widget in widgets(report).items()}


def stored_claims():
    with db.open_session() as session:
        return {claim.id: claim.data for claim in session.scalars(select(db.Claim))}


def not_checked_yet(value):
    """The example as the generate job leaves it: no number is marked verified before the verifier has run."""
    if isinstance(value, dict):
        return {key: False if key == "verified" else not_checked_yet(item) for key, item in value.items()}
    if isinstance(value, list):
        return [not_checked_yet(item) for item in value]
    return value


def test_start_answers_202_and_the_job_waits(client, example, stable, planned):
    reply = client.post(f"/reports/{planned['id']}/generate")
    assert reply.status_code == 202
    assert stable(reply.json()) == stable(example("job-accepted"))
    job = client.get(f"/jobs/{reply.json()['job_id']}").json()
    assert (job["kind"], job["status"], job["progress"]) == ("generate", "queued", {"done": 0, "total": 4})
    assert client.get(f"/reports/{planned['id']}").json()["status"] == "generating"


def test_generate_starts_from_an_outline_only(client, report, planned, run_jobs):
    assert client.post(f"/reports/{report['id']}/generate").status_code == 202
    assert client.post(f"/reports/{report['id']}/generate").status_code == 409
    run_jobs()
    reply = client.post(f"/reports/{report['id']}/generate")
    assert (reply.status_code, reply.headers["content-type"]) == (409, "application/problem+json")


def test_a_report_without_an_outline_cannot_be_generated(client, report):
    assert client.post(f"/reports/{report['id']}/generate").status_code == 409


@pytest.mark.parametrize("type", ["kpi", "narrative", "chart", "table"])
def test_each_widget_has_the_content_of_the_example(example, stable, generated, type):
    made, expected = widgets(generated)[type], widgets(example("report-draft"))[type]
    assert stable(made["content"]) == stable(not_checked_yet(expected["content"]))
    assert (made["state"], made["failure"], made["source_line"]) == ("draft", None, expected["source_line"])


def test_each_number_names_the_claim_of_its_own_year(generated):
    claims, built = stored_claims(), widgets(generated)
    item = built["kpi"]["content"]["items"][0]
    assert (claims[item["value"]["claim"]]["period"], item["value"]["display"]) == ("2023", "1,811.22")
    for point in built["chart"]["content"]["series"][0]["points"]:
        assert claims[point["claim"]]["period"] == point["x"]
        assert claims[point["claim"]]["value"] == str(point["y"])
    for row in built["table"]["content"]["rows"]:
        assert claims[row["value"]["claim"]]["period"] == row["period"]


def test_one_claim_is_stored_for_each_row(generated):
    claims = stored_claims()
    assert sorted(claim["period"] for claim in claims.values()) == ["2019", "2020", "2021", "2022", "2023"]
    with db.open_session() as session:
        assert {claim.report_id for claim in session.scalars(select(db.Claim))} == {generated["id"]}


def test_the_text_names_the_claims_of_2023_2019_and_2020(generated):
    claims = stored_claims()
    pieces = widgets(generated)["narrative"]["content"]["blocks"][0]["children"]
    assert [claims[piece["claim"]]["period"] for piece in pieces if "claim" in piece] == ["2023", "2019", "2020"]


def test_the_job_ends_succeeded_and_lists_every_widget(client, example, planned, run_jobs):
    job_id = client.post(f"/reports/{planned['id']}/generate").json()["job_id"]
    run_jobs()
    job = client.get(f"/jobs/{job_id}").json()
    assert (job["status"], job["progress"], job["error"]) == ("succeeded", {"done": 4, "total": 4}, None)
    now = client.get(f"/reports/{planned['id']}").json()
    assert now["status"] == "draft"
    assert job["widgets"] == [{"widget_id": widget["id"], "state": widget["state"], "stage": None}
                              for widget in now["pages"][0]["widgets"]]
    assert list(job["widgets"][0]) == list(example("job-succeeded")["widgets"][0])


def test_a_message_delivered_twice_generates_once(client, planned):
    job_id = client.post(f"/reports/{planned['id']}/generate").json()["job_id"]
    worker.run(job_id)
    worker.run(job_id)
    assert len(stored_claims()) == 5


def test_rows_data360_does_not_give_fail_the_widgets_and_not_the_job(client, example, intake_request, run_jobs):
    intake_request["intake"]["period"] = {"from": 2018, "to": 2023}  # no saved reply covers these years
    report = client.post("/reports", json=intake_request).json()
    client.post(f"/reports/{report['id']}/outline")
    run_jobs()
    reply = client.post(f"/reports/{report['id']}/generate")
    run_jobs()
    now = client.get(f"/reports/{report['id']}").json()
    assert (now["status"], set(states(now).values())) == ("draft", {"failed"})
    assert widgets(now)["narrative"]["failure"]["reason"] == "No data was fetched, so there is nothing to write from."
    failed = widgets(now)["table"]
    assert list(failed["failure"]) == list(example("widget-failed")["failure"])
    assert (failed["failure"]["retryable"], failed["content"]) == (True, None)
    assert failed["failure"]["correlation_id"] == reply.headers["x-correlation-id"]
    assert client.get(f"/jobs/{reply.json()['job_id']}").json()["status"] == "succeeded"
    assert stored_claims() == {}


def test_a_failure_that_another_try_cannot_change_is_not_retryable(client, planned, run_jobs, monkeypatch):
    def none(*asked):
        raise data360.Data360Error("no-data", "Data360 has no values for this indicator.")
    monkeypatch.setattr(data360, "rows", none)
    client.post(f"/reports/{planned['id']}/generate")
    run_jobs()
    failure = widgets(client.get(f"/reports/{planned['id']}").json())["kpi"]["failure"]
    assert (failure["reason"], failure["retryable"]) == ("Data360 has no values for this indicator.", False)


def test_a_crash_fails_the_job_and_the_report_goes_back_to_its_outline(client, planned, run_jobs, monkeypatch):
    def crash(indicator, made):
        raise RuntimeError("a fault in the builder")
    with monkeypatch.context() as broken:
        broken.setitem(builders.BUILDERS, "table", crash)
        job_id = client.post(f"/reports/{planned['id']}/generate").json()["job_id"]
        run_jobs()
    job = client.get(f"/jobs/{job_id}").json()
    assert (job["status"], job["error"]["code"]) == ("failed", "internal")
    now = client.get(f"/reports/{planned['id']}").json()
    assert (now["status"], set(states(now).values())) == ("outline", {"planned"})
    assert stored_claims() == {}
    assert client.post(f"/reports/{planned['id']}/generate").status_code == 202
    run_jobs()
    assert client.get(f"/reports/{planned['id']}").json()["status"] == "draft"


def test_a_job_that_runs_again_builds_only_what_is_missing(client, generated, run_jobs):
    before = widgets(generated)
    with db.open_session() as session:
        session.get(db.Report, generated["id"]).status = "outline"
        table = session.get(db.Widget, before["table"]["id"])
        table.state, table.content = "planned", None
        # a mark on a finished widget, to see that the job leaves it alone
        session.get(db.Widget, before["chart"]["id"]).source_line = "kept as it was"
        session.commit()
    job_id = client.post(f"/reports/{generated['id']}/generate").json()["job_id"]
    run_jobs()
    after = widgets(client.get(f"/reports/{generated['id']}").json())
    assert after["table"] == before["table"]
    assert after["chart"]["source_line"] == "kept as it was"
    assert client.get(f"/jobs/{job_id}").json()["progress"] == {"done": 4, "total": 4}
    assert len(stored_claims()) == 5


def test_two_economies_give_two_key_figures_and_two_lines():
    indicator = data360.indicator("WB_WDI", "WB_WDI_NY_GDP_PCAP_KD")

    def claim(code, name, period, value):
        return {"id": f"clm_{code}{period}", "value": value, "period": period, "economy": {"code": code, "name": name}}
    made = [claim("KEN", "Kenya", "2022", "1"), claim("KEN", "Kenya", "2023", "2"),
            claim("USA", "United States", "2023", "3")]
    assert [item["label"] for item in builders.kpi(indicator, made)["items"]] == ["Kenya, 2023", "United States, 2023"]
    assert [(line["name"], len(line["points"])) for line in builders.chart(indicator, made)["series"]] == [
        ("Kenya", 2), ("United States", 1)]
    # one sentence on how the value moved is true for one line only
    assert builders.chart(indicator, made)["description"] == (
        "Line chart of GDP per capita in Kenya, United States from 2022 to 2023.")
