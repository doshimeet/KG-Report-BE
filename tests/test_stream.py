"""Progress of a job as a stream of events."""
import json
import threading
import time

import pytest

from app import queue, worker
from app.api import jobs


@pytest.fixture(autouse=True)
def short_streams(monkeypatch):
    """A stream that fails to end by itself is cut after three seconds, so a test fails and does not hang."""
    monkeypatch.setattr(jobs, "LONGEST", 3)


def events(reply) -> list[tuple[str, dict]]:
    """The events of a stream that has ended, as (name, data)."""
    found = []
    for block in reply.text.split("\n\n"):
        lines = dict(line.split(": ", 1) for line in block.splitlines() if ": " in line and not line.startswith(":"))
        if "data" in lines:
            found.append((lines["event"], json.loads(lines["data"])))
    return found


def test_a_finished_job_gives_one_event_and_the_stream_ends(client, planned):
    job = client.post(f"/reports/{planned['id']}/generate").json()["job_id"]
    worker.run(queue.pending.popleft())
    started = time.monotonic()
    reply = client.get(f"/jobs/{job}/events")
    assert time.monotonic() - started < 2
    assert reply.status_code == 200 and reply.headers["content-type"].startswith("text/event-stream")
    assert reply.headers["cache-control"] == "no-cache"
    assert events(reply) == [("job", client.get(f"/jobs/{job}").json())]


def test_the_stream_follows_a_job_to_its_end(client, planned, monkeypatch):
    monkeypatch.setattr(jobs, "PAUSE", 0.02)
    job = client.post(f"/reports/{planned['id']}/generate").json()["job_id"]
    later = threading.Timer(0.3, lambda: worker.run(queue.pending.popleft()))
    later.start()
    seen = events(client.get(f"/jobs/{job}/events"))
    later.join()
    statuses = [data["status"] for _, data in seen]
    assert statuses[0] == "queued" and statuses[-1] == "succeeded" and len(seen) >= 2
    assert seen[-1][1] == client.get(f"/jobs/{job}").json()
    # An event is sent when something changed, and not otherwise.
    assert all(earlier != later for (_, earlier), (_, later) in zip(seen, seen[1:]))


def test_a_stream_with_nothing_to_say_sends_a_comment_to_stay_open(client, planned, monkeypatch):
    monkeypatch.setattr(jobs, "PAUSE", 0.01)
    monkeypatch.setattr(jobs, "QUIET", 0.03)
    job = client.post(f"/reports/{planned['id']}/generate").json()["job_id"]
    later = threading.Timer(0.3, lambda: worker.run(queue.pending.popleft()))
    later.start()
    reply = client.get(f"/jobs/{job}/events")
    later.join()
    assert ": waiting\n\n" in reply.text and events(reply)[-1][1]["status"] == "succeeded"


def test_a_stream_ends_by_itself_after_a_while(client, planned, monkeypatch):
    monkeypatch.setattr(jobs, "PAUSE", 0.01)
    monkeypatch.setattr(jobs, "LONGEST", 0.05)
    job = client.post(f"/reports/{planned['id']}/generate").json()["job_id"]
    started = time.monotonic()
    seen = events(client.get(f"/jobs/{job}/events"))
    assert [data["status"] for _, data in seen] == ["queued"] and time.monotonic() - started < 2


def test_a_stream_of_a_job_that_is_not_ones_own_is_a_404(client, planned, switch_author):
    job = client.post(f"/reports/{planned['id']}/generate").json()["job_id"]
    assert client.get("/jobs/job_000000/events").status_code == 404
    switch_author()
    reply = client.get(f"/jobs/{job}/events")
    assert (reply.status_code, reply.headers["content-type"]) == (404, "application/problem+json")
