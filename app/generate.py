"""The generate job: fetches the rows of each indicator, stores them as claims and fills the widgets."""
import json
import logging

from sqlalchemy import select

from app import db, ids, model, periods, sources, steps, structure, verifier, writer
from app.builders import BUILDERS, CHART_NAMES, source_line
from app.errors import Failure

log = logging.getLogger(__name__)
# Failures that another try will not change.
FINAL = ("no-data", "too-many-rows", "indicator-not-found")
# The widgets filled from the rows of one indicator. A text of its own is written last, from every claim.
FROM_ROWS = (*BUILDERS, "combined")


def styled(content: dict, element: dict) -> dict:
    """A chart in the style its element names, which the builder makes as a line chart, or a key figure with the
    number of figures it names."""
    if element["type"] == "kpi" and element.get("figures"):
        return content | {"figures": element["figures"]}
    style = element.get("chart_type")
    if element["type"] != "chart" or not style:
        return content
    return content | {"chart_type": style, "description": content["description"].replace("Line chart", CHART_NAMES[style], 1)}


def key(indicator: dict) -> tuple:
    return indicator.get("source", "data360"), indicator["database"], indicator["id"]


def own_indicators(widget: db.Widget) -> list[dict]:
    """The indicators a widget shows beside its first one: those its elements name themselves."""
    return [element["indicator"] for element in widget.plan.get("elements") or [] if element.get("indicator")]


def content_of(widget: db.Widget, indicator: dict, made: list[dict], others: dict, intake: dict, instruction: str | None) -> dict:
    """What a widget shows, from the claims of its indicator. A combined widget gets one content for each element, from
    the claims of the indicator the element names, when it names one. others holds those, by indicator."""
    elements = widget.plan.get("elements") or [{"type": widget.type}]
    if widget.type != "combined":
        return styled(BUILDERS[widget.type](indicator, made), elements[0])
    before, parts = (widget.content or {}).get("elements", []), []
    # Elements were added to a widget that has content: only those are made, and the rest stays as it is.
    adding = any(part.get("content") is None for part in before)
    of = [one["id"] for one in ids.identified({"id": widget.id, "plan": widget.plan, "content": widget.content})["plan"]["elements"]]
    for position, element in enumerate(elements):
        # What the author chose in an element stays when the widget is built again: a picture, a style, a number of figures.
        old = (before[position]["content"] if position < len(before) else None) or {}
        side = {"beside": True} if element.get("beside") else {}
        about, rows = others[key(element["indicator"])] if element.get("indicator") else (indicator, made)
        if adding and old:
            content = old
        elif element["type"] == "image":
            content = old or {"image_id": None, "alt": "", "fit": "contain"}
        elif element["type"] == "narrative":
            content = writer.write(rows, intake, instruction, note=len(elements) > 1, topic=element.get("topic"))
        else:
            chosen = {key: old[key] for key in ("chart_type", "figures") if key in old}
            content = styled(BUILDERS[element["type"]](about, rows), {"figures": "all"} | element | chosen)
        parts.append({"id": of[position], "type": element["type"], "content": content, **side})
    return {"elements": parts}


def insight_of(widget: db.Widget, made: list[dict], others: dict, intake: dict, instruction: str | None) -> dict | None:
    """What stands out. A combined widget with a text of its own needs none, and any other takes that of its first element."""
    if widget.type != "combined":
        return writer.insight(widget.type, made, intake, instruction)
    elements = widget.plan["elements"]
    if any(element["type"] == "narrative" for element in elements):
        return None
    first = next(element for element in elements if element["type"] != "image")
    return writer.insight(first["type"], others[key(first["indicator"])][1] if first.get("indicator") else made, intake, instruction)


