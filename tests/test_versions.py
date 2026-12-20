"""Finalise a report, and a version as a PDF file."""
from pathlib import Path

import pytest
import reportlab
from PIL import Image
from pydantic import ValidationError

from app import catalog, export, files
from app.schemas import Brand, BrandFonts


def test_finalising_closes_the_report_with_a_second_version(client, draft, widget):
    reply = client.post(f"/reports/{draft['id']}/finalise")
    assert reply.status_code == 200
    made = reply.json()
    assert (made["number"], made["event"], made["verified"]) == (2, "finalised", {"n": 14, "m": 14})
    now = client.get(f"/reports/{draft['id']}").json()
    assert (now["status"], now["current_version"]["id"]) == ("finalised", made["id"])
    assert {w["state"] for w in now["pages"][0]["widgets"]} == {"finalised"}
    assert [v["event"] for v in client.get(f"/reports/{draft['id']}/versions").json()] == ["generation_complete", "finalised"]


def test_a_finalised_report_takes_no_more_changes(client, draft, widget, edit):
    client.post(f"/reports/{draft['id']}/finalise")
    assert edit(widget("narrative"), title="Too late").status_code == 409
    assert client.post(f"/widgets/{widget('chart')['id']}/regenerate").status_code == 409
    assert client.post("/widgets", json={"page_id": draft["pages"][0]["id"], "type": "kpi"}).status_code == 409
    assert client.delete(f"/pages/{draft['pages'][0]['id']}/widgets/{widget('kpi')['id']}").status_code == 409
    assert client.post(f"/reports/{draft['id']}/finalise").status_code == 409
    assert client.post(f"/reports/{draft['id']}/generate").status_code == 409


def test_a_hidden_or_failed_widget_keeps_its_state(client, draft, widget, edit):
    edit(widget("table"), state="hidden")
    client.post(f"/reports/{draft['id']}/finalise")
    states = {w["type"]: w["state"] for w in client.get(f"/reports/{draft['id']}").json()["pages"][0]["widgets"]}
    assert states == {"kpi": "finalised", "narrative": "finalised", "chart": "finalised", "table": "hidden"}


def test_an_outline_is_not_finalised(client, planned):
    assert client.post(f"/reports/{planned['id']}/finalise").status_code == 409


def test_only_a_settled_draft_of_ones_own_is_finalised(client, draft, widget, switch_author):
    client.post(f"/widgets/{widget('chart')['id']}/regenerate")
    assert client.post(f"/reports/{draft['id']}/finalise").status_code == 409
    switch_author()
    assert client.post(f"/reports/{draft['id']}/finalise").status_code == 404


def test_a_proposal_that_waits_blocks_finalising(client, draft, widget, answers, run_jobs):
    answers({"text": "Shorter: [C5]."})
    client.post(f"/widgets/{widget('narrative')['id']}/assist", json={"instruction": "Make it shorter."})
    run_jobs()
    assert client.post(f"/reports/{draft['id']}/finalise").status_code == 409


def test_a_version_keeps_the_report_as_it_was(client, draft, widget, edit):
    """Version 1 still holds the text the generate job wrote, after the author changed it."""
    from app import db
    edit(widget("narrative"), content={"blocks": [{"type": "paragraph", "children": [{"text": "Rewritten."}]}]})
    client.post(f"/reports/{draft['id']}/finalise")
    with db.open_session() as session:
        first, second = session.get(db.Report, draft["id"]).versions
        texts = [next(w for w in version.snapshot["report"]["pages"][0]["widgets"] if w["type"] == "narrative")["content"]
                 for version in (first, second)]
    assert texts[0] == widget("narrative")["content"] and texts[1]["blocks"][0]["children"] == [{"text": "Rewritten."}]
    assert len(first.snapshot["claims"]) == 5 and first.snapshot["claims"][0]["fingerprint"].startswith("sha256:")


@pytest.fixture
def exported(client, draft, run_jobs, monkeypatch):
    """The Kenya draft's first version as a PDF: the reply to the request, and the file once the job is done."""
    monkeypatch.setattr(export, "COMPRESS", 0)
    version = draft["current_version"]["id"]
    reply = client.post(f"/versions/{version}/exports")
    run_jobs()
    return reply, client.get(f"/exports/{reply.json()['export_id']}/download")


def test_an_export_is_a_job_that_ends_with_a_pdf(client, draft, exported, example):
    reply, file = exported
    assert reply.status_code == 202 and set(reply.json()) == set(example("export-accepted"))
    job = client.get(f"/jobs/{reply.json()['job_id']}").json()
    assert (job["kind"], job["status"], job["progress"], job["export_id"]) == (
        "export", "succeeded", {"done": 1, "total": 1}, reply.json()["export_id"])
    assert (file.status_code, file.headers["content-type"]) == (200, "application/pdf")
    assert file.content.startswith(b"%PDF-") and file.content.rstrip().endswith(b"%%EOF")
    assert "Kenya%20since%202019" in file.headers["content-disposition"] and "v1.pdf" in file.headers["content-disposition"]
    assert client.get(f"/reports/{draft['id']}").json()["status"] == "draft"


