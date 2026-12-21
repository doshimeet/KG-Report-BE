"""The writer: the text of one widget, written from claims.

A number in the text is a piece of its own that names its claim. No value is ever typed into a sentence.
The AI model writes when one is set up and its answer keeps that rule. Otherwise a template writes.
"""
import logging
import re
from decimal import Decimal
from itertools import groupby

from app import claims, model, periods, verifier
from app.errors import Failure

log = logging.getLogger(__name__)
# What the model is told on every call.
RULES = ("You write short, plain text for a data report. You are given facts, each with a marker such as [C1]. "
         "Wherever you state a value, write the marker of its fact and nothing else. Never type a value yourself, and "
         "state no value that is not among the facts. The reader sees the value where the marker stands, so the "
         'sentence must read well with it there: "fell to [C2] in 2020", not "a dip in 2020 [C2]". Years may be '
         "typed. Give no cause and no forecast that the facts do not show. No headings, no lists, no markdown. "
         "When the author asks for something, such as a length or a tone, that comes before the task as given, "
         "and these rules still hold. "
         'Answer as JSON: {"text": "..."}. Add "title": "..." only when the author asks for a new title.')
TASKS = {"text": "Write one paragraph of two to four sentences on how the values moved.",
         "kpi": "Write one sentence of at most 25 words on what stands out. It goes under a key figure that shows the "
                "latest value.",
         "chart": "Write one sentence of at most 25 words on what stands out. It goes under a chart. When the author "
                  'asks for bars or for a line, add "chart_type": "bar" or "line" to the answer.',
         "table": "Write one sentence of at most 25 words on what stands out. It goes under a table of the values.",
         "map": "Write one sentence of at most 25 words on what stands out. It goes under a world map of the values."}
MARKER = re.compile(r"\[C(\d+)\]")
# With more facts than this the request grows too long, and the template writes.
MOST_FACTS = 200
WORDS = ("two", "three", "four", "five", "six", "seven", "eight", "nine", "ten")


def shape(series: list[dict]) -> tuple[str | None, dict | None, bool]:
    """How a series moved between its two ends.

    Gives "dip" or "peak" with the claim at the turn and whether the value kept one direction after it,
    "rise" or "fall" when every year went the same way, and None when there is nothing short and true to say.
    """
    if len(series) < 3:
        return None, None, False
    values = [Decimal(claim["value"]) for claim in series]
    steps = [later - earlier for earlier, later in zip(values, values[1:])]
    low, high, last = values.index(min(values)), values.index(max(values)), len(values) - 1
    # A turn is named only when one period alone holds the lowest or the highest value.
    if 0 < low < last and values.count(min(values)) == 1:
        return "dip", series[low], all(step > 0 for step in steps[low:])
    if 0 < high < last and values.count(max(values)) == 1:
        return "peak", series[high], all(step < 0 for step in steps[high:])
    if all(step > 0 for step in steps):
        return "rise", None, True
    if all(step < 0 for step in steps):
        return "fall", None, True
    return None, None, False


def unit_of(series: list[dict]) -> str:
    """What the values of a series stand for: a year, a quarter or a month."""
    return periods.read(series[0]["period"])[0] or "period"


def paragraph(series: list[dict]) -> dict:
    """One paragraph on one indicator in one economy. series is ordered by period."""
    pieces = []

    def add(*parts):
        for part in parts:
            if not isinstance(part, str):
                pieces.append(claims.ref(part))
            elif pieces and "text" in pieces[-1]:
                pieces[-1]["text"] += part
            else:
                pieces.append({"text": part})

    first, last = series[0], series[-1]
    add(f"{last['indicator']['name']} in {last['economy']['name']} was ", last, f" in {periods.spoken(last['period'])}")
    if len(series) > 1:
        change = Decimal(last["value"]) - Decimal(first["value"])
        add(", up from " if change > 0 else ", down from " if change < 0 else ", the same as ", first,
            f" in {periods.spoken(first['period'])}")
    kind, turn, steady = shape(series)
    if turn:
        verb, then = ("dipped to", "rose") if kind == "dip" else ("peaked at", "fell")
        after = len(series) - 1 - series.index(turn)
        unit = unit_of(series)
        years = f"the {unit} after" if after == 1 else f"in each of the {WORDS[after - 2] if after <= 10 else after} {unit}s after"
        add(f". It {verb} ", turn, f" in {periods.spoken(turn['period'])}" + (f" and {then} {years}" if steady else ""))
    elif kind:
        add(f". It {'rose' if kind == 'rise' else 'fell'} in every {unit_of(series)} of the period")
    add(".")
    return {"type": "paragraph", "children": pieces}


def subject(claim: dict) -> tuple:
    return claim["indicator"]["id"], claim["economy"]["code"]


def in_order(made: list[dict]) -> list[dict]:
    return sorted(made, key=lambda claim: (*subject(claim), claim["period"]))


def as_pieces(text: str, markers: dict) -> list[list[dict]]:
    """The model's text as paragraphs of pieces. A marker becomes a number that names its claim.

    Raises Failure when the text breaks a rule. The message is written for the model, which gets one more try.
    """
    if not isinstance(text, str) or not text.strip() or len(text) > 4000:
        raise Failure("model-answer-refused", "The answer had no text, or too much of it.")
    named = verifier.in_names(markers)
    paragraphs = []
    for part in re.split(r"\n\s*\n", text.strip()):
        pieces = []
        for position, bit in enumerate(MARKER.split(part)):
            if position % 2:
                if f"C{bit}" not in markers:
                    raise Failure("model-answer-refused", f"The marker [C{bit}] is not among the facts.")
                pieces.append(claims.ref(markers[f"C{bit}"]))
            elif bit:
                if typed := verifier.typed(bit, named):
                    raise Failure("model-answer-refused", f"The value {typed[0]} was typed in. Write the marker of "
                                                          "its fact in its place, or leave the value out.")
                pieces.append({"text": bit})
        paragraphs.append(pieces)
    return paragraphs


