import copy

import pytest

from app import queue


@pytest.fixture
def draft(client, planned, run_jobs):
    """The Kenya report after the generate job."""
    client.post(f"/reports/{planned['id']}/generate")
    run_jobs()
    return client.get(f"/reports/{planned['id']}").json()


@pytest.fixture
def widget(draft):
    """widget("chart") is that widget of the draft."""
    return lambda type: next(w for w in draft["pages"][0]["widgets"] if w["type"] == type)


@pytest.fixture
def claim_of(draft):
    """claim_of("2023") is the ID of the claim for that year."""
    return lambda period: next(id for id, claim in draft["claims"].items() if claim["period"] == period)


@pytest.fixture
def edit(client):
    def send(widget, **changes):
        return client.patch(f"/widgets/{widget['id']}/draft", json={"row_version": widget["row_version"]} | changes)
    return send


def paragraph(*children):
    return {"blocks": [{"type": "paragraph", "children": list(children)}]}


def number(claim, display, verified=False):
    return {"claim": claim, "display": display, "verified": verified}


@pytest.fixture
def example_edit(example, claim_of):
    """The edit of the contract, with the ID of the stored claim in place of the example's."""
    request = copy.deepcopy(example("patch-draft-request"))
    request["content"]["blocks"][0]["children"][1]["claim"] = claim_of("2023")
    return request


def test_the_edit_of_the_example_gives_the_reply_of_the_example(client, example, stable, widget, example_edit):
    reply = client.patch(f"/widgets/{widget('narrative')['id']}/draft", json=example_edit)
    assert reply.status_code == 200
    assert stable(reply.json()) == stable(example("patch-draft-reply"))
    assert reply.json()["verified"] == {"n": 1, "m": 2}


def test_the_report_counts_again_after_an_edit(client, draft, widget, example_edit):
    client.patch(f"/widgets/{widget('narrative')['id']}/draft", json=example_edit)
    now = client.get(f"/reports/{draft['id']}").json()
    assert now["verified"] == {"n": 12, "m": 13}
    assert now["row_version"] == draft["row_version"] + 1 and now["status"] == "draft"


def test_a_stale_edit_answers_409_like_the_example(client, example, stable, widget, example_edit):
    address = f"/widgets/{widget('narrative')['id']}/draft"
    client.patch(address, json=example_edit)
    reply = client.patch(address, json=example_edit)
    assert (reply.status_code, reply.headers["content-type"]) == (409, "application/problem+json")
    assert stable(reply.json()) == stable(example("problem-409"))
    assert client.get(address).json()["row_version"] == 2


@pytest.mark.parametrize("display, sent, verified", [
    ("1,811.22", False, True), ("1,811.2", False, True), ("1,811", True, True),
    ("1,900.00", False, False), ("1,900.00", True, False),
], ids=["as generated", "one decimal", "no decimals", "another value", "another value sent as verified"])
def test_a_number_in_edited_text_is_checked_against_its_claim(edit, widget, claim_of, display, sent, verified):
    made = edit(widget("narrative"), content=paragraph({"text": "It was "}, number(claim_of("2023"), display, sent))).json()
    assert made["content"]["blocks"][0]["children"][1]["verified"] is verified
    assert made["verified"] == {"n": int(verified), "m": 1}


def test_a_claim_that_is_unknown_or_of_another_report_is_not_verified(client, edit, widget, intake_request, run_jobs):
    other = client.post("/reports", json=intake_request).json()
    client.post(f"/reports/{other['id']}/outline")
    run_jobs()
    client.post(f"/reports/{other['id']}/generate")
    run_jobs()
    foreign = next(iter(client.get(f"/reports/{other['id']}").json()["claims"]))
    made = edit(widget("narrative"), content=paragraph(number(foreign, "1,811.22"), number("clm_000000", "1,811.22"))).json()
    assert made["verified"] == {"n": 0, "m": 2}


def test_a_claim_shown_wrongly_gets_a_failed_verdict_until_it_is_put_right(client, edit, widget, claim_of):
    text, claim = widget("narrative"), claim_of("2019")
    edit(text, content=paragraph(number(claim, "9.99")))
    assert client.get(f"/claims/{claim}").json()["verdict"]["status"] == "failed"
    edit(text | {"row_version": 2}, content=paragraph(number(claim, "1,645.71")))
    assert client.get(f"/claims/{claim}").json()["verdict"]["status"] == "verified"


def test_a_chart_changes_to_bars_without_a_job(client, edit, widget):
    chart = widget("chart")
    made = edit(chart, content={"chart_type": "bar"})
    assert made.status_code == 200
    assert made.json()["content"] == chart["content"] | {"chart_type": "bar"}
    assert (made.json()["row_version"], made.json()["verified"]) == (2, {"n": 5, "m": 5})
    assert not queue.pending


