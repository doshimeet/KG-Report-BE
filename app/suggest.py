"""The suggest job: has the AI model pick widgets worth adding to a report, each with a reason.

Code makes the list of indicators a new widget could show. The model picks from it and names no indicator of its own.
A pick that is not on the list, or that the report already has, is dropped.
"""
import logging
import re

from app import db, model, plan, sources
from app.errors import Failure

log = logging.getLogger(__name__)
TYPES = {"kpi": "a key figure with the latest value", "chart": "a line or bars over the years",
         "table": "the values year by year"}
# How many picks are kept, how many indicators of the report are searched for ones like them, and the longest reason.
MOST, SEARCHED, LONGEST = 3, 3, 300
RULES = ("You help the author of a statistical report decide what to add to it. Answer with a JSON object: "
         '{"suggestions": [{"indicator": "I2", "type": "chart", "reason": "..."}]}. '
         "Pick at most three widgets, the ones that serve the request of the author best, and none when nothing fits. "
         "indicator is a marker from the list of indicators. type is kpi, chart or table. "
         "Do not pick a widget the report already has. "
         "reason is one sentence of at most 30 words on what the reader gains from the widget. "
         "Write no digit in a reason: no value and no year. Do not repeat the name of the indicator in it.")


def key(indicator: dict) -> tuple:
    return indicator.get("source", "data360"), indicator["database"], indicator["id"]


def shown(report: db.Report) -> set:
    """The data widgets a report has, each as its type and its indicator."""
    return {(type, key(indicator)) for page in report.pages for widget in page.widgets if widget.plan
            for type, indicator in [(widget.type, widget.plan["indicator"]),
                                    *((element["type"], element.get("indicator") or widget.plan["indicator"])
                                      for element in widget.plan.get("elements", []))]}


def choices(report: db.Report) -> list[dict]:
    """The indicators a new widget could show: those of the report first, then ones like them that the source has."""
    found = {}
    for page in report.pages:
        for widget in page.widgets:
            if widget.plan:
                found.setdefault(key(widget.plan["indicator"]), widget.plan["indicator"])
    for chosen in report.intake["indicators"]:
        if key(chosen) not in found:
            try:
                found[key(chosen)] = plan.target(report.intake, chosen)["indicator"]
            except Failure as error:
                log.warning("an indicator of the request is left out: %s", error.message)
    for own in list(found.values())[:SEARCHED]:
        try:
            matches = sources.of(own).indicators(own["name"].split(" (")[0].lower(), report.intake["economies"][0])
        except Failure as error:
            log.warning("no search for indicators like %s: %s", own["name"], error.message)
            continue
        for match in matches:
            like = {"source": key(own)[0], "database": match["database"]["id"], "id": match["id"], "name": match["name"]}
            if match["available"] is not False:
                found.setdefault(key(like), like)
    return list(found.values())


def apply(session, report: db.Report, job: db.Job) -> None:
    if not model.on():
        raise Failure("ai-work-stopped", "AI work was stopped before this request was reached.")
    indicators = {f"I{number}": indicator for number, indicator in enumerate(choices(report), 1)}
    intake, have = report.intake, shown(report)
    has = [f"- {widget.type}: {widget.title}" for page in report.pages for widget in page.widgets]
    lines = [f"The author's request: {intake['request']}", f"Audience: {intake['audience']}. Tone: {intake['tone']}.",
             "", "The report has:", *(has or ["- nothing yet"]), "", "Indicators a new widget could show:",
             *(f"[{marker}] {indicator['name']}" for marker, indicator in indicators.items()), "", "Kinds of widget:",
             *(f"- {type}: {what}" for type, what in TYPES.items())]
    picks, items = model.ask(RULES, "\n".join(lines)).get("suggestions"), []
    for pick in picks if isinstance(picks, list) else []:
        marker, type, reason = (pick.get(name) for name in ("indicator", "type", "reason")) if isinstance(pick, dict) \
            else (None, None, None)
        indicator = indicators.get(marker.strip("[]")) if isinstance(marker, str) else None
        if not indicator or type not in TYPES or (type, key(indicator)) in have:
            continue
        # A number in a reason would be one that nothing checks.
        if not isinstance(reason, str) or not 0 < len(reason.strip()) <= LONGEST or re.search(r"\d", reason):
            continue
        have.add((type, key(indicator)))
        source, database, id = key(indicator)
        items.append({"type": type, "indicator": {"source": source, "database": database, "id": id},
                      "name": indicator["name"], "reason": reason.strip()})
    session.add(db.Suggestion(report_id=report.id, job_id=job.id, items=items[:MOST], created_at=db.now()))
    job.done = 1
