"""The plan job: proposes the pages and widgets of a report from its intake."""
from app import catalog, db, sources
from app.errors import Failure


def widget(type: str, title: str, width: str, target: dict | None) -> db.Widget:
    return db.Widget(id=db.new_id("wid"), type=type, title=title, state="planned", width=width, row_version=1,
                     schema_version=1, plan=target)


def target(intake: dict, chosen: dict) -> dict:
    """What a data widget shows: one indicator of the request, for its economies and years."""
    name = sources.of(chosen).indicator(chosen["database"], chosen["id"])["name"]
    return {"indicator": {**chosen, "name": name}, "economies": intake["economies"], "period": intake["period"]}


def title(type: str, shown: dict) -> str:
    short, first, last = shown["indicator"]["name"].split(" (")[0], shown["period"]["from"], shown["period"]["to"]
    return {"kpi": f"{short} in {last}", "narrative": f"{short} since {first}", "chart": f"{short}, {first} to {last}",
            "table": f"{short} by year"}[type]


def apply(report: db.Report) -> None:
    """Replaces the pages of the report with the pages of its report type.

    A key figure, a chart or a table of the type is made once for each indicator of the request. A text is written
    from every claim of the report, so a page holds it once.
    """
    intake = report.intake
    kind = next((kind for kind in catalog.REPORT_TYPES if kind.id == intake["report_type"]), None)
    if kind is None:
        raise Failure("report-type-not-found", "The report type of this report is no longer in the configuration.")
    if not intake["indicators"] and any(page.widgets for page in kind.pages):
        raise Failure("no-indicator", "The request names no indicator. Pick at least one.")
    shown = [target(intake, chosen) for chosen in intake["indicators"]]
    pages = []
    for page in kind.pages:
        widgets = [widget(planned.type, title(planned.type, one), planned.width,
                          None if planned.type == "narrative" else one)
                   for number, one in enumerate(shown) for planned in page.widgets
                   if planned.type != "narrative" or number == 0]
        for position, planned in enumerate(widgets):
            planned.position = position
        pages.append(db.Page(id=db.new_id("pg"), position=len(pages), title=page.title, columns=page.columns,
                             widgets=widgets))
    report.pages = pages
