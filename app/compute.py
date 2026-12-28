"""Computation queries: figures worked out from figures of the source (owner request 2026-12-24).

There is a fixed list of operations, and never a formula somebody typed. Every result is a claim of its own, which names the claims it was
worked out from, so a calculated figure can be followed back to the source. The same inputs always give the same result and the same IDs.

What is never done: a missing value is not counted as zero, two units are not mixed, and a share is not taken of percentages.
"""
import hashlib
import json
import re
from decimal import Context, Decimal, InvalidOperation

from sqlalchemy import select
from sqlalchemy.exc import IntegrityError

from app import claims, data_query, db, ids, periods
from app.errors import Failure

ACROSS_SERIES, ACROSS_PERIODS = "series", "periods"
# What each operation can work across. The first is what it does when the request does not say.
OPERATIONS = {"add": (ACROSS_SERIES, ACROSS_PERIODS), "subtract": (ACROSS_SERIES, ACROSS_PERIODS), "average": (ACROSS_SERIES, ACROSS_PERIODS),
              "minimum": (ACROSS_SERIES, ACROSS_PERIODS), "maximum": (ACROSS_SERIES, ACROSS_PERIODS), "growth": (ACROSS_PERIODS,),
              "share": (ACROSS_SERIES,), "rank": (ACROSS_SERIES,)}
SOURCE = {"id": "calculated", "name": "Calculated from values of Data360", "version": "1"}
# Enough for any figure of the source, and short enough that a third does not end in digits that mean nothing.
ROUNDED = Context(prec=15)
# SQL Server takes about 2,100 values in one statement, and a request may name more claims than that.
BATCH = 1000
RATE = re.compile(r"%|\b(?:per|percent\w*|scale|index|ratio|rate|score)\b", re.I)
LOCAL = re.compile(r"\b(?:domestic|local) currency\b", re.I)
# Groups of economies in the World Bank's lists. A total of a group and its members counts them twice.
GROUPS = frozenset("""AFE AFW ARB CEB CSS EAP EAR EAS ECA ECS EMU EUU FCS HIC HPC IBD IBT IDA IDB IDX INX LAC LCN LDC LIC LMC LMY LTE MEA MIC MNA
                   NAC OED OSS PRE PSS PST SAS SSA SSF SST TEA TEC TLA TMN TSA TSS UMC WLD""".split())


class Refused(Failure):
    """The figures cannot be calculated this way. code says why, and message says it to the author."""


def percentage(claim: dict) -> bool:
    unit = claim["unit"]
    return unit["code"].startswith(("PT", "PC")) or "%" in unit["name"] or "percent" in unit["name"].lower() or "%" in claim["indicator"]["name"]


def rate(claim: dict) -> bool:
    """A figure that is already relative to something, such as a percentage, a value per person or an index. A total of them says little."""
    return percentage(claim) or bool(RATE.search(f"{claim['unit']['name']} {claim['indicator']['name']}"))


def amount(claim: dict) -> Decimal | None:
    try:
        value = Decimal(claim["value"]).scaleb(claim["multiplier"] or 0)
    except (InvalidOperation, TypeError):
        return None
    return value if value.is_finite() else None


def text(value: Decimal) -> str:
    plain = f"{ROUNDED.plus(value):f}"
    plain = plain.rstrip("0").rstrip(".") if "." in plain else plain
    return "0" if plain in ("-0", "") else plain


def order(period: str) -> tuple:
    _, year, first, last = periods.read(period)
    return year, last, first, period


def year_before(period: str) -> str:
    return str(periods.year(period) - 1) + period[4:]


def key_of(claim: dict) -> str:
    """The series a claim belongs to: its indicator, its economy, and the groups it is split by."""
    return "|".join([claim["indicator"]["id"], claim["economy"]["code"], *(str(value) for _, value in sorted(claim["disaggregations"].items()))])


def same_figure(claim: dict) -> tuple:
    """What a claim is about, whatever its value and its ID are."""
    return key_of(claim), claim["period"]


