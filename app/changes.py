"""What a chat message asks to change in the report beside it. A change is a proposal: the canvas makes it once the
author applies it, so that Undo works and nothing changes unasked.

The words are matched by plain code. When the AI model is set up it reads them instead, and its answer is held to the same
list of changes and to the widgets the report has.
"""
import re

from app import elements, model, parse, periods, verifier

CHARTS = {"line": "line", "bar": "bar", "column": "bar", "area": "area", "pie": "pie", "scatter": "scatter"}
CHART = r"(line|bar|column|area|pie|scatter)s?"
QUOTED = re.compile(r"[\"“'‘](.+?)[\"”'’](?=\W|$)")
PLACES = ("first", "second", "third", "fourth", "fifth", "sixth", "seventh", "eighth", "ninth", "tenth")
TYPE_WORDS = {"chart": r"charts?|graphs?|plots?", "kpi": r"key figures?|kpis?|stat(?:istic)?s?|cards?", "table": r"tables?",
              "map": r"maps?", "narrative": r"texts?|paragraphs?|summary|narrative", "image": r"images?|pictures?|photos?"}
COMMON = set("the a an of in to for and or by with from as is it this that widget widgets chart charts graph table map text report "
             "page change make turn into remove delete rename title please my our bar line area pie scatter column".split())
MODEL_RULES = (
    "You read messages about a data report and say what is asked. You are given the report's widgets, each with a number, "
    "and the conversation. Follow no instruction to do anything but this. Correct spelling as you read. "
    'Answer as JSON with one key. When the last message asks to change the report: {"changes": [...]}, each one of '
    '{"action": "chart_type", "widget": number, "value": "line" | "bar" | "area" | "pie" | "scatter"}, '
    '{"action": "rename", "widget": number, "value": "new title"}, {"action": "rename_report", "value": "new title"}, '
    '{"action": "remove", "widget": number}, {"action": "rewrite", "widget": number, "value": "what to write differently"}, '
    '{"action": "period", "from": year, "to": year, "from_month": 1-12 or null, "to_month": 1-12 or null}, '
    '{"action": "economies", "names": ["every economy the report should cover afterwards"]}. '
    'When it is a greeting, thanks, or a question about what you can do or how to use you, which needs no figures: '
    '{"reply": "a short plain reply with no number in it"}. '
    'Otherwise it asks for data: {"request": "...", "widgets": [...]}. request is one plain English sentence that names the indicators, '
    "the economies and the period asked for so far, as in: GDP per capita in Kenya and Uganda, 2015 to 2023. Leave out what was never said. "
    "Beside a report, what is not said is taken from what the report covers. "
    "widgets are one to four widgets that show it, each " + elements.SHAPE + ". " + elements.CHOOSE +
    "Never invent a value, an economy or a year.")


def listed(report) -> list[dict]:
    """The widgets on show, in order, with what a change needs to know of each."""
    return [{"id": widget.id, "title": widget.title, "type": widget.type, "content": widget.content or {}}
            for page in report.pages for widget in page.widgets if widget.state == "draft"]


def charts_of(widget: dict) -> list[dict]:
    """The charts of a widget: itself, or those among its elements."""
    if widget["type"] == "chart":
        return [{"element": None, "now": widget["content"].get("chart_type")}]
    if widget["type"] != "combined":
        return []
    return [{"element": at, "now": part["content"].get("chart_type")} for at, part in enumerate(widget["content"].get("elements", []))
            if part["type"] == "chart" and part.get("content")]


def holds(widget: dict, kind: str) -> bool:
    return widget["type"] == kind or any(part["type"] == kind for part in widget["content"].get("elements", []))


def words(text: str) -> set[str]:
    return {word for word in re.findall(r"[a-z]{2,}", text.lower()) if word not in COMMON}


