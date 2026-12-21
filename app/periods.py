"""The period of a value: a year, a quarter or a month, as Data360 writes it, and the period a request asks for.

A request always names its first and last year. It may also name the first and the last month (from_month, to_month).
"""
import calendar
import re

SHAPES = (("month", re.compile(r"(\d{4})-(\d\d)(?:-\d\d)?")), ("quarter", re.compile(r"(\d{4})-?Q([1-4])")),
          ("year", re.compile(r"(\d{4})()")))
# What is read when an indicator comes in more than one frequency: the yearly values for a request in years, and the
# finest ones for a request in months.
FOR_YEARS, FOR_MONTHS = ("year", "quarter", "month"), ("month", "quarter", "year")


def read(text: str) -> tuple[str | None, int, int, int]:
    """The kind of a period, its year, and its first and last month."""
    for kind, shape in SHAPES:
        if match := shape.fullmatch(str(text)):
            year, part = int(match[1]), int(match[2] or 0)
            first, last = {"month": (part, part), "quarter": (part * 3 - 2, part * 3), "year": (1, 12)}[kind]
            return kind, year, first, last
    return None, int(found[0]) if (found := re.findall(r"\d{4}", str(text))) else 0, 1, 12


def year(text: str) -> int:
    return read(text)[1]


def clean(text: str) -> str:
    """2023-12-01 is how some databases write a month. It is kept as 2023-12."""
    kind, year_, month, _ = read(text)
    return f"{year_}-{month:02d}" if kind == "month" else text


def spoken(text: str) -> str:
    """A period as a sentence names it: 2023, December 2023 or the fourth quarter as Q4 2023."""
    kind, year_, first, last = read(text)
    return f"{calendar.month_name[first]} {year_}" if kind == "month" else f"Q{last // 3} {year_}" if kind == "quarter" else str(text)


def months(period: dict) -> tuple[int, int] | None:
    """The first and the last month of a request, or None when it is in years."""
    first, last = period.get("from_month"), period.get("to_month")
    return (first or 1, last or 12) if first or last else None


def ends(period: dict) -> tuple[str, str]:
    """The two ends of a request in words: 2019 and 2023, or March 2022 and June 2023."""
    if not months(period):
        return str(period["from"]), str(period["to"])
    first, last = months(period)
    return f"{calendar.month_name[first]} {period['from']}", f"{calendar.month_name[last]} {period['to']}"


def span(period: dict) -> str:
    first, last = ends(period)
    return first if first == last else f"{first} to {last}"


def pick(rows: list[dict], first: int, last: int, asked: tuple[int, int] | None) -> list[dict]:
    """The rows of one frequency, inside the period. Data360 sends the yearly, quarterly and monthly values of an
    indicator together, and a chart of all of them would mix a year with its own months."""
    kinds = {kind for row in rows if (kind := read(row["TIME_PERIOD"])[0])}
    wanted = next((kind for kind in (FOR_MONTHS if asked else FOR_YEARS) if kind in kinds), None)
    if wanted is None:
        return rows
    kept = [row for row in rows if read(row["TIME_PERIOD"])[0] == wanted]
    if asked is None:
        return kept
    low, high = (first, asked[0]), (last, asked[1])
    # A quarter or a year that the months fall in only partly is kept: it is the value the source has for them.
    return [row for row in kept for _, at, start, end in [read(row["TIME_PERIOD"])] if (at, end) >= low and (at, start) <= high]
