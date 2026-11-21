import copy
import json
import os
import re
import tempfile
from pathlib import Path

# Set before the app is imported. No .env.test exists, so tests never read a local settings file.
os.environ.update(APP_ENV="test", AUTH_MODE="dev", CORS_ORIGINS='["http://localhost:3000"]',
                  DATABASE_URL=f"sqlite:///{tempfile.mkdtemp()}/test.db", QUEUE_CONNECTION="memory",
                  MODEL_URL="", MODEL_NAME="", MODEL_KEY="")

import pytest
from fastapi.testclient import TestClient

from app import db, queue, worker
from app.auth import current_user
from app.main import API, app
from app.schemas import User

EXAMPLES = Path(__file__).resolve().parents[1] / "docs" / "frontend-handoff" / "examples"


@pytest.fixture(autouse=True)
def fresh_start():
    """Every test starts with an empty database and an empty queue."""
    db.Base.metadata.drop_all(db.engine)
    db.Base.metadata.create_all(db.engine)
    queue.pending.clear()


@pytest.fixture
def client():
    """Calls the API in-process. Paths are relative to /api/v1."""
    with TestClient(app, base_url=f"http://testserver{API}") as c:
        yield c


@pytest.fixture
def example():
    """example("me") is the payload in docs/frontend-handoff/examples/me.json."""
    def load(name):
        return json.loads((EXAMPLES / f"{name}.json").read_text(encoding="utf-8"))
    return load


VARIES = re.compile(r"(rep|pg|wid|job|clm|ver)_\w+|\d{4}-\d\d-\d\dT\d\d:\d\d:\d\dZ")


@pytest.fixture
def stable():
    """stable(payload) is the payload with what differs on every run replaced: generated IDs, times, correlation IDs.

    A time counts only in the contract's format, so a time in another format still fails the comparison.
    """
    def replace(value, key=None):
        if isinstance(value, dict):
            return {k: replace(v, k) for k, v in value.items()}
        if isinstance(value, list):
            return [replace(v) for v in value]
        if key == "correlation_id" or (isinstance(value, str) and VARIES.fullmatch(value)):
            return "<varies>"
        return value
    return replace


@pytest.fixture
def intake_request(example):
    """The Kenya request from the contract. A test changes its own copy."""
    return copy.deepcopy(example("create-report-request"))


@pytest.fixture
def switch_author(monkeypatch):
    """Call it, and every later request comes from another author."""
    other = User(id="usr_other", name="Other Author", email="other.author@example.org", roles=["author"])
    return lambda: monkeypatch.setitem(app.dependency_overrides, current_user, lambda: other)


@pytest.fixture
def run_jobs():
    """Call it to do what the worker does: run every job that waits in the queue."""
    def run():
        while queue.pending:
            worker.run(queue.pending.popleft())
    return run


@pytest.fixture
def report(client, intake_request):
    return client.post("/reports", json=intake_request).json()


@pytest.fixture
def planned(client, report, run_jobs):
    """The report after the plan job."""
    client.post(f"/reports/{report['id']}/outline")
    run_jobs()
    return client.get(f"/reports/{report['id']}").json()
