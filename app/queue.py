"""The job queues, one per kind of job. The API puts a job ID on one and the worker takes one at a time."""
import threading
from collections import deque
from datetime import timedelta

from azure.servicebus import ServiceBusClient, ServiceBusMessage
from sqlalchemy import select

from app import db
from app.settings import settings

# The queue of each kind of job. A request to change one widget waits in line with the generate jobs.
QUEUES = {"plan": "plan-jobs", "generate": "generate-jobs", "sections": "generate-jobs", "assist": "generate-jobs", "suggest": "generate-jobs",
          "export": "export-jobs"}
NAMES = tuple(dict.fromkeys(QUEUES.values()))
pending: deque[str] = deque()
senders = {}
lock = threading.Lock()


def local() -> bool:
    """True when the queue is the database itself (QUEUE_CONNECTION=local): no Service Bus and no container. The API only stores
    the job, and one worker reads the jobs that wait from the jobs table (worker.main)."""
    return settings.queue_connection == "local"


def address() -> str:
    """Where the queue is, without its key."""
    if local():
        return "the database (QUEUE_CONNECTION=local)"
    parts = settings.queue_connection.split(";")
    return next((part.removeprefix("Endpoint=") for part in parts if part.startswith("Endpoint=")), "QUEUE_CONNECTION")


def send(kind: str, job_id: str) -> None:
    if local():
        return      # the job is stored before this is called, and the worker finds it in the jobs table
    if settings.queue_connection == "memory":
        pending.append(job_id)
        return
    name = QUEUES[kind]
    # One sender per queue for the process, opened on first use. Opening one takes about a second, and it is not thread-safe.
    with lock:
        if name not in senders:
            # One more try and no longer. A job whose message does not go out is sent by the worker later.
            client = ServiceBusClient.from_connection_string(settings.queue_connection, retry_total=1)
            senders[name] = client.get_queue_sender(name)
        # The job ID is the message ID too, so a queue with duplicate detection drops a message that is sent twice.
        senders[name].send_messages(ServiceBusMessage(job_id, message_id=job_id))


def send_waiting(session, older_than: float = 0) -> None:
    """Sends the message of every job that waits without one.

    older_than, in seconds, leaves a job that was started a moment ago to the request that started it.
    """
    before = db.now() - timedelta(seconds=older_than)
    waiting = select(db.Job).where(~db.Job.sent, db.Job.created_at <= before)
    for job in session.scalars(waiting).all():
        send(job.kind, job.id)
        job.sent = True
        session.commit()
