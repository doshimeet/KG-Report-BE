import copy
import itertools
from datetime import datetime, timedelta

import pytest

from app import db
from app.auth import current_user
from app.main import app
from app.schemas import User

SOMEONE_ELSE = User(id="usr_other", name="Other Author", email="other.author@example.org", roles=["author"])


@pytest.fixture
def intake_request(example):
    """The Kenya request from the contract. A test changes its own copy."""
    return copy.deepcopy(example("create-report-request"))


@pytest.fixture
def clock(monkeypatch):
    """Each write happens one second after the one before."""
    ticks = itertools.count()
    monkeypatch.setattr(db, "now", lambda: datetime(2026, 11, 19, 14, 0, 0) + timedelta(seconds=next(ticks)))


def test_create_answers_201_with_a_report_in_intake(client, example, stable, intake_request):
    reply = client.post("/reports", json=intake_request)
    assert reply.status_code == 201
    expected = example("report-outline") | {"status": "intake", "row_version": 1, "pages": []}
    assert stable(reply.json()) == stable(expected)


def test_create_without_a_title_uses_the_first_80_characters_of_the_request(client, intake_request):
    del intake_request["title"]
    intake_request["intake"]["request"] = "Kenya since 2019: " + "income per person " * 10
    reply = client.post("/reports", json=intake_request)
    assert reply.status_code == 201
    assert reply.json()["title"] == intake_request["intake"]["request"][:80]


def test_two_bad_fields_answer_like_the_example(client, example, stable, intake_request):
    intake_request["intake"]["economies"] = []
    intake_request["intake"]["period"] = {"from": 2023, "to": 2019}
    reply = client.post("/reports", json=intake_request)
    assert reply.status_code == 422
    assert reply.headers["content-type"] == "application/problem+json"
    assert stable(reply.json()) == stable(example("problem-422"))


def change(path, value):
    """Sets one field of the request, for example change("intake.request", "")."""
    def apply(body):
        *parents, last = path.split(".")
        for key in parents:
            body = body[key]
        body[last] = value
    return apply


@pytest.mark.parametrize("apply, field", [
    (change("intake.request", ""), "intake.request"),
    (change("intake.request", "   "), "intake.request"),
    (change("intake.report_type", "weather_report"), "intake.report_type"),
    (change("intake.report_type", "comparative_analysis"), "intake.report_type"),
    (change("intake.persona", {"id": "astronaut", "version": 1}), "intake.persona"),
    (change("intake.persona", {"id": "economist", "version": 99}), "intake.persona"),
    (change("intake.colour", "red"), "intake.colour"),
    (change("colour", "red"), "colour"),
    (change("title", "x" * 201), "title"),
], ids=["no request", "blank request", "unknown type", "type not enabled", "unknown persona", "unknown persona version",
        "extra field in the intake", "extra field", "title too long"])
def test_one_bad_field_answers_422_and_names_it(client, intake_request, apply, field):
    apply(intake_request)
    reply = client.post("/reports", json=intake_request)
    assert reply.status_code == 422
    body = reply.json()
    assert [error["field"] for error in body["errors"]] == [field]
    assert body["detail"] == "One field needs a change."
    assert client.get("/reports").json() == []


def test_a_body_that_is_not_json_answers_422(client):
    reply = client.post("/reports", content="hello", headers={"Content-Type": "application/json"})
    assert reply.status_code == 422
    assert [error["field"] for error in reply.json()["errors"]] == ["body"]


def test_no_reports_yet(client):
    reply = client.get("/reports")
    assert (reply.status_code, reply.json()) == (200, [])


def test_list_has_the_fields_of_the_example(client, example, stable, intake_request):
    client.post("/reports", json=intake_request)
    expected = example("reports")[0] | {"status": "intake", "verified": None}
    assert stable(client.get("/reports").json()) == [stable(expected)]


def test_the_report_changed_last_comes_first(client, clock, intake_request):
    for title in ("first", "second", "third"):
        client.post("/reports", json=intake_request | {"title": title})
    assert [report["title"] for report in client.get("/reports").json()] == ["third", "second", "first"]


def test_read_gives_the_report_that_create_gave(client, intake_request):
    created = client.post("/reports", json=intake_request).json()
    reply = client.get(f"/reports/{created['id']}")
    assert (reply.status_code, reply.json()) == (200, created)


def test_times_are_utc_to_the_second(client, clock, intake_request):
    created = client.post("/reports", json=intake_request).json()
    assert (created["created_at"], created["updated_at"]) == ("2026-11-19T14:00:00Z", "2026-11-19T14:00:00Z")


def test_an_unknown_report_answers_404(client):
    reply = client.get("/reports/rep_000000")
    assert reply.status_code == 404
    assert reply.headers["content-type"] == "application/problem+json"
    assert reply.json()["correlation_id"] == reply.headers["x-correlation-id"]


def test_another_author_cannot_see_the_report(client, monkeypatch, intake_request):
    created = client.post("/reports", json=intake_request).json()
    monkeypatch.setitem(app.dependency_overrides, current_user, lambda: SOMEONE_ELSE)
    assert client.get("/reports").json() == []
    unknown, theirs = client.get("/reports/rep_000000"), client.get(f"/reports/{created['id']}")
    assert theirs.status_code == 404
    # nothing in the reply tells the two cases apart
    assert {k: v for k, v in theirs.json().items() if k != "correlation_id"} == \
           {k: v for k, v in unknown.json().items() if k != "correlation_id"}
