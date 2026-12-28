"""A widget the author built from several elements: planned, filled, checked, edited and exported as one widget."""
import io
import zipfile

import pytest

BUILT = [{"type": "kpi", "figures": "one"}, {"type": "chart", "chart_type": "bar"}, {"type": "narrative"}]


def guided(client, intake_request, run_jobs, pages):
    intake_request["intake"] |= {"pages": pages}
    made = client.post("/reports", json=intake_request)
    assert made.status_code == 201, made.json()
    id = made.json()["id"]
    for step in ("plan", "generate"):
        assert client.post(f"/reports/{id}/{step}").status_code == 202
        run_jobs()
        if step == "plan":
            planned = client.get(f"/reports/{id}").json()
    return planned, client.get(f"/reports/{id}").json()


@pytest.fixture
def built(client, intake_request, run_jobs):
    return guided(client, intake_request, run_jobs, [{"layout": "two-columns", "widgets": [
        {"title": "Headline", "elements": BUILT, "layout": {"height_px": 582}},
        {"elements": [{"type": "table"}, {"type": "image"}], "width": "full"},
        {"elements": [{"type": "chart", "chart_type": "area"}]}]}])


def test_the_elements_are_planned_as_one_widget(built):
    page = built[0]["pages"][0]
    first, second, third = page["widgets"]
    assert (page["title"], page["columns"]) == ("Page 1", 2)
    assert [w["type"] for w in page["widgets"]] == ["combined", "combined", "chart"]
    assert first["title"] == "Headline" and first["layout"] == {"height_px": 582} and first["content"] is None
    assert [e["type"] for e in first["plan"]["elements"]] == ["kpi", "chart", "narrative"]
    assert second["width"] == "full" and second["title"]


def test_every_element_is_filled_and_checked(built):
    first, second, third = built[1]["pages"][0]["widgets"]
    kpi, chart, text = first["content"]["elements"]
    assert kpi["content"]["figures"] == "one" and chart["content"]["chart_type"] == "bar"
    assert chart["content"]["description"].startswith("Bar chart")
    assert text["content"]["blocks"] and first["insight"] is None and first["source_line"]
    assert first["state"] == "draft" and first["verified"]["n"] == first["verified"]["m"] > 0
    assert [e["type"] for e in second["content"]["elements"]] == ["table", "image"] and second["insight"]
    assert third["content"]["chart_type"] == "area"


def edit(client, widget, elements):
    return client.patch(f"/widgets/{widget['id']}/draft", json={"row_version": widget["row_version"], "content": {"elements": elements}})


def test_an_element_is_edited_by_its_place_and_a_rebuild_keeps_the_style(client, built, run_jobs):
    first = built[1]["pages"][0]["widgets"][0]
    reply = edit(client, first, [{"index": 0, "content": {"figures": "all"}}, {"index": 1, "content": {"chart_type": "line"}},
                                 {"index": 2, "content": {"blocks": [{"type": "paragraph", "children": [{"text": "Mine."}]}]}}])
    kpi, chart, text = reply.json()["content"]["elements"]
    assert kpi["content"]["figures"] == "all" and chart["content"]["chart_type"] == "line" and chart["content"]["series"]
    assert text["content"]["blocks"][0]["children"] == [{"text": "Mine."}]
    assert client.post(f"/widgets/{first['id']}/regenerate").status_code == 202
    run_jobs()
    again = client.get(f"/widgets/{first['id']}/draft").json()["content"]["elements"]
    assert again[0]["content"]["figures"] == "all" and again[1]["content"]["chart_type"] == "line"


@pytest.mark.parametrize("change", [{"index": 9, "content": {}}, {"index": 1, "content": {"chart_type": "nope"}},
                                    {"index": 0, "content": {"items": []}}])
def test_a_wrong_edit_of_an_element_changes_nothing(client, built, change):
    first = built[1]["pages"][0]["widgets"][0]
    assert edit(client, first, [change]).status_code == 422
    assert client.get(f"/widgets/{first['id']}/draft").json()["content"] == first["content"]


