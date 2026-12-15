"""The canvas routes, the request edit, report delete and restore, versions, and the export formats."""
import pytest


def page_of(draft):
    return draft["pages"][0]


def test_a_widget_gets_a_layout_and_no_new_version(client, draft, widget):
    chart = widget("chart")
    reply = client.patch(f"/widgets/{chart['id']}", json={"layout": {"width_px": 468, "height_px": 240, "page_break_before": True}})
    assert reply.status_code == 200 and reply.json()["layout"] == {"width_px": 468, "height_px": 240, "page_break_before": True}
    assert reply.json()["row_version"] == chart["row_version"]
    # What is not sent stays, and a null takes the value away.
    again = client.patch(f"/widgets/{chart['id']}", json={"layout": {"height_px": None, "row_break_before": True}}).json()
    assert again["layout"] == {"width_px": 468, "page_break_before": True, "row_break_before": True}


def test_a_layout_value_out_of_range_answers_422(client, widget):
    assert client.patch(f"/widgets/{widget('chart')['id']}", json={"layout": {"width_px": 5}}).status_code == 422


def test_a_page_is_renamed_and_moved(client, draft):
    added = client.post(f"/reports/{draft['id']}/pages", json={"title": "Second"}).json()
    moved = client.patch(f"/pages/{added['id']}", json={"title": "Annex", "columns": 3, "position": 0})
    assert (moved.json()["title"], moved.json()["columns"]) == ("Annex", 3)
    assert [p["title"] for p in client.get(f"/reports/{draft['id']}").json()["pages"]][0] == "Annex"


def test_the_pages_are_put_in_a_new_order(client, draft):
    added = client.post(f"/reports/{draft['id']}/pages", json={"title": "Second"}).json()
    order = [{"id": added["id"]}, {"id": draft["pages"][0]["id"]}]
    reply = client.patch(f"/reports/{draft['id']}/layout", json={"pages": order})
    assert [p["id"] for p in reply.json()["pages"]] == [added["id"], draft["pages"][0]["id"]]
    assert client.patch(f"/reports/{draft['id']}/layout", json={"pages": order[:1]}).status_code == 422


def test_a_deleted_widget_comes_back_in_its_place(client, draft, widget):
    chart, page = widget("chart"), page_of(draft)
    at = [w["id"] for w in page["widgets"]].index(chart["id"])
    assert client.delete(f"/pages/{page['id']}/widgets/{chart['id']}").status_code == 204
    back = client.post(f"/pages/{page['id']}/widgets/{chart['id']}/restore")
    assert back.status_code == 201 and back.json()["content"] == chart["content"]
    now = client.get(f"/reports/{draft['id']}").json()
    assert [w["id"] for w in now["pages"][0]["widgets"]].index(chart["id"]) == at
    assert now["verified"] == draft["verified"]
    assert client.post(f"/pages/{page['id']}/widgets/{chart['id']}/restore").status_code == 404


def test_put_on_the_draft_saves_like_patch(client, widget):
    text = widget("narrative")
    reply = client.put(f"/widgets/{text['id']}/draft", json={"row_version": text["row_version"], "title": "New title"})
    assert reply.status_code == 200 and reply.json()["title"] == "New title"


def test_an_image_widget_is_ready_at_once_and_no_job_fills_it(client, draft, run_jobs):
    page = page_of(draft)
    added = client.post("/widgets", json={"page_id": page["id"], "type": "image", "content": {"alt": "Mombasa", "fit": "cover"}})
    assert added.status_code == 201 and added.json()["job_id"] is None
    shown = added.json()["widget"]
    assert (shown["state"], shown["content"]["alt"], shown["content"]["fit"]) == ("draft", "Mombasa", "cover")


def test_an_image_widget_takes_a_picture_of_its_author(client, draft):
    from tests.test_chats import png
    page = page_of(draft)
    image = client.post("/widgets", json={"page_id": page["id"], "type": "image"}).json()["widget"]
    picture = client.post("/images", files={"file": ("a.png", png((40, 20)))}).json()
    saved = client.patch(f"/widgets/{image['id']}/draft", json={
        "row_version": image["row_version"], "content": {"image_id": picture["id"], "alt": "Port of Mombasa", "fit": "cover"}})
    assert saved.status_code == 200
    assert saved.json()["content"] == {"image_id": picture["id"], "alt": "Port of Mombasa", "fit": "cover"}
    # A field that is not a picture's, and a picture that does not exist, are refused.
    again = saved.json()["row_version"]
    assert client.patch(f"/widgets/{image['id']}/draft", json={"row_version": again, "content": {"blocks": []}}).status_code == 422
    assert client.patch(f"/widgets/{image['id']}/draft", json={"row_version": again, "content": {"image_id": "img_none"}}).status_code == 404


