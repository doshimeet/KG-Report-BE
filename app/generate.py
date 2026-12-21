"""The generate job: fetches the rows of each indicator, stores them as claims and fills the widgets."""
import json
import logging

from sqlalchemy import select

from app import db, sources, verifier, writer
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


def content_of(widget: db.Widget, indicator: dict, made: list[dict], intake: dict, instruction: str | None) -> dict:
    """What a widget shows, from the claims of its indicator. A combined widget gets one content for each element."""
    elements = widget.plan.get("elements") or [{"type": widget.type}]
    if widget.type != "combined":
        return styled(BUILDERS[widget.type](indicator, made), elements[0])
    before, parts = (widget.content or {}).get("elements", []), []
    # Elements were added to a widget that has content: only those are made, and the rest stays as it is.
    adding = any(part.get("content") is None for part in before)
    for position, element in enumerate(elements):
        # What the author chose in an element stays when the widget is built again: a picture, a style, a number of figures.
        old = (before[position]["content"] if position < len(before) else None) or {}
        side = {"beside": True} if element.get("beside") else {}
        if adding and old:
            content = old
        elif element["type"] == "image":
            content = old or {"image_id": None, "alt": "", "fit": "contain"}
        elif element["type"] == "narrative":
            content = writer.write(made, intake, instruction)
        else:
            chosen = {key: old[key] for key in ("chart_type", "figures") if key in old}
            content = styled(BUILDERS[element["type"]](indicator, made), {"figures": "all"} | element | chosen)
        parts.append({"type": element["type"], "content": content, **side})
    return {"elements": parts}


def insight_of(widget: db.Widget, made: list[dict], intake: dict, instruction: str | None) -> dict | None:
    """What stands out. A combined widget with a text of its own needs none, and any other takes that of its first element."""
    if widget.type != "combined":
        return writer.insight(widget.type, made, intake, instruction)
    types = [element["type"] for element in widget.plan["elements"]]
    return None if "narrative" in types else writer.insight(next(type for type in types if type != "image"), made, intake, instruction)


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
             for claim in session.scalars(select(db.Claim).where(db.Claim.report_id == report.id))}
    groups = {}
    for widget in waiting:
        if widget.type in FROM_ROWS and widget.plan:
            # The elements are how it is drawn, so two widgets on the same rows still share one fetch.
            rows = {key: value for key, value in widget.plan.items() if key != "elements"}
            groups.setdefault(json.dumps(rows, sort_keys=True), []).append(widget)
    for widgets in groups.values():
        if session.scalar(select(db.Job.status).where(db.Job.id == job.id)) == "cancelled":
            return
        target = widgets[0].plan
        try:
            source = sources.of(target["indicator"])
            indicator = source.indicator(target["indicator"]["database"], target["indicator"]["id"])
            fetched = source.claims(indicator, target["economies"], target["period"]["from"], target["period"]["to"])
        except Failure as error:
            log.warning("job %s: %s", job.id, error.message)
            for widget in widgets:
                fail(widget, job, error.message, error.code not in FINAL)
        else:
            new = [claim for claim in fetched if claim["fingerprint"] not in known]
            session.add_all(db.Claim(id=claim["id"], report_id=report.id, data=claim) for claim in new)
            known.update((claim["fingerprint"], claim) for claim in new)
            made = [known[claim["fingerprint"]] for claim in fetched]
            for widget in widgets:
                adding = widget.type == "combined" and any(part.get("content") is None for part in (widget.content or {}).get("elements", []))
                widget.content = content_of(widget, indicator, made, report.intake, job.instruction)
                widget.source_line = source_line(made)
                if not adding:
                    widget.insight = insight_of(widget, made, report.intake, job.instruction)
                filled(widget, job)
        job.done += len(widgets)
        job.updated_at = db.now()
        db.touch(session, report)
        session.commit()
    # The texts come last. Each is written from the claims the report now holds, and from nothing else.
    made = list(known.values())
    for widget in waiting:
        if widget.type in FROM_ROWS and widget.plan:
            continue
        if widget.type == "combined":
            # Texts and pictures only: the author writes and chooses them, so nothing is made for them.
            filled(widget, job)
            job.done += 1
            continue
        if made:
            widget.content = writer.write(made, report.intake, job.instruction)
            widget.source_line = source_line(made)
            filled(widget, job)
        else:
            fail(widget, job, "No data was fetched, so there is nothing to write from.", True)
        job.done += 1
        job.updated_at = db.now()
        db.touch(session, report)
        session.commit()
    verifier.run(report)


def filled(widget: db.Widget, job: db.Job) -> None:
    widget.state, widget.failure, widget.stage = "draft", None, None
    if job.widget_id:
        # A widget built again on its own is a new edit of it. An edit based on the old one is then stale.
        widget.row_version += 1


def fail(widget: db.Widget, job: db.Job, reason: str, retryable: bool) -> None:
    widget.state, widget.stage = "failed", None
    widget.failure = {"reason": reason, "retryable": retryable, "correlation_id": job.correlation_id}
