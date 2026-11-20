"""Jobs: the progress of slow work."""
from fastapi import APIRouter

from app import db
from app.auth import Caller
from app.errors import Problem
from app.schemas import Job

router = APIRouter()


@router.get("/jobs/{id}")
def read_job(id: str, user: Caller, session: db.Db) -> Job:
    job = session.get(db.Job, id)
    if job is None or job.owner_id != user.id:
        raise Problem(404, "not-found", "Job not found", "No job has this ID.")
    return job
