"""Usage: what the AI model was used for, and the switch that stops new AI work."""
from fastapi import APIRouter

from app import catalog, db, usage
from app.api.reports import own_report
from app.auth import Caller
from app.errors import Problem
from app.schemas import AiWork, Spent, SwitchChange, UsageToday

router = APIRouter()
OWNER = "product_owner"


def state(session) -> dict:
    last = usage.switch(session)
    return {"stopped": bool(last and last.stopped), "reason": last and last.reason,
            "changed_by": last and last.changed_by, "changed_at": last and last.changed_at}


@router.get("/usage/me")
def read_my_usage(user: Caller, session: db.Db) -> UsageToday:
    """What the caller used today, the cap, and whether AI work is stopped."""
    return {"day": db.now().date(), **usage.today(session, user.id), "cap": catalog.LIMITS.tokens_per_person_per_day,
            "ai_work_stopped": usage.stopped(session)}


@router.get("/reports/{id}/usage")
def read_report_usage(id: str, user: Caller, session: db.Db) -> Spent:
    """What the AI model was used for on one report, over its whole life."""
    return usage.spent(session, db.Usage.report_id == own_report(session, user, id).id)


@router.get("/admin/ai-work")
def read_switch(user: Caller, session: db.Db) -> AiWork:
    return state(session)


@router.put("/admin/ai-work")
def set_switch(body: SwitchChange, user: Caller, session: db.Db) -> AiWork:
    """Stops new AI work, or lets it start again. Every change is kept with who made it and why."""
    if OWNER not in user.roles:
        raise Problem(403, "not-allowed", "Not allowed", "Only the product owner changes this switch.")
    session.add(db.Switch(stopped=body.stopped, reason=body.reason, changed_by=user.id, changed_at=db.now()))
    session.commit()
    return state(session)
