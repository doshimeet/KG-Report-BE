"""Claims: the evidence behind one number."""
from fastapi import APIRouter

from app import db
from app.api.widgets import own_widget
from app.auth import Caller
from app.errors import Problem
from app.schemas import Claim

router = APIRouter()


@router.get("/claims/{id}")
def read_claim(id: str, user: Caller, session: db.Db) -> Claim:
    """One claim: a value of a widget, or a value that a data query gave (POST /data/query).
    A figure that was calculated has calculation, with the IDs of the claims it was worked out from."""
    claim = session.get(db.Claim, id)
    if claim is not None and session.get(db.Report, claim.report_id).owner_id == user.id:
        return claim.data | {"verdict": claim.verdict}
    queried = session.get(db.QueryClaim, id)
    # A claim of another author answers like one that does not exist.
    if queried is None or queried.owner_id != user.id:
        raise Problem(404, "not-found", "Claim not found", "No claim has this ID.")
    return queried.data | {"verdict": None}


@router.get("/widgets/{id}/claims")
def read_widget_claims(id: str, user: Caller, session: db.Db) -> list[Claim]:
    """The claims of the numbers one widget shows, so the evidence panel needs no call for each number."""
    from app.verifier import marks
    widget, report = own_widget(session, user, id)
    named = dict.fromkeys(claim for claim, _ in marks([widget.content, widget.insight, widget.computations]))
    rows = {row.id: row for row in report.claim_rows}
    return [rows[claim].data | {"verdict": rows[claim].verdict} for claim in named if claim in rows]
