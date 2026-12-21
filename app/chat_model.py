"""The chat with the AI model: a reply to a question about an uploaded document, written from its quotes.

The model never supplies a number: a value in a reply is a marker that names its claim, as in the writer, and a reply with a value
the model typed is refused. The reading of what a person means (app/changes.py) and the words around the figures of a data reply
(app/writer.py) are the model's other two jobs in the chat; the rules and templates of app/chat.py answer whenever the model may not
be used (model.private(), usage.ready) or does not keep its rules.
"""
import logging
import re

from app import claims, db, model, verifier, writer
from app.errors import Failure

log = logging.getLogger(__name__)
# How much of the question the model reads.
LAST_CHARACTERS = 1500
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


def explain(question: str, made: list[dict], quotes: list[dict], ledger: list | None = None) -> tuple[str, dict]:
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
            paragraphs = writer.as_pieces(model.ask(EXPLAIN, request, ledger=ledger).get("text"), markers)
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
