"""The worker: takes one job at a time off the queue and runs it. Start it with: python -m app.worker"""
import logging

from azure.servicebus import ServiceBusClient

from app import db, plan, queue
from app.errors import Failure
from app.settings import settings

log = logging.getLogger(__name__)
FINISHED = ("succeeded", "failed", "cancelled")


def run(job_id: str) -> None:
    """Runs one job. The queue can deliver a message twice, so a job that is finished is left alone."""
    with db.open_session() as session:
        job = session.get(db.Job, job_id)
        if job is None or job.status in FINISHED:
            return
        report = session.get(db.Report, job.report_id)
        job.status, job.updated_at = "running", db.now()
        session.commit()
        try:
            plan.apply(report)
            report.status = "outline"
            job.status, job.done = "succeeded", job.total
        except Exception as error:
            # Nothing of a failed attempt is kept, so the report still has the pages it had before.
            session.rollback()
            if isinstance(error, Failure):
                job.error = {"code": error.code, "message": error.message}
            else:
                log.exception("job %s failed", job_id)
                job.error = {"code": "internal", "message": "The job failed. Its ID identifies it in the logs."}
            job.status = "failed"
            report.status = "outline" if report.pages else "intake"
        report.updated_at = job.updated_at = db.now()
        session.commit()
        log.info("job %s %s", job_id, job.status)


def main(idle: float | None = None) -> None:
    """Runs jobs as they arrive. idle is how many seconds to wait for a message before stopping. None waits for ever."""
    with ServiceBusClient.from_connection_string(settings.queue_connection) as client:
        with client.get_queue_receiver(queue.NAME, max_wait_time=idle) as receiver:
            log.info("waiting for jobs")
            for message in receiver:
                try:
                    run(str(message))
                    receiver.complete_message(message)
                except Exception:
                    # Given back to the queue. After the third delivery the queue sets the message aside.
                    log.exception("message %s could not be handled", message.message_id)
                    receiver.abandon_message(message)


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(message)s")
    logging.getLogger("azure").setLevel(logging.WARNING)
    main()
