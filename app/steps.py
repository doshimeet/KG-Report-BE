"""The steps of a piece of work, written down as they happen: each call to Data360, and what is made of the answers.

A job and a chat reply start a recorder with watch(). The code that does the work calls step(), which does nothing when
nobody watches. What is shown to the author is therefore what really ran, and nothing is added for show.
"""
import logging
import time
from contextlib import contextmanager
from contextvars import ContextVar
from datetime import UTC, datetime

log = logging.getLogger(__name__)
# A piece of work that takes more steps than this keeps the first ones.
MOST = 200
FIELDS = ("tool", "subject", "by", "source", "count", "ms")


class Recorder:
    def __init__(self, save):
        # save(rows) stores the steps so far. It is called when a step starts and when it ends.
        self.rows, self.seen, self.save = [], set(), save

    def keep(self) -> None:
        try:
            self.save([dict(row) for row in self.rows])
        except Exception as error:
            # The work itself does not depend on its list of steps.
            log.warning("the steps were not stored: %s", error)


recorder: ContextVar[Recorder | None] = ContextVar("recorder", default=None)


@contextmanager
def watch(save):
    token = recorder.set(Recorder(save))
    try:
        yield
    finally:
        recorder.reset(token)


@contextmanager
def step(kind: str, once: str | None = None, **about):
    """One step. The dict it gives can be filled in while the step runs. once names it, so that a call whose answer is
    already held is not listed a second time."""
    now = recorder.get()
    if now is None or len(now.rows) >= MOST or (once is not None and once in now.seen):
        yield {}
        return
    if once is not None:
        now.seen.add(once)
    row = {"id": len(now.rows) + 1, "kind": kind, "status": "running", "at": datetime.now(UTC).strftime("%Y-%m-%dT%H:%M:%SZ"),
           **dict.fromkeys(FIELDS), **about}
    now.rows.append(row)
    now.keep()
    started = time.monotonic()
    try:
        yield row
        row["status"] = "done"
    except BaseException:
        row["status"] = "failed"
        raise
    finally:
        row["ms"] = round((time.monotonic() - started) * 1000)
        now.keep()
