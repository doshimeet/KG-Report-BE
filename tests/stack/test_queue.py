"""Needs the laptop stack: docker compose up -d. Skipped when Floci AZ does not answer."""
import urllib.request

import pytest

from app import queue, worker
from app.settings import settings

FLOCI_QUEUE = ("Endpoint=sb://localhost:5673;SharedAccessKeyName=RootManageSharedAccessKey;"
               "SharedAccessKey=devkey;UseDevelopmentEmulator=true;")
# The development account that storage emulators share. Its key is public.
FLOCI_FILES = ("DefaultEndpointsProtocol=http;AccountName=devstoreaccount1;AccountKey=Eby8vdM02xNOcqFlqUwJPLlmEtlCDXJ1OUzFT50u"
               "SRZ6IFsuFq2UVErCz4I6tq/K1SZFPTOtr/KBHBeksoGMGw==;BlobEndpoint=http://localhost:4577/devstoreaccount1;")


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


def test_a_worker_started_for_one_queue_leaves_the_jobs_of_the_others(client, intake_request):
    report = client.post("/reports", json=intake_request).json()
    job_id = client.post(f"/reports/{report['id']}/outline").json()["job_id"]
    worker.main(idle=3, names=["export-jobs"])
    assert client.get(f"/jobs/{job_id}").json()["status"] == "queued"
    worker.main(idle=3, names=["plan-jobs"])
    assert client.get(f"/jobs/{job_id}").json()["status"] == "succeeded"


def test_a_job_started_while_the_queue_was_away_is_sent_by_the_worker(client, intake_request, monkeypatch):
    def refuse(kind, job_id):
        raise ConnectionError("the queue does not answer")
    report = client.post("/reports", json=intake_request).json()
    with monkeypatch.context() as away:
        away.setattr(queue, "send", refuse)
        job_id = client.post(f"/reports/{report['id']}/outline").json()["job_id"]
    monkeypatch.setattr(worker, "SWEEP_EVERY", 0)
    worker.main(idle=3)
    assert client.get(f"/jobs/{job_id}").json()["status"] == "succeeded"


def test_a_generate_job_goes_through_its_own_queue(client, intake_request):
    report = client.post("/reports", json=intake_request).json()
    client.post(f"/reports/{report['id']}/outline")
    worker.main(idle=3)
    job_id = client.post(f"/reports/{report['id']}/generate").json()["job_id"]
    worker.main(idle=3)
    assert client.get(f"/jobs/{job_id}").json()["status"] == "succeeded"
    assert client.get(f"/reports/{report['id']}").json()["status"] == "draft"


def test_work_on_one_widget_goes_through_the_queue(client, intake_request, answers):
    report = client.post("/reports", json=intake_request).json()
    client.post(f"/reports/{report['id']}/outline")
    worker.main(idle=3)
    client.post(f"/reports/{report['id']}/generate")
    worker.main(idle=3)
    text = next(w for w in client.get(f"/reports/{report['id']}").json()["pages"][0]["widgets"] if w["type"] == "narrative")
    again = client.post(f"/widgets/{text['id']}/regenerate").json()["job_id"]
    worker.main(idle=3)
    assert client.get(f"/jobs/{again}").json()["status"] == "succeeded"
    answers({"text": "Shorter: [C5]."})
    asked = client.post(f"/widgets/{text['id']}/assist", json={"instruction": "Make it shorter."}).json()["job_id"]
    worker.main(idle=3)
    assert client.get(f"/jobs/{asked}").json()["status"] == "succeeded"
    assert client.get(f"/widgets/{text['id']}/draft").json()["proposal"]["status"] == "pending"


def test_an_export_goes_through_its_queue_and_the_file_store(client, intake_request, monkeypatch):
    monkeypatch.setattr(settings, "files_connection", FLOCI_FILES)
    report = client.post("/reports", json=intake_request).json()
    client.post(f"/reports/{report['id']}/outline")
    worker.main(idle=3)
    client.post(f"/reports/{report['id']}/generate")
    worker.main(idle=3)
    version = client.get(f"/reports/{report['id']}").json()["current_version"]["id"]
    made = client.post(f"/versions/{version}/exports").json()
    worker.main(idle=3)
    assert client.get(f"/jobs/{made['job_id']}").json()["status"] == "succeeded"
    file = client.get(f"/exports/{made['export_id']}/download")
    assert file.status_code == 200 and file.content.startswith(b"%PDF-")