def test_a_number_typed_into_an_element_is_not_verified(client, built):
    first = built[1]["pages"][0]["widgets"][0]
    saved = edit(client, first, [{"index": 2, "content": {"blocks": [{"type": "paragraph", "children": [{"text": "It was 99.5."}]}]}}]).json()
    assert saved["verified"]["n"] < saved["verified"]["m"]


@pytest.mark.parametrize("widget, field", [
    ({"elements": []}, "elements"), ({"elements": [{"type": "image"}, {"type": "image"}]}, "elements"),
    ({"elements": [{"type": "nope"}]}, "elements"),
    ({"elements": BUILT, "indicator": {"database": "WB_WDI", "id": "NOT_IN_THE_REQUEST"}}, "indicator")])
def test_a_wrong_widget_is_refused(client, intake_request, widget, field):
    intake_request["intake"] |= {"pages": [{"widgets": [widget]}]}
    reply = client.post("/reports", json=intake_request)
    assert reply.status_code == 422 and field in str(reply.json()["errors"])


def test_a_combined_widget_is_added_to_a_draft(client, draft, run_jobs):
    page = draft["pages"][0]["id"]
    made = client.post("/widgets", json={"page_id": page, "type": "combined", "elements": BUILT, "title": "Mine"})
    assert made.status_code == 201 and made.json()["widget"]["type"] == "combined"
    run_jobs()
    widget = client.get(f"/widgets/{made.json()['widget']['id']}/draft").json()
    assert widget["state"] == "draft" and len(widget["content"]["elements"]) == 3
    alone = client.post("/widgets", json={"page_id": page, "type": "combined", "elements": [{"type": "narrative"}]})
    assert alone.status_code == 201 and alone.json()["widget"]["type"] == "narrative"
    picture = client.post("/widgets", json={"page_id": page, "type": "combined", "elements": [{"type": "image"}]})
    assert picture.json()["widget"]["type"] == "image" and picture.json()["job_id"] is None
    assert client.post("/widgets", json={"page_id": page, "type": "combined"}).status_code == 422
    assert client.post("/widgets", json={"page_id": page, "type": "chart", "elements": BUILT}).status_code == 422


def test_every_format_holds_every_element(client, built, run_jobs, monkeypatch):
    from app import export
    monkeypatch.setattr(export, "COMPRESS", 0)
    id = built[1]["id"]
    finalised = client.post(f"/reports/{id}/finalise")
    assert finalised.status_code in (200, 201), finalised.json()
    files = {}
    for format in ("pdf", "html", "docx", "pptx"):
        made = client.post(f"/versions/{finalised.json()['id']}/exports", json={"format": format}).json()
        run_jobs()
        reply = client.get(f"/exports/{made['export_id']}/download")
        assert reply.status_code == 200, (format, reply.text[:300])
        files[format] = reply.content
    assert files["html"].count(b"<article") == 3 and files["html"].count(b"<svg") == 2 and b"Headline" in files["pdf"]
    # One figure, as chosen: the value of the last year, once as a large figure.
    assert files["html"].count(b'class="big"') == 1
    assert "Headline" in zipfile.ZipFile(io.BytesIO(files["docx"])).read("word/document.xml").decode()
    assert len([name for name in zipfile.ZipFile(io.BytesIO(files["pptx"])).namelist() if "charts/chart" in name and name.endswith(".xml") and "rels" not in name]) == 2


def put(client, widget, elements):
    return client.put(f"/widgets/{widget['id']}/elements", json={"row_version": widget["row_version"], "elements": elements})


def test_a_text_dropped_beside_a_chart_makes_one_widget_of_both(client, built):
    chart = built[1]["pages"][0]["widgets"][2]
    reply = put(client, chart, [{"index": 0, "type": "chart"}, {"type": "narrative", "beside": True}])
    assert reply.status_code == 200, reply.json()
    widget = reply.json()["widget"]
    # Nothing to fetch: the chart keeps what it shows, and the text starts empty, to be written in.
    assert reply.json()["job_id"] is None and widget["type"] == "combined" and widget["state"] == "draft"
    first, second = widget["content"]["elements"]
    assert first["content"] == chart["content"] and "beside" not in first
    assert second == {"id": second["id"], "type": "narrative", "content": {"blocks": []}, "beside": True}
    assert [e["type"] for e in widget["plan"]["elements"]] == ["chart", "narrative"]
    assert widget["plan"]["elements"][0]["chart_type"] == "area" and widget["row_version"] == chart["row_version"] + 1
    assert widget["title"] != chart["title"] or "," in widget["title"]


