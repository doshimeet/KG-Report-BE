"""Widget builders: the content of a key figure, a chart and a table, made by code from claims.

Each takes the metadata of the indicator and its claims, ordered by economy and then by period.
"""
from datetime import datetime
from itertools import groupby

from app import claims, periods, writer


def short(indicator: dict) -> str:
    """The name without what is in brackets. A growth rate keeps the word: "GDP (annual % growth)" is not GDP itself."""
    name, _, detail = indicator["name"].partition(" (")
    return f"{name} growth" if "growth" in detail and "growth" not in name.lower() else name


def period_label(indicator: dict) -> str:
    return "Year" if indicator.get("periodicity") == "Annual" else "Period"


def by_economy(made: list[dict]) -> list[list[dict]]:
    return [list(group) for _, group in groupby(made, key=lambda claim: claim["economy"]["code"])]


def kpi(indicator: dict, made: list[dict]) -> dict:
    """The latest value of each economy."""
    latest = [group[-1] for group in by_economy(made)]
    return {"items": [{"label": f"{short(indicator) if len(latest) == 1 else claim['economy']['name']}, {periods.spoken(claim['period'])}",
                       "value": claims.ref(claim), "unit": indicator["measurement_unit"], "period": claim["period"]}
                      for claim in latest]}


def chart(indicator: dict, made: list[dict]) -> dict:
    """One line per economy. y is a number for drawing only. What is shown and checked is display."""
    series = [{"name": group[0]["economy"]["name"], "economy": group[0]["economy"]["code"],
               "points": [{"x": claim["period"], "y": float(claim["value"]), **claims.ref(claim)} for claim in group]}
              for group in by_economy(made)]
    first, last = (end(claim["period"] for claim in made) for end in (min, max))
    names = ", ".join(line["name"] for line in series)
    moved = writer.trend(made) if len(series) == 1 else ""
    return {"chart_type": "line", "allowed_chart_types": ["line", "bar", "area", "pie", "scatter"], "x": {"title": period_label(indicator)},
            "y": {"title": indicator["name"], "unit": indicator["measurement_unit"]}, "series": series,
            "description": f"Line chart of {short(indicator)} in {names} from {periods.spoken(first)} to {periods.spoken(last)}.{moved}"}


def table(indicator: dict, made: list[dict]) -> dict:
    return {"columns": [{"key": "economy", "label": "Economy"}, {"key": "period", "label": period_label(indicator)},
                        {"key": "value", "label": short(indicator), "unit": indicator["measurement_unit"],
                         "numeric": True}],
            "rows": [{"economy": claim["economy"]["name"], "period": claim["period"], "value": claims.ref(claim)}
                     for claim in made]}


def map_(indicator: dict, made: list[dict]) -> dict:
    """The latest value of each economy, for a map. value and claim_id are the fields of the contract. claim, display and
    verified are what the verifier reads, as in every other widget."""
    latest = [group[-1] for group in by_economy(made)]
    newest = max(claim["period"] for claim in latest)
    return {"indicator": {"id": indicator["idno"], "database_id": indicator["database_id"], "name": indicator["name"]},
            "unit": indicator["measurement_unit"], "year": periods.year(newest),
            "values": [{"economy": claim["economy"]["code"], "name": claim["economy"]["name"], "value": float(claim["value"]),
                        "claim_id": claim["id"], **claims.ref(claim)} for claim in latest if claim["period"] == newest]}


def source_line(made: list[dict]) -> str:
    """Where the claims of a widget come from, and when the newest of them was fetched."""
    fetched = datetime.strptime(max(claim["retrieved_at"] for claim in made), "%Y-%m-%dT%H:%M:%SZ")
    databases = {claim["database"]["name"]: claim["database"]["id"] for claim in made}
    names = "; ".join(name + (", World Bank" if id.startswith("WB_") else "") for name, id in sorted(databases.items()))
    return f"Source: {names}. Retrieved {fetched:%B} {fetched.day}, {fetched.year}."


BUILDERS = {"kpi": kpi, "chart": chart, "table": table, "map": map_}
# How the text description of a chart names each style.
CHART_NAMES = {"line": "Line chart", "bar": "Bar chart", "area": "Area chart", "pie": "Pie chart", "scatter": "Scatter plot"}


def heading(widget: dict) -> str | None:
    """The title the exports print: only a widget of several elements has one, as on the canvas."""
    return widget["title"] if widget["type"] == "combined" else None


def holds_contents(report: dict) -> bool:
    """True for a report whose own pages show a table of contents. Any other gets one at the front of its files (owner request 2026-12-24)."""
    return any(widget.get("section") and widget["section"]["id"] == "contents" and widget["content"] is not None and widget["state"] != "hidden"
               for page in report["pages"] for widget in page["widgets"])


def names_itself(page: dict) -> bool:
    """True for a page of sections, which carry their own headings, so the title of the page is not printed."""
    return bool(page["widgets"]) and all(widget.get("section") for widget in page["widgets"])


def foot(widget: dict) -> str:
    """The line under a widget: its source. One element has no title, so its line also says what the data is."""
    named = widget["type"] not in ("combined", "narrative", "image")
    return ". ".join(filter(None, [widget["title"].rstrip(".") if named else "", widget["source_line"] or ""]))


def rows(widget: dict) -> list[list[dict]]:
    """The parts of a widget in rows: an element beside the one before it shares its row."""
    out: list[list[dict]] = []
    for part in parts(widget):
        if part.get("beside") and out:
            out[-1].append(part)
        else:
            out.append([part])
    return out


def parts(widget: dict) -> list[dict]:
    """A widget as the plain widgets it is made of, for the exports and the checks: itself, or one for each element.
    A key figure set to show one figure keeps its first."""
    made = [{**widget, **element} for element in widget["content"]["elements"]] if widget["type"] == "combined" else [widget]
    planned = (widget.get("plan") or {}).get("elements") or []
    if widget["type"] == "combined" and any(element.get("indicator") for element in planned):
        # The widget mixes indicators, so a figure labelled with its economy alone also says what it is a figure of.
        for at, (part, element) in enumerate(zip(made, planned)):
            name = short(element.get("indicator") or widget["plan"]["indicator"])
            if part["type"] == "kpi":
                made[at] = {**part, "content": part["content"] | {"items": [
                    item if item["label"].startswith(name) else {**item, "label": f"{name}, {item['label']}"} for item in part["content"]["items"]]}}
    return [{**part, "content": part["content"] | {"items": part["content"]["items"][:1]}}
            if part["content"].get("figures") == "one" else part for part in made]
