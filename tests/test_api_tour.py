"""Every route of the API answers when it is used the way a person uses it: one walk through all of them."""
import pytest

from app import chat, data360, data_query, worker
from app.main import API, app
from scripts import api_tour
from tests.test_parse import lists  # noqa: F401  (fake lists of economies and indicators for the request parser)

# Routes that cannot answer 2xx in a test, and what they answer.
EXPECTED = {("POST", "/reports/{id}/suggestions"): 503, ("POST", "/widgets/{id}/assist"): 503}


def routes():
    schema = app.openapi()
    return {(method.upper(), path.removeprefix(API)) for path, ops in schema["paths"].items() for method in ops}


def test_the_tour_calls_every_route_and_none_answers_a_server_error(client, run_jobs, monkeypatch):
    monkeypatch.setattr(chat, "INLINE", True)
    data_query.answers.clear()
    # Coverage reads years that no saved reply holds one by one, so it reads the saved reply of the whole range.
    seen = {}

    def call(method, path, **options):
        reply = client.request(method, path, **options)
        seen.setdefault((method, path), reply.status_code)
        return reply

    api_tour.tour(call, lambda job_id: run_jobs())
    assert not [(key, status) for key, status in seen.items() if status >= 500 and not any(
        method == key[0] and key[1].startswith(path.split("{")[0]) and status == code for (method, path), code in EXPECTED.items())]
    import re

    def pattern(path):
        return re.compile("^" + re.sub(r"\{[^}]+\}", "[^/]+", path) + "$")
    uncalled = sorted(f"{method} {path}" for method, path in routes()
                      if not any(method == m and pattern(path).match(p.split("?")[0]) for (m, p) in seen))
    assert uncalled == [], f"The tour does not call these routes: {uncalled}"
