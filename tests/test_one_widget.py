"""Work on one widget of a draft: build it again, ask the AI model for a change, add one, remove one."""
import pytest

from app import data360, db, generate, queue, worker, writer
from app.errors import Failure


def count(client, draft):
    return client.get(f"/reports/{draft['id']}").json()["verified"]


def by_type(client, draft):
    return {w["type"]: w for w in client.get(f"/reports/{draft['id']}").json()["pages"][0]["widgets"]}


# Build one again

@pytest.fixture
def one_failed(client, planned, run_jobs, monkeypatch):
    """A draft whose data widgets failed because the source did not answer. The source answers again afterwards."""
    with monkeypatch.context() as down:
        down.setattr(data360, "rows", lambda *asked: (_ for _ in ()).throw(Failure("source-timeout", "The source did not answer.")))
        client.post(f"/reports/{planned['id']}/generate")
        run_jobs()
    return client.get(f"/reports/{planned['id']}").json()


def test_a_failed_widget_is_built_again_on_its_own(client, example, stable, one_failed, run_jobs):
    table = by_type(client, one_failed)["table"]
    assert table["state"] == "failed" and table["failure"]["retryable"] is True
    reply = client.post(f"/widgets/{table['id']}/regenerate")
    assert reply.status_code == 202 and stable(reply.json()) == stable(example("job-accepted"))
    job = client.get(f"/jobs/{reply.json()['job_id']}").json()
    assert (job["type"], job["widget_id"], job["progress"]) == ("generate", table["id"], {"done": 0, "total": 1})
    waiting = by_type(client, one_failed)
    assert (waiting["table"]["state"], client.get(f"/reports/{one_failed['id']}").json()["status"]) == ("generating", "draft")
    run_jobs()
    now = by_type(client, one_failed)
    assert (now["table"]["state"], now["table"]["failure"], now["table"]["row_version"]) == ("draft", None, 2)
    assert now["table"]["verified"] == {"n": 5, "m": 5}
    assert {type: widget["state"] for type, widget in now.items()} == {
        "kpi": "failed", "narrative": "failed", "chart": "failed", "table": "draft"}
    assert client.get(f"/jobs/{reply.json()['job_id']}").json()["progress"] == {"done": 1, "total": 1}
    assert count(client, one_failed) == {"n": 5, "m": 5}


def test_building_one_widget_again_makes_no_new_version(client, draft, widget, run_jobs):
    client.post(f"/widgets/{widget('chart')['id']}/regenerate")
    run_jobs()
    assert len(client.get(f"/reports/{draft['id']}/versions").json()) == 1
    assert len(client.get(f"/reports/{draft['id']}").json()["claims"]) == 5


def test_a_text_built_again_loses_the_hand_edit(client, draft, widget, edit, run_jobs):
    edited = edit(widget("narrative"), content={"blocks": [{"type": "paragraph", "children": [{"text": "Mine."}]}]}).json()
    client.post(f"/widgets/{edited['id']}/regenerate")
    run_jobs()
    now = by_type(client, draft)["narrative"]
    assert now["content"] == widget("narrative")["content"] and now["row_version"] == 3


def test_a_widget_is_not_built_twice_at_once_and_only_in_a_draft(client, planned, draft, widget, switch_author):
    assert client.post(f"/widgets/{widget('kpi')['id']}/regenerate").status_code == 202
    assert client.post(f"/widgets/{widget('kpi')['id']}/regenerate").status_code == 409
    assert client.patch(f"/widgets/{widget('kpi')['id']}/draft", json={"row_version": 1, "title": "New"}).status_code == 409
    assert client.post("/widgets/wid_000000/regenerate").status_code == 404
    switch_author()
    assert client.post(f"/widgets/{widget('chart')['id']}/regenerate").status_code == 404


def test_an_outline_has_nothing_to_build_again(client, planned):
    assert client.post(f"/widgets/{planned['pages'][0]['widgets'][0]['id']}/regenerate").status_code == 409


def test_a_crash_while_building_one_leaves_the_widget_and_the_draft(client, draft, widget, run_jobs, monkeypatch):
    monkeypatch.setitem(generate.BUILDERS, "chart", lambda *args: 1 / 0)
    job_id = client.post(f"/widgets/{widget('chart')['id']}/regenerate").json()["job_id"]
    run_jobs()
    job = client.get(f"/jobs/{job_id}").json()
    assert (job["status"], job["error"]["code"]) == ("failed", "internal")
    now = client.get(f"/reports/{draft['id']}").json()
    assert now["status"] == "draft" and by_type(client, draft)["chart"] == widget("chart")


