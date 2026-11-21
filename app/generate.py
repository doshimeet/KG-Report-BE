"""The generate job: fetches the rows of each indicator, stores them as claims and fills the widgets code builds."""
import json
import logging

from sqlalchemy import select

from app import claims, data360, db
from app.builders import BUILDERS, source_line
from app.errors import Failure

log = logging.getLogger(__name__)
# Failures that another try will not change.
FINAL = ("no-data", "too-many-rows", "indicator-not-found")


def apply(session, report: db.Report, job: db.Job) -> None:
    """Fills every widget that is not filled yet.

    The rows, the claims and the widgets of one indicator are saved together. A job that stops half way keeps what
    it finished, and builds only the rest when it runs again.
    """
    waiting = [widget for page in report.pages for widget in page.widgets
               if widget.type in BUILDERS and widget.state != "draft"]
    job.done = job.total - len(waiting)
    for widget in waiting:
        widget.state = "generating"
    session.commit()
    # A row the report already holds as a claim is not stored a second time.
    known = {claim.data["fingerprint"]: claim.data
             for claim in session.scalars(select(db.Claim).where(db.Claim.report_id == report.id))}
    groups = {}
    for widget in waiting:
        groups.setdefault(json.dumps(widget.plan, sort_keys=True), []).append(widget)
    for widgets in groups.values():
        target = widgets[0].plan
        asked = (target["indicator"]["database"], target["indicator"]["id"], target["economies"],
                 target["period"]["from"], target["period"]["to"])
        try:
            indicator = data360.indicator(*asked[:2])
            link = data360.link(*asked)
            fetched = [claims.from_row(row, indicator, link) for row in data360.rows(*asked)]
        except Failure as error:
            log.warning("job %s: %s", job.id, error.message)
            for widget in widgets:
                widget.state = "failed"
                widget.failure = {"reason": error.message, "retryable": error.code not in FINAL,
                                  "correlation_id": job.correlation_id}
        else:
            new = [claim for claim in fetched if claim["fingerprint"] not in known]
            session.add_all(db.Claim(id=claim["id"], report_id=report.id, data=claim) for claim in new)
            known.update((claim["fingerprint"], claim) for claim in new)
            made = [known[claim["fingerprint"]] for claim in fetched]
            for widget in widgets:
                widget.content = BUILDERS[widget.type](indicator, made)
                widget.source_line = source_line(indicator, made)
                widget.state, widget.failure = "draft", None
        job.done += len(widgets)
        job.updated_at = report.updated_at = db.now()
        session.commit()
