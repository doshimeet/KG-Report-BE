"""The database: one engine for the process, a session per request, and the tables."""
from datetime import UTC, datetime
from typing import Annotated

from fastapi import Depends
from sqlalchemy import JSON, String, create_engine
from sqlalchemy.orm import DeclarativeBase, Mapped, Session, mapped_column

from app.settings import settings

engine = create_engine(settings.database_url)


def now() -> datetime:
    # UTC with no zone attached, which SQLite and SQL Server store the same way.
    return datetime.now(UTC).replace(tzinfo=None)


def session():
    with Session(engine) as open_session:
        yield open_session


Db = Annotated[Session, Depends(session)]


class Base(DeclarativeBase):
    pass


class Report(Base):
    __tablename__ = "reports"

    id: Mapped[str] = mapped_column(String(40), primary_key=True)
    owner_id: Mapped[str] = mapped_column(String(100), index=True)
    owner_name: Mapped[str] = mapped_column(String(200))
    title: Mapped[str] = mapped_column(String(200))
    status: Mapped[str] = mapped_column(String(20))
    row_version: Mapped[int]
    created_at: Mapped[datetime]
    updated_at: Mapped[datetime]
    intake: Mapped[dict] = mapped_column(JSON)

    @property
    def owner(self):
        return {"id": self.owner_id, "name": self.owner_name}