class Table:
    """The figures to calculate from, by series and by period."""

    def __init__(self, given: list[dict]):
        self.at: dict[tuple[str, str], dict] = {}
        for claim in given:
            if amount(claim) is not None:
                # Two rows of one series and one period: the first is used, as a data query does.
                self.at.setdefault(same_figure(claim), claim)
        if not self.at:
            raise Refused("no-values", "There are no values to calculate from.")
        self.series = list(dict.fromkeys(key for key, _ in self.at))
        self.periods = sorted({period for _, period in self.at}, key=order)
        self.first = {key: next(claim for (other, _), claim in self.at.items() if other == key) for key in self.series}
        self.names = self.named()

    def named(self) -> dict[str, str]:
        """An economy names its series, and more is said only where two series would have one name."""
        parts = {key: [one["economy"]["name"], one["indicator"]["name"], ", ".join(map(str, one["disaggregations"].values()))]
                 for key, one in self.first.items()}
        several = [at == 0 or len({part[at] for part in parts.values()}) > 1 for at in range(3)]
        return {key: ", ".join(one for one, says in zip(part, several) if says and one) for key, part in parts.items()}

    def row(self, period: str) -> dict[str, dict]:
        return {key: self.at[key, period] for key in self.series if (key, period) in self.at}

    def column(self, key: str) -> dict[str, dict]:
        return {period: self.at[key, period] for period in self.periods if (key, period) in self.at}

    def operand(self, said: str, across: str, field: str) -> str:
        """The series or the period a request names: a series by its key, its economy or one of its claims."""
        if across == ACROSS_PERIODS:
            found = [period for period in self.periods if period == said]
        else:
            found = [key for key, one in self.first.items() if said in (key, one["economy"]["code"])] or \
                list(dict.fromkeys(key for (key, _), claim in self.at.items() if claim["id"] == said))
        if len(found) != 1:
            what = "period" if across == ACROSS_PERIODS else "economy"
            raise Refused("unknown-operand", f"{field} names no {what} of these values." if not found else
                          f"{field} fits several series. Name one of its claims instead.")
        return found[0]


def agree(table: Table, operation: str, across: str) -> list[dict]:
    """Refuses what would give a figure without a meaning. What only needs care comes back as notes."""
    some = list(table.first.values())
    units = {(one["unit"]["code"], one["unit"]["name"]) for one in some}
    if len(units) > 1:
        raise Refused("mixed-units", f"These values have different units: {', '.join(sorted(name for _, name in units))}. Choose values of one unit.")
    economies = {one["economy"]["code"] for one in some}
    local = some[0]["unit"]["code"].startswith("XDC") or LOCAL.search(some[0]["unit"]["name"])
    if across == ACROSS_SERIES and local and len(economies) > 1:
        raise Refused("local-currencies", "These values are in the currency of each economy, so they cannot be compared or added. "
                                          "Choose an indicator in US dollars or in PPP dollars.")
    if across == ACROSS_SERIES and len(table.series) < 2:
        raise Refused("one-series", "This needs the values of two economies or more.")
    if across == ACROSS_PERIODS and len(table.periods) < 2:
        raise Refused("one-period", "This needs the values of two years or more.")
    rates = any(rate(one) for one in some)
    if operation == "share" and rates:
        raise Refused("share-of-rates", "These values are percentages or rates, so they have no total to take a share of. "
                                        "Choose an indicator in amounts, such as GDP in US dollars.")
    notes = []
    if operation == "add" and rates:
        notes.append({"code": "rates-added", "text": "These values are percentages or rates. Their total seldom has a meaning; an average may suit better."})
    if operation in ("add", "share") and across == ACROSS_SERIES and economies & GROUPS and len(economies) > 1:
        notes.append({"code": "includes-group", "text": "The total includes a group of economies, so its members may be counted twice."})
    return notes


