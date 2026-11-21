"""The plan job: proposes the pages and widgets of a report from its intake."""
from app import data360, db
from app.errors import Failure


def widget(type: str, title: str, width: str, target: dict | None) -> db.Widget:
    return db.Widget(id=db.new_id("wid"), type=type, title=title, state="planned", width=width, row_version=1,
                     schema_version=1, plan=target)


def target(intake: dict, chosen: dict) -> dict:
    """What a data widget shows: one indicator of the request, for its economies and years."""
    name = data360.indicator(chosen["database"], chosen["id"])["name"]
    return {"indicator": {**chosen, "name": name}, "economies": intake["economies"], "period": intake["period"]}


def title(type: str, shown: dict) -> str:
    short, first, last = shown["indicator"]["name"].split(" (")[0], shown["period"]["from"], shown["period"]["to"]
    return {"kpi": f"{short} in {last}", "narrative": f"{short} since {first}", "chart": f"{short}, {first} to {last}",
            "table": f"{short} by year"}[type]


def apply(report: db.Report) -> None:
    """Replaces the pages of the report with one page: a key figure, a chart and a table per indicator, and one text."""
    intake = report.intake
    if not intake["indicators"]:
        raise Failure("no-indicator", "The request names no indicator. Pick at least one.")
    widgets = []
    for chosen in intake["indicators"]:
        shown = target(intake, chosen)
        widgets.append(widget("kpi", title("kpi", shown), "third", shown))
        if len(widgets) == 1:
            widgets.append(widget("narrative", title("narrative", shown), "full", None))
        widgets.append(widget("chart", title("chart", shown), "half", shown))
        widgets.append(widget("table", title("table", shown), "half", shown))
    for position, planned in enumerate(widgets):
        planned.position = position
    report.pages = [db.Page(id=db.new_id("pg"), position=0, title="Overview", columns=2, widgets=widgets)]
