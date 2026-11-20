"""The plan job: proposes the pages and widgets of a report from its intake."""
from app import data360, db
from app.errors import Failure


def widget(type: str, title: str, width: str, target: dict | None) -> db.Widget:
    return db.Widget(id=db.new_id("wid"), type=type, title=title, state="planned", width=width, row_version=1,
                     schema_version=1, plan=target)


def apply(report: db.Report) -> None:
    """Replaces the pages of the report with one page: a key figure, a chart and a table per indicator, and one text."""
    intake = report.intake
    if not intake["indicators"]:
        raise Failure("no-indicator", "The request names no indicator. Pick at least one.")
    first, last = intake["period"]["from"], intake["period"]["to"]
    widgets = []
    for chosen in intake["indicators"]:
        name = data360.indicator(chosen["database"], chosen["id"])["name"]
        short = name.split(" (")[0]
        target = {"indicator": {**chosen, "name": name}, "economies": intake["economies"], "period": intake["period"]}
        widgets.append(widget("kpi", f"{short} in {last}", "third", target))
        if len(widgets) == 1:
            widgets.append(widget("narrative", f"{short} since {first}", "full", None))
        widgets.append(widget("chart", f"{short}, {first} to {last}", "half", target))
        widgets.append(widget("table", f"{short} by year", "half", target))
    for position, planned in enumerate(widgets):
        planned.position = position
    report.pages = [db.Page(id=db.new_id("pg"), position=0, title="Overview", columns=2, widgets=widgets)]
