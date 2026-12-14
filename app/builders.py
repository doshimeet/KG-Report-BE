"""Widget builders: the content of a key figure, a chart and a table, made by code from claims.

Each takes the metadata of the indicator and its claims, ordered by economy and then by period.
"""
from datetime import datetime
from itertools import groupby

from app import claims, writer


def short(indicator: dict) -> str:
    return indicator["name"].split(" (")[0]


def period_label(indicator: dict) -> str:
    return "Year" if indicator.get("periodicity") == "Annual" else "Period"


def by_economy(made: list[dict]) -> list[list[dict]]:
    return [list(group) for _, group in groupby(made, key=lambda claim: claim["economy"]["code"])]


def kpi(indicator: dict, made: list[dict]) -> dict:
    """The latest value of each economy."""
    latest = [group[-1] for group in by_economy(made)]
    return {"items": [{"label": f"{short(indicator) if len(latest) == 1 else claim['economy']['name']}, {claim['period']}",
                       "value": claims.ref(claim), "unit": indicator["measurement_unit"], "period": claim["period"]}
                      for claim in latest]}


def chart(indicator: dict, made: list[dict]) -> dict:
    """One line per economy. y is a number for drawing only. What is shown and checked is display."""
    series = [{"name": group[0]["economy"]["name"], "economy": group[0]["economy"]["code"],
               "points": [{"x": claim["period"], "y": float(claim["value"]), **claims.ref(claim)} for claim in group]}
              for group in by_economy(made)]
    periods = sorted(claim["period"] for claim in made)
    names = ", ".join(line["name"] for line in series)
    moved = writer.trend(made) if len(series) == 1 else ""
    return {"chart_type": "line", "allowed_chart_types": ["line", "bar", "area", "pie", "scatter"], "x": {"title": period_label(indicator)},
            "y": {"title": indicator["name"], "unit": indicator["measurement_unit"]}, "series": series,
            "description": f"Line chart of {short(indicator)} in {names} from {periods[0]} to {periods[-1]}.{moved}"}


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
    year = max(int(claim["period"]) for claim in latest)
    return {"indicator": {"id": indicator["idno"], "database_id": indicator["database_id"], "name": indicator["name"]},
            "unit": indicator["measurement_unit"], "year": year,
            "values": [{"economy": claim["economy"]["code"], "name": claim["economy"]["name"], "value": float(claim["value"]),
                        "claim_id": claim["id"], **claims.ref(claim)} for claim in latest if int(claim["period"]) == year]}


def source_line(made: list[dict]) -> str:
    """Where the claims of a widget come from, and when the newest of them was fetched."""
    fetched = datetime.strptime(max(claim["retrieved_at"] for claim in made), "%Y-%m-%dT%H:%M:%SZ")
    databases = {claim["database"]["name"]: claim["database"]["id"] for claim in made}
    names = "; ".join(name + (", World Bank" if id.startswith("WB_") else "") for name, id in sorted(databases.items()))
    return f"Source: {names}. Retrieved {fetched:%B} {fetched.day}, {fetched.year}."


BUILDERS = {"kpi": kpi, "chart": chart, "table": table, "map": map_}
