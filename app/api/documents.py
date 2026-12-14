"""Documents: upload a file, list the files, remove one, and search their text for quotes."""
from fastapi import APIRouter, File, UploadFile
from sqlalchemy import select

from app import db, documents
from app.auth import Caller
from app.errors import Failure, Problem
from app.schemas_chat import DocumentOut, DocumentSearch, Quote

router = APIRouter()


def own_document(session, user, id: str) -> db.Document:
    row = session.get(db.Document, id)
    if row is None or row.owner_id != user.id or row.deleted_at:
        raise Problem(404, "not-found", "Document not found", "No document has this ID.")
    return row


@router.post("/documents", status_code=201)
async def upload(user: Caller, session: db.Db, file: UploadFile = File(...)) -> DocumentOut:
    """Uploads a txt, md, csv, json or pdf file of at most 2 MB. Its text is extracted at once and kept in this database.

    A file that fails is stored with status failed and a failure_code, so the list can say why.
    """
    data = await file.read(documents.MOST + 1)
    row = db.Document(id=db.new_id("doc"), owner_id=user.id, name=(file.filename or "document")[:250], type="",
                      size_bytes=len(data), status="processing", created_at=db.now())
    try:
        row.type, row.pages = documents.extract(row.name, data)
        row.status = "ready"
    except Failure as error:
        row.type, row.status, row.failure_code = row.name.rsplit(".", 1)[-1].lower()[:10] if "." in row.name else "", "failed", error.code
    session.add(row)
    session.commit()
    return row


@router.get("/documents")
def list_documents(user: Caller, session: db.Db) -> list[DocumentOut]:
    return session.scalars(select(db.Document).where(db.Document.owner_id == user.id, db.Document.deleted_at.is_(None))
                           .order_by(db.Document.created_at.desc())).all()


@router.get("/documents/{id}")
def read_document(id: str, user: Caller, session: db.Db) -> DocumentOut:
    return own_document(session, user, id)


@router.delete("/documents/{id}", status_code=204)
def remove_document(id: str, user: Caller, session: db.Db):
    """Takes the document off the list. Chats that used it keep their quotes."""
    own_document(session, user, id).deleted_at = db.now()
    session.commit()


@router.post("/documents/search")
def search(body: DocumentSearch, user: Caller, session: db.Db) -> list[Quote]:
    """The sentences of the documents that best answer the query, as quotes taken word for word from the text."""
    found = [own_document(session, user, id) for id in body.document_ids]
    return documents.search([row for row in found if row.status == "ready"], body.query, body.limit)
