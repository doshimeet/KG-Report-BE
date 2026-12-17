"""The worker: takes one job at a time off the queue and runs it.

Start it with: python -m app.worker. With queue names after it, it takes the jobs of those queues only.
"""
import json
import logging
import sys
import threading
import time
from contextlib import ExitStack
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

from azure.servicebus import ServiceBusClient
from azure.servicebus.exceptions import ServiceBusError
from sqlalchemy import select, update

from app import assist, db, export, generate, model, plan, queue, suggest, usage, versions
from app.errors import Failure
from app.settings import settings

log = logging.getLogger(__name__)
FINISHED = ("succeeded", "failed", "cancelled")
# Seconds between two looks for jobs whose message was never sent.
SWEEP_EVERY = 15


def run_plan(session, report: db.Report, job: db.Job) -> None:
    plan.apply(report)
    job.done = job.total
    # A report with nothing to fill in is a draft at once. Its author adds the widgets.
    db.touch(session, report, status="outline" if any(page.widgets for page in report.pages) else "draft")


# For each kind of job: what it does, the status of the report once it is done, and the version that marks the moment.
# Each counts its own progress.
JOBS = {"plan": (run_plan, None, None), "generate": (generate.apply, "draft", "generation_complete"),
        "assist": (assist.apply, "draft", None), "suggest": (suggest.apply, None, None),
        "export": (export.apply, None, None)}


def run(job_id: str) -> None:
    """Runs one job. The queue can deliver a message twice, so a job that is finished is left alone."""
    with db.open_session() as session:
        job = session.get(db.Job, job_id)
        if job is None or job.status in FINISHED:
            return
        report = session.get(db.Report, job.report_id)
        job.status, job.updated_at = "running", db.now()
        session.commit()
        log.info("job %s (%s) taken off %s, request %s", job_id, job.kind, queue.QUEUES[job.kind], job.correlation_id)
        work, status_when_done, event = JOBS[job.kind]
        # A job that was waiting when AI work was stopped runs without the model.
        model.stopped = usage.stopped(session)
        model.used.clear()
        try:
            work(session, report, job)
            if session.scalar(select(db.Job.status).where(db.Job.id == job.id)) == "cancelled":
                # The author stopped it. The cancel call already put the report back.
                model.stopped = False
                return
            if status_when_done:
                db.touch(session, report, status=status_when_done)
            if event and not job.widget_id:
                versions.create(report, event)
            job.status = "succeeded"
        except Exception as error:
            # Nothing of the step that failed is kept. A plan leaves the pages the report had before.
            session.rollback()
            if isinstance(error, Failure):
                job.error = {"code": error.code, "message": error.message}
            else:
                log.exception("job %s failed", job_id)
                job.error = {"code": "internal", "message": "The job failed. Its ID identifies it in the logs."}
            job.status = "failed"
            for page in report.pages:
                for widget in page.widgets:
                    if widget.state == "generating":
                        widget.state, widget.stage = "planned" if widget.content is None else "draft", None
            if job.kind == "export":
                session.get(db.Export, job.export_id).status = "failed"
            elif job.kind != "suggest":
                # Work on one widget leaves the report a draft. A whole plan or generate job puts it back a step.
                db.touch(session, report, status="draft" if job.widget_id else "outline" if report.pages else "intake")
        model.stopped = False
        usage.record(session, job)
        job.updated_at = db.now()
        db.touch(session, report)
        session.commit()
        log.info("job %s %s, request %s", job_id, job.status, job.correlation_id)


def claim(names: list[str]) -> str | None:
    """Local queue: the oldest job waiting on one of these queues, marked as running in the same statement that checks it still
    waits, so that two workers never take the same job. None when nothing waits."""
    kinds = [kind for kind, name in queue.QUEUES.items() if name in names]
    with db.open_session() as session:
        waiting = select(db.Job.id).where(db.Job.status == "queued", db.Job.kind.in_(kinds)).order_by(db.Job.created_at).limit(5)
        for job_id in session.scalars(waiting).all():
            taken = session.execute(update(db.Job).where(db.Job.id == job_id, db.Job.status == "queued").values(status="running"))
            session.commit()
            if taken.rowcount == 1:
                return job_id
    return None


