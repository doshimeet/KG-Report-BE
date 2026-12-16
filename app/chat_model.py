"""The chat with the AI model: what a person means by free wording, and the reply written from the data.

The model is used for two things only. It reads the conversation and says which economies, indicators and years the person
means (understand), and it writes the reply from facts it is given (explain). It never supplies a number: a value in a reply is a
marker that names its claim, as in the writer, and a reply with a value the model typed is refused. What the model names is looked
up in Data360's own lists by app/parse.py, as before, so nothing is guessed.

It runs only where what a person types and the text of an uploaded document may be sent: the company gateway, a model on this
machine, or an address that MODEL_IS_PRIVATE says is private (model.private()). Otherwise the chat is the rules and templates of
app/chat.py, as it always was.
"""
import logging
import re

from sqlalchemy import select

from app import claims, db, model, verifier, writer
from app.errors import Failure

log = logging.getLogger(__name__)
# How much of the conversation the model reads.
LAST_MESSAGES, LAST_CHARACTERS = 12, 1500
UNDERSTAND = ("You read a conversation between a person and an assistant that shows World Bank data, and you say what the person "
              "wants now. Answer as JSON: "
              '{"kind": "data" or "other", "economies": [...], "topics": [...], "from": year or null, "to": year or null, '
              '"reply": "..."}. '
              "kind data: the person wants figures, or asks about figures. economies are the countries or groups they mean, as "
              "proper names such as Kenya or Low income. topics are short indicator names such as GDP per capita or Inflation. "
              "from and to are years. When the last message leaves something out, take it from earlier in the conversation, "
              'so that "and for Uganda?" keeps the topic and the years. Leave a list empty or a year null when the person has '
              "not said it. Never guess a country or an indicator the person did not mention. "
              "kind other: a greeting, thanks, or a question about what you can do or how to use you, which needs no figures. "
              "Put a short plain reply in reply, with no number in it. For kind data, reply is empty.")
EXPLAIN = ("You answer a person's question about World Bank data. You are given facts, each with a marker such as [C1], and "
           "sometimes quotes from a document the person uploaded, each with a marker such as [QA]. Use only these. Wherever "
           "you state a value, write the marker of its fact and nothing else. Never type a value yourself, and state no value "
           "that is not among the facts. The reader sees the value where the marker stands, so the sentence must read well "
           'with it there: "fell to [C2] in 2020". Years may be typed. To point to a quote, write its marker. Do not restate '
           "a number from a quote. Answer the question in plain words, in at most six sentences. Give no cause, forecast or "
           "opinion that the facts and quotes do not show; when they do not show what was asked, say so plainly. No headings, "
           'no lists, no markdown. Answer as JSON: {"text": "..."}')
QUOTE = re.compile(r"\[Q([A-E])\]")
LABELS = "ABCDE"


def messages(history: list[dict]) -> str:
    """The last of the conversation as lines for the model."""
    return "\n".join(f"{'Person' if row['role'] == 'user' else 'Assistant'}: {row['text'][:LAST_CHARACTERS]}"
                     for row in history[-LAST_MESSAGES:])


def named(value) -> list[str]:
    return [item.strip() for item in value if isinstance(item, str) and item.strip()][:8] if isinstance(value, list) else []


def request_text(economies: list[str], topics: list[str], first, last) -> str:
    """What the model understood, as one plain sentence that app/parse.py reads: GDP per capita in Kenya, 2015 to 2020."""
    # A name in lower case is not read as a name of an economy.
    economies = [name.title() if name.islower() else name for name in economies]
    text = ", ".join(topics) + (" in " if topics and economies else "") + " and ".join(economies)
    years = {(True, True): f"{first} to {last}", (True, False): f"since {first}", (False, True): f"{last}"}.get(
        (isinstance(first, int), isinstance(last, int)), "")
    return (text + (", " if text and years else "") + years).strip(" ,")


def understand(history: list[dict], context: dict | None, ledger: list) -> dict:
    """What the person wants: {"kind": "data", "request": "<a sentence for parse>"} or {"kind": "other", "reply": "<words>"}.

    Raises Failure when the model gives no usable answer; the rules then read the conversation themselves.
    """
    lines = [messages(history)]
    if context:
        lines.append(f"The report they are working on is about {', '.join(context['economies'])}, "
                     f"{context['period']['from']} to {context['period']['to']}.")
    said = model.ask(UNDERSTAND, "\n\n".join(lines), ledger)
    if said.get("kind") == "other":
        reply = said.get("reply")
        # The model may not state a figure here: nothing in this reply names a claim.
        if isinstance(reply, str) and 0 < len(reply.strip()) <= 600 and not verifier.typed(reply):
            return {"kind": "other", "reply": reply.strip()}
        raise Failure("model-answer-refused", "The reply had no text, or it stated a figure.")
    years = [said.get("from"), said.get("to")]
    first, last = [year if isinstance(year, int) and 1900 <= year <= 2100 else None for year in years]
    return {"kind": "data", "request": request_text(named(said.get("economies")), named(said.get("topics")), first, last)}


def facts(query_id: str) -> list[dict]:
    """The claims of one data query."""
    with db.open_session() as session:
        rows = session.scalars(select(db.QueryClaim).where(db.QueryClaim.query_id == query_id)).all()
    return writer.in_order([row.data for row in rows])


def explain(question: str, made: list[dict], quotes: list[dict], ledger: list) -> tuple[str, dict]:
    """The reply to the question, written from the claims and the quotes: its text, and the same as blocks of pieces whose numbers name
    their claims and are verified. Raises Failure when the model does not keep the rules after a second try."""
    if len(made) > writer.MOST_FACTS:
        raise Failure("model-answer-refused", "There are too many facts for one request.")
    markers = {f"C{number}": claim for number, claim in enumerate(made, 1)}
    lines = ["Facts:"] + [f"[{marker}] {claim['indicator']['name']}, {claim['economy']['name']}, {claim['period']}: "
                          f"{claims.display(claim['value'])}" for marker, claim in markers.items()]
    if quotes:
        lines += ["", "Quotes from the document:"] + [f"[Q{LABELS[number]}] {quote['text']}" for number, quote in enumerate(quotes[:5])]
    request, refused = "\n".join(lines + ["", f"The question: {question[:LAST_CHARACTERS]}"]), None
    for _ in range(2):
        if refused:
            request += f"\n\nYour last answer was refused. {refused.message} Answer again."
        try:
            paragraphs = writer.as_pieces(model.ask(EXPLAIN, request, ledger).get("text"), markers)
        except Failure as error:
            refused = error
            continue
        shown = []
        for pieces in paragraphs:
            for piece in pieces:
                if "text" in piece:
                    piece["text"] = QUOTE.sub(lambda found: f"(quote {found[1]})" if LABELS.index(found[1]) < len(quotes) else "",
                                              piece["text"])
            shown.append({"type": "paragraph", "children": pieces})
        content, _ = verifier.check({"blocks": shown}, {claim["id"]: claim for claim in made})
        text = "\n\n".join("".join(piece["text"] if "text" in piece else piece["display"] for piece in block["children"])
                           for block in content["blocks"])
        return text, content
    raise refused


def record(owner: str, report_id: str, message_id: str, calls: list) -> None:
    """One row of the ledger for each call the reply made, so that the day's allowance counts chat too."""
    if not calls:
        return
    with db.open_session() as session:
        session.add_all(db.Usage(user_id=owner, report_id=report_id, job_id=message_id, widget_id=None, created_at=db.now(), **call)
                        for call in calls)
        session.commit()