# Ask the AI model for a change

SHORTER = {"text": "It reached [C5] in 2023."}


@pytest.fixture
def ask(client, run_jobs):
    """ask(widget, "Make it shorter.") sends the request, runs the job and returns the job."""
    def send(widget, instruction):
        reply = client.post(f"/widgets/{widget['id']}/assist", json={"instruction": instruction})
        assert reply.status_code == 202, reply.text
        run_jobs()
        return client.get(f"/jobs/{reply.json()['job_id']}").json()
    return send


def test_without_a_model_a_request_answers_503(client, widget):
    reply = client.post(f"/widgets/{widget('narrative')['id']}/assist", json={"instruction": "Make it shorter."})
    assert (reply.status_code, reply.headers["content-type"]) == (503, "application/problem+json")
    assert reply.json()["type"].endswith("/model-unavailable") and not queue.pending


def test_a_request_ends_with_a_proposal_and_changes_nothing(client, draft, widget, ask, answers, claim_of):
    answers(SHORTER)
    job = ask(widget("narrative"), "  Make it shorter.  ")
    assert (job["type"], job["status"], job["progress"]) == ("assist", "succeeded", {"done": 1, "total": 1})
    now = by_type(client, draft)["narrative"]
    proposal = now.pop("proposal")
    assert now | {"proposal": None} == widget("narrative") and count(client, draft) == {"n": 14, "m": 14}
    assert (proposal["status"], proposal["instruction"], proposal["title"], proposal["insight"]) == (
        "pending", "Make it shorter.", None, None)
    assert proposal["content"] == {"blocks": [{"type": "paragraph", "children": [
        {"text": "It reached "}, {"claim": claim_of("2023"), "display": "1,811.22", "verified": True}, {"text": " in 2023."}]}]}
    assert proposal["verified"] == {"n": 1, "m": 1} and proposal["decided_at"] is None


def test_the_model_sees_the_text_as_it_stands_and_what_was_asked(widget, ask, answers):
    answers(SHORTER)
    ask(widget("narrative"), "Make it shorter.")
    assert "The text now:\nGDP per capita (constant 2015 US$) in Kenya was [C5] in 2023, up from [C1] in 2019." in answers.asked[0]
    assert answers.asked[0].endswith("The author asks: Make it shorter.")


def test_only_the_facts_of_the_widget_go_to_the_model(widget, ask, answers):
    answers({"text": "The latest value is [C1]."})
    ask(widget("kpi"), "Say it plainly.")
    assert [line for line in answers.asked[0].split("\n") if line.startswith("[C")] == [
        "[C1] GDP per capita (constant 2015 US$), Kenya, 2023: 1,811.22"]


def test_accepting_puts_the_proposal_in_place(client, draft, widget, ask, answers):
    answers(SHORTER | {"title": "Income in 2023"})
    ask(widget("narrative"), "Make it shorter and give it a new title.")
    proposal = by_type(client, draft)["narrative"]["proposal"]
    reply = client.post(f"/proposals/{proposal['id']}/accept")
    assert reply.status_code == 200
    made = reply.json()
    assert (made["content"], made["title"], made["row_version"]) == (proposal["content"], "Income in 2023", 2)
    assert (made["proposal"], made["verified"], count(client, draft)) == (None, {"n": 1, "m": 1}, {"n": 12, "m": 12})
    history = client.get(f"/widgets/{made['id']}/proposals").json()
    assert [(old["id"], old["status"]) for old in history] == [(proposal["id"], "accepted")]
    assert history[0]["decided_at"] is not None


def test_rejecting_leaves_the_widget_and_keeps_the_proposal(client, draft, widget, ask, answers):
    answers(SHORTER, {"text": "Second try: [C5]."})
    ask(widget("narrative"), "Make it shorter.")
    proposal = by_type(client, draft)["narrative"]["proposal"]
    reply = client.post(f"/proposals/{proposal['id']}/reject")
    assert (reply.status_code, reply.json()["status"]) == (200, "rejected")
    assert by_type(client, draft)["narrative"] == widget("narrative")
    ask(widget("narrative"), "Try again.")
    history = client.get(f"/widgets/{widget('narrative')['id']}/proposals").json()
    assert [old["status"] for old in history] == ["pending", "rejected"]


