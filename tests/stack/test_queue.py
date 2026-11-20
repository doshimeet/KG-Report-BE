"""Needs the laptop stack: docker compose up -d. Skipped when Floci AZ does not answer."""
import urllib.request

import pytest

from app import worker
from app.settings import settings

FLOCI_QUEUE = ("Endpoint=sb://localhost:5673;SharedAccessKeyName=RootManageSharedAccessKey;"
               "SharedAccessKey=devkey;UseDevelopmentEmulator=true;")


@pytest.fixture(autouse=True)
def floci(monkeypatch):
    try:
        urllib.request.urlopen("http://localhost:4577/_floci/health", timeout=2)
    except OSError:
        pytest.skip("the laptop stack is not running")
    monkeypatch.setattr(settings, "queue_connection", FLOCI_QUEUE)


def test_a_job_goes_through_the_queue_to_the_worker(client, intake_request):
    report = client.post("/reports", json=intake_request).json()
    job_id = client.post(f"/reports/{report['id']}/outline").json()["job_id"]
    assert client.get(f"/jobs/{job_id}").json()["status"] == "queued"
    worker.main(idle=3)
    assert client.get(f"/jobs/{job_id}").json()["status"] == "succeeded"
    assert client.get(f"/reports/{report['id']}").json()["status"] == "outline"