def test_the_pdf_holds_the_numbers_the_count_and_the_evidence(exported):
    text = exported[1].content.decode("latin-1")
    for expected in ("Kenya since 2019: income per person", "14 of 14 numbers verified against their source.",
                     "1,811.22", "1,645.71", "1,609.33", "GDP per capita by year", "Evidence", "1811.216518",
                     "The highest value of the period, 2019 to 2023.",
                     "Source: World Development Indicators \\(WDI\\), World Bank."):
        assert expected in text, expected
    assert "does not match its source" not in text


def test_a_number_that_did_not_pass_carries_a_star_in_the_pdf(client, draft, widget, edit, run_jobs, monkeypatch):
    monkeypatch.setattr(export, "COMPRESS", 0)
    edit(widget("narrative"), content={"blocks": [{"type": "paragraph", "children": [
        {"text": "About "}, {"claim": "clm_none", "display": "1,900.00", "verified": True}, {"text": " & more <b>."}]}]})
    edit(widget("chart"), content={"chart_type": "bar"})
    version = client.post(f"/reports/{draft['id']}/finalise").json()["id"]
    made = client.post(f"/versions/{version}/exports").json()
    run_jobs()
    text = client.get(f"/exports/{made['export_id']}/download").content.decode("latin-1")
    assert "1,900.00*" in text and "A number with a star does not match its source." in text
    assert "11 of 12 numbers verified" in text


def test_an_earlier_version_is_exported_as_it_was(client, draft, widget, edit, run_jobs, monkeypatch):
    monkeypatch.setattr(export, "COMPRESS", 0)
    edit(widget("narrative"), title="A new title for the text")
    client.post(f"/reports/{draft['id']}/finalise")
    made = client.post(f"/versions/{draft['current_version']['id']}/exports").json()
    run_jobs()
    text = client.get(f"/exports/{made['export_id']}/download").content.decode("latin-1")
    assert "Version 1," in text and "A new title for the text" not in text
    assert client.get(f"/reports/{draft['id']}").json()["status"] == "finalised"


def test_a_hidden_widget_is_left_out_of_the_pdf(client, draft, widget, edit, run_jobs, monkeypatch):
    monkeypatch.setattr(export, "COMPRESS", 0)
    edit(widget("table"), state="hidden")
    version = client.post(f"/reports/{draft['id']}/finalise").json()["id"]
    made = client.post(f"/versions/{version}/exports").json()
    run_jobs()
    text = client.get(f"/exports/{made['export_id']}/download").content.decode("latin-1")
    assert "GDP per capita by year" not in text and "GDP per capita, 2019 to 2023" in text
    # A text prints without a title, as on the canvas.
    assert "GDP per capita since 2019" not in text
    assert "9 of 9 numbers verified" in text


@pytest.mark.parametrize("kind, drawn", [("line", "LinePlot"), ("bar", "VerticalBarChart")])
def test_the_chart_is_drawn_as_the_kind_the_widget_has(widget, kind, drawn):
    picture = export.picture(widget("chart")["content"] | {"chart_type": kind})
    assert [type(part).__name__ for part in picture.contents] == [drawn]


def test_a_bar_chart_starts_at_zero(widget):
    chart = export.picture(widget("chart")["content"] | {"chart_type": "bar"}).contents[0]
    assert chart.valueAxis.valueMin == 0
    assert [chart.valueAxis.labelTextFormat(value) for value in (1800, 2.5, 0)] == ["1,800", "2.5", "0"]


def test_a_chart_takes_its_colors_from_the_brand_in_order(widget, monkeypatch):
    monkeypatch.setattr(catalog.BRAND.colors, "chart", ["#ff0000", "#00ff00"])
    content = widget("chart")["content"]
    lines = export.picture(content | {"series": content["series"] * 3}).contents[0].lines
    assert [lines[position].strokeColor.hexval() for position in range(3)] == ["0xff0000", "0x00ff00", "0xff0000"]


@pytest.fixture
def pdf(client, draft, run_jobs):
    """pdf() is the first version of the Kenya draft as the bytes of a new export."""
    def made():
        export_id = client.post(f"/versions/{draft['current_version']['id']}/exports").json()["export_id"]
        run_jobs()
        file = client.get(f"/exports/{export_id}/download")
        assert file.status_code == 200
        return file.content
    return made


def test_every_page_carries_the_name_of_the_brand_and_its_number(pdf, monkeypatch):
    monkeypatch.setattr(export, "COMPRESS", 0)
    text = pdf().decode("latin-1")
    assert text.count("(Development DataWorkBench)") == text.count("/Type /Page\n") == 2
    assert "(Page 1)" in text and "(Page 2)" in text and "(Page 3)" not in text
    assert "(Kenya since 2019: income per person. Version 1, " in text


