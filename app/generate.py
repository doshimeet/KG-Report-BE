"""The generate job: fetches the rows of each indicator, stores them as claims and fills the widgets."""
import json
import logging

from sqlalchemy import select

from app import db, sources, verifier, writer
from app.builders import BUILDERS, source_line
from app.errors import Failure

log = logging.getLogger(__name__)
# Failures that another try will not change.
FINAL = ("no-data", "too-many-rows", "indicator-not-found")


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
        widget.state, widget.stage = "generating", "claims" if widget.type in BUILDERS else "write"
    session.commit()
    # A row the report already holds as a claim is not stored a second time.
    known = {claim.data["fingerprint"]: claim.data
             for claim in session.scalars(select(db.Claim).where(db.Claim.report_id == report.id))}
    groups = {}
    for widget in waiting:
        if widget.type in BUILDERS:
            groups.setdefault(json.dumps(widget.plan, sort_keys=True), []).append(widget)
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
                widget.content, widget.source_line = BUILDERS[widget.type](indicator, made), source_line(made)
                widget.insight = writer.insight(widget.type, made, report.intake, job.instruction)
                filled(widget, job)
        job.done += len(widgets)
        job.updated_at = db.now()
        db.touch(session, report)
        session.commit()
    # The texts come last. Each is written from the claims the report now holds, and from nothing else.
    made = list(known.values())
    for widget in waiting:
        if widget.type in BUILDERS:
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
