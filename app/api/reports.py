"""Reports: create one from an intake, list the caller's own, read one."""
import secrets

from fastapi import APIRouter
from sqlalchemy import select

from app import catalog, db
from app.auth import Caller
from app.errors import Problem, invalid
from app.schemas import CreateReport, Intake, Report, ReportSummary

router = APIRouter()


def not_in_the_catalog(intake: Intake) -> list[dict]:
    errors = []
    if not any(t.id == intake.report_type and t.enabled for t in catalog.REPORT_TYPES):
        errors.append({"field": "intake.report_type", "message": "This report type is not available."})
    if not any((p.id, p.version) == (intake.persona.id, intake.persona.version) for p in catalog.PERSONAS):
        errors.append({"field": "intake.persona", "message": "This preset or version does not exist."})
    return errors


def own_report(session, user, id: str) -> db.Report:
    row = session.get(db.Report, id)
    # Another author's report answers like one that does not exist.
    if row is None or row.owner_id != user.id:
        raise Problem(404, "not-found", "Report not found", "No report has this ID.")
    return row


@router.get("/reports")
def list_reports(user: Caller, session: db.Db) -> list[ReportSummary]:
    newest_first = select(db.Report).where(db.Report.owner_id == user.id).order_by(db.Report.updated_at.desc())
    return session.scalars(newest_first).all()


@router.post("/reports", status_code=201)
def create_report(body: CreateReport, user: Caller, session: db.Db) -> Report:
    if errors := not_in_the_catalog(body.intake):
        raise invalid(errors)
    now = db.now()
    row = db.Report(id=f"rep_{secrets.token_hex(6)}", owner_id=user.id, owner_name=user.name,
                    title=body.title or body.intake.request[:80], status="intake", row_version=1,
                    created_at=now, updated_at=now, intake=body.intake.model_dump(by_alias=True))
    session.add(row)
    session.commit()
    return row


@router.get("/reports/{id}")
def read_report(id: str, user: Caller, session: db.Db) -> Report:
    return own_report(session, user, id)
