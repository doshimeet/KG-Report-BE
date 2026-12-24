"""The worker: takes one job at a time off the queue and runs it.

Start it with: python -m app.worker. With queue names after it, it takes the jobs of those queues only.
"""
import logging
import os
import subprocess
import sys
import time
from contextlib import ExitStack
from datetime import timedelta

from azure.servicebus import AutoLockRenewer, ServiceBusClient
from azure.servicebus.exceptions import ServiceBusError
from sqlalchemy import func, select, update
from sqlalchemy.orm import aliased

from app import assist, brief, data360, db, export, generate, model, plan, queue, steps, structure, suggest, usage, versions
from app.errors import Failure
from app.settings import settings

log = logging.getLogger(__name__)
FINISHED = ("succeeded", "failed", "cancelled")
# Seconds between two looks for jobs whose message was never sent.
SWEEP_EVERY = 15
# Service Bus: the seconds a job's message stays locked at most, and its report held by the job.
LONGEST = 3600


def run_plan(session, report: db.Report, job: db.Job) -> None:
    with steps.step("plan") as step:
        plan.apply(report)
        brief.name(report)
        structure.plan(report)
        step["count"] = sum(len(page.widgets) for page in report.pages)
    job.done = job.total
    # A report with nothing to fill in is a draft at once. Its author adds the widgets.
    db.touch(session, report, status="outline" if any(page.widgets for page in report.pages) else "draft")


# For each kind of job: what it does, the status of the report once it is done, and the version that marks the moment.
# Each counts its own progress.
JOBS = {"plan": (run_plan, None, None), "generate": (generate.apply, "draft", "generation_complete"),
        "sections": (structure.apply, "draft", None), "assist": (assist.apply, "draft", None), "suggest": (suggest.apply, None, None),
        "export": (export.apply, None, None)}


def keep_steps(job_id: str, rows: list[dict]) -> None:
    """Stores the steps of a job in a transaction of their own, so that they show while the job still works."""
    with db.open_session() as session:
        session.execute(update(db.Job).where(db.Job.id == job_id).values(step_rows=rows))
        session.commit()


def was_cancelled(job_id: str) -> bool:
    with db.open_session() as session:
        return session.scalar(select(db.Job.status).where(db.Job.id == job_id)) == "cancelled"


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
        job_token = data360.in_job.set(True)
        try:
            with steps.watch(lambda rows: keep_steps(job_id, rows), lambda: was_cancelled(job_id)):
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
        except steps.Stopped:
            # The author stopped it while it read a large amount of data. What was finished before is kept.
            session.rollback()
            model.stopped = False
            return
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
                db.touch(session, report, status="draft" if job.widget_id or job.kind == "sections" else "outline" if report.pages else "intake")
        finally:
            data360.in_job.reset(job_token)
        model.stopped = False
        usage.record(session, job)
        job.updated_at = db.now()
        db.touch(session, report)
        session.commit()
        log.info("job %s %s, request %s", job_id, job.status, job.correlation_id)


def claim(names: list[str]) -> str | None:
    """Local queue: the next job waiting on one of these queues, marked as running in the same statement that checks it still
    waits, so that two workers never take the same job. None when nothing waits.

    The oldest job of the person with the fewest jobs at work comes first, so that one person's many reports do not hold up
    another's. A report has one job at a time: two would write over one another."""
    kinds = [kind for kind, name in queue.QUEUES.items() if name in names]
    other = aliased(db.Job)
    free = ~select(other.id).where(other.report_id == db.Job.report_id, other.held == True).exists()
    with db.open_session() as session:
        at_work = dict(session.execute(select(db.Job.owner_id, func.count()).where(db.Job.held == True).group_by(db.Job.owner_id)).all())
        waiting = session.execute(select(db.Job.id, db.Job.owner_id).where(db.Job.status == "queued", db.Job.kind.in_(kinds), free)
                                  .order_by(db.Job.created_at)).all()
        # The sort keeps the order of time among those with as many.
        for job_id, _ in sorted(waiting, key=lambda job: at_work.get(job.owner_id, 0))[:5]:
            taken = session.execute(update(db.Job).where(db.Job.id == job_id, db.Job.status == "queued", free)
                                    .values(status="running", held=True).execution_options(synchronize_session=False))
            session.commit()
            if taken.rowcount == 1:
                return job_id
    return None


