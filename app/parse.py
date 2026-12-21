"""Turns what a person typed into the fields of a request: economies, indicators and years.

Plain code, no AI model: the words are matched against Data360's own lists (the economies and the indicators it has),
so what is typed is looked up and never sent anywhere else. A name with no match is reported as unresolved and never guessed.
"""
import re
from datetime import datetime

from app import data360, periods
from app.errors import Failure

# Words that are not part of a name or a topic.
STOP = set("""a an the of in for from to between and or vs versus with on about at by across among over into than
compare comparing comparison show shows give gives me us please list create make build plot chart graph tell find get want need
would like could can you i we my our what how why which who is are was were be been do does did data report reports
indicator indicators year years last latest recent most since until through during analysis profile brief summary
country countries economy economies trend trends level levels rate rates figure figures number numbers it its this that these
those same add also include please all each every any some your choose choice up decide whatever anything fine ok yes no""".split())
# Capitalised words that are not economies.
NOT_ECONOMIES = {"GDP", "GNI", "CPI", "USD", "PPP", "WDI", "FDI", "API", "IMF", "UN", "WB", "US$", "ODA", "HIV", "CO2"}
GROUPS = ("low income", "lower middle income", "upper middle income", "high income", "middle income", "sub-saharan africa",
          "east asia", "south asia", "latin america", "middle east", "europe and central asia", "oecd", "world",
          "european union", "euro area", "small states", "least developed countries")
YOU_CHOOSE = re.compile(r"you choose|your choice|up to you|you decide|you pick|surprise me|whatever|anything|any is fine|don.t mind",
                        re.I)
YEAR = r"((?:19|20)\d\d)"
TOPICS = ("economies", "indicators", "period")
MONTHS = ("jan", "feb", "mar", "apr", "may", "jun", "jul", "aug", "sep", "oct", "nov", "dec")
MONTH = (r"(jan(?:uary)?|feb(?:ruary)?|mar(?:ch)?|apr(?:il)?|may|june?|july?|aug(?:ust)?|sept?(?:ember)?|oct(?:ober)?"
         r"|nov(?:ember)?|dec(?:ember)?)\.?")
# March 2022 to June 2023, March to June 2023, or March 2023.
IN_MONTHS = re.compile(rf"\b{MONTH}(?:\s+{YEAR})?\s*(?:to|-|–|—|and|until|through|thru)\s*{MONTH}\s+{YEAR}\b|\b{MONTH}\s+{YEAR}\b", re.I)


def this_year() -> int:
    return datetime.now().year


def months_of(text: str) -> dict | None:
    """The months the text names, each with its year. The last mention wins."""
    match = None
    for match in IN_MONTHS.finditer(text):
        pass
    if match is None:
        return None
    number = lambda name: MONTHS.index(name[:3].lower()) + 1
    if match[5]:
        return {"from": int(match[6]), "to": int(match[6]), "from_month": number(match[5]), "to_month": number(match[5])}
    ends = sorted([(int(match[2] or match[4]), number(match[1])), (int(match[4]), number(match[3]))])
    return {"from": ends[0][0], "to": ends[1][0], "from_month": ends[0][1], "to_month": ends[1][1]}


def period_of(text: str) -> dict | None:
    """The years the text names, or its months when it names months. The last mention wins."""
    if months := months_of(text):
        return months
    found, last = None, this_year() - 1
    for match in re.finditer(rf"{YEAR}\s*(?:to|-|–|—|and|until|through|thru)\s*{YEAR}", text, re.I):
        first, to = sorted((int(match[1]), int(match[2])))
        found = {"from": first, "to": to}
    if found:
        return found
    if match := re.search(r"last\s+(\d{1,2})\s+years?", text, re.I):
        n = int(match[1])
        return {"from": last - n + 1, "to": last}
    if match := re.search(rf"since\s+{YEAR}", text, re.I):
        return {"from": int(match[1]), "to": last}
    if re.search(r"latest year|most recent year|latest data|most recent", text, re.I):
        return {"from": last, "to": last, "latest": True}
    years = re.findall(YEAR, text)
    return {"from": int(years[-1]), "to": int(years[-1])} if years else None


def names_in(text: str) -> list[str]:
    """Words that may name an economy: runs of capitalised words, three-letter codes and the names of groups."""
    found = []
    for run in re.finditer(r"\b[A-Z][a-z'’]+(?:[ -][A-Z][a-z'’]+)*|\b[A-Z]{3}\b", text):
        phrase = run[0]
        words = phrase.split()
        # A sentence starts with a capital, whatever the word is.
        while words and words[0].lower() in STOP:
            words = words[1:]
        phrase = " ".join(words)
        if phrase and phrase not in NOT_ECONOMIES and phrase.lower() not in STOP:
            found.append(phrase)
    lowered = text.lower()
    found += [group for group in GROUPS if re.search(rf"\b{re.escape(group)}\b", lowered)]
    return list(dict.fromkeys(found))


def find_economy(name: str) -> dict | None:
    """The best match of Data360's list, or None. A name is matched in full, so Kenya never becomes Kenya Power."""
    try:
        matches = data360.economies(name, expand=False)
    except Failure:
        return None
    exact = [m for m in matches if m["name"].lower() == name.lower() or m["code"].lower() == name.lower()]
    best = (exact or matches or [None])[0]
    return best if best and (exact or best["score"] >= 90) else None


def topics_in(text: str, economies: list[str]) -> list[str]:
    """What is left of the text once the economies, the years and the filler words are taken out."""
    rest = text
    for name in economies:
        rest = re.sub(re.escape(name), " ", rest, flags=re.I)
    rest = re.sub(r"\b(?:19|20)\d\d\b|last\s+\d+\s+years?|latest year", " ", rest, flags=re.I)
    pieces = re.split(r"\s*(?:,|&|\band\b|\bvs\.?\b|\bversus\b|\bplus\b)\s*", rest, flags=re.I)
    topics = []
    for piece in pieces:
        words = [word for word in re.findall(r"[A-Za-z][A-Za-z'-]*", piece) if word.lower() not in STOP]
        if words:
            topics.append(" ".join(words))
    return topics


