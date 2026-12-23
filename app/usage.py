"""Cost control: the ledger of calls to the AI model, the cap for each person, and the switch that stops AI work."""
from contextlib import contextmanager
from datetime import datetime, time

from sqlalchemy import func, select

from app import catalog, db, model
from app.errors import Problem

# The kinds of job that may call the model.
AI_WORK = ("generate", "sections", "assist", "suggest")


def spent(session, *where) -> dict:
    """The calls and the tokens of the ledger rows that match."""
    total = func.coalesce(func.sum(db.Usage.tokens_in + db.Usage.tokens_out), 0)
    calls, tokens = session.execute(select(func.count(db.Usage.id), total).where(*where)).one()
    return {"calls": calls, "tokens": int(tokens)}


def today(session, user_id: str) -> dict:
    """What one person used since midnight UTC."""
    return spent(session, db.Usage.user_id == user_id, db.Usage.created_at >= datetime.combine(db.now().date(), time()))


def switch(session) -> db.Switch | None:
    """The last change to the switch. None while it was never used."""
    return session.scalars(select(db.Switch).order_by(db.Switch.id.desc()).limit(1)).first()


def stopped(session) -> bool:
    last = switch(session)
    return bool(last and last.stopped)


def allow(session, user_id: str) -> None:
    """Refuses new AI work while the switch is on, and once the person has used up the day's allowance."""
    if stopped(session):
        raise Problem(503, "ai-work-stopped", "AI work is stopped",
                      "New AI work is stopped for now. Reading, editing by hand and export still work.")
    cap = catalog.LIMITS.tokens_per_person_per_day
    if today(session, user_id)["tokens"] >= cap:
        raise Problem(429, "usage-cap-reached", "The allowance for the day is used up",
                      f"The allowance is {cap:,} tokens a day for each person. It starts again at midnight UTC.")


def why_not(session, user_id: str) -> str | None:
    """Why the model cannot be used for this person now: not_set_up, not_private (it may not receive what people type,
    model.private()), stopped or allowance. None when it can."""
    if model.mode() == "off":
        return "not_set_up"
    if not model.private():
        return "not_private"
    if not model.on() or stopped(session):
        return "stopped"
    return "allowance" if today(session, user_id)["tokens"] >= catalog.LIMITS.tokens_per_person_per_day else None


def ready(session, user_id: str) -> bool:
    """True when the model can be used for this person now. For work that goes on without it when it cannot."""
    return why_not(session, user_id) is None


@contextmanager
def charged(user_id: str, work: str, report_id: str | None = None):
    """The calls to the model made outside a job, as in a chat reply. Each is written in the ledger under the name of the
    work, and none mixes with the calls of another request that runs at the same time."""
    calls: list[dict] = []
    token = model.apart.set(calls)
    try:
        yield
    finally:
        model.apart.reset(token)
        if calls:
            with db.open_session() as session:
                session.add_all(db.Usage(user_id=user_id, report_id=report_id or "", job_id=work, widget_id=None,
                                         created_at=db.now(), **call) for call in calls)
                session.commit()


def record(session, job: db.Job) -> None:
    """One ledger row for each call the job made to the model. Rows are added and never changed."""
    session.add_all(db.Usage(user_id=job.owner_id, report_id=job.report_id, job_id=job.id, widget_id=job.widget_id,
                             created_at=db.now(), **call) for call in model.used)
    model.used.clear()
