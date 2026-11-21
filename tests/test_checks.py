"""The governance checks: rules run on a version when a report is finalised."""
import pytest

from app import catalog, checks, data360, db


def finalise(client, report):
    return client.post(f"/reports/{report['id']}/finalise").json()


def run_of(client, version):
    return client.get(f"/grace-runs/{version['checks']['run_id']}").json()


def rules_found(run):
    return [(found["rule"], found["severity"]) for found in run["findings"]]


def test_finalising_runs_the_checks_and_the_version_carries_the_result(client, draft):
    version = finalise(client, draft)
    assert version["checks"] | {"run_id": None} == {"run_id": None, "decision": "pass", "blocking": 0, "warn": 0, "info": 0}
    run = run_of(client, version)
    assert run | {"id": None, "created_at": None} == {
        "id": None, "created_at": None, "version_id": version["id"], "rules_version": 1, "enforced": False,
        "decision": "pass", "counts": {"blocking": 0, "warn": 0, "info": 0}, "findings": []}
    listed = client.get(f"/reports/{draft['id']}/versions").json()
    assert [item["checks"] for item in listed] == [None, version["checks"]]


def test_the_example_run_has_the_shape_of_a_run(client, draft, widget, edit, example):
    edit(widget("narrative"), content={"blocks": [{"type": "paragraph", "children": [{"text": "About 1,900 next year."}]}]})
    run = run_of(client, finalise(client, draft))
    assert set(run) == set(example("check-run")) and set(run["findings"][0]) == set(example("check-run")["findings"][0])
    assert rules_found(run) == [("numbers-have-evidence", "warn")] and run["decision"] == "pass"
    assert run["findings"][0]["widget_id"] == widget("narrative")["id"] and "1 of the numbers" in run["findings"][0]["message"]


def test_a_number_that_does_not_match_its_claim_is_a_blocking_finding(client, draft, widget, edit, claim_of):
    edit(widget("narrative"), content={"blocks": [{"type": "paragraph", "children": [
        {"text": "It was "}, {"claim": claim_of("2023"), "display": "1,900.00", "verified": True}, {"text": "."}]}]})
    version = finalise(client, draft)
    run = run_of(client, version)
    assert rules_found(run) == [("numbers-match", "blocking")] and run["decision"] == "fail"
    assert version["checks"]["blocking"] == 1 and run["findings"][0]["claim_id"] == claim_of("2023")


def test_a_hidden_widget_is_not_checked(client, draft, widget, edit, claim_of):
    edit(widget("narrative"), content={"blocks": [{"type": "paragraph", "children": [
        {"claim": claim_of("2023"), "display": "1,900.00", "verified": True}]}]})
    hidden = client.get(f"/widgets/{widget('narrative')['id']}/draft").json()
    edit(hidden, state="hidden")
    assert finalise(client, draft)["checks"]["decision"] == "pass"


def snapshot(**changes) -> tuple[dict, list]:
    """A small report as a version holds it: one table and one chart on one indicator, with two claims."""
    claims = [{"id": f"clm_{year}", "indicator": {"id": "IND", "name": "An indicator"}, "economy": {"code": "KEN", "name": "Kenya"},
               "period": str(year), "unit": {"name": "Persons"}, "source": {"name": "Data360"}, "retrieved_at": "2026-11-16T16:07:17Z",
               "fingerprint": "sha256:00", "methodology": "Counted."} for year in (2022, 2023)]
    ref = lambda year: {"claim": f"clm_{year}", "display": "1", "verified": True}
    asked = {"indicator": {"id": "IND", "name": "An indicator"}, "economies": ["KEN"], "period": {"from": 2022, "to": 2023}}
    table = {"id": "wid_table", "type": "table", "title": "A table", "state": "draft", "source_line": "Source: somewhere.",
             "insight": None, "verified": {"n": 2, "m": 2}, "plan": asked,
             "content": {"rows": [{"value": ref(2022)}, {"value": ref(2023)}]}}
    chart = {"id": "wid_chart", "type": "chart", "title": "A chart", "state": "draft", "source_line": "Source: somewhere.",
             "insight": None, "verified": {"n": 2, "m": 2}, "plan": asked,
             "content": {"x": {"title": "Year"}, "y": {"title": "An indicator", "unit": "Persons"},
                         "series": [{"points": [ref(2022), ref(2023)]}]}}
    report = {"pages": [{"widgets": [table, chart]}]}
    return report, claims


def found_by(rule, report, claims):
    return list(checks.RULES[rule](report, claims))


def test_a_clean_report_gives_no_finding_under_any_rule():
    report, claims = snapshot()
    assert {rule: found_by(rule, report, claims) for rule in checks.RULES} == {rule: [] for rule in checks.RULES}


def test_a_failed_widget_is_found():
    report, claims = snapshot()
    report["pages"][0]["widgets"][1] |= {"state": "failed", "content": None}
    assert found_by("nothing-failed", report, claims) == [{"widget_id": "wid_chart", "message": '"A chart" could not be built.'}]


def test_a_widget_with_data_and_no_source_line_is_found():
    report, claims = snapshot()
    report["pages"][0]["widgets"][0]["source_line"] = None
    assert [found["widget_id"] for found in found_by("sources-cited", report, claims)] == ["wid_table"]


def test_a_text_with_no_number_needs_no_source_line():
    report, claims = snapshot()
    report["pages"][0]["widgets"].append({
        "id": "wid_text", "type": "narrative", "title": "A note", "state": "draft", "source_line": None, "insight": None,
        "verified": {"n": 0, "m": 0}, "plan": None,
        "content": {"blocks": [{"type": "paragraph", "children": [{"text": "Written by hand."}]}]}})
    assert found_by("sources-cited", report, claims) == []


