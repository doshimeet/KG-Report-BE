"""The plan job: proposes the pages and widgets of a report from its intake."""
from app import builders, catalog, db, ids, periods, sources, steps
from app.errors import Failure


def widget(type: str, title: str, width: str, target: dict | None) -> db.Widget:
    row = db.Widget(id=db.new_id("wid"), type=type, title=title, state="planned", width=width, row_version=1,
                    schema_version=1, plan=target)
    if type == "image":
        # A picture is chosen by the author. Nothing is fetched or written for it, so it is ready at once.
        row.state, row.content, row.verified = "draft", {"image_id": None, "alt": "", "fit": "contain"}, {"n": 0, "m": 0}
    return row


def built(elements: list[dict], title_: str | None, width: str, shown: dict | None, layout: dict | None = None) -> db.Widget:
    """A widget the author built from elements. One element makes a plain widget of its type, several a combined one."""
    type = elements[0]["type"] if len(elements) == 1 else "combined"
    bare = type in ("narrative", "image")
    elements = [{"id": ids.element(), **element} for element in elements]
    if len(elements) == 1 and "indicator" in elements[0]:
        # One element makes a plain widget, which has one indicator: its own.
        shown = {**shown, "indicator": elements[0]["indicator"]}
        elements = [without_indicator(elements[0])]
    # The plan keeps the elements, so the generate job knows what to make and in which style.
    row = widget(type, title_ or ("Image" if type == "image" else title(type, shown, elements)), width,
                 None if bare else {**shown, "elements": elements})
    row.layout = layout
    return row


def without_indicator(element: dict) -> dict:
    return {key: value for key, value in element.items() if key != "indicator"}


def named(intake: dict, elements: list[dict], shown: dict | None) -> list[dict]:
    """The elements with the name of each indicator that is their own. One that is the widget's is left to the widget."""
    made = []
    for element in elements:
        own = element.get("indicator")
        same = own is None or element["type"] == "image" or shown and all(own[key] == shown["indicator"][key] for key in ("source", "database", "id"))
        made.append(without_indicator(element) if same else {**element, "indicator": target(intake, own)["indicator"]})
    return made


def target(intake: dict, chosen: dict) -> dict:
    """What a data widget shows: one indicator of the request, for its economies and years."""
    name = sources.of(chosen).indicator(chosen["database"], chosen["id"])["name"]
    return {"indicator": {**chosen, "name": name}, "economies": intake["economies"], "period": intake["period"]}


def title(type: str, shown: dict, elements: list[dict] = ()) -> str:
    """What a widget shows, in a few words. One that mixes indicators names each of them once."""
    names = dict.fromkeys(builders.short(one) for one in
                          (shown["indicator"], *(element["indicator"] for element in elements if "indicator" in element)))
    short, first, last = ", ".join(names)[:180], *periods.ends(shown["period"])
    return {"kpi": f"{short} in {last}", "narrative": f"{short} since {first}", "chart": f"{short}, {first} to {last}",
            "table": f"{short} by {'month' if periods.months(shown['period']) else 'year'}", "map": f"{short}, {last}", "combined": f"{short}, {first} to {last}"}[type]


def apply(report: db.Report) -> None:
    """Replaces the pages of the report with the pages of its report type.

    A key figure, a chart or a table of the type is made once for each indicator of the request. A text is written
    from every claim of the report, so a page holds it once.
    """
    intake = report.intake
    if intake.get("pages"):
        return from_templates(report)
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


def shows(target: dict) -> tuple:
    """What a data widget shows, as a key: two widgets of one type with the same key show the same figure."""
    return (target["indicator"]["database"], target["indicator"]["id"], tuple(target["economies"]),
            *periods.ends(target["period"]))


LAYOUT_COLUMNS = {"one-column": 1, "two-columns": 2, "three-columns": 3}


def from_templates(report: db.Report) -> None:
    """The pages the author picked in the guided form, each with the widgets of its template or the ones they built.

    Nothing is shown twice (owner request 2026-12-14): a data slot takes the next indicator of the request
    that no widget of its type shows yet, and a slot with none left is not made. A text is written from every
    claim of the report, so the report holds one. Pictures are chosen by the author and always stay. The author
    can still add the same figure again on the canvas.
    """
    intake = report.intake
    templates = {template.id: template for template in catalog.PAGE_TEMPLATES}
    def needs_data(choice):
        if "widgets" in choice:
            return any(element["type"] != "image" for made in choice["widgets"] for element in made["elements"])
        return any(planned.type not in ("narrative", "image") for planned in templates[choice["template"]].widgets)

    if not intake["indicators"] and any(needs_data(choice) for choice in intake["pages"]):
        raise Failure("no-indicator", "The request names no indicator. Pick at least one.")
    shown = [target(intake, chosen) for chosen in intake["indicators"]]
    pages, used, made, turn = [], 0, set(), 0
    for choice in intake["pages"]:
        if "widgets" in choice:
            # Built by the author, so all of it is made, also what another widget shows already.
            widgets = []
            for position, wanted in enumerate(choice["widgets"]):
                elements = [{key: value for key, value in element.items() if value is not None} for element in wanted["elements"]]
                one = None
                if any(element["type"] != "image" for element in elements):
                    one = target(intake, wanted["indicator"]) if wanted["indicator"] else shown[turn % len(shown)]
                    turn += 1
                layout = wanted["layout"] and {key: value for key, value in wanted["layout"].items() if value is not None}
                elements = named(intake, elements, one)
                widgets.append(built(elements, wanted["title"], wanted["width"], one, layout))
                widgets[-1].position = position
            pages.append(db.Page(id=db.new_id("pg"), position=len(pages), title=choice["title"] or f"Page {len(pages) + 1}",
                                 columns=LAYOUT_COLUMNS[choice["layout"]], widgets=widgets))
            continue
        template = templates[choice["template"]]
        widgets = []
        for planned in template.widgets:
            one = None
            if planned.type == "narrative":
                if "narrative" in made:
                    continue
                made.add("narrative")
            elif planned.type != "image":
                # The next indicator in turn that this type does not show yet.
                fresh = [shown[(used + step) % len(shown)] for step in range(len(shown))]
                one = next((each for each in fresh if (planned.type, shows(each)) not in made), None)
                if one is None:
                    continue
                made.add((planned.type, shows(one)))
                used += 1
            widgets.append(widget(planned.type, title(planned.type, one) if one else
                                  "Text" if planned.type == "narrative" else "Image", planned.width, one))
        for position, row in enumerate(widgets):
            row.position = position
        pages.append(db.Page(id=db.new_id("pg"), position=len(pages), title=template.label,
                             columns=LAYOUT_COLUMNS.get(choice["layout"], 1), widgets=widgets))
    report.pages = pages
