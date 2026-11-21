"""Lookups: find an economy or an indicator by what the author types."""
from typing import Annotated

from fastapi import APIRouter, Query

from app import data360
from app.auth import Caller
from app.errors import Failure, Problem
from app.schemas import EconomyMatch, IndicatorMatch

router = APIRouter()
Typed = Annotated[str, Query(min_length=2, max_length=100)]


def ask(find, *arguments) -> list[dict]:
    try:
        return find(*arguments)
    except Failure as error:
        raise Problem(502, "source-unavailable", "The data source gave no answer", error.message)


@router.get("/lookup/economies")
def find_economies(q: Typed, user: Caller) -> list[EconomyMatch]:
    return ask(data360.economies, q.strip().lower())


@router.get("/lookup/indicators")
def find_indicators(q: Typed, user: Caller, economy: Annotated[str | None, Query(max_length=20)] = None) -> list[IndicatorMatch]:
    return ask(data360.indicators, q.strip().lower(), economy)
