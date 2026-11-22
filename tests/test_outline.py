import contextlib
import copy
import logging

import pytest
from azure.servicebus.exceptions import ServiceBusConnectionError
from sqlalchemy.orm.exc import StaleDataError

from app import db, queue, worker
from app.settings import settings


def widget_ids(report):
    return [widget["id"] for page in report["pages"] for widget in page["widgets"]]


def test_start_answers_202_and_the_job_waits(client, example, stable, report):
    reply = client.post(f"/reports/{report['id']}/outline")
    assert reply.status_code == 202
    assert stable(reply.json()) == stable(example("job-accepted"))
    job = client.get(f"/jobs/{reply.json()['job_id']}").json()
    assert (job["kind"], job["status"], job["report_id"]) == ("plan", "queued", report["id"])
    assert job["progress"] == {"done": 0, "total": 1}
    now = client.get(f"/reports/{report['id']}").json()
    assert (now["status"], now["row_version"], now["pages"]) == ("planning", 2, [])


def test_the_plan_job_gives_the_outline_of_the_example(example, stable, planned):
    assert stable(planned) == stable(example("report-outline"))


def test_the_job_ends_succeeded_with_the_fields_of_the_example(client, example, report, run_jobs):
    job_id = client.post(f"/reports/{report['id']}/outline").json()["job_id"]
    run_jobs()
    job = client.get(f"/jobs/{job_id}").json()
    assert (job["status"], job["progress"], job["error"]) == ("succeeded", {"done": 1, "total": 1}, None)
    assert list(job) == list(example("job-succeeded"))


def test_a_second_start_while_the_job_waits_answers_409(client, report):
    client.post(f"/reports/{report['id']}/outline")
    reply = client.post(f"/reports/{report['id']}/outline")
    assert reply.status_code == 409
    assert reply.headers["content-type"] == "application/problem+json"
    assert len(queue.pending) == 1


def test_planning_again_replaces_the_outline(client, planned, run_jobs):
    assert client.post(f"/reports/{planned['id']}/outline").status_code == 202
    run_jobs()
    again = client.get(f"/reports/{planned['id']}").json()
    assert (again["status"], again["row_version"], len(again["pages"]), len(widget_ids(again))) == ("outline", 3, 1, 4)
    assert not set(widget_ids(again)) & set(widget_ids(planned))


def test_a_message_delivered_twice_plans_once(client, report):
    job_id = client.post(f"/reports/{report['id']}/outline").json()["job_id"]
    worker.run(job_id)
    once = client.get(f"/reports/{report['id']}").json()
    worker.run(job_id)
    now = client.get(f"/reports/{report['id']}").json()
    # A second run would make new widgets with new IDs.
    assert now == once and (len(now["pages"]), len(widget_ids(now))) == (1, 4)


def test_a_message_for_an_unknown_job_is_ignored():
    worker.run("job_000000")


@pytest.mark.parametrize("indicators, code", [
    ([{"database": "WB_WDI", "id": "WB_WDI_NOT_A_REAL_CODE"}], "indicator-not-found"),
    ([], "no-indicator"),
], ids=["an indicator Data360 does not have", "no indicator"])
def test_a_plan_that_cannot_be_made_fails_the_job(client, intake_request, run_jobs, indicators, code):
    intake_request["intake"]["indicators"] = indicators
    report = client.post("/reports", json=intake_request).json()
    job_id = client.post(f"/reports/{report['id']}/outline").json()["job_id"]
    run_jobs()
    job = client.get(f"/jobs/{job_id}").json()
    assert (job["status"], job["error"]["code"]) == ("failed", code)
    assert job["error"]["message"]
    now = client.get(f"/reports/{report['id']}").json()
    assert (now["status"], now["pages"]) == ("intake", [])
    assert client.post(f"/reports/{report['id']}/outline").status_code == 202


@pytest.fixture
def queue_down(monkeypatch):
    """Inside "with queue_down():" no message can be sent."""
    def refuse(kind, job_id):
        raise ConnectionError("the queue does not answer")

    @contextlib.contextmanager
    def down():
        with monkeypatch.context() as patch:
            patch.setattr(queue, "send", refuse)
            yield
    return down