@pytest.mark.parametrize("field, value, said", [("unit", {"name": ""}, "a unit"), ("source", None, "a source"),
                                                ("retrieved_at", None, "a time of retrieval"), ("fingerprint", "", "a fingerprint")])
def test_a_claim_that_lacks_part_of_its_metadata_is_found(field, value, said):
    report, claims = snapshot()
    claims[1][field] = value
    assert found_by("metadata-complete", report, claims) == [
        {"claim_id": "clm_2023", "message": f"The claim for Kenya, 2023 lacks {said}."}]


def test_a_claim_no_widget_shows_is_not_checked_for_metadata():
    report, claims = snapshot()
    claims.append(claims[0] | {"id": "clm_other", "unit": None})
    assert found_by("metadata-complete", report, claims) == []


def test_an_indicator_without_methodology_is_found_once():
    report, claims = snapshot()
    for claim in claims:
        claim["methodology"] = None
    assert [found["message"] for found in found_by("methodology-present", report, claims)] == [
        "An indicator comes with no methodology text."]


def test_a_year_asked_for_and_not_there_is_found_once_for_the_indicator():
    report, claims = snapshot()
    for widget in report["pages"][0]["widgets"]:
        widget["plan"]["period"] = {"from": 2020, "to": 2023}
    assert found_by("no-missing-values", report, claims) == [
        {"widget_id": "wid_table", "message": "An indicator has no value for KEN in 2020, 2021."}]


def test_the_last_year_asked_for_is_looked_at_too():
    report, claims = snapshot()
    assert found_by("no-missing-values", report, claims[:1]) == [
        {"widget_id": "wid_table", "message": "An indicator has no value for KEN in 2023."}]


@pytest.mark.parametrize("axis, part", [("x", "title"), ("y", "title"), ("y", "unit")])
def test_a_chart_that_lacks_a_label_is_found(axis, part):
    report, claims = snapshot()
    report["pages"][0]["widgets"][1]["content"][axis][part] = ""
    assert [found["widget_id"] for found in found_by("charts-labelled", report, claims)] == ["wid_chart"]


def test_the_checks_can_be_run_again_and_every_run_is_kept(client, draft):
    version = finalise(client, draft)
    again = client.post(f"/versions/{version['id']}/grace")
    assert again.status_code == 201 and again.json()["id"] != version["checks"]["run_id"]
    assert client.get(f"/grace-runs/{version['checks']['run_id']}").status_code == 200
    assert client.get(f"/reports/{draft['id']}/versions").json()[-1]["checks"]["run_id"] == again.json()["id"]
    first = client.post(f"/versions/{draft['current_version']['id']}/grace")
    assert first.status_code == 201 and first.json()["version_id"] == draft["current_version"]["id"]


def test_runs_of_another_author_are_not_found(client, draft, switch_author):
    version = finalise(client, draft)
    assert client.get("/grace-runs/chk_000000").status_code == 404
    assert client.post("/versions/ver_000000/grace").status_code == 404
    switch_author()
    assert client.get(f"/grace-runs/{version['checks']['run_id']}").status_code == 404
    assert client.post(f"/versions/{version['id']}/grace").status_code == 404


@pytest.fixture
def blocked(client, draft, widget, edit, claim_of):
    """A finalised version with one blocking finding."""
    edit(widget("narrative"), content={"blocks": [{"type": "paragraph", "children": [
        {"claim": claim_of("2023"), "display": "1,900.00", "verified": True}]}]})
    return finalise(client, draft)


def test_with_enforcement_off_a_blocking_finding_does_not_stop_the_export(client, blocked):
    assert client.post(f"/versions/{blocked['id']}/exports").status_code == 202


def test_with_enforcement_on_a_blocking_finding_stops_the_export(client, draft, blocked, monkeypatch):
    monkeypatch.setattr(catalog.CHECKS, "enforce", True)
    reply = client.post(f"/versions/{blocked['id']}/exports")
    assert (reply.status_code, reply.headers["content-type"]) == (409, "application/problem+json")
    assert reply.json()["type"].endswith("/checks-blocking") and reply.json()["run_id"] == blocked["checks"]["run_id"]
    # The first version has no run and no finding, so it still exports.
    assert client.post(f"/versions/{draft['current_version']['id']}/exports").status_code == 202
    assert client.post(f"/versions/{blocked['id']}/grace").json()["enforced"] is True


def test_the_severity_of_a_rule_comes_from_the_file(client, draft, widget, edit, monkeypatch):
    rule = next(rule for rule in catalog.CHECKS.rules if rule.id == "numbers-have-evidence")
    monkeypatch.setattr(rule, "severity", "blocking")
    edit(widget("narrative"), content={"blocks": [{"type": "paragraph", "children": [{"text": "About 1,900 next year."}]}]})
    assert run_of(client, finalise(client, draft))["decision"] == "fail"


def test_every_rule_in_the_file_exists_and_a_rule_taken_out_does_not_run(client, draft, widget, edit, monkeypatch):
    assert {rule.id for rule in catalog.CHECKS.rules} == set(checks.RULES) and catalog.CHECKS.enforce is False
    monkeypatch.setattr(catalog.CHECKS, "rules", [rule for rule in catalog.CHECKS.rules if rule.id != "numbers-have-evidence"])
    edit(widget("narrative"), content={"blocks": [{"type": "paragraph", "children": [{"text": "About 1,900 next year."}]}]})
    assert run_of(client, finalise(client, draft))["findings"] == []
