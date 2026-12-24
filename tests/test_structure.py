"""The structure of a report: sections written around its widgets."""
import json

import pytest

from app import model, structure

PAGES = [{"layout": "one-column", "widgets": [{"elements": [{"type": "chart", "chart_type": "line"}], "width": "full"}]},
         {"layout": "one-column", "widgets": [{"elements": [{"type": "table"}], "width": "full"}]}]
ALL = [{"id": "contents"}, {"id": "introduction"}, {"id": "overview"}, {"id": "findings"}, {"id": "comparison"}, {"id": "conclusion"}, {"id": "sources"}]


def made(client, run_jobs, intake_request, sections, **more):
    body = {**intake_request, "intake": {**intake_request["intake"], "pages": PAGES, "sections": sections, **more}}
    answer = client.post("/reports", json=body)
    assert answer.status_code == 201, answer.text
    id = answer.json()["id"]
    client.post(f"/reports/{id}/outline")
    run_jobs()
    client.post(f"/reports/{id}/generate")
    run_jobs()
    return client.get(f"/reports/{id}").json()


def sections_of(report):
    return [widget for page in report["pages"] for widget in page["widgets"] if "section" in widget]


def words(widget):
    return " ".join("".join(piece.get("text") or piece["display"] for piece in block["children"]) for block in widget["content"]["blocks"])


def layout(report):
    return [[widget["section"]["id"] if "section" in widget else widget["type"] for widget in page["widgets"]] for page in report["pages"]]


def test_the_sections_are_offered(client):
    offered = client.get("/config/report-sections").json()
    assert [one["id"] for one in offered] == ["contents", "introduction", "overview", "comparison", "conclusion", "sources"]
    assert [one["id"] for one in offered if one["suggested"]] == ["introduction", "overview", "comparison", "conclusion"]


def test_a_report_without_sections_is_as_before(client, run_jobs, intake_request, draft):
    assert "sections" not in draft["intake"] and not sections_of(draft)


def test_the_sections_stand_around_the_widgets_and_are_written_from_the_data(client, run_jobs, intake_request):
    report = made(client, run_jobs, intake_request, ALL)
    assert report["status"] == "draft"
    assert layout(report) == [["contents", "introduction", "overview"], ["chart"], ["table"], ["comparison", "conclusion", "sources"]]
    # The pages of widgets are named after what they show, not Page 1.
    assert not any(page["title"].startswith("Page ") for page in report["pages"])
    by_id = {widget["section"]["id"]: widget for widget in sections_of(report)}
    assert all(widget["state"] == "draft" and widget["width"] == "full" for widget in by_id.values())
    assert by_id["contents"]["content"] == {"blocks": []}
    for id in ("introduction", "overview", "comparison", "conclusion", "sources"):
        assert words(by_id[id]), id
        # Every number is checked against its source, and none is typed.
        assert by_id[id]["verified"]["n"] == by_id[id]["verified"]["m"], id
    assert by_id["overview"]["verified"]["m"] > 0
    assert "Conclusion" in words(by_id["introduction"]) and "Table of contents" not in words(by_id["introduction"])
    shown = [widget["id"] for page in report["pages"] for widget in page["widgets"] if "section" not in widget]
    assert by_id["conclusion"]["section"]["from"] == shown


def test_without_a_place_for_the_findings_the_usual_one_is_taken(client, run_jobs, intake_request):
    report = made(client, run_jobs, intake_request, [{"id": "conclusion"}, {"id": "introduction"}])
    assert layout(report) == [["introduction"], ["chart"], ["table"], ["conclusion"]]


def test_a_section_of_the_author_s_own_waits_for_them_without_a_model(client, run_jobs, intake_request):
    report = made(client, run_jobs, intake_request, [{"id": "findings"}, {"id": "own-1", "title": "Policy context", "about": "Recent reforms"}])
    own = sections_of(report)[0]
    assert own["title"] == "Policy context" and own["state"] == "draft" and words(own) == ""


@pytest.mark.parametrize("sections, field", [
    ([{"id": "introduction"}, {"id": "introduction"}], "intake.sections"),
    ([{"id": "own-1"}], "intake.sections"),
    ([{"id": "appendix"}], "intake.sections.0.id"),
])
def test_wrong_sections_are_refused(client, intake_request, sections, field):
    answer = client.post("/reports", json={**intake_request, "intake": {**intake_request["intake"], "sections": sections}})
    assert answer.status_code == 422 and field in json.dumps(answer.json())


def test_a_draft_is_organized_later_and_its_widgets_stay(client, run_jobs, draft):
    before = [widget for page in draft["pages"] for widget in page["widgets"]]
    answer = client.put(f"/reports/{draft['id']}/sections", json={"sections": ALL})
    assert answer.status_code == 200, answer.text
    assert answer.json()["job_id"] and answer.json()["report"]["status"] == "draft"
    # No second change while the first is written.
    assert client.put(f"/reports/{draft['id']}/sections", json={"sections": ALL}).status_code == 409
    run_jobs()
    report = client.get(f"/reports/{draft['id']}").json()
    after = [widget for page in report["pages"] for widget in page["widgets"] if "section" not in widget]
    assert [widget["id"] for widget in after] == [widget["id"] for widget in before]
    assert [widget["content"] for widget in after] == [widget["content"] for widget in before]
    assert len(sections_of(report)) == 6 and all(widget["state"] == "draft" for widget in sections_of(report))
    assert len(report["intake"]["sections"]) == 7


