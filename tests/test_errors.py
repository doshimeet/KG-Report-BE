import logging
import re

import pytest

from app.auth import current_user
from app.main import API, app
from app.settings import settings

FRONT_END = "http://localhost:3000"


@pytest.fixture
def crashing(monkeypatch):
    """Every request fails inside the app."""
    def crash():
        raise RuntimeError("the password is hunter2")

    monkeypatch.setitem(app.dependency_overrides, current_user, crash)


def test_unknown_path_answers_with_a_problem(client):
    reply = client.get("/nope")
    assert reply.status_code == 404
    assert reply.headers["content-type"] == "application/problem+json"
    body = reply.json()
    assert set(body) == {"type", "title", "status", "code", "detail", "correlation_id"}
    assert body["status"] == 404
    assert body["correlation_id"] == reply.headers["x-correlation-id"]


def test_each_request_gets_its_own_correlation_id(client):
    first, second = client.get("/me"), client.get("/me")
    assert first.headers["x-correlation-id"] != second.headers["x-correlation-id"]


def test_a_crash_answers_with_a_problem_and_hides_the_cause(client, crashing):
    reply = client.get("/me", headers={"Origin": FRONT_END})
    assert reply.status_code == 500
    assert reply.headers["content-type"] == "application/problem+json"
    assert "hunter2" not in reply.text
    assert reply.json()["correlation_id"] == reply.headers["x-correlation-id"]
    # without this header the browser hides the reply from the front end
    assert reply.headers["access-control-allow-origin"] == FRONT_END


def test_a_crash_is_logged_under_its_correlation_id(client, crashing, caplog):
    reply = client.get("/me")
    assert "hunter2" in caplog.text
    assert reply.json()["correlation_id"] in caplog.text


def test_every_request_is_one_line_in_the_log_with_its_status_and_correlation_id(client, caplog):
    with caplog.at_level(logging.INFO, logger="app.requests"):
        found, missing = client.get("/me", params={"q": "kenya"}), client.get("/nope")
    lines = [record.getMessage() for record in caplog.records if record.name == "app.requests"]
    assert len(lines) == 2
    assert re.fullmatch(rf"GET {API}/me\?q=kenya 200 in \d+ ms, request {found.headers['x-correlation-id']}", lines[0])
    # An error reply also puts its message on the line, so a 4xx can be understood from the log alone.
    assert re.fullmatch(rf"GET {API}/nope 404 in \d+ ms, request {missing.headers['x-correlation-id']} -- Not Found: Not Found", lines[1])


def test_every_operation_in_the_api_needs_a_caller(client, monkeypatch):
    monkeypatch.setattr(settings, "auth_mode", "entra")
    paths = app.openapi()["paths"]
    assert len(paths) >= 3
    for path, operations in paths.items():
        for method in operations:
            reply = client.request(method.upper(), path.removeprefix(API).replace("{", "").replace("}", ""), json={})
            assert reply.status_code == 401, f"{method} {path}"
            assert reply.headers["content-type"] == "application/problem+json"


def test_health_needs_no_caller(client, monkeypatch):
    monkeypatch.setattr(settings, "auth_mode", "entra")
    reply = client.get("/health")
    assert (reply.status_code, reply.json()) == (200, {"status": "ok"})


def test_the_front_end_origin_can_read_errors_and_the_correlation_id(client):
    reply = client.get("/nope", headers={"Origin": FRONT_END})
    assert reply.headers["access-control-allow-origin"] == FRONT_END
    assert "x-correlation-id" in reply.headers["access-control-expose-headers"].lower()


def test_the_front_end_origin_may_send_a_json_patch(client):
    reply = client.options("/widgets/wid_text/draft", headers={
        "Origin": FRONT_END, "Access-Control-Request-Method": "PATCH", "Access-Control-Request-Headers": "content-type"})
    assert reply.status_code == 200
    assert reply.headers["access-control-allow-origin"] == FRONT_END
    assert "PATCH" in reply.headers["access-control-allow-methods"]


def test_another_origin_gets_no_cors_headers(client):
    reply = client.get("/me", headers={"Origin": "http://elsewhere.example"})
    assert "access-control-allow-origin" not in reply.headers