def apply(session, report: db.Report, job: db.Job) -> None:
    """Fills every widget that is not filled yet, or the one widget the job names.

    The rows, the claims and the widgets of one indicator are saved together. A job that stops half way keeps what
    it finished, and builds only the rest when it runs again.
    """
    every = [widget for page in report.pages for widget in page.widgets]
    waiting = [widget for widget in every if widget.id == job.widget_id if job.widget_id] if job.widget_id else \
        [widget for widget in every if widget.state != "draft"]
    job.done = job.total - len(waiting)
    for widget in waiting:
        widget.state, widget.stage = "generating", "claims" if widget.type in FROM_ROWS else "write"
    session.commit()
    # A row the report already holds as a claim is not stored a second time.
    known = {claim.data["fingerprint"]: claim.data
             for claim in session.scalars(select(db.Claim).where(db.Claim.report_id == report.id))
             if not claim.data.get("calculation")}
    fetched_already = {}

    def fetch(target: dict, chosen: dict) -> tuple[dict, list[dict]]:
        """The indicator and its claims, for the economies and years of the target. Each is fetched once in a job."""
        period = target["period"]
        at = (key(chosen), tuple(target["economies"]), *periods.ends(period))
        if at not in fetched_already:
            source = sources.of(chosen)
            indicator = source.indicator(chosen["database"], chosen["id"])
            # Only a request in months hands them on, so a source that knows only years still works.
            asked = {"months": periods.months(period)} if periods.months(period) else {}
            fetched = source.claims(indicator, target["economies"], period["from"], period["to"], **asked)
            new = [claim for claim in fetched if claim["fingerprint"] not in known]
            session.add_all(db.Claim(id=claim["id"], report_id=report.id, data=claim) for claim in new)
            known.update((claim["fingerprint"], claim) for claim in new)
            fetched_already[at] = indicator, [known[claim["fingerprint"]] for claim in fetched]
        return fetched_already[at]

    groups = {}
    for widget in waiting:
        if widget.type in FROM_ROWS and widget.plan:
            # The elements are how it is drawn, so two widgets on the same rows still share one fetch.
            rows = {key: value for key, value in widget.plan.items() if key != "elements"}
            groups.setdefault(json.dumps(rows, sort_keys=True), []).append(widget)
    for widgets in groups.values():
        if db.cancelled(session, job):
            return
        target = widgets[0].plan
        try:
            indicator, made = fetch(target, target["indicator"])
        except Failure as error:
            log.warning("job %s: %s", job.id, error.message)
            for widget in widgets:
                fail(widget, job, error.message, error.code not in FINAL)
        else:
            for widget in widgets:
                try:
                    others = {key(own): fetch(target, own) for own in own_indicators(widget)}
                except Failure as error:
                    log.warning("job %s: %s", job.id, error.message)
                    fail(widget, job, error.message, error.code not in FINAL)
                    continue
                adding = widget.type == "combined" and any(part.get("content") is None for part in (widget.content or {}).get("elements", []))
                shown = [*made, *(claim for _, rows in others.values() for claim in rows)]
                with steps.step("build", subject=widget.title, by=writes(), count=len(shown)):
                    widget.content = content_of(widget, indicator, made, others, report.intake, job.instruction)
                    widget.source_line = source_line(shown)
                    if not adding:
                        widget.insight = insight_of(widget, made, others, report.intake, job.instruction)
                filled(widget, job)
        job.done += len(widgets)
        job.updated_at = db.now()
        db.touch(session, report)
        session.commit()
    # The texts come last. Each is written from the claims the report now holds, and from nothing else.
    made = list(known.values())
    for widget in waiting:
        if widget.type in FROM_ROWS and widget.plan or widget.section:
            continue
        if widget.type == "combined":
            # Texts and pictures only: the author writes and chooses them, so nothing is made for them.
            filled(widget, job)
            job.done += 1
            continue
        if made:
            with steps.step("write", subject=widget.title, by=writes(), count=len(made)):
                widget.content = writer.write(made, report.intake, job.instruction)
            widget.source_line = source_line(made)
            filled(widget, job)
        else:
            fail(widget, job, "No data was fetched, so there is nothing to write from.", True)
        job.done += 1
        job.updated_at = db.now()
        db.touch(session, report)
        session.commit()
    # The sections are written about all of it, so they come after every other text.
    structure.fill(session, report, job, [widget for widget in waiting if widget.section], made)
    with steps.step("check") as step:
        verifier.run(report)
        step["count"] = (report.verified or {}).get("n")


def writes() -> str:
    """Who writes the words of a widget now: the AI model, or the templates."""
    return "model" if model.on() else "rules"


def filled(widget: db.Widget, job: db.Job) -> None:
    widget.state, widget.failure, widget.stage = "draft", None, None
    if job.widget_id:
        # A widget built again on its own is a new edit of it. An edit based on the old one is then stale.
        widget.row_version += 1


def fail(widget: db.Widget, job: db.Job, reason: str, retryable: bool) -> None:
    widget.state, widget.stage = "failed", None
    widget.failure = {"reason": reason, "retryable": retryable, "correlation_id": job.correlation_id}