def test_the_pdf_takes_its_look_from_the_brand(pdf, monkeypatch):
    monkeypatch.setattr(export, "COMPRESS", 0)
    brand = catalog.BRAND.model_copy(deep=True)
    brand.name, brand.footer = "Another name", "Official use only"
    brand.colors.bar, brand.colors.heading = "#ff0000", "#00ff00"
    monkeypatch.setattr(catalog, "BRAND", brand)
    text = pdf().decode("latin-1")
    assert "(Another name)" in text and "Development DataWorkBench" not in text
    assert text.count("(Official use only)") == 2 and "(Kenya since 2019: income per person. Version" not in text
    assert "1 0 0 rg" in text and "0 1 0 rg" in text


def test_the_fonts_of_the_brand_are_put_in_the_file_when_both_are_there(pdf, monkeypatch):
    folder = Path(reportlab.__file__).parent / "fonts"
    assert b"FontFile2" not in pdf()
    monkeypatch.setattr(catalog.BRAND, "fonts", BrandFonts(regular=str(folder / "Vera.ttf"), bold="fonts/missing.ttf"))
    assert b"FontFile2" not in pdf()
    monkeypatch.setattr(catalog.BRAND.fonts, "bold", str(folder / "VeraBd.ttf"))
    with_files = pdf()
    assert b"BitstreamVeraSans-Roman" in with_files and b"BitstreamVeraSans-Bold" in with_files
    # The file the tests read keeps its text as text.
    monkeypatch.setattr(export, "COMPRESS", 0)
    readable = pdf()
    assert b"(Development DataWorkBench)" in readable and b"FontFile2" not in readable


def test_the_logo_of_the_brand_is_drawn_once_for_all_pages(pdf, monkeypatch, tmp_path):
    with Image.open(catalog.CONFIG / catalog.BRAND.logo) as logo:
        assert logo.mode == "RGBA" and logo.width / logo.height == 5
    # A picture with a clear background is kept as the picture and its mask.
    assert pdf().count(b"/Subtype /Image") == 2
    Image.new("RGB", (40, 10), "white").save(tmp_path / "logo.png")
    monkeypatch.setattr(catalog.BRAND, "logo", str(tmp_path / "logo.png"))
    assert pdf().count(b"/Subtype /Image") == 1
    monkeypatch.setattr(catalog.BRAND, "logo", "")
    assert b"/Subtype /Image" not in pdf()


def test_a_color_of_the_brand_that_is_not_a_color_is_refused():
    brand = catalog.BRAND.model_dump()
    Brand.model_validate(brand)
    for wrong in ("navy", "#12345", "002244", "#0022445", "x#002244"):
        with pytest.raises(ValidationError):
            Brand.model_validate(brand | {"colors": brand["colors"] | {"bar": wrong}})


def test_a_file_that_is_not_ready_or_not_ones_own(client, draft, switch_author):
    made = client.post(f"/versions/{draft['current_version']['id']}/exports").json()
    assert client.get(f"/exports/{made['export_id']}/download").status_code == 409
    assert client.get("/exports/exp_000000/download").status_code == 404
    assert client.post("/versions/ver_000000/exports").status_code == 404
    switch_author()
    assert client.get(f"/exports/{made['export_id']}/download").status_code == 404
    assert client.post(f"/versions/{draft['current_version']['id']}/exports").status_code == 404


def test_an_export_that_crashes_fails_and_leaves_the_report(client, draft, run_jobs, monkeypatch):
    monkeypatch.setattr(files, "put", lambda name, data: 1 / 0)
    made = client.post(f"/versions/{draft['current_version']['id']}/exports").json()
    run_jobs()
    assert client.get(f"/jobs/{made['job_id']}").json()["status"] == "failed"
    reply = client.get(f"/exports/{made['export_id']}/download")
    assert reply.status_code == 409 and reply.json()["detail"] == "The export is failed."
    assert client.get(f"/reports/{draft['id']}").json()["status"] == "draft"


def test_every_queue_the_code_uses_is_one_the_laptop_stack_has():
    import json
    from pathlib import Path

    from app import queue
    declared = json.loads(Path("queues.json").read_text())["UserConfig"]["Namespaces"][0]["Queues"]
    assert {entry["Name"] for entry in declared} == set(queue.NAMES) == {"plan-jobs", "generate-jobs", "export-jobs"}
    assert queue.QUEUES["export"] == "export-jobs"


def test_a_file_is_read_back_from_the_folder_it_was_put_in(tmp_path, monkeypatch):
    from app.settings import settings
    monkeypatch.setattr(settings, "files_connection", f"folder:{tmp_path / 'kept'}")
    files.put("a.pdf", b"%PDF-1.4 test")
    assert files.get("a.pdf") == b"%PDF-1.4 test" and (tmp_path / "kept" / "a.pdf").exists()
