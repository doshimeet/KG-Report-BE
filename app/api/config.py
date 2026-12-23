"""Who is signed in, and the lists that fill the intake form."""
from fastapi import APIRouter

from app import catalog
from app.auth import Caller
from app.schemas import Persona, ReportSection, ReportType, User

router = APIRouter()


@router.get("/me")
def me(user: Caller) -> User:
    return user


@router.get("/config/report-types")
def report_types() -> list[ReportType]:
    return catalog.REPORT_TYPES


@router.get("/config/report-sections")
def report_sections() -> list[ReportSection]:
    """The sections a report can have around its widgets, in their usual order. The author can add others of their own."""
    return catalog.REPORT_SECTIONS


@router.get("/config/personas")
def personas() -> list[Persona]:
    return catalog.PERSONAS
