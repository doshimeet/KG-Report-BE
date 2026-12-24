"""The data query: the numbers behind every chart, table and stat card, with a claim for each point.

One call to Data360 for each indicator, with all economies and years at once. Nothing is made up: a value is a row of
Data360's reply, and an economy or a year without a row is listed as missing.
"""
import json
import logging
import time
from datetime import datetime
from decimal import Decimal

from app import data360, db, periods
from app.errors import Failure

log = logging.getLogger(__name__)
SITE = "https://data360.worldbank.org/en/indicator/"
# Answers of the last queries, kept for this many seconds for the same author and the same request.
KEEP = 600
answers: dict[str, tuple[float, dict]] = {}


def citation(about: list[dict]) -> str:
    """The databases of the indicators, in the form of a reference."""
    year = datetime.now().year
    names = dict.fromkeys(one["database_name"].split(" (")[0] for one in about)
    return "; ".join(f"{'World Bank, ' if about[0]['database_id'].startswith('WB_') else ''}{name} ({year})." for name in names)


def number(claim: dict) -> float:
    return float(Decimal(claim["value"]).scaleb(claim["multiplier"] or 0))


def years_of(first: int, last: int) -> list[int]:
    return list(range(first, last + 1))


# How many values of a year an indicator has at most.
A_YEAR = {"Quarterly": 4, "Monthly": 12, "Weekly": 53, "Daily": 366}


def estimate(body: dict) -> dict:
    """About how many values a query reads, before it is made: the years the indicator covers in every economy. The real number is
    often lower. background is True for an indicator that is too large to wait for, and too_large when a report cannot hold it."""
    rows = []
    for one in body["indicators"]:
        about = data360.metadata(one["database_id"], one["indicator_id"])["indicator_metadata"]
        spans = [(periods.year(span["start"]), periods.year(span["end"])) for span in about.get("time_periods") or []
                 if span.get("start") and span.get("end")]
        first = max(body["period"]["from"], min((span[0] for span in spans), default=0))
        last = min(body["period"]["to"], max((span[1] for span in spans), default=9999))
        values = max(0, last - first + 1) * A_YEAR.get(about.get("periodicity"), 1) * len(set(body["economies"]))
        rows.append(one | {"values": values, "seconds": round((values / data360.PAGE + 1) * (data360.PAUSE + 0.3)),
                           "background": False, "too_large": values > data360.PAGE * (data360.MOST_PAGES_JOB - 1)})
    # The calls are made one after another, so what matters is all of them together. The smallest come first.
    waiting, most = 0, data360.PAGE * (data360.MOST_PAGES - 1)
    for row in sorted(rows, key=lambda row: row["values"]):
        waiting += row["values"]
        row["background"] = row["values"] > most or waiting > most * 1.5
    return {"indicators": rows, "most_values": data360.PAGE * (data360.MOST_PAGES_JOB - 1)}


def fetch(owner: str, body: dict) -> tuple[list[dict], list[tuple[dict, list[dict]]], bool]:
    """Every indicator of the query: its metadata and its claims. Raises Failure when Data360 cannot answer."""
    found, stale = [], False
    for one in body["indicators"]:
        reply = data360.metadata(one["database_id"], one["indicator_id"])
        about, stale = reply["indicator_metadata"], stale or bool(reply.get("stale"))
        try:
            made = data360.claims(about, body["economies"], body["period"]["from"], body["period"]["to"], body.get("filters"),
                                  periods.months(body["period"]))
        except Failure as error:
            # No values is an answer, and not an error. Any other failure is.
            if error.code != "no-data":
                raise
            made = []
        found.append((about, made))
    return [about for about, _ in found], found, stale


def query(owner: str, body: dict) -> dict:
    """The answer to one data query. body is a DataQuery as a dict (the period as from and to)."""
    key = owner + json.dumps(body, sort_keys=True)
    if key in answers and time.monotonic() - answers[key][0] < KEEP:
        return answers[key][1]
    query_id = db.new_id("qry")
    first, last = body["period"]["from"], body["period"]["to"]
    about, found, stale = fetch(owner, body)
    series, stored, seen, retrieved = [], [], {}, []
    for meta, made in found:
        by_economy: dict[str, list[dict]] = {}
        for claim in made:
            by_economy.setdefault(claim["economy"]["code"], []).append(claim)
        for code in body["economies"]:
            claims = by_economy.get(code)
            if not claims:
                continue
            # Two rows of one year would draw two points on one place: the first one is used.
            once = {claim["period"]: claim for claim in reversed(claims)}
            claims = sorted(once.values(), key=lambda claim: claim["period"])
            if body.get("latest_only"):
                claims = claims[-1:]
            stored += claims
            retrieved += [claim["retrieved_at"] for claim in claims]
            seen.setdefault(code, set()).update(periods.year(claim["period"]) for claim in claims)
            series.append({"indicator": {"database_id": meta["database_id"], "id": meta["idno"], "name": meta["name"]},
                           "economy": claims[0]["economy"], "unit": meta.get("measurement_unit"),
                           "points": [{"year": periods.year(claim["period"]), "period": claim["period"], "value": number(claim), "claim_id": claim["id"]}
                                      for claim in claims]})
    coverage = [{"economy": code, "from": min(years), "to": max(years)} for code, years in seen.items()]
    # Only a yearly indicator can say which year is missing. A series that exists but has holes lists them.
    yearly = all(meta.get("periodicity") == "Annual" for meta in about)
    missing = [] if body.get("latest_only") or not yearly or not series else [
        {"economy": code, "years": gaps} for code in body["economies"] if code in seen
        if (gaps := [year for year in years_of(first, last) if year not in seen[code]])]
    answer = {"series": series, "coverage": coverage, "missing": missing, "citation": citation(about) if about else "",
              "source_url": SITE + about[0]["idno"] if about else "",
              "retrieved_at": max(retrieved) if retrieved else datetime.now().strftime("%Y-%m-%dT%H:%M:%SZ"),
              "query_id": query_id, "stale": stale}
    with db.open_session() as session:
        session.add_all(db.QueryClaim(id=claim["id"], owner_id=owner, query_id=query_id, data=claim, created_at=db.now())
                        for claim in stored)
        session.commit()
    answers[key] = (time.monotonic(), answer)
    return answer
