"""Images: the pictures of image widgets."""
from io import BytesIO

from fastapi import APIRouter, File, Response, UploadFile
from PIL import Image, UnidentifiedImageError

from app import db
from app.auth import Caller
from app.errors import Problem
from app.schemas_chat import ImageOut

router = APIRouter()
MOST, LONG_SIDE = 10 * 1024 * 1024, 1600
TYPES = {"PNG": "image/png", "JPEG": "image/jpeg", "WEBP": "image/webp", "GIF": "image/gif"}


def refuse(status: int, code: str, title: str, detail: str) -> Problem:
    return Problem(status, code, title, detail)


@router.post("/images", status_code=201)
async def upload_image(user: Caller, session: db.Db, file: UploadFile = File(...)) -> ImageOut:
    """Stores a PNG, JPEG, WebP or GIF of at most 10 MB. It is made at most 1600 px on its long side and loses its metadata."""
    data = await file.read(MOST + 1)
    if len(data) > MOST:
        raise refuse(422, "image_too_large", "The image is too large", "An image is at most 10 MB.")
    try:
        picture = Image.open(BytesIO(data))
        kind = picture.format
        if kind not in TYPES:
            raise refuse(422, "image_type", "This kind of image is not accepted", "Upload a PNG, JPEG, WebP or GIF.")
        picture.load()
    except UnidentifiedImageError:
        raise refuse(422, "image_unreadable", "The image cannot be read", "The file is not a picture.")
    except OSError:
        raise refuse(422, "image_unreadable", "The image cannot be read", "The file is damaged.")
    if max(picture.size) > LONG_SIDE:
        picture.thumbnail((LONG_SIDE, LONG_SIDE))
    # A PNG stays a PNG. Anything else becomes a JPEG. Saving anew drops the metadata (location, camera, ...).
    out, kind = BytesIO(), "PNG" if kind == "PNG" else "JPEG"
    picture.convert("RGBA" if kind == "PNG" else "RGB").save(out, kind, **({"quality": 86} if kind == "JPEG" else {}))
    row = db.Image(id=db.new_id("img"), owner_id=user.id, type=TYPES[kind], width=picture.width, height=picture.height,
                   size_bytes=len(out.getvalue()), data=out.getvalue(), created_at=db.now())
    session.add(row)
    session.commit()
    return row


def own_image(session, user, id: str) -> db.Image:
    row = session.get(db.Image, id)
    if row is None or row.owner_id != user.id or row.deleted_at:
        raise Problem(404, "not-found", "Image not found", "No image has this ID.")
    return row


@router.get("/images/{id}", response_class=Response)
def read_image(id: str, user: Caller, session: db.Db) -> Response:
    """The picture. The ID changes when the picture does, so it may be kept for a long time."""
    row = own_image(session, user, id)
    return Response(row.data, media_type=row.type, headers={"Cache-Control": "private, max-age=31536000, immutable"})


@router.delete("/images/{id}", status_code=204)
def remove_image(id: str, user: Caller, session: db.Db):
    """Takes the picture away, but keeps it, so that an Undo works."""
    own_image(session, user, id).deleted_at = db.now()
    session.commit()