def send_waiting(**options):
    with db.open_session() as session:
        queue.send_waiting(session, **options)


def test_a_job_started_while_the_queue_is_down_waits_and_is_sent_later(client, report, queue_down, run_jobs):
    with queue_down():
        reply = client.post(f"/reports/{report['id']}/outline")
    assert reply.status_code == 202
    job_id = reply.json()["job_id"]
    assert client.get(f"/jobs/{job_id}").json()["status"] == "queued"
    assert not queue.pending
    send_waiting()
    assert list(queue.pending) == [job_id]
    run_jobs()
    assert client.get(f"/reports/{report['id']}").json()["status"] == "outline"


def test_a_queue_that_is_down_is_one_line_in_the_log_of_the_api(client, report, queue_down, caplog, monkeypatch):
    monkeypatch.setattr(settings, "queue_connection", "SharedAccessKey=secret;Endpoint=sb://localhost:5673;")
    with queue_down():
        job_id = client.post(f"/reports/{report['id']}/outline").json()["job_id"]
    [line] = [record for record in caplog.records if job_id in record.getMessage()]
    assert line.exc_info is None
    said = f"job {job_id} waits: the queue at sb://localhost:5673 cannot be used: the queue does not answer"
    assert line.getMessage() == said


def test_a_worker_that_cannot_reach_the_queue_stops_with_one_line(monkeypatch):
    class Down:
        def __enter__(self):
            return self

        def __exit__(self, *error):
            return False

        def get_queue_receiver(self, name):
            raise ServiceBusConnectionError(message="Connection refused\nError condition: amqp:socket-error.")

    monkeypatch.setattr(settings, "queue_connection", "Endpoint=sb://localhost:5673;SharedAccessKey=secret;")
    monkeypatch.setattr(worker.ServiceBusClient, "from_connection_string", lambda *given, **more: Down())
    with pytest.raises(SystemExit) as stopped:
        worker.main(idle=1)
    said = str(stopped.value)
    assert said.startswith("The queue at sb://localhost:5673 cannot be used: Connection refused Error condition")
    assert "docker compose up -d" in said and "secret" not in said and "\n" not in said


def test_a_message_is_sent_once(client, report, queue_down):
    with queue_down():
        client.post(f"/reports/{report['id']}/outline")
    send_waiting()
    send_waiting()
    assert len(queue.pending) == 1


def test_a_message_that_went_out_with_the_request_is_not_sent_again(client, report):
    client.post(f"/reports/{report['id']}/outline")
    send_waiting()
    assert len(queue.pending) == 1


def test_a_job_started_a_moment_ago_is_left_to_its_own_request(client, report, queue_down):
    with queue_down():
        client.post(f"/reports/{report['id']}/outline")
    send_waiting(older_than=60)
    assert not queue.pending


def test_the_job_carries_the_correlation_id_of_its_request(client, report):
    reply = client.post(f"/reports/{report['id']}/outline")
    with db.open_session() as session:
        assert session.get(db.Job, reply.json()["job_id"]).correlation_id == reply.headers["x-correlation-id"]


def test_the_worker_logs_when_it_takes_a_job_and_when_the_job_ends(client, report, run_jobs, caplog):
    reply = client.post(f"/reports/{report['id']}/outline")
    job, request = reply.json()["job_id"], reply.headers["x-correlation-id"]
    with caplog.at_level(logging.INFO, logger="app.worker"):
        run_jobs()
    assert [record.getMessage() for record in caplog.records if record.name == "app.worker"] == [
        f"job {job} (plan) taken off plan-jobs, request {request}", f"job {job} succeeded, request {request}"]


def test_another_author_gets_404_for_the_outline_and_the_job(client, planned, switch_author):
    job_id = client.post(f"/reports/{planned['id']}/outline").json()["job_id"]
    switch_author()
    assert client.post(f"/reports/{planned['id']}/outline").status_code == 404
    assert client.put(f"/reports/{planned['id']}/outline", json=planned).status_code == 404
    assert client.get(f"/jobs/{job_id}").status_code == 404


