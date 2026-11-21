"""Report types: the pages and widgets a report starts with come from config/report-types.json."""
import pytest
from pydantic import ValidationError

from app import catalog, db
from app.schemas import ReportType

GDP = {"database": "WB_WDI", "id": "WB_WDI_NY_GDP_PCAP_KD"}
POPULATION = {"database": "WB_WDI", "id": "WB_WDI_SP_POP_TOTL"}


def planned(client, run_jobs, intake_request, **intake):
    intake_request["intake"] |= intake
    reply = client.post("/reports", json=intake_request)
    assert reply.status_code == 201, reply.json()
    client.post(f"/reports/{reply.json()['id']}/outline")
    run_jobs()
    return client.get(f"/reports/{reply.json()['id']}").json()


def shape(report):
    return [(page["title"], page["columns"], [(widget["type"], widget["width"]) for widget in page["widgets"]])
            for page in report["pages"]]


def test_the_recipe_of_the_type_decides_the_pages_and_the_widgets(client, run_jobs, intake_request, monkeypatch):
    recipe = ReportType.model_validate({"id": "country_profile", "name": "Any", "enabled": True, "pages": [
        {"title": "First", "columns": 3, "widgets": [{"type": "table", "width": "full"}, {"type": "narrative", "width": "half"}]},
        {"title": "Second", "columns": 1, "widgets": [{"type": "kpi", "width": "third"}]}]})
    monkeypatch.setattr(catalog, "REPORT_TYPES", [recipe])
    report = planned(client, run_jobs, intake_request, indicators=[GDP, POPULATION])
    # A data widget is made for each indicator. A text is written from every claim, so a page holds it once.
    assert shape(report) == [("First", 3, [("table", "full"), ("narrative", "half"), ("table", "full")]),
                             ("Second", 1, [("kpi", "third"), ("kpi", "third")])]
    first, second = report["pages"]
    assert [widget["title"].split(" ")[0] for widget in first["widgets"] + second["widgets"]] == [
        "GDP", "GDP", "Population,", "GDP", "Population,"]
    assert report["status"] == "outline" and {widget["state"] for widget in first["widgets"]} == {"planned"}
    with db.open_session() as session:
        assert [session.get(db.Page, page["id"]).position for page in report["pages"]] == [0, 1]


@pytest.mark.parametrize("kind, intake, pages", [
    ("country_profile", {}, ["Overview"]),
    ("comparative_analysis", {"economies": ["KEN", "USA"]}, ["Comparison"]),
    ("thematic_brief", {"indicators": [GDP, POPULATION]}, ["Key messages", "Evidence"]),
])
def test_each_type_of_the_file_fills_in_with_every_number_verified(client, run_jobs, intake_request, kind, intake, pages):
    report = planned(client, run_jobs, intake_request, report_type=kind, **intake)
    assert [page["title"] for page in report["pages"]] == pages
    client.post(f"/reports/{report['id']}/generate")
    run_jobs()
    report = client.get(f"/reports/{report['id']}").json()
    widgets = [widget for page in report["pages"] for widget in page["widgets"]]
    assert {widget["type"] for widget in widgets} == {"kpi", "narrative", "chart", "table"}
    assert {widget["state"] for widget in widgets} == {"draft"}
    assert report["verified"]["n"] == report["verified"]["m"] > 0


def test_a_type_that_is_switched_off_is_refused(client, intake_request, monkeypatch):
    off = [kind.model_copy(update={"enabled": False}) for kind in catalog.REPORT_TYPES]
    monkeypatch.setattr(catalog, "REPORT_TYPES", off)
    reply = client.post("/reports", json=intake_request)
    assert reply.status_code == 422 and [error["field"] for error in reply.json()["errors"]] == ["intake.report_type"]


def test_a_type_that_compares_economies_needs_two_of_them(client, intake_request):
    intake_request["intake"]["report_type"] = "comparative_analysis"
    reply = client.post("/reports", json=intake_request)
    assert reply.status_code == 422
    assert reply.json()["errors"] == [{"field": "intake.economies", "message": "This report type needs at least 2 economies."}]


def test_a_report_from_scratch_starts_as_a_draft_with_one_empty_page(client, run_jobs, intake_request):
    report = planned(client, run_jobs, intake_request, report_type="scratch")
    assert report["status"] == "draft" and shape(report) == [("Page 1", 2, [])]
    made = client.post("/widgets", json={"page_id": report["pages"][0]["id"], "type": "chart"})
    assert made.status_code == 201
    run_jobs()
    now = client.get(f"/reports/{report['id']}").json()
    assert [(widget["type"], widget["state"]) for widget in now["pages"][0]["widgets"]] == [("chart", "draft")]
    assert now["verified"] == {"n": 5, "m": 5}


def test_a_report_from_scratch_with_no_indicator_takes_a_text_written_by_hand(client, run_jobs, intake_request):
    report = planned(client, run_jobs, intake_request, report_type="scratch", indicators=[])
    page = report["pages"][0]["id"]
    made = client.post("/widgets", json={"page_id": page, "type": "narrative", "by_hand": True})
    assert made.status_code == 201 and made.json()["widget"]["title"] == "Text"
    for body in ({"type": "chart"}, {"type": "narrative", "by_hand": True, "indicator": GDP | {"id": "WB_WDI_NOT_A_REAL_CODE"}}):
        refused = client.post("/widgets", json={"page_id": page} | body)
        assert refused.status_code == 422 and refused.json()["errors"][0]["field"] == "indicator"


def test_a_report_whose_type_left_the_file_fails_the_plan_job_with_the_reason(client, report, run_jobs, monkeypatch):
    monkeypatch.setattr(catalog, "REPORT_TYPES", [])
    job = client.post(f"/reports/{report['id']}/outline").json()["job_id"]
    run_jobs()
    assert client.get(f"/jobs/{job}").json()["error"]["code"] == "report-type-not-found"
    assert client.get(f"/reports/{report['id']}").json()["status"] == "intake"


PAGE = {"title": "P", "columns": 2, "widgets": []}


@pytest.mark.parametrize("change", [
    {"pages": [PAGE | {"widgets": [{"type": "map", "width": "full"}]}]}, {"pages": [PAGE | {"columns": 4}]},
    {"pages": []}, {"pages": None}, {"min_economies": 0},
], ids=["a widget type that does not exist", "four columns", "no page", "no recipe", "no economy needed"])
def test_a_recipe_the_app_cannot_build_is_refused(change):
    entry = {"id": "x", "name": "X", "enabled": True, "pages": [PAGE]} | change
    with pytest.raises(ValidationError):
        ReportType.model_validate({key: value for key, value in entry.items() if value is not None})
