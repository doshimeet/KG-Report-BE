"""The worker can answer GET /health, for a host that wants an HTTP answer from every app (Azure App Service)."""
import json
import urllib.error
import urllib.request

import pytest

from app import worker


@pytest.fixture
def health():
    server = worker.serve_health(0)
    yield f"http://127.0.0.1:{server.server_address[1]}"
    server.shutdown()
    server.server_close()


def get(url):
    try:
        with urllib.request.urlopen(url, timeout=5) as reply:
            return reply.status, json.loads(reply.read())
    except urllib.error.HTTPError as error:
        return error.code, json.loads(error.read())


def test_health_and_the_root_answer_200(health):
    assert get(health + "/health") == (200, {"status": "ok"})
    assert get(health + "/") == (200, {"status": "ok"})
    assert get(health + "/health?probe=1") == (200, {"status": "ok"})


def test_any_other_path_is_404(health):
    assert get(health + "/jobs")[0] == 404


def test_the_worker_opens_no_port_by_default():
    from app.settings import settings
    assert settings.worker_health_port == 0
