"""Calls every route of a running API and prints what each one answered.

    python -m scripts.check_live [http://localhost:8000]

Start the stack first (python3 run.py). It makes a report, chats, documents and images of its own and deletes what it can.
It exits with 1 when a route answers an error that the tour does not expect.
"""
import re
import sys
import time

import httpx2

from scripts.api_tour import tour

# Routes that answer an error on purpose in the tour: they need the AI model, and none is set up.
NEEDS_MODEL = [("POST", re.compile(r"^/reports/[^/]+/suggestions$")), ("POST", re.compile(r"^/widgets/[^/]+/assist$"))]


def expected(method: str, path: str, status: int) -> bool:
    if status == 503 and any(method == m and pattern.match(path) for m, pattern in NEEDS_MODEL):
        return True
    # A shared token is one author, never the product owner. And a plan job on a quick worker may finish before it is cancelled.
    return (status == 404 and path.startswith("/proposals/")) or (method == "PUT" and path == "/admin/ai-work" and status == 403) or \
        (method == "POST" and path.endswith("/cancel") and status == 409)


def main(base: str) -> int:
    client = httpx2.Client(base_url=base.rstrip("/") + "/api/v1", timeout=120)
    results: list[tuple[str, str, int, float]] = []

    def call(method, path, **options):
        started = time.perf_counter()
        reply = client.request(method, path, **options)
        results.append((method, path, reply.status_code, time.perf_counter() - started))
        return reply

    def wait_job(job_id):
        for _ in range(180):
            if client.get(f"/jobs/{job_id}").json()["status"] in ("succeeded", "failed", "cancelled"):
                return
            time.sleep(1)
        raise SystemExit(f"job {job_id} did not finish in 3 minutes: is the worker running?")

    if client.get("/health").status_code != 200:
        raise SystemExit(f"No API answers at {base}.")
    tour(call, wait_job)
    bad = [r for r in results if r[2] >= 400 and not expected(r[0], r[1].split("?")[0], r[2])]
    for method, path, status, seconds in results:
        mark = "FAIL" if (method, path, status, seconds) in bad else "ok  "
        print(f"{mark} {status} {method:6} {path[:90]}  {seconds * 1000:.0f} ms")
    print(f"\n{len(results)} calls, {len(results) - len(bad)} answered as expected, {len(bad)} did not.")
    return 1 if bad else 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1] if len(sys.argv) > 1 else "http://localhost:8000"))
