"""The IDs of the parts of a widget, and the reading of rows written before type was called type.

Reports, pages, widgets and claims have an ID in the database. An element gets one when it is made, kept in the plan and in the
content of its widget, so it stays with the element when elements move or are filled again (owner request 2026-12-24). An element made
before that gets one worked out from the widget and its place: the same on every read, and stored with the next change of the elements.
A series has no row of its own. Its ID is worked out from its element and its economy, so new data does not change it.
"""
import hashlib

from app import db


def worked_out(prefix: str, *parts) -> str:
    return f"{prefix}_{hashlib.sha256(':'.join(map(str, parts)).encode()).hexdigest()[:12]}"


def element() -> str:
    return db.new_id("elm")


def with_series(content: dict | None, element_id: str) -> dict | None:
    """The content of an element with an ID on each series of a chart."""
    if not isinstance(content, dict) or not isinstance(content.get("series"), list):
        return content
    seen, series = {}, []
    for one in content["series"]:
        about = one.get("economy") or one.get("name")
        seen[about] = seen.get(about, 0) + 1
        # Two series of one economy, such as women and men, are told apart by their order.
        again = [seen[about]] if seen[about] > 1 else []
        series.append({**one, "id": worked_out("ser", element_id, about, *again)})
    return {**content, "series": series}


def identified(widget: dict) -> dict:
    """A widget, as a dict with id, plan and content, with an ID on each of its elements and series. The dict sent is not changed."""
    plan, content = widget.get("plan"), widget.get("content")
    planned = (plan.get("elements") if isinstance(plan, dict) else None) or []
    parts = content.get("elements") if isinstance(content, dict) else None
    parts = parts if isinstance(parts, list) else None
    of = [next((one["id"] for one in (*(parts or [])[at:at + 1], *planned[at:at + 1]) if one.get("id")), None) or worked_out("elm", widget["id"], at)
          for at in range(max(len(planned), len(parts or []), 1))]
    out = dict(widget)
    if planned:
        out["plan"] = {**plan, "elements": [{**one, "id": id} for one, id in zip(planned, of)]}
    if parts is not None:
        out["content"] = {**content, "elements": [{**one, "id": id, "content": with_series(one.get("content"), id)} for one, id in zip(parts, of)]}
    else:
        out["content"] = with_series(content, of[0])
    return out


def elements(widget: db.Widget) -> dict[str, dict | None]:
    """The content of each element a widget has now, by the ID of the element. A plain widget is one element."""
    now = identified({"id": widget.id, "plan": widget.plan, "content": widget.content})
    if widget.type == "combined":
        return {part["id"]: part.get("content") for part in (now["content"] or {}).get("elements") or []}
    own = next(iter((now["plan"] or {}).get("elements") or []), {}).get("id") or worked_out("elm", widget.id, 0)
    return {own: widget.content}


def copied(widget: dict) -> dict:
    """The widget as a copy that is a widget of its own: its elements get new IDs."""
    widget = identified(widget)
    plan, content = widget["plan"], widget["content"]
    planned, parts = (plan or {}).get("elements") or [], (content or {}).get("elements") or []
    new = [element() for _ in range(max(len(planned), len(parts)))]
    if planned:
        widget["plan"] = {**plan, "elements": [{**one, "id": id} for one, id in zip(planned, new)]}
    if parts:
        widget["content"] = {**content, "elements": [{**one, "id": id} for one, id in zip(parts, new)]}
    return widget


def typed(row):
    """A step or a claim as it is written now. Until 2026-12-24 its type was called kind."""
    if isinstance(row, dict) and "kind" in row:
        return {("type" if key == "kind" else key): value for key, value in row.items() if key != "kind" or "type" not in row}
    return row


def upgraded(report: dict) -> dict:
    """The report of a version, as it is written now. The stored version stays as it was."""
    return {**report, "pages": [{**page, "widgets": [identified(widget) for widget in page["widgets"]]} for page in report.get("pages") or []]}