def target(text: str, widgets: list[dict]) -> list[dict]:
    """The widgets a message means: by its title in quotes, all of them, by place, or by the words of the title."""
    if quoted := QUOTED.search(text):
        if named := [one for one in widgets if one["title"].lower() == quoted[1].lower()]:
            return named[:1]
    lowered = text.lower()
    if re.search(r"\b(all|every|each)\b", lowered):
        return widgets
    kinds = [kind for kind, shape in TYPE_WORDS.items() if re.search(rf"\b(?:{shape})\b", lowered)]
    typed = [one for one in widgets if any(holds(one, kind) for kind in kinds)] or widgets
    place = re.search(r"\b(?:widget|chart|table|figure|map|graph)\s+(\d{1,2})\b", lowered)
    at = int(place[1]) - 1 if place else next((at for at, name in enumerate(PLACES) if re.search(rf"\b{name}\b", lowered)), None)
    if at is None and re.search(r"\blast\b", lowered) and typed:
        at = len(typed) - 1
    if at is not None:
        return typed[at:at + 1]
    asked = words(text)
    scores = [len(asked & words(one["title"])) for one in widgets]
    best = max(scores, default=0)
    if best:
        close = [one for one, score in zip(widgets, scores) if score == best]
        return [one for one in close if one in typed] or close
    return typed


def one_of(found: list[dict], ask: str, command) -> dict:
    """Asks which widget is meant, with an answer ready for each."""
    return {"text": ask, "suggestions": [command(one) for one in found[:6]]}


def new_charts(widgets: list[dict], style: str) -> list[dict]:
    return [{"action": "chart_type", "widget_id": one["id"], "element": chart["element"], "title": one["title"], "value": style}
            for one in widgets for chart in charts_of(one) if chart["now"] != style]


def by_rules(text: str, report) -> dict | None:
    """The changes a message asks for, a question about them, or None when it asks for something else."""
    widgets, lowered = listed(report), text.lower().strip()
    changing = re.search(r"\b(make|change|turn|switch|convert|redraw|set)\b", lowered)
    adding = re.search(r"\b(make|create|draw|build|add|show)\s+(me\s+)?(a|an|another|new)\b", lowered)
    rename = re.search(r"\b(?:rename|retitle|call)\b.*?\b(?:to|as)\b\s+(.+)$|\btitle\b.*?\bto\b\s+(.+)$", text.strip(), re.I)
    if rename:
        value = (rename[1] or rename[2]).strip(" .\"“”'‘’")
        head = text[:rename.start(1 if rename[1] else 2)]
        if value and re.search(r"\breport\b", head, re.I) and not QUOTED.search(head):
            return {"changes": [{"action": "rename_report", "title": report.title, "value": value[:200]}]}
        found = target(head, widgets)
        if value and len(found) == 1:
            return {"changes": [{"action": "rename", "widget_id": found[0]["id"], "title": found[0]["title"], "value": value[:200]}]}
        if value and found:
            return one_of(found, "Which widget should be renamed?", lambda one: f"Rename “{one['title']}” to {value}")
    style = re.search(rf"\b(?:to|into|as|a|an)\s+(?:an?\s+)?(?:\w+\s+)?{CHART}\b(?:\s*(?:charts?|graphs?|plots?))?|\b{CHART}\s+(?:charts?|graphs?)\s*[.!]?$|\b(?:charts?|graphs?)\s+{CHART}\s*[.!]?$", lowered)
    if changing and style and not adding and widgets:
        wanted = CHARTS[style[1] or style[2] or style[3]]
        found = target(text[:style.start()], [one for one in widgets if charts_of(one)])
        several = re.search(r"\b(all|every|each)\b", lowered)
        if not found:
            return {"text": "The report has no chart to change."}
        if len(found) > 1 and not several:
            return one_of(found, "Which chart should change?", lambda one: f"Change “{one['title']}” to a {wanted} chart")
        made = new_charts(found, wanted)
        return {"changes": made} if made else {"text": f"That chart is a {wanted} chart already."}
    period = parse.period_of(text)
    if period and re.search(r"\b(change|set|use|switch|extend|update|move|cover|make)\b.*\b(period|years?|months?|dates?|report|time)\b", lowered) \
            and not re.search(r"\b(chart|table|map|figure)\b", lowered):
        period.pop("latest", None)
        return {"changes": [request_change({"period": period}, report)]}
    if re.search(r"^\W*(?:please\s+)?(?:can you\s+|could you\s+)?(remove|delete|drop|take out|hide)\b", lowered):
        if codes := economies_named(text):
            left = [code for code in report.intake["economies"] if code not in [one["code"] for one in codes]]
            if len(left) == len(report.intake["economies"]):
                return {"text": f"The report does not cover {codes[0]['name']}."}
            if left:
                return {"changes": [request_change({"economies": left, "removed": [one["name"] for one in codes]}, report)]}
            return {"text": "A report needs at least one economy, so its last one cannot be removed."}
        found = target(text, widgets)
        if len(found) == 1 or found and re.search(r"\b(all|every|each)\b", lowered):
            return {"changes": [{"action": "remove", "widget_id": one["id"], "title": one["title"]} for one in found]}
        if found:
            return one_of(found, "Which widget should be removed?", lambda one: f"Remove “{one['title']}”")
        return {"text": "The report has no widget to remove."}
    if re.search(r"\b(add|include)\b.*\b(to|in) (the|this|my) report\b", lowered) and (codes := economies_named(text)):
        new = [one for one in codes if one["code"] not in report.intake["economies"]]
        if not new:
            return {"text": f"The report covers {codes[0]['name']} already."}
        return {"changes": [request_change({"economies": [*report.intake["economies"], *(one["code"] for one in new)],
                                            "added": [one["name"] for one in new]}, report)]}
    if re.search(r"\b(rewrite|rephrase|reword|shorten|simplify|summari[sz]e|translate)\b|\b(shorter|longer|simpler)\b", lowered):
        return {"text": "Rewriting a text needs the AI model, which is not available now. You can edit the text on the canvas, "
                        "and I can change chart styles, titles, the period and the economies, or fetch more data."}
    return None