def test_a_report_is_deleted_and_restored(client, draft):
    assert client.delete(f"/reports/{draft['id']}").status_code == 204
    assert client.get(f"/reports/{draft['id']}").status_code == 404 and client.get("/reports").json() == []
    assert client.post(f"/reports/{draft['id']}/restore").json()["id"] == draft["id"]
    assert [r["id"] for r in client.get("/reports").json()] == [draft["id"]]


def test_the_request_is_edited_and_the_widgets_stay(client, draft):
    reply = client.patch(f"/reports/{draft['id']}/request", json={"tone": "Warm", "row_version": draft["row_version"]})
    assert reply.status_code == 200 and reply.json()["intake"]["tone"] == "Warm"
    assert len(reply.json()["pages"][0]["widgets"]) == len(draft["pages"][0]["widgets"])
    stale = client.patch(f"/reports/{draft['id']}/request", json={"tone": "Cold", "row_version": 1})
    assert (stale.status_code, stale.json()["code"]) == (409, "conflict")


def test_a_request_that_is_not_valid_is_refused_with_the_field(client, draft):
    reply = client.patch(f"/reports/{draft['id']}/request", json={"economies": []})
    assert reply.status_code == 422 and reply.json()["errors"][0]["field"].startswith("intake.economies")


def test_clearing_the_request_keeps_the_widgets(client, draft):
    reply = client.patch(f"/reports/{draft['id']}/request", json={"clear": True})
    assert reply.status_code == 200 and reply.json()["intake"]["economies"] == []
    assert len(reply.json()["pages"][0]["widgets"]) == len(draft["pages"][0]["widgets"])


def test_plan_starts_the_same_job_as_outline(client, report, run_jobs):
    job = client.post(f"/reports/{report['id']}/plan")
    assert job.status_code == 202
    run_jobs()
    assert client.get(f"/reports/{report['id']}").json()["status"] == "outline"


def test_the_guided_form_picks_the_pages(client, intake_request, run_jobs):
    intake_request["intake"] |= {"report_type": "country-profile", "sources": ["data360", "wdi"],
                                 "pages": [{"template": "key-figures", "layout": "three-columns"},
                                           {"template": "text-diagram", "layout": "two-columns"}]}
    made = client.post("/reports", json=intake_request)
    assert made.status_code == 201 and made.json()["intake"]["report_type"] == "country_profile"
    client.post(f"/reports/{made.json()['id']}/plan")
    run_jobs()
    pages = client.get(f"/reports/{made.json()['id']}").json()["pages"]
    # One indicator, so the three key figures of the template would show one figure three times: it is made once.
    assert [(p["title"], p["columns"], [w["type"] for w in p["widgets"]]) for p in pages] == [
        ("Key figures", 3, ["kpi"]), ("Text and diagram", 2, ["narrative", "image"])]
    assert pages[1]["widgets"][1]["state"] == "draft"


def planned_pages(client, intake_request, run_jobs, pages, indicators=None):
    intake_request["intake"] |= {"pages": pages} | ({"indicators": indicators} if indicators else {})
    made = client.post("/reports", json=intake_request).json()
    client.post(f"/reports/{made['id']}/plan")
    run_jobs()
    return client.get(f"/reports/{made['id']}").json()["pages"]


def test_a_template_never_shows_the_same_figure_twice(client, intake_request, run_jobs):
    pages = planned_pages(client, intake_request, run_jobs, [{"template": "header-charts", "layout": "two-columns"},
                                                             {"template": "header-charts", "layout": "two-columns"},
                                                             {"template": "text", "layout": "one-column"}])
    # One chart for the one indicator, one text for the report; the pages that would repeat them stay empty.
    assert [[w["type"] for w in p["widgets"]] for p in pages] == [["narrative", "chart"], [], []]


def test_two_indicators_fill_two_slots_of_a_type_and_no_more(client, intake_request, run_jobs, monkeypatch):
    from app import plan
    monkeypatch.setattr(plan, "target", lambda intake, chosen: {
        "indicator": {**chosen, "name": chosen["id"]}, "economies": intake["economies"], "period": intake["period"]})
    two = [{"database": "WB_WDI", "id": "A"}, {"database": "WB_WDI", "id": "B"}]
    pages = planned_pages(client, intake_request, run_jobs, [{"template": "key-figures", "layout": "three-columns"},
                                                             {"template": "header-charts", "layout": "two-columns"},
                                                             {"template": "chart", "layout": "one-column"}], two)
    shown = [[(w["type"], (w["plan"] or {}).get("indicator", {}).get("id")) for w in p["widgets"]] for p in pages]
    assert shown == [[("kpi", "A"), ("kpi", "B")],
                     [("narrative", None), ("chart", "A"), ("chart", "B")],
                     []]


