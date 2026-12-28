"""The data endpoints: what Data360 holds about an indicator, how far its values reach, and the values themselves."""
from fastapi import APIRouter

from app import catalog, compute, data360, data_query, db, periods
from app.auth import Caller
from app.errors import Failure, Problem
from app.schemas import Computation
from app.schemas_data import (ComputeQuery, CoverageReply, DataEstimate, DataQuery, DataReply, Dimension, IndicatorDetail, PageTemplate, SourceChip)

router = APIRouter()
SITE = data_query.SITE


def unavailable(error: Failure) -> Problem:
    if error.code == "indicator-not-found":
        return Problem(404, "not-found", "Indicator not found", error.message)
    if error.code == "too-many-rows":
        return Problem(422, "too-many-rows", "The request returns too many values", error.message)
    if isinstance(error, compute.Refused):
        return Problem(422, "cannot-compute", "This cannot be calculated", error.message, reason=error.code)
    return Problem(503, "source-unavailable", "The data source gave no answer", error.message)


@router.get("/config/sources")
def source_chips(user: Caller) -> list[SourceChip]:
    """The sources a report can draw on, and whether each may leave the organisation."""
    return catalog.SOURCE_CHIPS


@router.get("/config/page-templates")
def page_templates(user: Caller) -> list[PageTemplate]:
    """The page templates of the guided form: the widgets each one starts with, and the layouts it allows."""
    return catalog.PAGE_TEMPLATES


@router.get("/indicators/{database_id}/{indicator_id}")
def indicator_details(database_id: str, indicator_id: str, user: Caller) -> IndicatorDetail:
    """What Data360 says about one indicator: unit, definition, methodology, source, licence and how to cite it."""
    try:
        reply = data360.metadata(database_id, indicator_id)
    except Failure as error:
        raise unavailable(error)
    about = reply["indicator_metadata"]
    sources = about.get("sources") or []
    licences = about.get("license") or []
    stamp = (about.get("version_statement") or {}).get("version_date")
    return {"database": {"id": about["database_id"], "name": about["database_name"]}, "id": about["idno"],
            "name": about["name"], "unit": about.get("measurement_unit"), "definition": about.get("definition_long"),
            "methodology": about.get("methodology"),
            "source_organisation": sources[0].get("organization") if sources else None,
            "citation": data_query.citation([about])[:-1] + f" {about['name']}.",
            "source_url": SITE + about["idno"], "license": ", ".join(one["name"] for one in licences) or None,
            "last_updated": stamp, "stale": bool(reply.get("stale"))}


@router.get("/indicators/{database_id}/{indicator_id}/dimensions")
def indicator_dimensions(database_id: str, indicator_id: str, user: Caller) -> list[Dimension]:
    """The dimensions an indicator is split by, and the values of each. A value goes into the filters of a data query."""
    try:
        return data360.disaggregation(database_id, indicator_id)
    except Failure as error:
        raise unavailable(error)


@router.get("/indicators/{database_id}/{indicator_id}/coverage")
def indicator_coverage(database_id: str, indicator_id: str, economies: str, user: Caller) -> CoverageReply:
    """The first and the last year with a value, for each economy named (codes, separated by commas)."""
    codes = [code.strip().upper() for code in economies.split(",") if code.strip()][:20]
    if not codes:
        raise Problem(422, "validation", "The request is not valid", "One field needs a change.",
                      errors=[{"field": "economies", "message": "Name at least one economy."}])
    try:
        about = data360.metadata(database_id, indicator_id)["indicator_metadata"]
        spans = about.get("time_periods") or []
        first, last = min(periods.year(span["start"]) for span in spans), max(periods.year(span["end"]) for span in spans)
        rows = data360.rows(database_id, indicator_id, codes, first, last)
    except Failure as error:
        if error.code == "no-data":
            return {"coverage": []}
        raise unavailable(error)
    except (ValueError, TypeError):
        raise Problem(503, "source-unavailable", "The data source gave no answer", "Data360 gave no years for this indicator.")
    seen: dict[str, list[int]] = {}
    for row in rows:
        seen.setdefault(row["REF_AREA"], []).append(periods.year(row["TIME_PERIOD"]))
    return {"coverage": [{"economy": code, "from": min(seen[code]), "to": max(seen[code])} for code in codes if code in seen]}


@router.post("/data/estimate")
def data_estimate_route(body: DataQuery, user: Caller) -> DataEstimate:
    """About how many values a data query reads and how long that takes, without reading them."""
    try:
        return data_query.estimate(body.model_dump(by_alias=True))
    except Failure as error:
        raise unavailable(error)


@router.post("/data/query")
def data_query_route(body: DataQuery, user: Caller) -> DataReply:
    """The values of one or more indicators for some economies and years. Every point carries a claim ID.

    A request with no values at all is answered with 200 and series: [].
    """
    try:
        return data_query.query(user.id, body.model_dump(by_alias=True))
    except Failure as error:
        raise unavailable(error)


@router.post("/data/compute")
def compute_route(body: ComputeQuery, user: Caller, session: db.Db) -> Computation:
    """Works out new figures from values of the source: add, subtract, average, minimum, maximum, growth, share or rank.

    Every result has a claim of its own, which names the claims it came from. A missing value is never counted as zero: what is left out is
    listed. What would have no meaning, such as adding two units, is answered with 422, and reason says why.
    """
    try:
        return compute.answer(session, user.id, body.model_dump(by_alias=True))
    except Failure as error:
        raise unavailable(error)