def test_a_proposal_is_answered_once_and_only_while_the_widget_is_as_it_was(client, draft, widget, ask, answers, edit, switch_author):
    answers(SHORTER, SHORTER)
    ask(widget("narrative"), "Make it shorter.")
    first = by_type(client, draft)["narrative"]["proposal"]["id"]
    again = client.post(f"/widgets/{widget('narrative')['id']}/assist", json={"instruction": "And again."})
    assert again.status_code == 409
    edit(widget("narrative"), title="Changed by hand")
    stale = client.post(f"/proposals/{first}/accept")
    assert (stale.status_code, stale.json()["type"].rsplit("/", 1)[-1], stale.json()["current_row_version"]) == (409, "stale-write", 2)
    assert client.post(f"/proposals/{first}/reject").status_code == 200
    assert client.post(f"/proposals/{first}/reject").status_code == 409
    assert client.post(f"/proposals/{first}/accept").status_code == 409
    assert client.post("/proposals/prp_000000/accept").status_code == 404
    switch_author()
    assert client.post(f"/proposals/{first}/accept").status_code == 404
    assert client.get(f"/widgets/{widget('narrative')['id']}/proposals").status_code == 404


def test_the_report_lists_every_request_made_in_it_newest_first(client, draft, widget, ask, answers, example, stable,
                                                                 monkeypatch):
    # Later requests get smaller IDs, so an order by ID fails as well.
    real, made = db.new_id, iter("987")
    monkeypatch.setattr(db, "new_id", lambda prefix: f"prp_{next(made)}" if prefix == "prp" else real(prefix))
    plainly = {"text": "The latest value is [C1]."}
    answers(plainly, SHORTER, plainly)
    ask(widget("kpi"), "Say it plainly.")
    ask(widget("narrative"), "Make it shorter.")
    client.post(f"/proposals/{by_type(client, draft)['narrative']['proposal']['id']}/reject")
    reply = client.get(f"/reports/{draft['id']}/proposals")
    assert reply.status_code == 200 and stable(reply.json()) == stable(example("proposals"))
    # The newest is neither first on the page, nor waiting first, nor the one answered last.
    client.post(f"/proposals/{by_type(client, draft)['kpi']['proposal']['id']}/reject")
    ask(widget("kpi"), "Say it again.")
    history = client.get(f"/reports/{draft['id']}/proposals").json()
    assert [old["instruction"] for old in history] == ["Say it again.", "Make it shorter.", "Say it plainly."]


def test_a_report_lists_only_its_own_requests_and_only_for_its_author(client, draft, widget, ask, answers,
                                                                       intake_request, switch_author):
    answers(SHORTER)
    ask(widget("narrative"), "Make it shorter.")
    second = client.post("/reports", json=intake_request).json()
    assert client.get(f"/reports/{second['id']}/proposals").json() == []
    assert len(client.get(f"/reports/{draft['id']}/proposals").json()) == 1
    assert client.get("/reports/rep_000000/proposals").status_code == 404
    switch_author()
    assert client.get(f"/reports/{draft['id']}/proposals").status_code == 404


def test_a_hidden_widget_keeps_its_requests_and_a_removed_one_takes_them_along(client, draft, widget, ask, answers,
                                                                                edit):
    answers({"text": "The latest value is [C1]."}, SHORTER)
    ask(widget("kpi"), "Say it plainly.")
    ask(widget("narrative"), "Make it shorter.")
    assert client.delete(f"/pages/{draft['pages'][0]['id']}/widgets/{widget('kpi')['id']}").status_code == 204
    assert edit(widget("narrative"), state="hidden").status_code == 200
    assert [old["instruction"] for old in client.get(f"/reports/{draft['id']}/proposals").json()] == ["Make it shorter."]


def test_a_request_on_a_chart_proposes_an_insight_and_a_kind_of_chart(client, draft, widget, ask, answers):
    answers({"text": "The low point is [C2], in 2020.", "chart_type": "bar", "title": "Bars by year"})
    ask(widget("chart"), "Show bars and point at the low year.")
    proposal = by_type(client, draft)["chart"]["proposal"]
    assert (proposal["content"], proposal["title"], proposal["insight"]["origin"]) == ({"chart_type": "bar"}, "Bars by year", "model")
    made = client.post(f"/proposals/{proposal['id']}/accept").json()
    assert made["content"] == widget("chart")["content"] | {"chart_type": "bar"}
    assert made["insight"]["children"][1]["display"] == "1,609.33" and made["verified"] == {"n": 6, "m": 6}


def test_a_kind_of_chart_that_is_not_offered_is_left_out(client, draft, widget, ask, answers):
    answers({"text": "Lowest in 2020.", "chart_type": "radar"})
    ask(widget("chart"), "Make it a radar.")
    assert by_type(client, draft)["chart"]["proposal"]["content"] is None


