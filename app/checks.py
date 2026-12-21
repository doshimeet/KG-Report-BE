"""The governance checks: fixed rules run on a version when a report is finalised.

Which rules run, and how severe a finding of each is, is set in config/checks.json. The checks report. They block
an export only when enforce is switched on there.
"""
from app import builders, catalog, db, periods, verifier


def on_show(report: dict) -> list[dict]:
    return [widget for page in report["pages"] for widget in page["widgets"]
            if widget["content"] is not None and widget["state"] != "hidden"]


def numbers(widget: dict) -> list[tuple[str, bool]]:
    """Every number of the widget that names a claim: the claim, and whether it passed the verifier."""
    return list(verifier.marks([widget["content"], widget["insight"]]))


def nothing_failed(report, claims):
    for page in report["pages"]:
        for widget in page["widgets"]:
            if widget["state"] == "failed":
                yield {"widget_id": widget["id"], "message": f"\"{widget['title']}\" could not be built."}


def numbers_match(report, claims):
    for widget in on_show(report):
        if wrong := [id for id, passed in numbers(widget) if not passed]:
            yield {"widget_id": widget["id"], "claim_id": wrong[0],
                   "message": f"{len(wrong)} of the numbers in \"{widget['title']}\" do not match their claim."}


def numbers_have_evidence(report, claims):
    for widget in on_show(report):
        typed = (widget["verified"] or {"m": 0})["m"] - len(numbers(widget))
        if typed > 0:
            yield {"widget_id": widget["id"],
                   "message": f"{typed} of the numbers in \"{widget['title']}\" were typed by hand and name no claim."}


def sources_cited(report, claims):
    for widget in on_show(report):
        if numbers(widget) and not widget["source_line"]:
            yield {"widget_id": widget["id"], "message": f"\"{widget['title']}\" shows data and has no source line."}


def shown_claims(report, claims) -> list[dict]:
    used = {id for widget in on_show(report) for id, _ in numbers(widget)}
    return [claim for claim in claims if claim["id"] in used]


def metadata_complete(report, claims):
    for claim in shown_claims(report, claims):
        parts = {"a unit": (claim.get("unit") or {}).get("name"), "a source": (claim.get("source") or {}).get("name"),
                 "a time of retrieval": claim.get("retrieved_at"), "a fingerprint": claim.get("fingerprint")}
        if lacking := [name for name, value in parts.items() if not value]:
            yield {"claim_id": claim["id"], "message": f"The claim for {claim['economy']['name']}, {claim['period']} "
                                                       f"lacks {' and '.join(lacking)}."}


def methodology_present(report, claims):
    silent = {claim["indicator"]["id"]: claim for claim in shown_claims(report, claims) if not claim.get("methodology")}
    for claim in silent.values():
        yield {"claim_id": claim["id"], "message": f"{claim['indicator']['name']} comes with no methodology text."}


def no_missing_values(report, claims):
    held = {(claim["indicator"]["id"], claim["economy"]["code"], claim["period"]) for claim in claims}
    for widget in on_show(report):
        asked = widget.get("plan")
        if not asked or all(part["type"] != "table" for part in builders.parts(widget)):
            # One finding for each indicator, raised on its table, which lists every value.
            continue
        tables = [element.get("indicator") or asked["indicator"] for element in asked.get("elements") or [] if element["type"] == "table"]
        for indicator in {one["id"]: one for one in tables or [asked["indicator"]]}.values():
            for economy in asked["economies"]:
                have = {period for id, code, period in held if (id, code) == (indicator["id"], economy)}
                if any(periods.read(period)[0] != "year" for period in have):
                    # Values by month or quarter: only whole years with none at all are named.
                    have = {str(periods.year(period)) for period in have}
                years = [str(year) for year in range(asked["period"]["from"], asked["period"]["to"] + 1) if str(year) not in have]
                if years:
                    yield {"widget_id": widget["id"],
                           "message": f"{indicator['name']} has no value for {economy} in {', '.join(years)}."}


def charts_labelled(report, claims):
    for widget in (part for shown in on_show(report) for part in builders.parts(shown)):
        content = widget["content"]
        if widget["type"] == "chart" and not (content["x"].get("title") and content["y"].get("title")
                                              and content["y"].get("unit")):
            yield {"widget_id": widget["id"], "message": f"The chart \"{widget['title']}\" lacks an axis title or a unit."}


RULES = {"nothing-failed": nothing_failed, "numbers-match": numbers_match,
         "numbers-have-evidence": numbers_have_evidence, "sources-cited": sources_cited,
         "metadata-complete": metadata_complete, "methodology-present": methodology_present,
         "no-missing-values": no_missing_values, "charts-labelled": charts_labelled}


def run(version: db.Version) -> db.CheckRun:
    """Runs every rule of the file on one version and keeps what they found with the version."""
    pack, report, claims = catalog.CHECKS, version.snapshot["report"], version.snapshot["claims"]
    findings = [{"rule": rule.id, "severity": rule.severity, "widget_id": None, "claim_id": None} | found
                for rule in pack.rules for found in RULES[rule.id](report, claims)]
    made = db.CheckRun(id=db.new_id("chk"), report_id=report["id"], rules_version=pack.version,
                       enforced=pack.enforce, findings=findings, created_at=db.now(),
                       decision="fail" if any(found["severity"] == "blocking" for found in findings) else "pass")
    version.check_runs.append(made)
    return made
