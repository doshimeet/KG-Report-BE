"""The local queue (QUEUE_CONNECTION=local): the jobs wait in the database and one worker reads them, with no Service Bus."""
import pytest

from app import db, queue, worker
from app.settings import settings


@pytest.fixture(autouse=True)
def local_queue(monkeypatch):
    monkeypatch.setattr(settings, "queue_connection", "local")


def test_starting_a_job_sends_nothing_and_the_job_waits_in_the_database(client, report):
    job_id = client.post(f"/reports/{report['id']}/outline").json()["job_id"]
    assert not queue.pending
    assert client.get(f"/jobs/{job_id}").json()["status"] == "queued"
    assert queue.address() == "the database (QUEUE_CONNECTION=local)"


def test_the_worker_runs_the_waiting_jobs_oldest_first_until_it_has_been_idle(client, report):
    plan_id = client.post(f"/reports/{report['id']}/outline").json()["job_id"]
    worker.main(idle=0.2)
    assert client.get(f"/jobs/{plan_id}").json()["status"] == "succeeded"
    generate_id = client.post(f"/reports/{report['id']}/generate").json()["job_id"]
    worker.main(idle=0.2)
    done = client.get(f"/jobs/{generate_id}").json()
    assert done["status"] == "succeeded" and done["error"] is None
    assert client.get(f"/reports/{report['id']}").json()["status"] == "draft"


def test_a_job_is_taken_by_one_claim_only(client, report):
    job_id = client.post(f"/reports/{report['id']}/outline").json()["job_id"]
    assert worker.claim(list(queue.NAMES)) == job_id
    assert worker.claim(list(queue.NAMES)) is None


def test_a_worker_takes_only_the_jobs_of_its_queues(client, report):
    client.post(f"/reports/{report['id']}/outline")
    assert worker.claim(["export-jobs"]) is None
    assert worker.claim(["plan-jobs"]) is not None


def test_jobs_a_stopped_worker_left_running_are_queued_again(client, report):
    job_id = client.post(f"/reports/{report['id']}/outline").json()["job_id"]
    worker.claim(list(queue.NAMES))
    assert client.get(f"/jobs/{job_id}").json()["status"] == "running"
    assert worker.requeue(list(queue.NAMES)) == 1
    assert client.get(f"/jobs/{job_id}").json()["status"] == "queued"