def test_an_element_with_data_is_filled_and_what_was_there_stays(client, built, run_jobs):
    first = built[1]["pages"][0]["widgets"][0]
    mine = {"blocks": [{"type": "paragraph", "children": [{"text": "Mine."}]}]}
    first = edit(client, first, [{"index": 2, "content": mine}]).json()
    reply = put(client, first, [{"index": 2, "type": "narrative"}, {"index": 1, "type": "chart"},
                                {"type": "table", "beside": True}, {"index": 0, "type": "kpi"}])
    assert reply.status_code == 200 and reply.json()["job_id"] and reply.json()["widget"]["state"] == "generating"
    run_jobs()
    widget = client.get(f"/widgets/{first['id']}/draft").json()
    text, chart, table, kpi = widget["content"]["elements"]
    assert text["content"] == mine and chart["content"] == first["content"]["elements"][1]["content"]
    assert table["content"]["rows"] and table["beside"] is True and kpi["content"]["figures"] == "one"
    assert widget["state"] == "draft" and widget["verified"]["m"] > 0


def test_taking_out_all_but_one_element_leaves_a_plain_widget(client, built):
    first = built[1]["pages"][0]["widgets"][0]
    widget = put(client, first, [{"index": 1, "type": "chart"}]).json()["widget"]
    assert widget["type"] == "chart" and widget["content"] == first["content"]["elements"][1]["content"]
    assert [(e["type"], e["chart_type"]) for e in widget["plan"]["elements"]] == [("chart", "bar")]


def test_a_text_and_a_picture_need_no_indicator_and_no_job(client, draft, run_jobs):
    page = draft["pages"][0]["id"]
    text = client.post("/widgets", json={"page_id": page, "type": "narrative", "by_hand": True}).json()["widget"]
    reply = put(client, text, [{"index": 0, "type": "narrative"}, {"type": "image", "beside": True}])
    assert reply.json()["job_id"] is None and reply.json()["widget"]["plan"] is None
    both = reply.json()["widget"]
    # A data element shows the first indicator of the report.
    more = put(client, both, [{"index": 0, "type": "narrative"}, {"index": 1, "type": "image", "beside": True}, {"type": "kpi"}])
    assert more.status_code == 200 and more.json()["widget"]["plan"]["indicator"]["id"]
    run_jobs()
    widget = client.get(f"/widgets/{text['id']}/draft").json()
    assert widget["state"] == "draft" and widget["content"]["elements"][2]["content"]["items"]


@pytest.mark.parametrize("elements", [
    [{"type": "narrative", "beside": True}],
    [{"index": 0, "type": "kpi"}],
    [{"index": 7, "type": "chart"}],
    [{"type": "narrative"}, {"type": "image", "beside": True}, {"type": "image", "beside": True}, {"type": "image", "beside": True}],
    [{"type": "image"}, {"type": "image"}]])
def test_wrong_elements_change_nothing(client, built, elements):
    chart = built[1]["pages"][0]["widgets"][2]
    assert put(client, chart, elements).status_code == 422
    assert client.get(f"/widgets/{chart['id']}/draft").json()["content"] == chart["content"]


def test_a_stale_or_finalised_widget_keeps_its_elements(client, built):
    chart = built[1]["pages"][0]["widgets"][2]
    assert put(client, chart | {"row_version": 0}, [{"type": "narrative"}]).status_code == 409
    assert client.post(f"/reports/{built[1]['id']}/finalise").status_code in (200, 201)
    assert put(client, chart, [{"type": "narrative"}]).status_code == 409