def test_a_change_of_the_sections_writes_only_what_is_new(client, run_jobs, intake_request):
    report = made(client, run_jobs, intake_request, ALL)
    intro = next(widget for widget in sections_of(report) if widget["section"]["id"] == "introduction")
    client.patch(f"/widgets/{intro['id']}/draft", json={"row_version": intro["row_version"], "content": {"blocks": [{"type": "paragraph", "children": [{"text": "Mine."}]}]}})
    url = f"/reports/{report['id']}/sections"
    # Only moved, renamed and taken out: no job.
    answer = client.put(url, json={"sections": [{"id": "introduction", "title": "Background"}, {"id": "findings"}, {"id": "conclusion"}]}).json()
    assert answer["job_id"] is None and layout(answer["report"]) == [["introduction"], ["chart"], ["table"], ["conclusion"]]
    kept = sections_of(answer["report"])[0]
    assert kept["id"] == intro["id"] and kept["title"] == "Background" and words(kept) == "Mine."
    answer = client.put(url, json={"sections": [{"id": "introduction"}], "rewrite": True}).json()
    run_jobs()
    again = client.get(f"/reports/{report['id']}").json()
    assert answer["job_id"] and layout(again) == [["introduction"], ["chart"], ["table"]]
    assert words(sections_of(again)[0]) != "Mine."
    # No sections at all: the widgets alone.
    assert layout(client.put(url, json={"sections": []}).json()["report"]) == [["chart"], ["table"]]


def test_stopping_the_job_leaves_a_draft(client, run_jobs, draft):
    job = client.put(f"/reports/{draft['id']}/sections", json={"sections": ALL}).json()["job_id"]
    assert client.post(f"/jobs/{job}/cancel").status_code == 200
    report = client.get(f"/reports/{draft['id']}").json()
    assert report["status"] == "draft" and {widget["state"] for widget in sections_of(report)} == {"planned"}
    # The next change writes what was left.
    client.put(f"/reports/{draft['id']}/sections", json={"sections": ALL})
    run_jobs()
    assert {widget["state"] for widget in sections_of(client.get(f"/reports/{draft['id']}").json())} == {"draft"}


def test_the_model_is_told_what_each_section_is_for(client, run_jobs, intake_request, monkeypatch):
    asked = []

    def ask(rules, request, *_):
        asked.append((rules, request))
        if rules == structure.BRIEF:
            return {"sections": [f"Cover part {name}." for name in ("one", "two", "three", "four", "five")]}
        if "titles" in rules or "title" in rules and "pages" in rules:
            return {}
        return {"text": "The value was [C1] percent."}
    monkeypatch.setattr(model, "ask", ask)
    monkeypatch.setattr(model, "on", lambda: True)
    monkeypatch.setattr(model, "private", lambda: True)
    chosen = [*ALL[:-1], {"id": "own-1", "title": "Policy context", "about": "Recent reforms in the energy sector"}]
    report = made(client, run_jobs, intake_request, chosen)
    by_id = {widget["section"]["id"]: widget for widget in sections_of(report)}
    assert by_id["own-1"]["section"]["covers"] == "Cover part five."
    assert "percent" in words(by_id["own-1"]) and by_id["own-1"]["verified"] == {"n": 1, "m": 1}
    own = next(request for _, request in asked if 'Write the section "Policy context"' in request)
    assert "Recent reforms in the energy sector" in own and "Cover part five." in own
    # It is shown what the earlier sections say, without their values.
    assert "Overview: The value was (value) percent." in own
    assert "state no value and no finding" in next(request for _, request in asked if "Write the introduction" in request)


def test_an_answer_that_breaks_a_rule_leaves_the_section_to_the_template(client, run_jobs, intake_request, monkeypatch):
    monkeypatch.setattr(model, "ask", lambda *_: {"text": "It was 7.7 percent."})
    monkeypatch.setattr(model, "on", lambda: True)
    monkeypatch.setattr(model, "private", lambda: True)
    report = made(client, run_jobs, intake_request, ALL)
    assert all("7.7" not in words(widget) and widget["state"] == "draft" for widget in sections_of(report))


@pytest.mark.parametrize("format", ["pdf", "html", "docx", "pptx"])
def test_every_file_holds_the_sections(client, run_jobs, intake_request, format, monkeypatch):
    from app import export
    monkeypatch.setattr(export, "COMPRESS", 0)
    report = made(client, run_jobs, intake_request, ALL)
    version = client.get(f"/reports/{report['id']}/versions").json()[-1]
    export_id = client.post(f"/versions/{version['id']}/exports", json={"format": format}).json()["export_id"]
    run_jobs()
    file = client.get(f"/exports/{export_id}/download")
    assert file.status_code == 200, file.text
    if format == "html":
        assert file.text.count(">Table of contents<") == 1 and file.text.count(">Conclusion</a>") == 1 and "<h2>Conclusion</h2>" in file.text
        assert "Closing" not in file.text and "Opening" not in file.text
    if format == "docx":
        from io import BytesIO

        from docx import Document
        doc = Document(BytesIO(file.content))
        heads = [one.text for one in doc.paragraphs if one.style.name == "Heading 1"]
        assert heads[:3] == ["Table of contents", "Introduction", "Overview"] and heads[-1] == "Data and sources"


def test_a_widget_from_the_chat_goes_before_the_closing_sections(client, run_jobs, intake_request):
    report = made(client, run_jobs, intake_request, ALL)
    from app import db
    with db.open_session() as session:
        assert structure.body_page(session.get(db.Report, report["id"])).id == report["pages"][2]["id"]


def test_the_chat_of_the_report_counts_its_sections_apart_from_its_widgets(client, run_jobs, intake_request):
    report = made(client, run_jobs, intake_request, [{"id": "introduction"}, {"id": "findings"}, {"id": "conclusion"}])
    chat = client.post("/chats", json={"report_id": report["id"], "introduce": True}).json()
    said = client.get(f"/chats/{chat['id']}/messages").json()[1]["text"]
    assert said.startswith("Your report is ready: 2 widgets and 2 sections, built from")
