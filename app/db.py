"""The database: one engine for the process, a session per request, and the tables."""
import secrets
from datetime import UTC, datetime
from typing import Annotated

from fastapi import Depends
from sqlalchemy import JSON, ForeignKey, String, create_engine, inspect
from sqlalchemy.orm import DeclarativeBase, Mapped, Session, mapped_column, relationship, sessionmaker

from app.settings import settings

engine = create_engine(settings.database_url)
# Changes reach the database once, at commit, so one request adds exactly one to a report's row_version.
open_session = sessionmaker(engine, autoflush=False)


def now() -> datetime:
    # UTC with no zone attached, which SQLite and SQL Server store the same way.
    return datetime.now(UTC).replace(tzinfo=None)


def new_id(prefix: str) -> str:
    return f"{prefix}_{secrets.token_hex(6)}"


def session():
    with open_session() as request_session:
        yield request_session


Db = Annotated[Session, Depends(session)]


def check(engine) -> None:
    """Stops the start when a table was made by older code. Tables are created at start and never altered."""
    found = inspect(engine)
    for table in Base.metadata.sorted_tables:
        if found.has_table(table.name):
            missing = {column.name for column in table.columns} - {column["name"] for column in found.get_columns(table.name)}
            if missing:
                raise SystemExit(f"Table {table.name} lacks {sorted(missing)}. The database was made by older code. "
                                 "Move it aside and start again.")


class Base(DeclarativeBase):
    pass


class Report(Base):
    __tablename__ = "reports"

    id: Mapped[str] = mapped_column(String(40), primary_key=True)
    owner_id: Mapped[str] = mapped_column(String(100), index=True)
    owner_name: Mapped[str] = mapped_column(String(200))
    title: Mapped[str] = mapped_column(String(200))
    status: Mapped[str] = mapped_column(String(20))
    row_version: Mapped[int] = mapped_column()
    created_at: Mapped[datetime]
    updated_at: Mapped[datetime]
    intake: Mapped[dict] = mapped_column(JSON)
    pages: Mapped[list["Page"]] = relationship(order_by="Page.position", cascade="all, delete-orphan")

    # Every update adds one to row_version and fails if another writer changed the row in between.
    __mapper_args__ = {"version_id_col": row_version}

    @property
    def owner(self):
        return {"id": self.owner_id, "name": self.owner_name}


class Page(Base):
    __tablename__ = "pages"

    id: Mapped[str] = mapped_column(String(40), primary_key=True)
    report_id: Mapped[str] = mapped_column(ForeignKey("reports.id"), index=True)
    position: Mapped[int]
    title: Mapped[str] = mapped_column(String(200))
    columns: Mapped[int]
    widgets: Mapped[list["Widget"]] = relationship(order_by="Widget.position", cascade="all, delete-orphan")


class Widget(Base):
    __tablename__ = "widgets"

    id: Mapped[str] = mapped_column(String(40), primary_key=True)
    page_id: Mapped[str] = mapped_column(ForeignKey("pages.id"), index=True)
    position: Mapped[int]
    type: Mapped[str] = mapped_column(String(20))
    title: Mapped[str] = mapped_column(String(200))
    state: Mapped[str] = mapped_column(String(20))
    width: Mapped[str] = mapped_column(String(10))
    row_version: Mapped[int]
    schema_version: Mapped[int]
    plan: Mapped[dict | None] = mapped_column(JSON)
    # The three below are filled by the generate job.
    content: Mapped[dict | None] = mapped_column(JSON)
    source_line: Mapped[str | None] = mapped_column(String(300))
    failure: Mapped[dict | None] = mapped_column(JSON)


class Claim(Base):
    __tablename__ = "claims"

    id: Mapped[str] = mapped_column(String(40), primary_key=True)
    report_id: Mapped[str] = mapped_column(ForeignKey("reports.id"), index=True)
    # The claim as the API returns it. It does not change once it is stored.
    data: Mapped[dict] = mapped_column(JSON)


class Job(Base):
    __tablename__ = "jobs"

    id: Mapped[str] = mapped_column(String(40), primary_key=True)
    report_id: Mapped[str] = mapped_column(ForeignKey("reports.id"), index=True)
    owner_id: Mapped[str] = mapped_column(String(100))
    kind: Mapped[str] = mapped_column(String(20))
    status: Mapped[str] = mapped_column(String(20))
    done: Mapped[int]
    total: Mapped[int]
    error: Mapped[dict | None] = mapped_column(JSON)
    # False until the job's message is on the queue. The worker sends what is still waiting.
    sent: Mapped[bool]
    # Of the request that started the job, so the worker's log lines can be found from the reply the caller got.
    correlation_id: Mapped[str] = mapped_column(String(40))
    created_at: Mapped[datetime]
    updated_at: Mapped[datetime]
    report: Mapped[Report] = relationship()

    @property
    def progress(self):
        return {"done": self.done, "total": self.total}

    @property
    def widgets(self):
        """The state of each widget of the report, for the progress view."""
        return [{"widget_id": widget.id, "state": widget.state, "stage": None}
                for page in self.report.pages for widget in page.widgets]
