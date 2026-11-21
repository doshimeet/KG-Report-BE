"""The writer: the text of one widget, written from claims.

A number in the text is a piece of its own that names its claim. No value is ever typed into a sentence.
For now the sentences come from a template. The AI model takes its place behind write().
"""
from decimal import Decimal
from itertools import groupby

from app import claims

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
    add(f"{last['indicator']['name']} in {last['economy']['name']} was ", last, f" in {last['period']}")
    if len(series) > 1:
        change = Decimal(last["value"]) - Decimal(first["value"])
        add(", up from " if change > 0 else ", down from " if change < 0 else ", the same as ", first,
            f" in {first['period']}")
    kind, turn, steady = shape(series)
    if turn:
        verb, then = ("dipped to", "rose") if kind == "dip" else ("peaked at", "fell")
        after = len(series) - 1 - series.index(turn)
        years = "the year after" if after == 1 else f"in each of the {WORDS[after - 2] if after <= 10 else after} years after"
        add(f". It {verb} ", turn, f" in {turn['period']}" + (f" and {then} {years}" if steady else ""))
    elif kind:
        add(f". It {'rose' if kind == 'rise' else 'fell'} in every year of the period")
    add(".")
    return {"type": "paragraph", "children": pieces}


def write(made: list[dict]) -> dict:
    """The content of a text widget: one paragraph for each indicator and economy among the claims it may use."""
    def subject(claim):
        return claim["indicator"]["id"], claim["economy"]["code"]
    ordered = sorted(made, key=lambda claim: (*subject(claim), claim["period"]))
    return {"blocks": [paragraph(list(series)) for _, series in groupby(ordered, key=subject)]}


def insight(type: str, series: list[dict]) -> dict | None:
    """What stands out in the claims of a key figure, a chart or a table, with no value in it.

    None when there is nothing short and true to say: one period, several economies, or two periods that share
    the highest or the lowest value.
    """
    values = [Decimal(claim["value"]) for claim in series]
    if len(values) < 2 or len({claim["economy"]["code"] for claim in series}) > 1:
        return None
    top, bottom = values.index(max(values)), values.index(min(values))
    if values.count(max(values)) > 1 or values.count(min(values)) > 1:
        top = bottom = None
    first, last, change = series[0]["period"], series[-1]["period"], values[-1] - values[0]
    if type == "kpi":
        step = values[-1] - values[-2]
        said = (f"The highest value of the period, {first} to {last}." if top == len(values) - 1
                else f"The lowest value of the period, {first} to {last}." if bottom == len(values) - 1
                else f"{'Up' if step > 0 else 'Down' if step < 0 else 'Unchanged'} from {series[-2]['period']}.")
    elif type == "chart":
        said = trend(series).strip() or (f"{'Higher' if change > 0 else 'Lower'} in {last} than in {first}." if change
                                         else f"The same in {last} as in {first}.")
    elif top is not None:
        said = (f"Values from {first} to {last}. The highest is in {series[top]['period']} "
                f"and the lowest in {series[bottom]['period']}.")
    else:
        return None
    return {"children": [{"text": said}], "origin": "template"}


def trend(series: list[dict]) -> str:
    """One sentence on how a series moved, with no value in it, for the description of a chart. Empty when unsure."""
    kind, turn, steady = shape(series)
    if turn:
        where, then = ("lowest", "rises") if kind == "dip" else ("highest", "falls")
        return f" The value is {where} in {turn['period']}" + (f" and {then} in each later year." if steady else ".")
    if kind:
        return f" The value {'rises' if kind == 'rise' else 'falls'} in every year."
    return ""