def method(operation: str, across: str, over: str | None, points: bool, highest: bool) -> str:
    """How a figure was worked out, in words. It goes with every result."""
    each = "the economies" if across == ACROSS_SERIES else "the periods"
    before = "a year before" if over == "year" else "in the first period"
    return {"add": f"Sum of the values of {each}.", "average": f"Mean of the values of {each}: their sum divided by how many there are.",
            "subtract": "The first value less the second.", "minimum": f"The lowest value of {each}.", "maximum": f"The highest value of {each}.",
            "growth": f"The value less the value {before}, in percentage points." if points else
                      f"The value less the value {before}, divided by the value {before}, times 100.",
            "share": "The value divided by the sum of the values of all the economies in the same period, times 100.",
            "rank": f"The place of the value among those of the economies in the same period, from the {'highest' if highest else 'lowest'}. "
                    "Equal values share a place."}[operation]


def whole(operation: str, values: list[Decimal]) -> Decimal:
    return {"add": sum, "average": lambda all: sum(all) / len(all), "minimum": min, "maximum": max}[operation](values)


def work_out(table: Table, operation: str, across: str, over: str | None, highest: bool, first: str | None, second: str | None):
    """(series, period, value, the claims used) for each result, and what was left out with the reason. series is None for a result of all."""
    results, missing = [], []
    interval = f"{table.periods[0]}/{table.periods[-1]}"

    def left_out(period, keys, reason):
        missing.append({"period": period, "series": [table.names[key] for key in keys], "reason": reason})

    if operation == "subtract":
        for other in table.periods if across == ACROSS_SERIES else table.series:
            pair = [(key, other) if across == ACROSS_SERIES else (other, key) for key in (first, second)]
            if gaps := [at for at in pair if at not in table.at]:
                for key, period in gaps:
                    left_out(period, [key], "no-value")
                continue
            used = [table.at[at] for at in pair]
            value = amount(used[0]) - amount(used[1])
            results.append((None, other, value, used) if across == ACROSS_SERIES else (other, f"{second}/{first}", value, used))
    elif operation == "growth":
        points = percentage(next(iter(table.first.values())))
        for key in table.series:
            column = table.column(key)
            pairs = [(year_before(period), period) for period in table.periods] if over == "year" else \
                [(table.periods[0], table.periods[-1])]
            for before, period in pairs:
                if over == "year" and order(before) < order(table.periods[0]):
                    # The first year has none before it, which is no gap.
                    continue
                if before not in column or period not in column:
                    left_out(period, [key], "no-value")
                    continue
                used = [column[before], column[period]]
                old, new = map(amount, used)
                if not points and old <= 0:
                    left_out(period, [key], "base-not-positive")
                    continue
                value = new - old if points else (new - old) / old * 100
                results.append((key, period if over == "year" else interval, value, used))
    elif across == ACROSS_PERIODS:
        for key in table.series:
            column = table.column(key)
            if gaps := [period for period in table.periods if period not in column]:
                missing.extend({"period": period, "series": [table.names[key]], "reason": "covers-less"} for period in gaps)
            results.append((key, interval, whole(operation, [amount(claim) for claim in column.values()]), list(column.values())))
    else:
        for period in table.periods:
            row = table.row(period)
            gaps = [key for key in table.series if key not in row]
            values, used = {key: amount(claim) for key, claim in row.items()}, list(row.values())
            if gaps:
                # A year without every economy would look like a drop in the total. A place among those there is still true.
                left_out(period, gaps, "covers-less" if operation == "rank" and len(row) > 1 else "no-value")
                if operation != "rank" or len(row) < 2:
                    continue
            if operation == "rank":
                results.extend((key, period, Decimal(1 + sum(other > value if highest else other < value for other in values.values())), used)
                               for key, value in values.items())
            elif operation == "share":
                total = sum(values.values())
                if min(values.values()) < 0 or total <= 0:
                    left_out(period, [key for key, value in values.items() if value <= 0], "base-not-positive")
                    continue
                results.extend((key, period, value / total * 100, used) for key, value in values.items())
            else:
                results.append((None, period, whole(operation, list(values.values())), used))
    return results, missing


def joined(names: list[str]) -> str:
    names = list(dict.fromkeys(names))
    return ", ".join(names[:5]) + (f" and {len(names) - 5} more" if len(names) > 5 else "")