@pytest.mark.parametrize("change, field", [({"sources": ["nope"]}, "intake.sources.0"),
                                           ({"sources": ["uploads"], "external_publishing": True}, "intake.sources.0"),
                                           ({"pages": [{"template": "nope"}]}, "intake.pages.0.template"),
                                           ({"pages": [{"template": "text", "layout": "three-columns"}]}, "intake.pages.0.layout")])
def test_the_new_intake_fields_are_checked(client, intake_request, change, field):
    intake_request["intake"] |= change
    reply = client.post("/reports", json=intake_request)
    assert reply.status_code == 422 and reply.json()["errors"][0]["field"] == field


def test_the_claims_of_one_widget_are_listed(client, widget):
    claims = client.get(f"/widgets/{widget('table')['id']}/claims").json()
    assert len(claims) == 5 and all(c["verdict"]["status"] == "verified" for c in claims)


def test_a_version_is_read_opened_and_costed(client, draft):
    version = client.post(f"/reports/{draft['id']}/finalise").json()
    read = client.get(f"/versions/{version['id']}").json()
    assert read["report"]["id"] == draft["id"] and read["claims"]
    assert client.post(f"/versions/{version['id']}/open").json()["id"] == draft["id"]
    assert client.get(f"/versions/{version['id']}/cost").json() == {"calls": 0, "tokens": 0}


def test_the_history_of_a_widget_follows_the_versions(client, draft, widget):
    client.post(f"/reports/{draft['id']}/finalise")
    history = client.get(f"/widgets/{widget('chart')['id']}/versions").json()
    assert history and history[0]["widget"]["id"] == widget("chart")["id"] and history[0]["version"]["number"] >= 1


@pytest.mark.parametrize("kind, start", [("pdf", b"%PDF"), ("html", b"<!doctype html>"), ("docx", b"PK"), ("pptx", b"PK")])
def test_every_format_is_made_and_downloaded(client, draft, run_jobs, kind, start):
    version = client.post(f"/reports/{draft['id']}/finalise").json()
    made = client.post(f"/versions/{version['id']}/exports", json={"format": kind}).json()
    run_jobs()
    state = client.get(f"/exports/{made['export_id']}").json()
    assert (state["status"], state["format"]) == ("ready", kind) and state["file_name"].endswith("." + kind)
    file = client.get(f"/exports/{made['export_id']}/download")
    assert file.status_code == 200 and file.content.startswith(start)


def test_the_word_and_powerpoint_files_hold_the_report(client, draft, run_jobs):
    from io import BytesIO

    from docx import Document
    from pptx import Presentation
    version = client.post(f"/reports/{draft['id']}/finalise").json()
    ids = {}
    for kind in ("docx", "pptx", "html"):
        ids[kind] = client.post(f"/versions/{version['id']}/exports", json={"format": kind}).json()["export_id"]
    run_jobs()
    got = {kind: client.get(f"/exports/{id}/download").content for kind, id in ids.items()}
    word = Document(BytesIO(got["docx"]))
    assert draft["title"] in " ".join(cell.text for table in word.tables for row in table.rows for cell in row.cells)
    deck = Presentation(BytesIO(got["pptx"]))
    # A cover, the contents, and a slide for each page of the report.
    assert len(deck.slides) == 2 + len(draft["pages"]) and deck.slides[0].shapes[0].fill.fore_color.rgb is not None
    html = got["html"].decode()
    assert "<svg" in html and "#0067B1" in html and draft["title"] in html


def test_an_unknown_format_is_refused(client, draft):
    version = client.post(f"/reports/{draft['id']}/finalise").json()
    assert client.post(f"/versions/{version['id']}/exports", json={"format": "odt"}).status_code == 422
    assert client.post(f"/versions/{version['id']}/exports").status_code == 202


def test_an_error_carries_a_code_for_the_front_end(client):
    assert client.get("/reports/rep_nope").json()["code"] == "not_found"
    assert client.get("/nope").json()["code"] == "not_found"


def test_a_job_that_waits_is_cancelled_and_never_starts(client, report, run_jobs):
    job = client.post(f"/reports/{report['id']}/plan").json()["job_id"]
    cancelled = client.post(f"/jobs/{job}/cancel")
    assert (cancelled.status_code, cancelled.json()["status"]) == (200, "cancelled")
    run_jobs()
    assert client.get(f"/jobs/{job}").json()["status"] == "cancelled"
    assert client.get(f"/reports/{report['id']}").json()["status"] == "intake"


def test_a_finished_job_cannot_be_cancelled(client, report, run_jobs):
    job = client.post(f"/reports/{report['id']}/plan").json()["job_id"]
    run_jobs()
    assert client.post(f"/jobs/{job}/cancel").status_code == 409
