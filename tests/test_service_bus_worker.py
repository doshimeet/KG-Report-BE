"""The worker on Service Bus: the lock of a message is renewed while its job works, and a report has one job at work at a time."""
from datetime import timedelta

from sqlalchemy import select
from sqlalchemy.dialects import mssql

from app import db, queue, worker
from app.settings import settings


class Opened:
    def __enter__(self):
        return self

    def __exit__(self, *error):
        return False


def test_the_lock_of_a_message_is_renewed_and_the_report_is_let_go(client, report, monkeypatch):
    job_id = client.post(f"/reports/{report['id']}/outline").json()["job_id"]
    queue.pending.clear()
    renewed, done, waiting = [], [], [job_id]

    class Renewer(Opened):
        def __init__(self, max_lock_renewal_duration):
            assert max_lock_renewal_duration == worker.LONGEST

        def register(self, receiver, message):
            renewed.append(message)

    class Receiver(Opened):
        def receive_messages(self, **given):
            return [waiting.pop()] if waiting else []

        def complete_message(self, message):
            done.append(message)

    class Client(Opened):
        def get_queue_receiver(self, name):
            return Receiver()

    monkeypatch.setattr(settings, "queue_connection", "Endpoint=sb://localhost:5673;SharedAccessKey=devkey;")
    monkeypatch.setattr(worker, "AutoLockRenewer", Renewer)
    monkeypatch.setattr(worker.ServiceBusClient, "from_connection_string", lambda *given, **more: Client())
    worker.main(idle=1)
    assert renewed == done == [job_id]
    assert client.get(f"/jobs/{job_id}").json()["status"] == "succeeded"
    with db.open_session() as session:
        assert session.get(db.Job, job_id).held is None


def test_a_second_job_of_a_report_waits_for_the_first(client, report):
    first = client.post(f"/reports/{report['id']}/outline").json()["job_id"]
    with db.open_session() as session:
        job = session.get(db.Job, first)
        session.add(db.Job(id="job_next", report_id=job.report_id, owner_id=job.owner_id, kind="assist", status="queued", done=0,
                           total=1, sent=True, correlation_id="c", created_at=db.now(), updated_at=db.now()))
        session.commit()
    assert worker.hold(first)
    assert not worker.hold("job_next")
    # A message delivered again, after its worker stopped, takes its own report back.
    assert worker.hold(first)
    worker.let_go(first)
    assert worker.hold("job_next")
    with db.open_session() as session:
        session.get(db.Job, "job_next").updated_at = db.now() - timedelta(seconds=worker.LONGEST + 1)
        session.commit()
    assert worker.hold(first)


def test_the_held_checks_are_sql_that_sql_server_takes():
    made = str(select(db.Job.id).where(db.Job.held == True).compile(dialect=mssql.dialect(), compile_kwargs={"literal_binds": True}))
    assert "held = 1" in made
