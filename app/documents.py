"""Uploaded documents: what is read from the file, and the search over the text. The text stays in this database."""
import re
from io import BytesIO

from app import db
from app.errors import Failure

TYPES = ("txt", "md", "csv", "json", "pdf")
MOST = 2 * 1024 * 1024


def extract(name: str, data: bytes) -> tuple[str, list[str]]:
    """The type of the file and its text, one entry for each page. Raises Failure with unsupported_type, too_large or unreadable."""
    kind = name.rsplit(".", 1)[-1].lower() if "." in name else ""
    if kind not in TYPES:
        raise Failure("unsupported_type", "Upload a txt, md, csv, json or pdf file.")
    if len(data) > MOST:
        raise Failure("too_large", "The file is larger than 2 MB.")
    try:
        if kind == "pdf":
            from pypdf import PdfReader
            pages = [(page.extract_text() or "") for page in PdfReader(BytesIO(data)).pages]
        else:
            pages = [data.decode("utf-8")]
    except Exception:
        raise Failure("unreadable", "The text of the file cannot be read.")
    if not any(page.strip() for page in pages):
        raise Failure("unreadable", "The file has no text.")
    return kind, pages


def words(text: str) -> set[str]:
    return {word for word in re.findall(r"[a-z0-9]+", text.lower()) if len(word) > 2}


def sentences(page: str) -> list[str]:
    cut = re.split(r"(?<=[.!?])\s+|\n{2,}|\n(?=[-*#\d])", page)
    return [" ".join(piece.split()) for piece in cut if len(piece.split()) >= 4]


def search(documents: list[db.Document], query: str, limit: int) -> list[dict]:
    """The sentences that share most words with the query. A quote is taken from the text as it is, so it is verified."""
    wanted, scored = words(query), []
    for document in documents:
        for number, page in enumerate(document.pages or [], 1):
            for sentence in sentences(page):
                score = len(wanted & words(sentence))
                if score:
                    scored.append((score, document, number if len(document.pages) > 1 else None, sentence))
    scored.sort(key=lambda found: -found[0])
    return [{"document_id": document.id, "source": document.name.rsplit(".", 1)[0], "text": sentence[:400], "page": page,
             "verdict": "verified"} for _, document, page, sentence in scored[:limit]]
