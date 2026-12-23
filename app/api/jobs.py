"""Jobs: the progress of slow work, as one reply or as a stream of events."""
import time

from fastapi import APIRouter
from fastapi.responses import StreamingResponse

from app import db
from app.auth import Caller
from app.errors import Problem
from app.schemas import Job

router = APIRouter()
FINISHED = ("succeeded", "failed", "cancelled")
# Seconds between two looks at the job, seconds of silence before a comment keeps the connection open, and the
# longest one stream stays open. Azure cuts a request at 240 seconds. A browser opens the next stream by itself.
PAUSE, QUIET, LONGEST = 0.5, 15, 200


def own_job(session, user, id: str) -> db.Job:
    job = session.get(db.Job, id)
    if job is None or job.owner_id != user.id:
        raise Problem(404, "not-found", "Job not found", "No job has this ID.")
    return job


@router.get("/jobs/{id}")
def read_job(id: str, user: Caller, session: db.Db) -> Job:
    return own_job(session, user, id)


@router.post("/jobs/{id}/cancel")
def cancel_job(id: str, user: Caller, session: db.Db) -> Job:
    """Stops a job. A job that waits never starts. One that runs stops before the next widget, and keeps what it finished.

    The report goes back to the status it had before the job."""
    job = own_job(session, user, id)
    if job.status in FINISHED:
        raise Problem(409, "wrong-state", "The job is finished", f"The job is {job.status}.")
    job.status, job.updated_at = "cancelled", db.now()
    report = job.report
    if job.kind == "export":
        session.get(db.Export, job.export_id).status = "failed"
    elif job.kind in ("plan", "generate", "sections", "assist"):
        for page in report.pages:
            for widget in page.widgets:
                if widget.state == "generating":
                    widget.state, widget.stage = "planned" if widget.content is None else "draft", None
        report.status = "draft" if job.widget_id or job.kind == "sections" else "outline" if report.pages else "intake"
    report.updated_at = db.now()
    session.commit()
    return job


@router.get("/jobs/{id}/events", response_class=StreamingResponse)
def stream_job(id: str, user: Caller, session: db.Db):
    """The same progress as server-sent events: one event named job each time the job changes, until it is finished."""
    own_job(session, user, id)

    def events():
        opened = spoke = time.monotonic()
        last = None
        while time.monotonic() - opened < LONGEST:
            # A new session for each look, so that no connection is held while the stream waits.
            with db.open_session() as look:
                job = look.get(db.Job, id)
                now, status = Job.model_validate(job, from_attributes=True).model_dump_json(by_alias=True), job.status
            if now != last:
                yield f"event: job\ndata: {now}\n\n"
                last, spoke = now, time.monotonic()
                if status in FINISHED:
                    return
            elif time.monotonic() - spoke >= QUIET:
                yield ": waiting\n\n"
                spoke = time.monotonic()
            time.sleep(PAUSE)

    return StreamingResponse(events(), media_type="text/event-stream",
                             headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"})