def test_an_answer_refused_twice_fails_the_job_and_leaves_the_widget(client, draft, widget, ask, answers):
    answers({"text": "It was 1,811.22."}, {"text": "It was 1,811.22 again."})
    job = ask(widget("narrative"), "Make it shorter.")
    assert (job["status"], job["error"]["code"]) == ("failed", "model-answer-refused")
    assert by_type(client, draft)["narrative"] == widget("narrative")
    assert client.get(f"/reports/{draft['id']}").json()["status"] == "draft"


def test_a_job_that_fails_after_an_edit_on_another_widget_still_ends_as_failed(client, draft, widget, edit, ask, answers,
                                                                                monkeypatch):
    real, saved = writer.as_pieces, []

    def meanwhile(*args):
        if not saved:
            saved.append(True)
            assert edit(widget("chart"), title="Changed meanwhile").status_code == 200
        return real(*args)
    monkeypatch.setattr(writer, "as_pieces", meanwhile)
    answers({"text": "It was 1,811.22."}, {"text": "It was 1,811.22 again."})
    job = ask(widget("narrative"), "Make it shorter.")
    assert (job["status"], job["error"]["code"]) == ("failed", "model-answer-refused")
    now = client.get(f"/reports/{draft['id']}").json()
    assert now["status"] == "draft" and by_type(client, draft)["chart"]["title"] == "Changed meanwhile"


def test_a_worker_asked_for_a_queue_that_does_not_exist_stops_with_its_name():
    with pytest.raises(SystemExit, match="No queue is named nope-jobs"):
        worker.main(names=["export-jobs", "nope-jobs"])


@pytest.mark.parametrize("body", [{}, {"instruction": "  "}, {"instruction": "x" * 1001}, {"instruction": "ok", "tone": "x"}],
                         ids=["nothing asked", "blank", "too long", "a field that does not exist"])
def test_a_request_outside_the_contract_answers_422(client, widget, answers, body):
    answers()
    assert client.post(f"/widgets/{widget('narrative')['id']}/assist", json=body).status_code == 422


# Add one and remove one

@pytest.fixture
def add(client, draft):
    def send(**body):
        return client.post("/widgets", json={"page_id": draft["pages"][0]["id"]} | body)
    return send


def test_a_text_to_write_by_hand_is_added_empty_at_the_end(client, draft, add, edit):
    reply = add(type="narrative", by_hand=True, title="Notes", width="full")
    assert reply.status_code == 201 and reply.json()["job_id"] is None
    made = reply.json()["widget"]
    assert (made["state"], made["content"], made["title"], made["width"], made["verified"]) == (
        "draft", {"blocks": []}, "Notes", "full", {"n": 0, "m": 0})
    assert client.get(f"/reports/{draft['id']}").json()["pages"][0]["widgets"][-1]["id"] == made["id"]
    written = edit(made, content={"blocks": [{"type": "paragraph", "children": [{"text": "A note with 12.5 in it."}]}]})
    assert written.json()["verified"] == {"n": 0, "m": 1} and count(client, draft) == {"n": 14, "m": 15}


def test_a_widget_added_from_the_data_is_filled_by_a_job(client, draft, add, widget, run_jobs):
    reply = add(type="chart")
    assert reply.status_code == 201
    made, job_id = reply.json()["widget"], reply.json()["job_id"]
    assert (made["state"], made["title"], made["plan"]) == ("generating", widget("chart")["title"], widget("chart")["plan"])
    run_jobs()
    now = client.get(f"/widgets/{made['id']}/draft").json()
    # The same data, in series of its own: a series is one of its widget, so the two charts share no ID.
    shown = [{key: value for key, value in one.items() if key != "id"} for one in now["content"]["series"]]
    first = widget("chart")["content"]
    assert shown == [{key: value for key, value in one.items() if key != "id"} for one in first["series"]]
    assert not {one["id"] for one in now["content"]["series"]} & {one["id"] for one in first["series"]}
    assert (now["state"], now["content"] | {"series": []}, now["row_version"]) == ("draft", first | {"series": []}, 2)
    assert client.get(f"/jobs/{job_id}").json()["progress"] == {"done": 1, "total": 1}
    assert count(client, draft) == {"n": 19, "m": 19}