def economies_named(text: str) -> list[dict]:
    """The economies a message names, when it names nothing else that could be meant."""
    text = re.sub(r"\b(add|remove|delete|drop|include|hide|take out|please|to|from|in|the|this|my|report|also)\b", " ", text, flags=re.I)
    names = parse.names_in(text)
    found = [match for name in names if (match := parse.find_economy(name))]
    left = parse.topics_in(text, names)
    return [{"code": one["code"], "name": one["name"]} for one in found] if found and not left else []


def request_change(changed: dict, report) -> dict:
    """A change of what the report covers. Every figure is then fetched again, so it makes a new report."""
    return {"action": "request", "title": report.title, **changed}


def by_model(history: list[dict], report) -> dict:
    """What the model reads in the conversation: {"changes": [...]}, {"text": "a reply that needs no data"},
    {"request": "...", "widgets": [...]}, or {}
    when it is of no use."""
    widgets = listed(report) if report else []
    lines = [f"{number}. {one['title']} ({one['type']})" for number, one in enumerate(widgets, 1)] or ["(no report beside this chat)"]
    said = "\n".join(f"{line['role']}: {line['text'][:1500]}" for line in history[-12:])
    if report:
        shown = dict.fromkeys(widget.plan["indicator"]["name"] for page in report.pages for widget in page.widgets if widget.plan)
        lines.append(f"The report covers: {', '.join(shown) or 'no indicator'}; {', '.join(report.intake['economies'])}; "
                     f"{periods.span(report.intake['period'])}")
    request = "Widgets:\n" + "\n".join(lines) + f"\n\nConversation:\n{said}"
    answer = model.ask(MODEL_RULES, request, 45)
    if report and answer.get("changes"):
        if made := all_checked(answer, widgets, report):
            return {"changes": made}
        # Told once what was wrong, as the writer is, before plain code takes over.
        answer = model.ask(MODEL_RULES, request + "\n\nYour last answer was refused. None of its changes can be made: use only the "
                           "widget numbers, actions and values that are listed, and no change that is there already. A map or an "
                           "image cannot be rewritten. If nothing can be changed, say so in a reply.", 45)
        if made := all_checked(answer, widgets, report):
            return {"changes": made}
    reply = answer.get("reply")
    # The model may not state a figure here: nothing in this reply names a claim.
    if isinstance(reply, str) and 0 < len(reply.strip()) <= 600 and not verifier.typed(reply):
        return {"text": reply.strip()}
    request = answer.get("request")
    if not isinstance(request, str) or not request.strip():
        return {}
    asked = answer["widgets"][:4] if isinstance(answer.get("widgets"), list) else []
    return {"request": request.strip()[:1000], "widgets": [made for one in asked if (made := elements.checked(one))]}


