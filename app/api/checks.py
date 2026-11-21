"""The governance checks of a version: run them again, and read one run."""
from fastapi import APIRouter

from app import checks, db
from app.api.reports import own_report
from app.auth import Caller
from app.errors import Problem
from app.schemas import CheckRun

router = APIRouter()


@router.post("/versions/{id}/grace", status_code=201)
def run_checks(id: str, user: Caller, session: db.Db) -> CheckRun:
    """Runs the checks on one version again. Earlier runs are kept."""
    version = session.get(db.Version, id)
    if version is None:
        raise Problem(404, "not-found", "Version not found", "No version has this ID.")
    own_report(session, user, version.report_id)
    made = checks.run(version)
    session.commit()
    return made


@router.get("/grace-runs/{id}")
def read_run(id: str, user: Caller, session: db.Db) -> CheckRun:
    made = session.get(db.CheckRun, id)
    if made is None:
        raise Problem(404, "not-found", "Run not found", "No run has this ID.")
    own_report(session, user, made.report_id)
    return made
