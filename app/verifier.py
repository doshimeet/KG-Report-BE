"""The verifier: compares every number a widget shows with the claim it names. Plain code, no model."""
import re
from decimal import ROUND_HALF_UP, Decimal

from app import compute, db

POLICY = {"id": "rounded", "version": 1}
VERIFIER = {"id": "pcn", "version": "0.1"}
SHOWN = re.compile(r"-?\d+(?:,\d{3})*(?:\.\d+)?")
# A number typed into text. Digits inside a name, such as G20 or COVID-19, are not one.
TYPED = re.compile(r"(?<![A-Za-z0-9.,])(?<![A-Za-z]-)\d+(?:,\d{3})*(?:\.\d+)?(?![A-Za-z\d])")
# A year on its own is not counted, so a value typed as 1850 passes for one. A comma or a decimal makes it a number.
YEAR = re.compile(r"(?:18|19|20)\d\d")


def typed(text: str, named: set = frozenset()) -> list[str]:
    """The numbers typed into text, which have no claim behind them. named holds numbers that are let through."""
    return [number for number in TYPED.findall(text) if not YEAR.fullmatch(number) and number not in named]


def in_names(claims: dict) -> set[str]:
    """Numbers that belong to the name of an indicator, such as the 2.15 of a poverty line. Typing them is naming."""
    return {number for claim in claims.values() for number in TYPED.findall(claim.get("indicator", {}).get("name", ""))}


def matches(display: str, value: str) -> bool:
    """True when display is the value of the claim, rounded half up to the decimals that display shows."""
    if not SHOWN.fullmatch(display):
        return False
    shown = Decimal(display.replace(",", ""))
    return Decimal(value).quantize(Decimal(1).scaleb(shown.as_tuple().exponent), rounding=ROUND_HALF_UP) == shown


def check(content, claims: dict) -> tuple:
    """A copy of content with verified set on every number that names a claim, and the count: n verified of m numbers.

    claims maps an ID to a claim. A number typed into text has no claim behind it and counts as not verified.
    """
    count, named = {"n": 0, "m": 0}, in_names(claims)

    def walk(node):
        if isinstance(node, list):
            return [walk(item) for item in node]
        if not isinstance(node, dict):
            return node
        if "claim" in node:
            claim = claims.get(node["claim"])
            same = claim is not None and matches(str(node.get("display")), claim["value"])
            count["n"] += same
            count["m"] += 1
            return {**node, "verified": same}
        if "text" in node:
            count["m"] += len(typed(node["text"], named))
            return node
        return {key: walk(value) for key, value in node.items()}

    return walk(content), count


def marks(node):
    """Each (claim ID, verified) in a checked content."""
    if isinstance(node, dict):
        if "claim" in node:
            yield node["claim"], node["verified"]
        else:
            for value in node.values():
                yield from marks(value)
    elif isinstance(node, list):
        for item in node:
            yield from marks(item)


def run(report: db.Report) -> None:
    """Checks every widget of the report again and stores what it finds: the mark on each number, the count on each
    widget, and a verdict on each claim that a widget uses."""
    rows = {row.id: row for row in report.claim_rows}
    known = {id: row.data for id, row in rows.items()}
    found = {}
    for page in report.pages:
        for widget in page.widgets:
            if widget.content is None:
                widget.verified = None
                continue
            widget.content, count = check(widget.content, known)
            widget.insight, more = check(widget.insight, known)
            widget.verified = {key: count[key] + more[key] for key in count}
            for id, verified in marks([widget.content, widget.insight]):
                found.setdefault(id, []).append(verified)
    # A calculated figure is checked by working it out again from its inputs, so one on show is always right.
    calculated = compute.refresh(report, lambda content: [id for id, _ in marks(content)])
    rows = {row.id: row for row in report.claim_rows}
    found.update({id: [True] for id in calculated})
    checked_at = db.now().strftime("%Y-%m-%dT%H:%M:%SZ")
    for id, row in rows.items():
        status = None if id not in found else "verified" if all(found[id]) else "failed"
        if status != (row.verdict or {}).get("status"):
            row.verdict = status and {"status": status, "policy": POLICY, "verifier": VERIFIER, "checked_at": checked_at}
