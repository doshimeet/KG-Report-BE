"""The job queue. The API puts a job ID on it and the worker takes one at a time."""
import threading
from collections import deque

from azure.servicebus import ServiceBusClient, ServiceBusMessage

from app.settings import settings

NAME = "plan-jobs"
pending: deque[str] = deque()
sender = None
lock = threading.Lock()


def send(job_id: str) -> None:
    global sender
    if settings.queue_connection == "memory":
        pending.append(job_id)
        return
    # One sender for the process, opened on first use. Opening one takes about a second, and it is not thread-safe.
    with lock:
        if sender is None:
            sender = ServiceBusClient.from_connection_string(settings.queue_connection).get_queue_sender(NAME)
        sender.send_messages(ServiceBusMessage(job_id))
