"""The elements a widget is asked to have, read from words: "a map and a table of inflation" is a map and a table.

Shared by the chat (app/chat.py) and the Widgets step of the guided form (app/form_widgets.py). The AI model names the elements when
it is set up, and its answer is held to the same list here. Without it, plain code finds the words.
"""
import re

from pydantic import TypeAdapter, ValidationError

from app import parse, verifier
from app.schemas import Elements

MOST = 6
# The widget and element names in a reply of the model, as every prompt that asks for them says it.
SHAPE = ('{"title": "a short noun phrase with no value in it", "elements": [1 to 6 of {"type": "kpi" | "chart" | "table" | "map" | "text", '
         '"chart_type": "line" | "bar" | "area" | "pie" | "scatter" (charts only), "figures": "one" | "all" (kpi only), '
         '"indicator": "the indicator it shows"}]}')
CHOOSE = ("Use the elements the person names. When none is named, choose those that suit the data: a line chart for a change over years, "
          "a bar chart to compare economies, a map for many economies in one year, a table for exact values, a kpi for the latest value, "
          "and a text where an explanation helps. What belongs together goes into one widget, its elements from top to bottom. ")
STYLES = {"line": "line", "bar": "bar", "column": "bar", "area": "area", "pie": "pie", "scatter": "scatter"}
# The first pattern that matches at a place wins, so "line chart" is not also read as a chart of any style.
WORDS = [
    (re.compile(r"\b(line|bar|column|area|pie|scatter)[ -]?(?:charts?|graphs?|plots?|diagrams?)\b", re.I), "chart"),
    (re.compile(r"\b(?:key figures|kpis|stat(?:istic)?s? cards?|figure cards?)\b", re.I), "all"),
    (re.compile(r"\b(?:key figure|kpi|headline (?:figure|number)|big number)\b", re.I), "one"),
    (re.compile(r"\b(?:data )?tables?\b", re.I), "table"),
    (re.compile(r"\b(?:country |world )?maps?\b", re.I), "map"),
    (re.compile(r"\b(?:texts?|narratives?|paragraphs?|commentary|explanations?)\b", re.I), "narrative"),
    (re.compile(r"\b(?:images?|pictures?|photos?)\b", re.I), "image"),
    (re.compile(r"\b(?:charts?|graphs?|plots?|diagrams?)\b", re.I), "any chart"),
]
# Words that ask for a widget and say nothing of its data. In small letters only: "One" and "New" can start a name.
# Never part of a hyphenated word: "under-five" and "single-parent" name data.
FILLER = re.compile(r"(?<![\w-])(?:widgets?|with|one|single|combined?|separate|another|instead|too|containing|contains|has|having|holding|below|under|beside|next)(?![\w-])")


def found(text: str) -> list[tuple[int, int, dict]]:
    """Each element the text names, with where its words start and end, in the order of the text."""
    taken: list[tuple[int, int, dict]] = []
    for pattern, kind in WORDS:
        for match in pattern.finditer(text):
            if any(match.start() < end and start < match.end() for start, end, _ in taken):
                continue
            element = {"type": "chart", "chart_type": STYLES[match[1].lower()]} if kind == "chart" else {"type": "chart"} if kind == "any chart" \
                else {"type": "kpi", "figures": kind} if kind in ("one", "all") else {"type": kind}
            taken.append((*match.span(), element))
    return sorted(taken, key=lambda one: one[0])


def named(text: str) -> list[dict]:
    """The elements the text names, each once. A picture is chosen by the author, so it is never made from words."""
    out: list[dict] = []
    for _, _, element in found(text):
        if element["type"] != "image" and element not in out:
            out.append(element)
    return out[:MOST]


def without(text: str) -> str:
    """The text without the words that name elements, so that what is left names the data."""
    spans = found(text)
    if not spans and not re.search(r"\bwidgets?\b", text, re.I):
        return text
    for start, end, _ in reversed(spans):
        text = text[:start] + " " + text[end:]
    return FILLER.sub(" ", text)


def styled(element: dict, one_period: bool) -> dict:
    """A chart of no style is a line over time, and bars when there is one period."""
    return element if element["type"] != "chart" or element.get("chart_type") else element | {"chart_type": "bar" if one_period else "line"}


def checked(widget, pictures: bool = False) -> dict | None:
    """A widget of the model as {title, elements}, or None when it is not one. An element keeps the words that name its indicator."""
    if not isinstance(widget, dict) or not isinstance(widget.get("elements"), list):
        return None
    elements, about = [], []
    for one in widget["elements"][:MOST]:
        if not isinstance(one, dict):
            return None
        kind = {"text": "narrative"}.get(one.get("type"), one.get("type"))
        if kind == "image" and not pictures:
            continue
        element = {"type": kind}
        if kind == "chart" and one.get("chart_type"):
            element["chart_type"] = one["chart_type"]
        if kind == "kpi":
            element["figures"] = one.get("figures") or "all"
        elements.append(element)
        about.append(one["indicator"].strip()[:300] if isinstance(one.get("indicator"), str) and one["indicator"].strip() else None)
    try:
        TypeAdapter(Elements).validate_python(elements)
    except ValidationError:
        return None
    title = widget.get("title")
    fits = isinstance(title, str) and 0 < len(title.strip()) <= 200 and not verifier.typed(title)
    return {"title": title.strip() if fits else None, "elements": [{**element, "about": words} for element, words in zip(elements, about)]}


def words_of(name: str) -> set[str]:
    return {word.removesuffix("s") for word in re.findall(r"[a-z0-9]{2,}", name.lower()) if word not in parse.STOP}


def same(words: str, names: list[str]) -> int | None:
    """The place of the name that words mean: the same name, or the one name that holds all of its words."""
    exact = [at for at, name in enumerate(names) if name.lower() == words.strip().lower()]
    if exact:
        return exact[0]
    wanted = words_of(words)
    # The shortest name that holds the words: "GDP" is GDP and not GDP per capita.
    holds = sorted((len(words_of(name)), at) for at, name in enumerate(names) if wanted and wanted <= words_of(name))
    return holds[0][1] if holds else None


def in_words(elements: list[dict]) -> str:
    """The elements as a list: a line chart, a table and a text."""
    names = {"kpi": "key figures", "narrative": "a text", "table": "a table", "map": "a map", "image": "an image"}
    said = list(dict.fromkeys(
        ("a scatter plot" if one.get("chart_type") == "scatter" else f"{'an' if one.get('chart_type') == 'area' else 'a'} {one.get('chart_type') or ''} chart".replace("  ", " "))
        if one["type"] == "chart" else "a key figure" if one["type"] == "kpi" and one.get("figures") == "one" else names[one["type"]] for one in elements))
    return said[0] if len(said) == 1 else f"{', '.join(said[:-1])} and {said[-1]}"


# The height each element asks for on the canvas, as the front end has it (domain/widget-structure.ts).
ROOM = {"narrative": 130, "kpi": 150, "chart": 230, "table": 220, "map": 320, "image": 200}


def height(elements: list[dict]) -> int:
    return min(1188, max(380, 130 + sum(ROOM[one["type"]] for one in elements)))
