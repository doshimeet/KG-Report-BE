"""Cost control: the ledger, the cap for each person and the switch that stops new AI work."""
from datetime import timedelta

import pytest

from app import catalog, db, model
from app.errors import Failure

TEXT = {"text": "It was [C5] in 2023."}
NOTE = {"text": "The latest value is [C5]."}


@pytest.fixture
def written(client, planned, run_jobs, answers):
    """The Kenya report written by the model: three insights and one text, so four calls."""
    answers(NOTE, NOTE, NOTE, TEXT)
    job = client.post(f"/reports/{planned['id']}/generate").json()["job_id"]
    run_jobs()
    return client.get(f"/reports/{planned['id']}").json() | {"job_id": job}


def rows():
    with db.open_session() as session:
        return [(row.user_id, row.report_id, row.job_id, row.widget_id, row.model, row.tokens_in, row.tokens_out)
                for row in session.query(db.Usage).order_by(db.Usage.id)]


def widget_of(report, type):
    return next(w for w in report["pages"][0]["widgets"] if w["type"] == type)


# The ledger

def test_every_call_of_a_job_becomes_a_ledger_row(written):
    assert rows() == [("usr_dev", written["id"], written["job_id"], None, "writer-test", 400, 100)] * 4
    assert model.used == []


def test_a_ledger_row_carries_the_person_the_job_belongs_to(client, switch_author, intake_request, run_jobs, answers):
    switch_author()
    theirs = client.post("/reports", json=intake_request).json()
    client.post(f"/reports/{theirs['id']}/outline")
    run_jobs()
    answers(NOTE, NOTE, NOTE, TEXT)
    client.post(f"/reports/{theirs['id']}/generate")
    run_jobs()
    assert {row[0] for row in rows()} == {"usr_other"} and client.get("/usage/me").json()["tokens"] == 2000


def test_nothing_is_written_down_when_no_model_is_set_up(draft):
    assert rows() == []


def test_work_on_one_widget_names_the_widget_in_the_ledger(client, written, run_jobs, answers):
    text = widget_of(written, "narrative")
    answers({"text": "Shorter: [C5]."})
    client.post(f"/widgets/{text['id']}/assist", json={"instruction": "Make it shorter."})
    run_jobs()
    assert len(rows()) == 5 and rows()[-1][3] == text["id"]


def test_a_job_that_fails_still_pays_for_its_calls(client, written, run_jobs, answers):
    text = widget_of(written, "narrative")
    answers({"text": "It was 1,811.22."}, {"text": "It was 1,811.22."})
    job = client.post(f"/widgets/{text['id']}/assist", json={"instruction": "Make it shorter."}).json()["job_id"]
    run_jobs()
    assert client.get(f"/jobs/{job}").json()["status"] == "failed"
    assert [row[2] for row in rows()].count(job) == 2


def test_calls_left_over_from_before_a_job_are_not_charged_to_it(client, planned, run_jobs):
    model.used.append({"model": "stray", "tokens_in": 9, "tokens_out": 9, "seconds": 0.1})
    client.post(f"/reports/{planned['id']}/generate")
    run_jobs()
    assert rows() == []


# What a person and a report used

def test_a_person_reads_what_they_used_today(client, written, example):
    reply = client.get("/usage/me")
    assert reply.status_code == 200 and set(reply.json()) == set(example("usage-me"))
    assert reply.json() | {"day": None} == {"day": None, "calls": 4, "tokens": 2000, "cap": 200000, "ai_work_stopped": False}
    assert reply.json()["day"] == db.now().date().isoformat()


def test_usage_starts_at_nothing(client):
    assert client.get("/usage/me").json() | {"day": None} == {
        "day": None, "calls": 0, "tokens": 0, "cap": 200000, "ai_work_stopped": False}