def find_indicator(topic: str, economy: str | None, period: dict | None) -> dict | None:
    try:
        matches = data360.indicators(topic, economy, period and period["from"], period and period["to"])
    except Failure:
        return None
    # An indicator the economy has values for comes first, and one of the World Development Indicators before the others.
    ranked = sorted(matches, key=lambda m: (not m["available"], m["database"]["id"] != "WB_WDI"))
    best = ranked[0] if ranked else None
    return best and {"database_id": best["database"]["id"], "id": best["id"], "name": best["name"], "years": best["years"]}


def read(texts: list[str], context: dict | None) -> dict:
    """The fields the texts name. Economies and indicators are matched against Data360; period is read from the words."""
    joined = " . ".join(texts)
    period, joined = period_of(joined), IN_MONTHS.sub(" ", joined)
    names = names_in(joined)
    economies, unresolved, seen = [], [], set()
    for name in names:
        match = find_economy(name)
        if match is None:
            # A sentence starts with a capital: "Inflation in Kenya" names no economy called Inflation.
            if not (" " not in name and re.search(rf"(?:^|[.!?]\s+){re.escape(name)}\b", joined)):
                unresolved.append({"kind": "economy", "name": name})
        elif match["code"] not in seen:
            seen.add(match["code"])
            economies.append({"code": match["code"], "name": match["name"]})
    # A name inside a longer match (Tobago in Trinidad and Tobago) is not a second miss.
    unresolved = [one for one in unresolved if not any(one["name"].lower() in e["name"].lower() for e in economies)]
    topics = topics_in(joined, [e["name"] for e in economies] + [u["name"] for u in unresolved])
    return {"economies": economies, "topics": topics, "period": period, "unresolved": unresolved}


def defaults(topic: str) -> dict:
    last = this_year() - 1
    return {"period": {"from": last - 9, "to": last}}.get(topic) or {}


def suggestions(topic: str) -> list[str]:
    last = this_year() - 1
    return {"economies": [], "indicators": ["GDP per capita", "Inflation", "Unemployment"],
            "period": [f"{last - 9} to {last}", "Last 10 years", "Latest year"]}[topic]


def parse(messages: list[dict], context: dict | None = None) -> dict:
    """The request fields so far and, when something is missing, the next question: economies, then indicators, then years."""
    texts = [m["text"] for m in messages if m["role"] == "user"]
    context = context or {}
    now = read(texts, context)
    before = read(texts[:-1], context) if len(texts) > 1 else {"economies": [], "topics": [], "period": None}
    from_report, assumed, limited = [], [], False
    economies = now["economies"]
    if not economies and context.get("economies"):
        economies, from_report = [{"code": c, "name": c} for c in context["economies"]], from_report + ["economies"]
    period = now["period"]
    if period is None and context.get("period"):
        period, from_report = dict(context["period"]), from_report + ["period"]
    # "You choose" answers the question that was open before the last message.
    if len(texts) > 1 and YOU_CHOOSE.search(texts[-1]):
        asked = next((t for t in TOPICS if not (before["economies"] if t == "economies" else before["topics"]
                                                 if t == "indicators" else before["period"] or context.get("period"))), None)
        if asked == "period" and period is None:
            period, assumed = defaults("period"), assumed + ["period"]
        if asked == "indicators" and not now["topics"]:
            now["topics"] = ["GDP per capita"]
            assumed.append("indicators")
    indicators = []
    first = economies[0]["code"] if economies else None
    for topic in now["topics"][:5]:
        found = find_indicator(topic, first, period)
        if found and found["id"] not in [i["id"] for i in indicators]:
            indicators.append(found)
        elif not found:
            now["unresolved"].append({"kind": "indicator", "name": topic})
    if period and period.get("latest") and indicators:
        end = data360.years(indicators[0]["years"])
        period = {"from": end[1], "to": end[1]} if end else {"from": period["from"], "to": period["to"]}
    if period:
        period.pop("latest", None)
    # The years are cut to those the indicators have values in.
    if period and indicators:
        spans = [s for s in (data360.years(i["years"]) for i in indicators) if s]
        if spans:
            low, high = max(s[0] for s in spans), min(s[1] for s in spans)
            if low <= high and (period["from"] < low or period["to"] > high):
                cut = {"from": max(period["from"], low), "to": min(period["to"], high)}
                if months := periods.months(period):
                    # A year that was cut is read whole, from its first month or to its last.
                    cut |= {"from_month": months[0] if cut["from"] == period["from"] else 1,
                            "to_month": months[1] if cut["to"] == period["to"] else 12}
                period, limited = cut, True
    fields = {"economies": economies,
              "indicators": [{key: one[key] for key in ("database_id", "id", "name")} for one in indicators],
              "period": period}
    missing = [t for t in TOPICS if not fields[t]]
    gained = [t for t in TOPICS if fields[t] and not {"economies": before["economies"], "indicators": before["topics"],
                                                         "period": before["period"]}[t]]
    if missing:
        # The last message added nothing: the question is asked again.
        unclear = len(texts) > 1 and not gained and not YOU_CHOOSE.search(texts[-1])
        return {"complete": False, "fields": fields,
                "question": {"topic": missing[0], "suggestions": suggestions(missing[0]), "unclear": unclear}}
    return {"complete": True, "fields": fields, "assumed": assumed, "from_report": from_report, "limited": limited,
            "unresolved": now["unresolved"]}