def requeue(names: list[str]) -> int:
    """Local queue: puts back the jobs a worker that was stopped left as running, as a queue delivers a message again. It is called
    before the workers start, and "python -m app.worker" is meant to run once, so a job that is running then has no worker."""
    kinds = [kind for kind, name in queue.QUEUES.items() if name in names]
    with db.open_session() as session:
        done = session.execute(update(db.Job).where(db.Job.status == "running", db.Job.kind.in_(kinds)).values(status="queued"))
        session.execute(update(db.Job).where(db.Job.held == True, db.Job.kind.in_(kinds)).values(held=None))
        session.commit()
        return done.rowcount


def let_go(job_id: str) -> None:
    """The job is out of this worker's hands, so the next one of its report can start."""
    with db.open_session() as session:
        session.execute(update(db.Job).where(db.Job.id == job_id).values(held=None))
        session.commit()


def hold(job_id: str) -> bool:
    """Service Bus: takes the job's report for this worker. False while another job of the report is at work: two would write over
    one another. A hold older than LONGEST was left by a worker that stopped, and does not count."""
    other = aliased(db.Job)
    with db.open_session() as session:
        job = session.get(db.Job, job_id)
        if job is None or job.status in FINISHED:
            return True
        # Writing to the report first makes two workers that ask about it at the same moment take turns.
        session.execute(update(db.Report).where(db.Report.id == job.report_id).values(updated_at=db.Report.updated_at))
        busy = select(other.id).where(other.report_id == job.report_id, other.id != job_id, other.held == True,
                                      other.updated_at > db.now() - timedelta(seconds=LONGEST))
        free = session.scalars(busy).first() is None
        if free:
            session.execute(update(db.Job).where(db.Job.id == job_id).values(held=True, updated_at=db.now()))
        session.commit()
        return free


def main_local(idle: float | None, names: list[str]) -> None:
    """The worker of the local queue. It runs the jobs that wait in the database, one at a time, and starts the other workers
    (settings.workers), which do the same: a large report then does not hold up the next one."""
    db.wait_for_tables(db.engine)
    db.check(db.engine)
    if again := requeue(names):
        log.info("%d job(s) a stopped worker left running are queued again", again)
    helpers = [subprocess.Popen([sys.executable, "-m", "app.worker", HELPER, *names]) for _ in range(settings.workers - 1)] if idle is None else []
    try:
        work_local(idle, names)
    finally:
        for helper in helpers:
            helper.terminate()


# The first argument of a worker that another one started.
HELPER = "--helper"


def work_local(idle: float | None, names: list[str], parent: int | None = None) -> None:
    """Runs waiting jobs. A worker that was started by another one ends when that one is gone."""
    log.info("waiting for jobs in the database on %s", ", ".join(names))
    last_job = time.monotonic()
    while (idle is None or time.monotonic() - last_job < idle) and (parent is None or os.getppid() == parent):
        job_id = claim(names)
        if job_id is None:
            time.sleep(0.5)
            continue
        last_job = time.monotonic()
        try:
            run(job_id)
        except Exception:
            log.exception("job %s could not be handled", job_id)
        finally:
            let_go(job_id)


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
            # A job can take longer than the lock of its message, so the lock is renewed while the job works.
            renewer = opened.enter_context(AutoLockRenewer(max_lock_renewal_duration=LONGEST))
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
                            renewer.register(receiver, message)
                            job_id = str(message)
                            while not hold(job_id):
                                time.sleep(1)
                            try:
                                run(job_id)
                            finally:
                                let_go(job_id)
                            receiver.complete_message(message)
                        except Exception:
                            # Given back to the queue. After the third delivery the queue sets the message aside.
                            log.exception("message %s could not be handled", message.message_id)
                            receiver.abandon_message(message)
    except ServiceBusError as error:
        reason = " ".join(str(error).split())
        raise SystemExit(f"The queue at {queue.address()} cannot be used: {reason} "
                         "On a laptop the queue is started with: docker compose up -d") from None


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(message)s")
    logging.getLogger("azure").setLevel(logging.WARNING)
    if sys.argv[1:2] == [HELPER]:
        work_local(None, sys.argv[2:], parent=os.getppid())
    else:
        main(names=sys.argv[1:])