def test_what_one_report_used(client, written, intake_request, switch_author):
    other = client.post("/reports", json=intake_request).json()
    assert client.get(f"/reports/{written['id']}/usage").json() == {"calls": 4, "tokens": 2000}
    assert client.get(f"/reports/{other['id']}/usage").json() == {"calls": 0, "tokens": 0}
    switch_author()
    assert client.get(f"/reports/{written['id']}/usage").status_code == 404
    assert client.get("/usage/me").json()["tokens"] == 0


# The cap

@pytest.fixture
def small_cap(monkeypatch):
    monkeypatch.setattr(catalog.LIMITS, "tokens_per_person_per_day", 2000)


def ai_requests(client, report):
    """Every request that starts work for the AI model, on a draft."""
    text, page = widget_of(report, "narrative"), report["pages"][0]["id"]
    return [client.post(f"/widgets/{text['id']}/regenerate"),
            client.post(f"/widgets/{text['id']}/assist", json={"instruction": "Make it shorter."}),
            client.post("/widgets", json={"page_id": page, "type": "narrative"}),
            client.post(f"/reports/{report['id']}/suggestions")]


def test_at_the_cap_new_ai_work_is_refused(client, written, small_cap):
    for reply in ai_requests(client, written):
        assert (reply.status_code, reply.headers["content-type"]) == (429, "application/problem+json")
        assert reply.json()["type"].endswith("/usage-cap-reached") and "2,000 tokens a day" in reply.json()["detail"]
    now = client.get(f"/reports/{written['id']}").json()
    assert {w["state"] for w in now["pages"][0]["widgets"]} == {"draft"} and len(now["pages"][0]["widgets"]) == 4


def test_generating_a_whole_report_is_refused_at_the_cap(client, written, small_cap, intake_request, run_jobs):
    other = client.post("/reports", json=intake_request).json()
    client.post(f"/reports/{other['id']}/outline")
    run_jobs()
    assert client.post(f"/reports/{other['id']}/generate").status_code == 429
    assert client.get(f"/reports/{other['id']}").json()["status"] == "outline"


def test_at_the_cap_everything_else_still_works(client, written, small_cap, edit, run_jobs):
    assert edit(widget_of(written, "narrative"), title="By hand").status_code == 200
    assert client.post("/widgets", json={"page_id": written["pages"][0]["id"], "type": "narrative", "by_hand": True}).status_code == 201
    version = client.post(f"/reports/{written['id']}/finalise").json()["id"]
    made = client.post(f"/versions/{version}/exports").json()
    run_jobs()
    assert client.get(f"/exports/{made['export_id']}/download").status_code == 200


def test_one_token_under_the_cap_is_let_through(client, written, monkeypatch):
    monkeypatch.setattr(catalog.LIMITS, "tokens_per_person_per_day", 2001)
    assert client.post(f"/widgets/{widget_of(written, 'narrative')['id']}/regenerate").status_code == 202


def test_the_cap_is_for_each_person_and_each_day(client, written, small_cap, switch_author, intake_request, run_jobs):
    with db.open_session() as session:
        for row in session.query(db.Usage):
            session.add(db.Usage(user_id="usr_other", report_id=row.report_id, job_id=row.job_id, model=row.model,
                                 tokens_in=1, tokens_out=1, seconds=0.1, created_at=row.created_at))
        session.commit()
    assert client.post(f"/widgets/{widget_of(written, 'narrative')['id']}/regenerate").status_code == 429
    with db.open_session() as session:
        for row in session.query(db.Usage).filter(db.Usage.user_id == "usr_dev"):
            # The ledger is not changed anywhere but here, to stand in for a day that has passed.
            row.created_at -= timedelta(days=1)
        session.commit()
    assert client.get("/usage/me").json()["tokens"] == 0
    assert client.post(f"/widgets/{widget_of(written, 'narrative')['id']}/regenerate").status_code == 202


def test_without_a_model_the_cap_stops_nothing(client, written, small_cap, monkeypatch):
    monkeypatch.setattr("app.settings.settings.model_url", "")
    assert client.post(f"/widgets/{widget_of(written, 'chart')['id']}/regenerate").status_code == 202


# The switch