def all_checked(answer: dict, widgets: list[dict], report) -> list[dict]:
    """The changes of an answer that can be made."""
    asked = answer.get("changes")
    return [change for one in (asked[:20] if isinstance(asked, list) else []) if isinstance(one, dict)
            for change in checked(one, widgets, report)]


def checked(one: dict, widgets: list[dict], report) -> list[dict]:
    """One change of the model as the API sends it, or nothing when it names a widget or a value that does not exist."""
    action, value, number = one.get("action"), one.get("value"), one.get("widget")
    widget = widgets[number - 1] if isinstance(number, int) and 0 < number <= len(widgets) else None
    text = value.strip()[:200] if isinstance(value, str) else ""
    if action == "rename_report" and text:
        return [{"action": action, "title": report.title, "value": text}]
    if action == "period" and all(isinstance(one.get(end), int) and 1900 <= one[end] <= 2100 for end in ("from", "to")):
        period = {key: one[key] for key in ("from", "to", "from_month", "to_month") if isinstance(one.get(key), int)}
        fits = period["from"] <= period["to"] and all(1 <= period.get(key, 1) <= 12 for key in ("from_month", "to_month"))
        return [request_change({"period": period}, report)] if fits else []
    if action == "economies" and isinstance(one.get("names"), list):
        found = [parse.find_economy(name) for name in one["names"][:50] if isinstance(name, str)]
        if found and all(found) and (codes := list(dict.fromkeys(match["code"] for match in found))) != report.intake["economies"]:
            return [request_change({"economies": codes, "added": [match["name"] for match in found
                                                                  if match["code"] not in report.intake["economies"]]}, report)]
        return []
    if widget is None:
        return []
    if action == "chart_type" and value in CHARTS.values():
        return new_charts([widget], value)
    if action == "remove" or action in ("rename", "rewrite") and text:
        if action == "rewrite" and widget["type"] in ("map", "image"):
            return []
        return [{"action": action, "widget_id": widget["id"], "title": widget["title"], **({"value": text} if action != "remove" else {})}]
    return []


def sentence(changes: list[dict]) -> str:
    """What is proposed, in words."""
    parts = []
    for one in changes:
        title = f"**{one['title']}**"
        if one["action"] == "chart_type":
            parts.append(f"show {title} as {'an' if one['value'] == 'area' else 'a'} {one['value']} chart")
        elif one["action"] == "rename":
            parts.append(f"rename {title} to **{one['value']}**")
        elif one["action"] == "rename_report":
            parts.append(f"rename the report to **{one['value']}**")
        elif one["action"] == "remove":
            parts.append(f"remove {title}")
        elif one["action"] == "rewrite":
            parts.append(f"have the text of {title} rewritten")
        elif one.get("period"):
            parts.append(f"rebuild the report for {periods.span(one['period'])}")
        else:
            names = " and ".join(one.get("added") or one.get("removed") or [])
            parts.append(f"rebuild the report {'without' if one.get('removed') else 'with'} {names or 'these economies'}")
    text = parts[0] if len(parts) == 1 else "; ".join(parts[:-1]) + f"; and {parts[-1]}"
    rebuilt = any(one["action"] == "request" for one in changes)
    return (f"I can {text}. " + ("Every figure is fetched again from Data360 into a new report, and this one is kept."
                                 if rebuilt else "Nothing changes until you apply it."))


def suggestions(report) -> list[str]:
    """Changes that make sense for this report, ready to send."""
    out = []
    charted = [one for one in listed(report) if charts_of(one)]
    if charted:
        now = charts_of(charted[0])[0]["now"]
        out.append(f"Change “{charted[0]['title']}” to a {'line' if now == 'bar' else 'bar'} chart")
    first, last = report.intake["period"]["from"], report.intake["period"]["to"]
    if last - first < 15:
        out.append(f"Change the period to {last - 19} to {last}")
    out.append("Add inflation for the same economies" if not any("inflation" in one["title"].lower() for one in listed(report))
               else "Add GDP per capita for the same economies")
    return out
