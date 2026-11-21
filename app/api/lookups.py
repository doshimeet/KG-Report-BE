"""Lookups: the data sources, and an economy or an indicator found by what the author types."""
from typing import Annotated

from fastapi import APIRouter, Query

from app import catalog, sources
from app.auth import Caller
from app.errors import Failure, Problem, invalid
from app.schemas import EconomyMatch, IndicatorMatch, Named

router = APIRouter()
Typed = Annotated[str, Query(min_length=2, max_length=100)]
# The source to search. Left out, the first one of the file.
Source = Annotated[str | None, Query(max_length=40)]


def ask(source: str | None, find: str, *arguments) -> list[dict]:
    try:
        module = sources.get(source)
    except Failure as error:
        raise invalid([{"field": "source", "message": error.message}])
    try:
        return getattr(module, find)(*arguments)
    except Failure as error:
        raise Problem(502, "source-unavailable", "The data source gave no answer", error.message)


@router.get("/sources")
def list_sources(user: Caller) -> list[Named]:
    return [{"id": source.id, "name": source.name} for source in catalog.SOURCES if source.enabled]


@router.get("/lookup/economies")
def find_economies(q: Typed, user: Caller, source: Source = None) -> list[EconomyMatch]:
    return ask(source, "economies", q.strip().lower())


@router.get("/lookup/indicators")
def find_indicators(q: Typed, user: Caller, economy: Annotated[str | None, Query(max_length=20)] = None,
                    source: Source = None) -> list[IndicatorMatch]:
    return ask(source, "indicators", q.strip().lower(), economy)