def compute(scope: str, body: dict, given: list[dict]) -> tuple[dict, list[dict]]:
    """The answer to one computation, and a claim for each result. given are the claims to calculate from. scope is whose the result is:
    a claim ID is a key of the database, so two reports with the same figures need IDs of their own."""
    operation = body["operation"]
    if any(claim.get("calculation") for claim in given):
        raise Refused("already-calculated", "A calculated figure cannot be calculated from again. Choose values of the source.")
    table = Table(given)
    across = body.get("across") or OPERATIONS[operation][0]
    if across not in OPERATIONS[operation]:
        raise Refused("across", f"{operation} works across {OPERATIONS[operation][0]} only.")
    notes = agree(table, operation, across)
    over = (body.get("over") or "year") if operation == "growth" else None
    highest = body.get("order") != "lowest"
    first = second = None
    if operation == "subtract":
        first, second = (table.operand(body.get(field) or "", across, field) for field in ("first", "second"))
        if first == second:
            raise Refused("same-operands", "first and second are the same. Choose two that differ.")
    points = operation == "growth" and percentage(next(iter(table.first.values())))
    results, missing = work_out(table, operation, across, over, highest, first, second)
    used_all = list(table.at.values())
    about = next(iter(table.first.values()))
    unit = {"growth": {"code": "PP", "name": "Percentage points"} if points else {"code": "PC", "name": "Percentage change"},
            "share": {"code": "PT", "name": "Percentage of the total"},
            "rank": {"code": "RANK", "name": f"Place, 1 is the {'highest' if highest else 'lowest'}"}}.get(operation, about["unit"])
    how = method(operation, across, over, points, highest)
    asked = {"operation": operation, "across": across, "over": over, "order": ("highest" if highest else "lowest") if operation == "rank" else None,
             "first": first, "second": second}
    id = ids.worked_out("cmp", scope, json.dumps(asked, sort_keys=True), *(claim["id"] for claim in used_all))
    made, series = [], {}
    for key, period, value, used in results:
        claim_id = ids.worked_out("clm", id, key, period)
        value, same = text(value), lambda field, part: list(dict.fromkeys(one[field][part] for one in used))
        own = [table.first[key]] if key else used
        made.append({
            "id": claim_id, "origin": "calculated", "type": "calculated", "value": value, "unit": unit, "multiplier": 0, "observation_status": None,
            "indicator": {"id": ",".join(same("indicator", "id")), "name": joined(same("indicator", "name"))},
            "database": {"id": ",".join(same("database", "id")), "name": joined(same("database", "name"))},
            "economy": {"code": ",".join(dict.fromkeys(one["economy"]["code"] for one in own)), "name": joined([one["economy"]["name"] for one in own])},
            "period": period, "disaggregations": table.first[key]["disaggregations"] if key else {},
            "source": SOURCE | {"source_row_id": "|".join([id, key or "all", period]), "mcp_claim_id": None},
            "retrieved_at": max(one["retrieved_at"] for one in used),
            "fingerprint": "sha256:" + hashlib.sha256(json.dumps([asked, key, period, value, [one["fingerprint"] for one in used]]).encode()).hexdigest(),
            "evidence_url": used[0]["evidence_url"], "api_url": None, "methodology": how,
            "license": ", ".join(dict.fromkeys(one["license"] for one in used if one["license"])) or None,
            "calculation": {"computation_id": id, "operation": operation, "inputs": [one["id"] for one in used]},
        })
        if key not in series:
            one = table.first[key] if key else None
            series[key] = {"id": ids.worked_out("ser", id, key), "name": table.names[key] if key else None,
                           "economy": one and one["economy"], "points": []}
        series[key]["points"].append({"year": periods.year(period.split("/")[-1]), "period": period, "value": float(value),
                                      "claim": claim_id, "display": claims.display(value), "verified": True})
    operands = lambda said: said and {"id": said, "name": said if across == ACROSS_PERIODS else table.names[said]}
    answer = {"id": id, "type": "computation", **asked, "first": operands(first), "second": operands(second), "chart": body.get("chart"), "unit": unit, "method": how,
              "of": [{"id": key, "name": table.names[key]} for key in table.series], "periods": table.periods,
              "series": list(series.values()), "missing": missing, "notes": notes, "inputs": [claim["id"] for claim in used_all],
              "citation": data_query.citation([{"database_id": one["database"]["id"], "database_name": one["database"]["name"]}
                                               for one in table.first.values()])}
    return answer, made