def marked(paragraphs: list[list[dict]], markers: dict) -> str:
    """Pieces back as text for the model, with the marker of each number whose claim is among the facts."""
    by_id = {claim["id"]: marker for marker, claim in markers.items()}
    return "\n\n".join("".join(piece["text"] if "text" in piece else
                               f"[{by_id[piece['claim']]}]" if piece["claim"] in by_id else piece["display"]
                               for piece in pieces) for pieces in paragraphs)


def by_model(task: str, made: list[dict], reader: dict | None = None, instruction: str | None = None,
             now: list[list[dict]] | None = None) -> tuple[str | None, list[list[dict]], str | None]:
    """Has the model write from the claims: the title it proposes, paragraphs of pieces, and a kind of chart.

    reader is the intake of the report, for its audience and tone. instruction is what the author asked for.
    now is the text as it stands. An answer that breaks a rule goes back once with the reason. After the second
    refusal this raises Failure.
    """
    if len(made) > MOST_FACTS:
        raise Failure("model-answer-refused", "There are too many facts for one request.")
    markers = {f"C{number}": claim for number, claim in enumerate(in_order(made), 1)}
    lines = ["Facts:"] + [f"[{marker}] {claim['indicator']['name']}, {claim['economy']['name']}, {periods.spoken(claim['period'])}: "
                          f"{claims.display(claim['value'])}" for marker, claim in markers.items()]
    lines += ["", TASKS[task]]
    if reader:
        lines.append((f"The author writes as: {reader['role']}. " if reader.get("role") else "") +
                     f"Audience: {reader['audience']}. Tone: {reader['tone']}.")
    if now:
        lines.append(f"The text now:\n{marked(now, markers)}")
    if instruction:
        lines.append(f"The author asks: {instruction}")
    request, refused = "\n".join(lines), None
    for _ in range(2):
        if refused:
            request += f"\n\nYour last answer was refused. {refused.message} Answer again."
        reply = model.ask(RULES, request)
        try:
            paragraphs = as_pieces(reply.get("text"), markers)
        except Failure as error:
            refused = error
            continue
        title = reply.get("title")
        fits = isinstance(title, str) and 0 < len(title.strip()) <= 200 and not verifier.typed(title)
        return title.strip() if fits else None, paragraphs, reply.get("chart_type")
    raise refused


def write(made: list[dict], reader: dict | None = None, instruction: str | None = None) -> dict:
    """The content of a text widget, from the claims it may use. The model writes it, or else the template."""
    if model.on():
        try:
            return {"blocks": [{"type": "paragraph", "children": pieces}
                               for pieces in by_model("text", made, reader, instruction)[1]]}
        except Failure as error:
            log.warning("the template writes the text: %s", error.message)
    # One paragraph for each indicator and economy.
    return {"blocks": [paragraph(list(series)) for _, series in groupby(in_order(made), key=subject)]}


def insight(type: str, series: list[dict], reader: dict | None = None, instruction: str | None = None) -> dict | None:
    """What stands out in the claims of a key figure, a chart or a table. The model writes it, or else the template.

    The template types no value. It gives None when there is nothing short and true to say: one period, several
    economies, or two periods that share the highest or the lowest value.
    """
    if model.on():
        try:
            return {"children": by_model(type, series, reader, instruction)[1][0], "origin": "model"}
        except Failure as error:
            log.warning("the template writes the insight: %s", error.message)
    values = [Decimal(claim["value"]) for claim in series]
    if len(values) < 2 or len({claim["economy"]["code"] for claim in series}) > 1:
        return None
    top, bottom = values.index(max(values)), values.index(min(values))
    if values.count(max(values)) > 1 or values.count(min(values)) > 1:
        top = bottom = None
    first, last, change = periods.spoken(series[0]["period"]), periods.spoken(series[-1]["period"]), values[-1] - values[0]
    if type == "kpi":
        step = values[-1] - values[-2]
        said = (f"The highest value of the period, {first} to {last}." if top == len(values) - 1
                else f"The lowest value of the period, {first} to {last}." if bottom == len(values) - 1
                else f"{'Up' if step > 0 else 'Down' if step < 0 else 'Unchanged'} from {periods.spoken(series[-2]['period'])}.")
    elif type == "chart":
        said = trend(series).strip() or (f"{'Higher' if change > 0 else 'Lower'} in {last} than in {first}." if change
                                         else f"The same in {last} as in {first}.")
    elif top is not None:
        said = (f"Values from {first} to {last}. The highest is in {periods.spoken(series[top]['period'])} "
                f"and the lowest in {periods.spoken(series[bottom]['period'])}.")
    else:
        return None
    return {"children": [{"text": said}], "origin": "template"}


def trend(series: list[dict]) -> str:
    """One sentence on how a series moved, with no value in it, for the description of a chart. Empty when unsure."""
    kind, turn, steady = shape(series)
    if turn:
        where, then = ("lowest", "rises") if kind == "dip" else ("highest", "falls")
        return f" The value is {where} in {periods.spoken(turn['period'])}" + (f" and {then} in each later {unit_of(series)}." if steady else ".")
    if kind:
        return f" The value {'rises' if kind == 'rise' else 'falls'} in every {unit_of(series)}."
    return ""