@pytest.mark.parametrize("type, content, field", [
    ("chart", {"chart_type": "pie"}, "content.chart_type"),
    ("chart", {"chart_type": "bar", "series": []}, "content.series"),
    ("kpi", {"items": []}, "content"),
    ("table", {"rows": []}, "content"),
    ("narrative", {"blocks": [{"type": "table", "children": []}]}, "content.blocks.0.type"),
    ("narrative", {"blocks": "text"}, "content.blocks"),
    ("narrative", {}, "content.blocks"),
], ids=["a chart type that is not offered", "more than the chart type", "a key figure", "a table", "an unknown block",
        "blocks that are no list", "no blocks"])
def test_content_that_cannot_be_saved_answers_422(edit, widget, example, type, content, field):
    reply = edit(widget(type), content=content)
    assert (reply.status_code, reply.headers["content-type"]) == (422, "application/problem+json")
    assert list(reply.json()) == list(example("problem-422"))
    assert reply.json()["errors"][0]["field"] == field


def test_a_title_alone_is_saved(client, edit, widget, draft):
    made = edit(widget("kpi"), title="  Income per person  ").json()
    assert (made["title"], made["row_version"], made["content"]) == ("Income per person", 2, widget("kpi")["content"])
    assert client.get(f"/reports/{draft['id']}").json()["verified"] == {"n": 14, "m": 14}


@pytest.mark.parametrize("change", [{"title": "  "}, {"title": "x" * 201}, {"colour": "red"}, {"state": "finalised"}],
                         ids=["a blank title", "a long title", "a field that does not exist", "a state that is not offered"])
def test_an_edit_outside_the_contract_answers_422(edit, widget, change):
    assert edit(widget("kpi"), **change).status_code == 422


def test_an_edit_needs_the_row_version(client, widget):
    assert client.patch(f"/widgets/{widget('kpi')['id']}/draft", json={"title": "New"}).status_code == 422


def test_a_hidden_widget_leaves_the_count_and_comes_back(client, edit, widget, draft):
    hidden = edit(widget("narrative"), state="hidden").json()
    assert (hidden["state"], hidden["content"]) == ("hidden", widget("narrative")["content"])
    assert client.get(f"/reports/{draft['id']}").json()["verified"] == {"n": 11, "m": 11}
    assert edit(hidden, state="draft").json()["state"] == "draft"
    assert client.get(f"/reports/{draft['id']}").json()["verified"] == {"n": 14, "m": 14}


def test_only_a_draft_is_edited(client, planned, edit):
    reply = edit(planned["pages"][0]["widgets"][0], title="New")
    assert (reply.status_code, reply.json()["type"].rsplit("/", 1)[-1]) == (409, "wrong-state")


def test_a_widget_that_is_unknown_or_of_another_author_answers_404(client, edit, widget, switch_author):
    assert client.patch("/widgets/wid_000000/draft", json={"row_version": 1}).status_code == 404
    switch_author()
    assert edit(widget("kpi"), title="New").status_code == 404
    assert client.get(f"/widgets/{widget('kpi')['id']}/draft").status_code == 404


def test_one_widget_is_read_on_its_own(client, widget):
    assert client.get(f"/widgets/{widget('chart')['id']}/draft").json() == widget("chart")


def test_each_data_widget_has_an_insight_and_the_text_has_none(example, widget):
    expected = {w["type"]: w["insight"] for w in example("report-draft")["pages"][0]["widgets"]}
    assert {type: widget(type)["insight"] for type in expected} == expected
    assert expected["narrative"] is None and expected["chart"]["origin"] == "template"


def test_an_insight_is_edited_and_its_numbers_are_checked(client, edit, widget, claim_of, draft):
    said = {"children": [{"text": "Up from "}, number(claim_of("2022"), "1,747.53", True), {"text": ", about 3.6% more."}]}
    made = edit(widget("kpi"), insight=said).json()
    assert made["insight"] == said | {"origin": "author"}
    assert made["verified"] == {"n": 2, "m": 3}
    assert made["content"] == widget("kpi")["content"]
    assert client.get(f"/reports/{draft['id']}").json()["verified"] == {"n": 15, "m": 16}


def test_an_insight_is_removed_with_null_and_kept_when_not_sent(edit, widget):
    kept = edit(widget("chart"), title="Another title").json()
    assert kept["insight"] == widget("chart")["insight"]
    assert edit(kept, insight=None).json()["insight"] is None