def test_elements_side_by_side_share_a_row_in_every_format(client, built, run_jobs, monkeypatch):
    from app import export
    monkeypatch.setattr(export, "COMPRESS", 0)
    chart = built[1]["pages"][0]["widgets"][2]
    put(client, chart, [{"index": 0, "type": "chart"}, {"type": "narrative", "beside": True}])
    version = client.post(f"/reports/{built[1]['id']}/finalise").json()["id"]
    files = {}
    for format in ("pdf", "html", "docx", "pptx"):
        made = client.post(f"/versions/{version}/exports", json={"format": format}).json()
        run_jobs()
        reply = client.get(f"/exports/{made['export_id']}/download")
        assert reply.status_code == 200, (format, reply.text[:300])
        files[format] = reply.content
    assert b'<div class="row"><div><svg' in files["html"]


INCOME = {"source": "data360", "database": "WB_WDI", "id": "WB_WDI_NY_GDP_PCAP_KD"}
PEOPLE = {"source": "data360", "database": "WB_WDI", "id": "WB_WDI_SP_POP_TOTL"}


@pytest.fixture
def mixed(client, intake_request, run_jobs):
    """One widget with two indicators: a chart of the first, and a figure, a table and a text of the second."""
    intake_request["intake"]["indicators"] = [INCOME, PEOPLE]
    return guided(client, intake_request, run_jobs, [{"layout": "one-column", "widgets": [
        {"indicator": INCOME, "elements": [{"type": "chart", "chart_type": "line", "indicator": INCOME}, {"type": "kpi", "figures": "one", "indicator": PEOPLE},
                                           {"type": "table", "indicator": PEOPLE}, {"type": "narrative", "indicator": PEOPLE}]}]}])


def test_a_widget_mixes_indicators(mixed):
    planned, filled = (report["pages"][0]["widgets"][0] for report in mixed)
    # The indicator of the widget itself is not repeated on its elements.
    assert [(element["indicator"] or {}).get("id") for element in planned["plan"]["elements"]] == [None] + [PEOPLE["id"]] * 3
    assert "GDP per capita" in planned["title"] and "Population" in planned["title"]
    chart, figure, table, text = (element["content"] for element in filled["content"]["elements"])
    assert "GDP per capita" in chart["y"]["title"] and "Population" in table["columns"][2]["label"]
    about = {id: claim for id, claim in mixed[1]["claims"].items()}
    assert "Population" in about[figure["items"][0]["value"]["claim"]]["indicator"]
    said = [piece["claim"] for block in text["blocks"] for piece in block["children"] if "claim" in piece]
    assert said and all("Population" in about[id]["indicator"] for id in said)
    assert filled["state"] == "draft" and filled["verified"]["n"] == filled["verified"]["m"] > 0


def test_an_element_keeps_its_indicator_when_the_others_change(client, mixed, run_jobs):
    widget = mixed[1]["pages"][0]["widgets"][0]
    reply = client.put(f"/widgets/{widget['id']}/elements", json={"row_version": widget["row_version"], "elements": [
        {"type": "table", "index": 2}, {"type": "chart", "chart_type": "line", "index": 0}, {"type": "map", "indicator": PEOPLE}]})
    assert reply.status_code == 200, reply.json()
    run_jobs()
    saved = client.get(f"/widgets/{widget['id']}/draft").json()
    assert [(element["indicator"] or {}).get("id") for element in saved["plan"]["elements"]] == [PEOPLE["id"], None, PEOPLE["id"]]
    assert saved["content"]["elements"][2]["content"]["indicator"]["id"] == PEOPLE["id"]
    alone = client.put(f"/widgets/{widget['id']}/elements", json={"row_version": saved["row_version"], "elements": [{"type": "table", "index": 0}]}).json()["widget"]
    assert alone["type"] == "table" and alone["plan"]["indicator"]["id"] == PEOPLE["id"]


def test_an_element_shows_only_an_indicator_of_the_request(client, intake_request):
    intake_request["intake"]["indicators"] = [INCOME]
    intake_request["intake"] |= {"pages": [{"layout": "one-column", "widgets": [{"elements": [{"type": "table", "indicator": PEOPLE}]}]}]}
    assert client.post("/reports", json=intake_request).status_code == 422