def stop(client, **more):
    return client.put("/admin/ai-work", json={"stopped": True, "reason": "Spending is being looked into."} | more)


def test_the_switch_starts_off_and_keeps_who_changed_it(client, example, stable):
    assert client.get("/admin/ai-work").json() == {"stopped": False, "reason": None, "changed_by": None, "changed_at": None}
    reply = stop(client)
    assert reply.status_code == 200 and stable(reply.json()) == stable(example("ai-work"))
    assert client.get("/admin/ai-work").json() == reply.json()
    assert client.get("/usage/me").json()["ai_work_stopped"] is True
    assert client.put("/admin/ai-work", json={"stopped": False}).json()["stopped"] is False
    with db.open_session() as session:
        assert [(row.stopped, row.changed_by) for row in session.query(db.Switch).order_by(db.Switch.id)] == [
            (True, "usr_dev"), (False, "usr_dev")]


def test_only_the_product_owner_changes_the_switch(client, switch_author):
    switch_author()
    reply = stop(client)
    assert (reply.status_code, reply.headers["content-type"]) == (403, "application/problem+json")
    assert client.get("/admin/ai-work").json()["stopped"] is False


def test_a_change_to_the_switch_must_say_on_or_off(client):
    assert client.put("/admin/ai-work", json={"reason": "No state."}).status_code == 422
    assert client.put("/admin/ai-work", json={"stopped": True, "reason": "x" * 301}).status_code == 422


def test_while_stopped_new_ai_work_is_refused_with_a_503(client, written):
    stop(client)
    for reply in ai_requests(client, written):
        assert (reply.status_code, reply.headers["content-type"]) == (503, "application/problem+json")
        assert reply.json()["type"].endswith("/ai-work-stopped")


def test_while_stopped_reading_editing_and_export_keep_working(client, written, edit, run_jobs):
    stop(client)
    assert client.get(f"/reports/{written['id']}").status_code == 200
    assert edit(widget_of(written, "narrative"), title="By hand").status_code == 200
    version = client.post(f"/reports/{written['id']}/finalise").json()["id"]
    made = client.post(f"/versions/{version}/exports").json()
    run_jobs()
    assert client.get(f"/exports/{made['export_id']}/download").status_code == 200


def test_once_released_ai_work_starts_again(client, written):
    stop(client)
    client.put("/admin/ai-work", json={"stopped": False})
    assert client.post(f"/widgets/{widget_of(written, 'narrative')['id']}/regenerate").status_code == 202


def test_a_report_that_waited_in_the_queue_is_written_by_the_template_once_stopped(client, planned, run_jobs, answers):
    answers(Failure("must-not-be-called", "The model was called."))
    client.post(f"/reports/{planned['id']}/generate")
    stop(client)
    run_jobs()
    now = client.get(f"/reports/{planned['id']}").json()
    assert now["status"] == "draft" and now["verified"] == {"n": 14, "m": 14}
    assert widget_of(now, "kpi")["insight"]["origin"] == "template" and answers.asked == [] and rows() == []
    assert model.stopped is False


def test_a_request_to_the_ai_that_waited_in_the_queue_fails_once_stopped(client, written, run_jobs, answers):
    text = widget_of(written, "narrative")
    answers({"text": "Shorter: [C5]."})
    job = client.post(f"/widgets/{text['id']}/assist", json={"instruction": "Make it shorter."}).json()["job_id"]
    stop(client)
    run_jobs()
    assert client.get(f"/jobs/{job}").json()["error"]["code"] == "ai-work-stopped"
    assert client.get(f"/widgets/{text['id']}/draft").json() | {"row_version": 0} == text | {"row_version": 0}
    assert len(rows()) == 4


def test_the_limits_file_is_checked_when_it_is_read():
    from pydantic import ValidationError

    from app.schemas import Limits
    assert catalog.LIMITS.version == 1 and catalog.LIMITS.tokens_per_person_per_day == 200000
    with pytest.raises(ValidationError):
        Limits.model_validate({"version": 1, "tokens_per_person_per_day": 0})
