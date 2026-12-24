"""Large requests: Data360 gives 100 values at a time, so they are read in parts, kept for everyone, and never hold up other work."""
from types import SimpleNamespace

import pytest

from app import data360, db, queue, worker
from app.settings import settings

ECONOMIES = [f"E{number:02d}" for number in range(10)]
# 10 economies from 1960 to 2024: a first reply of 50 values and six of 100.
VALUES, REPLIES = 650, 7


@pytest.fixture
def source(monkeypatch):
    """A stand-in for Data360 that gives a large request in parts. source.asked lists the offset of each part that was asked for.
    source.before(offset), when it is set, is called before a part is given."""
    made = SimpleNamespace(asked=[], before=lambda offset: None)

    def patient(tool, arguments):
        if tool == "data360_get_data_api_url":
            return {"reply": {"result": "https://example.org/data"}, "saved_at": "2026-12-24T00:00:00Z"}
        if tool != "data360_get_data":
            return data360.load(tool, arguments)
        start = arguments.get("offset", 0)
        made.asked.append(start)
        made.before(start)
        every = [(code, year) for code in arguments["country_code"].split(";") for year in range(arguments["start_year"], arguments["end_year"] + 1)]
        rows = [{"OBS_VALUE": str(year), "UNIT_MULT": 0, "REF_AREA": code, "REF_AREA_NAME": f"Economy {code}", "TIME_PERIOD": str(year),
                 "UNIT_MEASURE": "USD", "UNIT_MEASURE_NAME": "US dollars", "claim_id": f"{code}{year}"}
                for code, year in every[start:start + arguments.get("limit", 50)]]
        return {"reply": {"data": rows, "has_more": start + len(rows) < len(every), "error": None}, "saved_at": "2026-12-24T00:00:00Z"}

    monkeypatch.setattr(data360, "patient", patient)
    monkeypatch.setattr(settings, "data360_url", "http://data360.test/mcp")
    # As on a laptop: the jobs wait in the database, and the API and the workers are processes of their own.
    monkeypatch.setattr(settings, "queue_connection", "local")
    return made


def read():
    return data360.rows("WB_WDI", "X", ECONOMIES, 1960, 2024)


def another_process():
    """What a process keeps by itself is gone. What is in the database stays."""
    data360.kept.clear()


def work_through():
    worker.main(idle=0.1)


@pytest.fixture
def large(client, intake_request, source):
    """Call it for the ID of a new report with a large request, after its plan job."""
    def make():
        intake_request["intake"] |= {"economies": ECONOMIES, "period": {"from": 1960, "to": 2024}}
        id = client.post("/reports", json=intake_request).json()["id"]
        client.post(f"/reports/{id}/outline")
        work_through()
        return id
    return make


def generate(client, id):
    return client.post(f"/reports/{id}/generate").json()["job_id"]


def test_a_large_request_that_failed_goes_on_where_it_stopped(source):
    def broken(offset):
        if offset >= 350:
            raise data360.Data360Error("source-unavailable", "Data360 gave no usable answer.")
    source.before = broken
    with pytest.raises(data360.Data360Error):
        read()
    assert source.asked == [0, 50, 150, 250, 350]
    source.asked.clear()
    source.before = lambda offset: None
    another_process()
    assert len({(row["REF_AREA"], row["TIME_PERIOD"]) for row in read()}) == VALUES
    assert source.asked == [350, 450, 550]


def test_the_same_request_is_not_read_twice_within_a_day(source):
    first = read()
    assert len(source.asked) == REPLIES
    another_process()
    assert read() == first and len(source.asked) == REPLIES
    with db.open_session() as session:
        for row in session.query(db.SourceReply):
            row.created_at -= data360.STORED
        session.commit()
    another_process()
    assert read() == first and len(source.asked) == REPLIES * 2


def test_a_report_has_one_job_at_a_time_and_people_take_turns(client, large, intake_request, switch_author):
    mine, also_mine = large(), large()
    first, second = generate(client, mine), generate(client, also_mine)
    switch_author()
    theirs = client.post("/reports", json=intake_request).json()["id"]
    third = client.post(f"/reports/{theirs}/outline").json()["job_id"]
    names = list(queue.NAMES)
    assert worker.claim(names) == first
    # The other person has nothing at work, so their job comes before the older one of the first person.
    assert worker.claim(names) == third
    assert worker.claim(names) == second
    # A second job of a report waits for the first, also when that one was cancelled and is still in a worker's hands.
    with db.open_session() as session:
        job = session.get(db.Job, first)
        session.add(db.Job(id="job_next", report_id=job.report_id, owner_id=job.owner_id, kind="generate", status="queued", done=0, total=1,
                           sent=False, correlation_id="c", created_at=db.now(), updated_at=db.now()))
        job.status = "cancelled"
        session.commit()
    assert worker.claim(names) is None
    worker.let_go(first)
    assert worker.claim(names) == "job_next"


def test_cancelling_stops_a_large_request_and_the_report_can_start_again(client, large, source):
    id = large()
    source.asked.clear()
    job = generate(client, id)

    def cancel(offset):
        if offset == 150:
            assert client.post(f"/jobs/{job}/cancel").status_code == 200
    source.before = cancel
    work_through()
    assert source.asked == [0, 50, 150]
    assert client.get(f"/jobs/{job}").json()["status"] == "cancelled"
    assert client.get(f"/reports/{id}").json()["status"] == "outline"
    source.before = lambda offset: None
    again = generate(client, id)
    work_through()
    assert client.get(f"/jobs/{again}").json()["status"] == "succeeded"
    report = client.get(f"/reports/{id}").json()
    assert report["status"] == "draft" and len(report["claims"]) == VALUES
    assert source.asked == [0, 50, 150, 250, 350, 450, 550]