def batches(ids: list[str]):
    return (ids[at:at + BATCH] for at in range(0, len(ids), BATCH))


def chosen(session, owner: str, body: dict) -> list[dict]:
    """The claims a request names, or those its data query gives. A claim of another author is one that does not exist."""
    if body.get("query"):
        reply = data_query.query(owner, body["query"])
        wanted = [point["claim_id"] for one in reply["series"] for point in one["points"]]
    else:
        wanted = list(dict.fromkeys(body["claim_ids"]))
    rows = {}
    for some in batches(wanted):
        rows |= {row.id: row.data for row in session.scalars(select(db.QueryClaim).where(db.QueryClaim.id.in_(some), db.QueryClaim.owner_id == owner))}
        rows |= {row.id: row.data for row in session.scalars(select(db.Claim).join(db.Report, db.Report.id == db.Claim.report_id)
                                                             .where(db.Claim.id.in_(some), db.Report.owner_id == owner))}
    if unknown := [id for id in wanted if id not in rows]:
        raise Refused("unknown-claims", f"{len(unknown)} of the claims do not exist, such as {unknown[0]}.")
    return [rows[id] for id in wanted]


def keep(session, owner: str, query_id: str, made: list[dict]) -> None:
    """Stores the claims that are not stored yet. The same request gives the same IDs, so another one that runs at the same moment
    may store them first: then what is there is read again."""
    for last in (False, False, True):
        have = {id for some in batches([claim["id"] for claim in made])
                for id in session.scalars(select(db.QueryClaim.id).where(db.QueryClaim.id.in_(some)))}
        session.add_all(db.QueryClaim(id=claim["id"], owner_id=owner, query_id=query_id, data=claim, created_at=db.now())
                        for claim in made if claim["id"] not in have)
        try:
            session.commit()
            return
        except IntegrityError:
            session.rollback()
            if last:
                raise


def answer(session, owner: str, body: dict) -> dict:
    """One computation, which belongs to no report. Its claims are kept as those of a data query are."""
    result, made = compute(owner, body, chosen(session, owner, body))
    keep(session, owner, result["id"], made)
    return result


def again(report_id: str, stored: dict, given: list[dict]) -> tuple[dict, list[dict]]:
    """A computation of a widget worked out again from the claims the element shows now."""
    said = {**stored, **{field: stored[field] and stored[field]["id"] for field in ("first", "second")}}
    return compute(report_id, said, given)


def refresh(report: db.Report, shown) -> dict[str, dict]:
    """Works out every computation of the report again, after anything in it changed. One whose element or whose figures are gone is taken
    out: the widget then shows its own chart or table. shown gives the claim IDs in a content. Returns the calculated claims on show."""
    rows, on_show = {row.id: row for row in report.claim_rows}, {}
    for widget in (widget for page in report.pages for widget in page.widgets if widget.computed):
        elements, kept = ids.elements(widget), {}
        for element_id, stored in widget.computed.items():
            now = {same_figure(rows[id].data): rows[id].data for id in dict.fromkeys(shown(elements.get(element_id))) if id in rows}
            before = [rows[id].data for id in stored["inputs"] if id in rows]
            if not before or len(before) < len(stored["inputs"]) or any(same_figure(claim) not in now for claim in before):
                continue
            try:
                kept[element_id], made = again(report.id, stored, [now[same_figure(claim)] for claim in before])
            except Refused:
                continue
            for claim in made:
                if claim["id"] not in rows:
                    rows[claim["id"]] = db.Claim(id=claim["id"], report_id=report.id, data=claim)
                    report.claim_rows.append(rows[claim["id"]])
                elif rows[claim["id"]].data != claim:
                    rows[claim["id"]].data = claim
                on_show[claim["id"]] = claim
        if kept != widget.computed:
            widget.computed = kept or None
    return on_show
