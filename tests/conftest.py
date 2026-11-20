import json
import os
import re
import tempfile
from pathlib import Path

# Set before the app is imported. No .env.test exists, so tests never read a local settings file.
os.environ.update(APP_ENV="test", AUTH_MODE="dev", CORS_ORIGINS='["http://localhost:3000"]',
                  DATABASE_URL=f"sqlite:///{tempfile.mkdtemp()}/test.db")

import pytest
from fastapi.testclient import TestClient

from app import db
from app.main import API, app

EXAMPLES = Path(__file__).resolve().parents[1] / "docs" / "frontend-handoff" / "examples"


@pytest.fixture(autouse=True)
def empty_database():
    db.Base.metadata.drop_all(db.engine)
    db.Base.metadata.create_all(db.engine)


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