def test_unknown_ids_answer_404(client, planned):
    assert client.post("/reports/rep_000000/outline").status_code == 404
    assert client.put("/reports/rep_000000/outline", json=planned).status_code == 404
    assert client.get("/jobs/job_000000").status_code == 404


def test_put_keeps_the_new_order(client, planned):
    body = copy.deepcopy(planned)
    body["pages"][0]["widgets"].reverse()
    reply = client.put(f"/reports/{planned['id']}/outline", json=body)
    assert reply.status_code == 200
    assert widget_ids(reply.json()) == widget_ids(body) != widget_ids(planned)
    assert reply.json()["row_version"] == planned["row_version"] + 1
    assert client.get(f"/reports/{planned['id']}").json() == reply.json()


def test_put_without_one_widget_removes_it(client, planned):
    body = copy.deepcopy(planned)
    removed = body["pages"][0]["widgets"].pop(1)
    reply = client.put(f"/reports/{planned['id']}/outline", json=body)
    assert reply.status_code == 200
    assert removed["id"] not in widget_ids(client.get(f"/reports/{planned['id']}").json())
    assert widget_ids(reply.json()) == widget_ids(body)


def test_put_changes_the_order_and_nothing_else(client, planned):
    body = copy.deepcopy(planned)
    body["title"] = "Another title"
    body["pages"][0]["widgets"][0] |= {"title": "Another title", "state": "draft", "type": "table"}
    reply = client.put(f"/reports/{planned['id']}/outline", json=body)
    assert reply.status_code == 200
    assert reply.json()["pages"] == planned["pages"]
    assert reply.json()["title"] == planned["title"]


def unknown_widget(body):
    body["pages"][0]["widgets"].append({"id": "wid_000000"})


def same_widget_twice(body):
    body["pages"][0]["widgets"].append(body["pages"][0]["widgets"][0])


def no_widget_left(body):
    body["pages"][0]["widgets"] = []


def unknown_page(body):
    body["pages"][0]["id"] = "pg_000000"


def page_left_out(body):
    body["pages"] = []


def no_row_version(body):
    del body["row_version"]


@pytest.mark.parametrize("change, field", [
    (unknown_widget, "pages.0.widgets.4.id"), (same_widget_twice, "pages.0.widgets.4.id"), (no_widget_left, "pages"),
    (unknown_page, "pages.0.id"), (page_left_out, "pages"), (no_row_version, "row_version"),
], ids=lambda value: value.__name__ if callable(value) else None)
def test_put_that_does_not_fit_the_report_answers_422(client, planned, change, field):
    body = copy.deepcopy(planned)
    change(body)
    reply = client.put(f"/reports/{planned['id']}/outline", json=body)
    assert reply.status_code == 422
    assert [error["field"] for error in reply.json()["errors"]] == [field]
    assert client.get(f"/reports/{planned['id']}").json() == planned


def test_put_with_a_stale_row_version_answers_409(client, example, planned):
    assert client.put(f"/reports/{planned['id']}/outline", json=planned).status_code == 200
    reply = client.put(f"/reports/{planned['id']}/outline", json=planned)
    assert reply.status_code == 409
    body = reply.json()
    assert (body["type"], body["current_row_version"]) == (example("problem-409")["type"], 3)
    assert body["detail"] == ("Row version 2 was sent and the stored version is 3. "
                              "Load the report again and reapply the edit.")


def test_put_before_the_outline_exists_answers_409(client, report):
    reply = client.put(f"/reports/{report['id']}/outline", json=report)
    assert reply.status_code == 409
    assert reply.headers["content-type"] == "application/problem+json"


def test_two_writers_on_one_report_cannot_both_win(report):
    with db.open_session() as one, db.open_session() as two:
        first, second = one.get(db.Report, report["id"]), two.get(db.Report, report["id"])
        first.status = "planning"
        one.commit()
        second.status = "planning"
        with pytest.raises(StaleDataError):
            two.commit()
