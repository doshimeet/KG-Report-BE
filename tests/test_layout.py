"""Page layout: add a page, and move and resize the widgets of a page."""
import pytest


def ids(page):
    return [widget["id"] for widget in page["widgets"]]


def page_of(client, report, at=0):
    return client.get(f"/reports/{report['id']}").json()["pages"][at]


def layout(client, page, **changes):
    return client.patch(f"/pages/{page['id']}/layout", json=changes)


def test_a_page_is_added_after_the_last_one(client, draft):
    reply = client.post(f"/reports/{draft['id']}/pages", json={"title": "  Annex ", "columns": 1})
    assert reply.status_code == 201
    assert reply.json() | {"id": None} == {"id": None, "title": "Annex", "columns": 1, "widgets": []}
    pages = client.get(f"/reports/{draft['id']}").json()["pages"]
    assert [page["title"] for page in pages] == ["Overview", "Annex"] and pages[1]["id"] == reply.json()["id"]


def test_a_new_page_has_a_title_and_two_columns_unless_told_otherwise(client, planned):
    reply = client.post(f"/reports/{planned['id']}/pages", json={})
    assert (reply.status_code, reply.json()["title"], reply.json()["columns"]) == (201, "New page", 2)


@pytest.mark.parametrize("body", [{"columns": 0}, {"columns": 4}, {"title": " "}, {"title": "x" * 201}])
def test_a_page_that_is_not_valid_is_refused(client, draft, body):
    assert client.post(f"/reports/{draft['id']}/pages", json=body).status_code == 422


def test_the_example_request_is_one_the_api_takes(client, draft, example):
    page = draft["pages"][0]
    body = example("layout-request")
    for placed, id in zip(body["widgets"], ids(page)):
        placed["id"] = id
    reply = layout(client, page, **body)
    assert reply.status_code == 200 and [widget["width"] for widget in reply.json()["widgets"]][:2] == ["third", "full"]


def test_widgets_are_put_in_a_new_order_with_new_widths(client, draft):
    page = draft["pages"][0]
    order = ids(page)[::-1]
    reply = layout(client, page, widgets=[{"id": order[0], "width": "full"}, *({"id": id} for id in order[1:])])
    assert reply.status_code == 200 and ids(reply.json()) == order
    kept = {widget["id"]: widget["width"] for widget in page["widgets"]}
    assert [widget["width"] for widget in reply.json()["widgets"]] == ["full", *(kept[id] for id in order[1:])]
    assert kept[order[0]] != "full"
    assert page_of(client, draft) == reply.json()


def test_a_layout_change_leaves_content_versions_and_counts_alone(client, draft):
    page = draft["pages"][0]
    layout(client, page, title="Summary", columns=3, widgets=[{"id": id, "width": "third"} for id in ids(page)[::-1]])
    now = client.get(f"/reports/{draft['id']}").json()
    assert (now["pages"][0]["title"], now["pages"][0]["columns"]) == ("Summary", 3)
    before = {widget["id"]: widget for widget in page["widgets"]}
    for widget in now["pages"][0]["widgets"]:
        assert widget | {"width": None} == before[widget["id"]] | {"width": None}
    assert now["verified"] == draft["verified"] and now["current_version"] == draft["current_version"]


def test_a_widget_moves_to_another_page(client, draft):
    first = draft["pages"][0]
    second = client.post(f"/reports/{draft['id']}/pages", json={"title": "Annex"}).json()
    table, chart = ids(first)[3], ids(first)[2]
    reply = layout(client, second, widgets=[{"id": table}, {"id": chart, "width": "full"}])
    assert reply.status_code == 200 and ids(reply.json()) == [table, chart]
    assert ids(page_of(client, draft, 0)) == ids(first)[:2] and ids(page_of(client, draft, 1)) == [table, chart]
    report = client.get(f"/reports/{draft['id']}").json()
    assert report["verified"] == {"n": 14, "m": 14}
    assert client.get(f"/widgets/{table}/draft").json()["content"] == first["widgets"][3]["content"]


def test_only_the_title_or_the_columns_may_be_sent(client, draft):
    page = draft["pages"][0]
    assert layout(client, page, title="Only the title").json()["title"] == "Only the title"
    assert layout(client, page, columns=1).json()["columns"] == 1
    assert ids(page_of(client, draft)) == ids(page)


def test_a_layout_must_name_every_widget_of_the_page_once(client, draft, report):
    page = draft["pages"][0]
    left_out = layout(client, page, widgets=[{"id": id} for id in ids(page)[:3]])
    assert left_out.status_code == 422 and ids(page)[3] in left_out.json()["errors"][0]["message"]
    twice = layout(client, page, widgets=[{"id": id} for id in ids(page) + ids(page)[:1]])
    assert twice.json()["errors"] == [{"field": "widgets.4.id", "message": "This widget is in the request twice."}]
    unknown = layout(client, page, widgets=[{"id": id} for id in ids(page) + ["wid_000000"]])
    assert unknown.json()["errors"] == [{"field": "widgets.4.id", "message": "This widget is not in the report."}]
    assert layout(client, page, widgets=[{"id": id, "width": "wide"} for id in ids(page)]).status_code == 422
    assert layout(client, page, columns=4).status_code == 422
    assert ids(page_of(client, draft)) == ids(page)


def test_the_layout_of_an_outline_can_be_changed_too(client, planned):
    page = planned["pages"][0]
    assert ids(layout(client, page, widgets=[{"id": id} for id in ids(page)[::-1]]).json()) == ids(page)[::-1]


def test_no_layout_change_on_a_finalised_report_or_another_authors(client, draft, switch_author):
    page = draft["pages"][0]
    client.post(f"/reports/{draft['id']}/finalise")
    assert layout(client, page, title="Too late").status_code == 409
    assert client.post(f"/reports/{draft['id']}/pages", json={}).status_code == 409
    assert layout(client, {"id": "pg_000000"}, title="Nowhere").status_code == 404
    switch_author()
    assert layout(client, page, title="Not mine").status_code == 404
    assert client.post(f"/reports/{draft['id']}/pages", json={}).status_code == 404


def test_a_page_with_no_widgets_is_left_out_of_the_pdf(client, draft, run_jobs, monkeypatch):
    from app import export
    monkeypatch.setattr(export, "COMPRESS", 0)
    client.post(f"/reports/{draft['id']}/pages", json={"title": "An empty annex"})
    version = client.post(f"/reports/{draft['id']}/finalise").json()["id"]
    made = client.post(f"/versions/{version}/exports").json()
    run_jobs()
    text = client.get(f"/exports/{made['export_id']}/download").content.decode("latin-1")
    assert "Overview" in text and "An empty annex" not in text


def test_a_page_can_be_added_before_another(client, draft):
    url = f"/reports/{draft['id']}/pages"
    last = client.post(url, json={"title": "Closing"}).json()
    added = client.post(url, json={"title": "More", "before": last["id"]})
    assert added.status_code == 201
    assert [page["title"] for page in client.get(f"/reports/{draft['id']}").json()["pages"]][-2:] == ["More", "Closing"]
    refused = client.post(url, json={"title": "More", "before": "pg_other"})
    assert refused.status_code == 422 and refused.json()["errors"][0]["field"] == "before"
