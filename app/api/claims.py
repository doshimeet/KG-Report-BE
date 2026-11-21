"""Claims: the evidence behind one number."""
from fastapi import APIRouter

from app import db
from app.auth import Caller
from app.errors import Problem
from app.schemas import Claim

router = APIRouter()


@router.get("/claims/{id}")
def read_claim(id: str, user: Caller, session: db.Db) -> Claim:
    claim = session.get(db.Claim, id)
    # A claim of another author's report answers like one that does not exist.
    if claim is None or session.get(db.Report, claim.report_id).owner_id != user.id:
        raise Problem(404, "not-found", "Claim not found", "No claim has this ID.")
    return claim.data | {"verdict": claim.verdict}