def test_what_the_author_asks_for_a_new_widget_reaches_the_model(client, draft, add, answers, run_jobs):
    assert add(type="narrative", instruction="Two sentences for a minister.").status_code == 503
    answers({"text": "For the minister: [C5]."})
    made = add(type="narrative", instruction="Two sentences for a minister.").json()["widget"]
    run_jobs()
    assert answers.asked[0].endswith("The author asks: Two sentences for a minister.")
    assert client.get(f"/widgets/{made['id']}/draft").json()["content"]["blocks"][0]["children"][1]["display"] == "1,811.22"


def test_what_the_author_asks_also_shapes_the_insight_of_a_new_data_widget(client, add, answers, run_jobs):
    answers({"text": "For the minister: the low point is [C2]."})
    made = add(type="chart", instruction="Point at the low year.").json()["widget"]
    run_jobs()
    assert answers.asked[0].endswith("The author asks: Point at the low year.")
    assert client.get(f"/widgets/{made['id']}/draft").json()["insight"]["origin"] == "model"


@pytest.mark.parametrize("body, status", [
    ({"type": "chart", "by_hand": True}, 422), ({"type": "pie"}, 422), ({}, 422),
    ({"type": "kpi", "indicator": {"database": "WB_WDI", "id": "WB_WDI_NOT_A_REAL_CODE"}}, 422),
    ({"type": "kpi", "page_id": "pg_000000"}, 404),
], ids=["a chart by hand", "an unknown type", "no type", "an indicator the source does not have", "an unknown page"])
def test_a_widget_that_cannot_be_added(add, body, status):
    assert add(**body).status_code == status


def test_a_widget_is_added_to_a_report_of_ones_own_only(add, switch_author):
    switch_author()
    assert add(type="kpi").status_code == 404


def test_an_outline_takes_no_new_widget(client, planned):
    assert client.post("/widgets", json={"page_id": planned["pages"][0]["id"], "type": "kpi"}).status_code == 409


def test_a_widget_is_removed_for_good(client, draft, widget, claim_of):
    page = draft["pages"][0]["id"]
    assert client.delete(f"/pages/pg_000000/widgets/{widget('table')['id']}").status_code == 404
    reply = client.delete(f"/pages/{page}/widgets/{widget('table')['id']}")
    assert reply.status_code == 204
    assert set(by_type(client, draft)) == {"kpi", "narrative", "chart"} and count(client, draft) == {"n": 9, "m": 9}
    assert client.get(f"/widgets/{widget('table')['id']}/draft").status_code == 404
    assert client.delete(f"/pages/{page}/widgets/{widget('table')['id']}").status_code == 404
    assert client.get(f"/claims/{claim_of('2021')}").json()["verdict"]["status"] == "verified"


def test_removing_the_only_widget_that_showed_a_claim_wrongly_clears_its_verdict(client, draft, widget, edit, claim_of):
    claim = claim_of("2019")
    edit(widget("narrative"), content={"blocks": [{"type": "paragraph", "children": [
        {"claim": claim, "display": "9.99", "verified": False}]}]})
    assert client.get(f"/claims/{claim}").json()["verdict"]["status"] == "failed"
    client.delete(f"/pages/{draft['pages'][0]['id']}/widgets/{widget('narrative')['id']}")
    assert client.get(f"/claims/{claim}").json()["verdict"]["status"] == "verified"


@pytest.mark.parametrize("on, step", [("chart", "app.data360.rows"), ("narrative", "app.writer.write"),
                                      ("chart", "app.verifier.run")],
                         ids=["while rows are fetched", "while the text is written", "while the numbers are checked"])
def test_an_edit_made_while_a_job_runs_on_another_widget_does_not_fail_the_job(client, draft, widget, edit, run_jobs,
                                                                               monkeypatch, on, step):
    import importlib
    other = "narrative" if on == "chart" else "chart"
    module, name = step.rsplit(".", 1)
    real = getattr(importlib.import_module(module), name)

    saved = []

    def meanwhile(*args):
        # The author saves a title on another widget while the worker is in the middle of this step. Once only:
        # the save runs the check too.
        if not saved:
            saved.append(True)
            assert edit(widget(other), title="Changed meanwhile").status_code == 200
        return real(*args)
    monkeypatch.setattr(step, meanwhile)
    job = client.post(f"/widgets/{widget(on)['id']}/regenerate").json()["job_id"]
    run_jobs()
    assert client.get(f"/jobs/{job}").json()["status"] == "succeeded"
    now = {w["type"]: w for w in client.get(f"/reports/{draft['id']}").json()["pages"][0]["widgets"]}
    assert now[other]["title"] == "Changed meanwhile" and now[on]["state"] == "draft"
    assert client.get(f"/reports/{draft['id']}").json()["status"] == "draft"