def requeue(names: list[str]) -> int:
    """Local queue: puts back the jobs a worker that was stopped left as running, as a queue delivers a message again. Only one local
    worker is meant to run, so a job that is running when it starts has no worker."""
    kinds = [kind for kind, name in queue.QUEUES.items() if name in names]
    with db.open_session() as session:
        done = session.execute(update(db.Job).where(db.Job.status == "running", db.Job.kind.in_(kinds)).values(status="queued"))
        session.commit()
        return done.rowcount


def main_local(idle: float | None, names: list[str]) -> None:
    """The worker of the local queue: runs the jobs that wait in the database, one at a time, oldest first."""
    db.check(db.engine)
    if again := requeue(names):
        log.info("%d job(s) a stopped worker left running are queued again", again)
    log.info("waiting for jobs in the database on %s", ", ".join(names))
    last_job = time.monotonic()
    while idle is None or time.monotonic() - last_job < idle:
        job_id = claim(names)
        if job_id is None:
            time.sleep(0.5)
            continue
        last_job = time.monotonic()
        try:
            run(job_id)
        except Exception:
            log.exception("job %s could not be handled", job_id)


def main(idle: float | None = None, names: list[str] | None = None) -> None:
    """Runs jobs as they arrive, and sends the messages that could not be sent when their job was started.

    idle is how many seconds without a message before it stops. None never stops. names are the queues to take
    jobs from. None is all of them.
    """
    names = names or queue.NAMES
    if unknown := [name for name in names if name not in queue.NAMES]:
        raise SystemExit(f"No queue is named {', '.join(unknown)}. The queues are: {', '.join(queue.NAMES)}.")
    if queue.local():
        return main_local(idle, list(names))
    db.check(db.engine)
    try:
        with ServiceBusClient.from_connection_string(settings.queue_connection) as client, ExitStack() as opened:
            receivers = [opened.enter_context(client.get_queue_receiver(name)) for name in names]
            log.info("waiting for jobs on %s", ", ".join(names))
            last_message, next_sweep = time.monotonic(), 0.0
            while idle is None or time.monotonic() - last_message < idle:
                if time.monotonic() >= next_sweep:
                    with db.open_session() as session:
                        queue.send_waiting(session, older_than=SWEEP_EVERY)
                    next_sweep = time.monotonic() + SWEEP_EVERY
                for receiver in receivers:
                    for message in receiver.receive_messages(max_message_count=1, max_wait_time=1):
                        last_message = time.monotonic()
                        try:
                            run(str(message))
                            receiver.complete_message(message)
                        except Exception:
                            # Given back to the queue. After the third delivery the queue sets the message aside.
                            log.exception("message %s could not be handled", message.message_id)
                            receiver.abandon_message(message)
    except ServiceBusError as error:
        reason = " ".join(str(error).split())
        raise SystemExit(f"The queue at {queue.address()} cannot be used: {reason} "
                         "On a laptop the queue is started with: docker compose up -d") from None


class Health(BaseHTTPRequestHandler):
    """GET / and GET /health answer 200 while the process is alive. It says nothing about jobs: a job can run for minutes without a pause,
    so an answer that waited for the loop would fail a worker that is busy."""

    def do_GET(self):
        found = self.path.split("?")[0] in ("/", "/health")
        body = json.dumps({"status": "ok"} if found else {"status": "not found"}).encode()
        self.send_response(200 if found else 404)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def log_message(self, *args):
        pass


def serve_health(port: int) -> ThreadingHTTPServer:
    """Answers GET /health on this port, from a thread of its own, until the process ends. Port 0 takes any free port."""
    server = ThreadingHTTPServer(("0.0.0.0", port), Health)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    return server


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(message)s")
    logging.getLogger("azure").setLevel(logging.WARNING)
    if settings.worker_health_port:
        serve_health(settings.worker_health_port)
        log.info("answering GET /health on port %s", settings.worker_health_port)
    main(names=sys.argv[1:])
