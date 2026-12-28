"""The database: one engine for the process, a session per request, and the tables."""
import secrets
import time
from datetime import UTC, datetime
from typing import Annotated

from fastapi import Depends
from sqlalchemy import JSON, ForeignKey, LargeBinary, String, Text, create_engine, inspect, select, text, update
from sqlalchemy.exc import DBAPIError
from sqlalchemy.orm import DeclarativeBase, Mapped, Session, mapped_column, relationship, sessionmaker

from app.settings import settings

# A connection the database closed while it sat idle is replaced before use.
engine = create_engine(settings.database_url, pool_pre_ping=True)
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
    """Tables are created at start. A table made by older code gets the columns it lacks when they may be empty
    (they are added); a missing column that must hold a value stops the start."""
    found = inspect(engine)
    for table in Base.metadata.sorted_tables:
        if found.has_table(table.name):
            have = {column["name"] for column in found.get_columns(table.name)}
            for column in table.columns:
                if column.name in have:
                    continue
                if not column.nullable:
                    raise SystemExit(f"Table {table.name} lacks {column.name}. The database was made by older code. "
                                     "Move it aside and start again.")
                kind = column.type.compile(engine.dialect)
                try:
                    with engine.begin() as connection:
                        connection.execute(text(f'ALTER TABLE {table.name} ADD {column.name} {kind}'))
                except DBAPIError:
                    # The API and the worker start together, and the other one may have added it a moment before.
                    if column.name not in {one["name"] for one in inspect(engine).get_columns(table.name)}:
                        raise


def wait_for_tables(engine, patience: float = 60) -> None:
    """The API makes the tables. A worker that is up before it waits for them."""
    until = time.monotonic() + patience
    while missing := [table.name for table in Base.metadata.sorted_tables if not inspect(engine).has_table(table.name)]:
        if time.monotonic() > until:
            raise SystemExit(f"The database has no table {missing[0]}. Start the API first: it makes the tables.")
        time.sleep(0.5)


class Base(DeclarativeBase):
    pass


def touch(session, report: "Report", **changed) -> None:
    """A job's own write to the row of its report: the time, and the status when it changes.

    It leaves row_version alone. An edit the author saves while a job runs does not make the job fail, and a job
    does not make the author's next save stale.
    """
    session.execute(update(Report).where(Report.id == report.id).values(updated_at=now(), **changed))


def cancelled(session, job: "Job") -> bool:
    """True once the author has stopped the job."""
    return session.scalar(select(Job.status).where(Job.id == job.id)) == "cancelled"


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
    # The ID of the page and of the section each widget is on, by its ID. See Place in app/schemas.py.
    places: Mapped[dict | None] = mapped_column(JSON)
    # The address of each page of the canvas, by the ID of the page.
    page_paths: Mapped[dict | None] = mapped_column(JSON)
    # What the author chose for the application the report is published as. See AppSettings in app/schemas.py.
    settings: Mapped[dict | None] = mapped_column(JSON)
    # Set when the author deleted the report. It stays for the undo.
    deleted_at: Mapped[datetime | None]
    pages: Mapped[list["Page"]] = relationship(order_by="Page.position", cascade="all, delete-orphan")
    claim_rows: Mapped[list["Claim"]] = relationship(cascade="all, delete-orphan")
    versions: Mapped[list["Version"]] = relationship(order_by="Version.number", cascade="all, delete-orphan")

    # Every update adds one to row_version and fails if another writer changed the row in between.
    __mapper_args__ = {"version_id_col": row_version}

    @property
    def owner(self):
        return {"id": self.owner_id, "name": self.owner_name}

    @property
    def verified(self):
        """How many of the numbers in the widgets on show passed the check. None before anything is filled."""
        counts = [widget.verified for page in self.pages for widget in page.widgets
                  if widget.verified and widget.state != "hidden"]
        return {key: sum(count[key] for count in counts) for key in ("n", "m")} if counts else None

    @property
    def source_rows(self):
        """The claims that came from the source. A text is written from these, and never from a figure that was worked out from them."""
        return [row for row in self.claim_rows if not row.data.get("calculation")]

    @property
    def claims(self):
        """Each claim of the source in short, enough to label a number without another call."""
        return {row.id: {"id": row.id, "value": claim["value"], "unit": claim["unit"]["name"],
                         "indicator": claim["indicator"]["name"], "economy": claim["economy"]["name"],
                         "period": claim["period"], "source": claim["source"]["name"]}
                for row in self.source_rows for claim in [row.data]}

    @property
    def current_version(self):
        return self.versions[-1] if self.versions else None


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
    # What the generate job is doing with the widget right now: "claims", "write" or nothing.
    stage: Mapped[str | None] = mapped_column(String(20))
    # Set by the verifier: {"n": numbers that match their claim, "m": numbers shown}.
    verified: Mapped[dict | None] = mapped_column(JSON)
    # What stands out, in a sentence or two: {"children": text and numbers, "origin": who wrote it}.
    insight: Mapped[dict | None] = mapped_column(JSON)
    # Layout only, and never a new version of the widget: {"width_px", "height_px", "page_break_before",
    # "row_break_before", "sections"}.
    layout: Mapped[dict | None] = mapped_column(JSON)
    # Which section of the report a text is (app/structure.py): {"id", "title", "about", "covers", "from"}. None for any other widget.
    section: Mapped[dict | None] = mapped_column(JSON)
    # What the widget shows in place of the figures of an element, worked out from them, by the ID of the element (app/compute.py).
    computed: Mapped[dict | None] = mapped_column(JSON)
    proposals: Mapped[list["Proposal"]] = relationship(order_by="Proposal.created_at", cascade="all, delete-orphan")

    @property
    def computations(self):
        return [{"element_id": element, **one} for element, one in self.computed.items()] if self.computed else None

    @property
    def proposal(self):
        """The proposal that waits for a yes or a no, if there is one."""
        return next((proposal for proposal in self.proposals if proposal.status == "pending"), None)


class Proposal(Base):
    """What the AI model made of one widget when the author asked for a change. Kept whether accepted or not."""
    __tablename__ = "proposals"

    id: Mapped[str] = mapped_column(String(40), primary_key=True)
    widget_id: Mapped[str] = mapped_column(ForeignKey("widgets.id"), index=True)
    report_id: Mapped[str] = mapped_column(ForeignKey("reports.id"), index=True)
    instruction: Mapped[str] = mapped_column(String(1000))
    status: Mapped[str] = mapped_column(String(20))
    # The row_version of the widget the proposal was made from. Accepting fails once the widget has moved on.
    based_on: Mapped[int]
    # Each of the three is what would replace the widget's own. None leaves that part as it is.
    title: Mapped[str | None] = mapped_column(String(200))
    content: Mapped[dict | None] = mapped_column(JSON)
    insight: Mapped[dict | None] = mapped_column(JSON)
    verified: Mapped[dict | None] = mapped_column(JSON)
    created_at: Mapped[datetime]
    decided_at: Mapped[datetime | None]


class Claim(Base):
    __tablename__ = "claims"

    id: Mapped[str] = mapped_column(String(40), primary_key=True)
    report_id: Mapped[str] = mapped_column(ForeignKey("reports.id"), index=True)
    # The claim as the API returns it. It does not change once it is stored.
    data: Mapped[dict] = mapped_column(JSON)
    # Set by the verifier once a widget shows the claim.
    verdict: Mapped[dict | None] = mapped_column(JSON)


class Version(Base):
    """The report as it was at one moment. It is written once and never changed."""
    __tablename__ = "versions"

    id: Mapped[str] = mapped_column(String(40), primary_key=True)
    report_id: Mapped[str] = mapped_column(ForeignKey("reports.id"), index=True)
    number: Mapped[int]
    event: Mapped[str] = mapped_column(String(40))
    created_at: Mapped[datetime]
    verified: Mapped[dict | None] = mapped_column(JSON)
    # {"report": the report as the API returned it, "claims": every claim in full}
    snapshot: Mapped[dict] = mapped_column(JSON)
    check_runs: Mapped[list["CheckRun"]] = relationship(order_by="CheckRun.created_at", cascade="all, delete-orphan")

    @property
    def checks(self):
        """The last run of the governance checks in short. None when none was run."""
        if not self.check_runs:
            return None
        last = self.check_runs[-1]
        return {"run_id": last.id, "decision": last.decision, **last.counts}


class CheckRun(Base):
    """One run of the governance checks on one version: the rules in force and what they found."""
    __tablename__ = "check_runs"

    id: Mapped[str] = mapped_column(String(40), primary_key=True)
    version_id: Mapped[str] = mapped_column(ForeignKey("versions.id"), index=True)
    report_id: Mapped[str] = mapped_column(ForeignKey("reports.id"), index=True)
    rules_version: Mapped[int]
    # Whether a blocking finding stopped exports when the run was made.
    enforced: Mapped[bool]
    # pass, or fail when a finding is blocking
    decision: Mapped[str] = mapped_column(String(10))
    findings: Mapped[list] = mapped_column(JSON)
    created_at: Mapped[datetime]

    @property
    def counts(self):
        return {severity: sum(found["severity"] == severity for found in self.findings)
                for severity in ("blocking", "warn", "info")}


class Suggestion(Base):
    """What the AI model suggested adding to a report in one run. Each run adds a row, and the last one is shown."""
    __tablename__ = "suggestions"

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    report_id: Mapped[str] = mapped_column(ForeignKey("reports.id"), index=True)
    job_id: Mapped[str] = mapped_column(String(40))
    items: Mapped[list] = mapped_column(JSON)
    created_at: Mapped[datetime]


class Usage(Base):
    """The ledger: one row for each call to the AI model. Rows are added and never changed."""
    __tablename__ = "usage_ledger"

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    user_id: Mapped[str] = mapped_column(String(100), index=True)
    report_id: Mapped[str] = mapped_column(String(40), index=True)
    job_id: Mapped[str] = mapped_column(String(40))
    # Set when the job worked on one widget.
    widget_id: Mapped[str | None] = mapped_column(String(40))
    model: Mapped[str] = mapped_column(String(100))
    tokens_in: Mapped[int]
    tokens_out: Mapped[int]
    seconds: Mapped[float]
    created_at: Mapped[datetime]


class Switch(Base):
    """Every change to the switch that stops new AI work. The last row is the state now."""
    __tablename__ = "ai_switch"

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    stopped: Mapped[bool]
    reason: Mapped[str | None] = mapped_column(String(300))
    changed_by: Mapped[str] = mapped_column(String(100))
    changed_at: Mapped[datetime]


class Export(Base):
    """One version made into a file."""
    __tablename__ = "exports"

    id: Mapped[str] = mapped_column(String(40), primary_key=True)
    report_id: Mapped[str] = mapped_column(ForeignKey("reports.id"), index=True)
    version_id: Mapped[str] = mapped_column(ForeignKey("versions.id"))
    # queued, ready or failed
    status: Mapped[str] = mapped_column(String(20))
    # The name in the file store, and the name the download carries.
    name: Mapped[str] = mapped_column(String(100))
    file_name: Mapped[str] = mapped_column(String(250))
    size: Mapped[int | None]
    created_at: Mapped[datetime]
    # pdf, html, docx or pptx. An export made before formats existed has none and is a PDF.
    format: Mapped[str | None] = mapped_column(String(10))


class Job(Base):
    __tablename__ = "jobs"

    id: Mapped[str] = mapped_column(String(40), primary_key=True)
    report_id: Mapped[str] = mapped_column(ForeignKey("reports.id"), index=True)
    owner_id: Mapped[str] = mapped_column(String(100))
    # The column keeps the name it had, so no database has to change.
    type: Mapped[str] = mapped_column("kind", String(20))
    status: Mapped[str] = mapped_column(String(20))
    done: Mapped[int]
    total: Mapped[int]
    error: Mapped[dict | None] = mapped_column(JSON)
    # False until the job's message is on the queue. The worker sends what is still waiting.
    sent: Mapped[bool]
    # Of the request that started the job, so the worker's log lines can be found from the reply the caller got.
    correlation_id: Mapped[str] = mapped_column(String(40))
    # Set when the job works on one widget and not on the whole report.
    widget_id: Mapped[str | None] = mapped_column(String(40))
    # What the author asked the AI model for, if anything.
    instruction: Mapped[str | None] = mapped_column(String(1000))
    # Set when the job makes a file.
    export_id: Mapped[str | None] = mapped_column(String(40))
    # What the job did, step by step (app/steps.py). None for a job made before steps were kept.
    step_rows: Mapped[list | None] = mapped_column(JSON)
    # Local queue: True while a worker has the job in its hands, which can be a moment longer than it is running: a job
    # that was cancelled still has to stop. No other worker takes a job of the same report meanwhile.
    held: Mapped[bool | None]
    created_at: Mapped[datetime]
    updated_at: Mapped[datetime]
    report: Mapped[Report] = relationship()

    @property
    def steps(self):
        return self.step_rows or []

    @property
    def progress(self):
        return {"done": self.done, "total": self.total}

    @property
    def widgets(self):
        """The state of each widget of the report, for the progress view."""
        return [{"widget_id": widget.id, "state": widget.state, "stage": widget.stage}
                for page in self.report.pages for widget in page.widgets]


class QueryClaim(Base):
    """A claim made by a data query (POST /data/query), which belongs to no report. It does not change once stored."""
    __tablename__ = "query_claims"

    id: Mapped[str] = mapped_column(String(40), primary_key=True)
    owner_id: Mapped[str] = mapped_column(String(100), index=True)
    query_id: Mapped[str] = mapped_column(String(40), index=True)
    data: Mapped[dict] = mapped_column(JSON)
    created_at: Mapped[datetime]


class SourceReply(Base):
    """A reply of Data360 kept for a day, for every author and every process: a request that was read before needs no call, and
    a large one that failed half way goes on where it stopped (app/data360.py)."""
    __tablename__ = "source_replies"

    # The hash of the tool and its arguments.
    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    tool: Mapped[str] = mapped_column(String(100))
    # The reply and the time Data360 gave it.
    data: Mapped[dict] = mapped_column(JSON)
    created_at: Mapped[datetime] = mapped_column(index=True)


class SourceTurn(Base):
    """One row: the earliest time, in seconds, of the next call to Data360. The API and the workers take turns with it."""
    __tablename__ = "source_turns"

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=False)
    next_at: Mapped[float]


class DeletedWidget(Base):
    """A widget taken off its page, kept so that Undo can put it back."""
    __tablename__ = "deleted_widgets"

    id: Mapped[str] = mapped_column(String(40), primary_key=True)
    page_id: Mapped[str] = mapped_column(String(40), index=True)
    report_id: Mapped[str] = mapped_column(String(40), index=True)
    position: Mapped[int]
    # The columns of the widget row.
    data: Mapped[dict] = mapped_column(JSON)
    deleted_at: Mapped[datetime]


class Chat(Base):
    __tablename__ = "chats"

    id: Mapped[str] = mapped_column(String(40), primary_key=True)
    owner_id: Mapped[str] = mapped_column(String(100), index=True)
    title: Mapped[str] = mapped_column(String(200))
    archived: Mapped[bool]
    report_id: Mapped[str | None] = mapped_column(String(40))
    document_id: Mapped[str | None] = mapped_column(String(40))
    created_at: Mapped[datetime]
    updated_at: Mapped[datetime]
    # Set when the author deleted the chat. It stays for the undo.
    deleted_at: Mapped[datetime | None]
    messages: Mapped[list["Message"]] = relationship(order_by="Message.number", cascade="all, delete-orphan")


class Message(Base):
    __tablename__ = "messages"

    id: Mapped[str] = mapped_column(String(40), primary_key=True)
    chat_id: Mapped[str] = mapped_column(ForeignKey("chats.id"), index=True)
    number: Mapped[int]
    role: Mapped[str] = mapped_column(String(10))
    at: Mapped[datetime]
    text: Mapped[str] = mapped_column(Text)
    # An assistant message only: streaming, done, stopped or failed.
    status: Mapped[str | None] = mapped_column(String(10))
    # question, quotes, request, widgets, added, error
    body: Mapped[dict | None] = mapped_column(JSON)
    # Set when "Clear the chat" removed the message.
    cleared: Mapped[bool] = mapped_column(default=False)


class Document(Base):
    """A file the author uploaded. Its text is internal: it stays in this database and is searched here."""
    __tablename__ = "documents"

    id: Mapped[str] = mapped_column(String(40), primary_key=True)
    owner_id: Mapped[str] = mapped_column(String(100), index=True)
    name: Mapped[str] = mapped_column(String(250))
    type: Mapped[str] = mapped_column(String(10))
    size_bytes: Mapped[int]
    # processing, ready or failed
    status: Mapped[str] = mapped_column(String(12))
    failure_code: Mapped[str | None] = mapped_column(String(30))
    # One entry for each page of a PDF, one for the whole of any other file.
    pages: Mapped[list | None] = mapped_column(JSON)
    created_at: Mapped[datetime]
    deleted_at: Mapped[datetime | None]


class Image(Base):
    """A picture of an image widget."""
    __tablename__ = "images"

    id: Mapped[str] = mapped_column(String(40), primary_key=True)
    owner_id: Mapped[str] = mapped_column(String(100), index=True)
    type: Mapped[str] = mapped_column(String(20))
    width: Mapped[int]
    height: Mapped[int]
    size_bytes: Mapped[int]
    data: Mapped[bytes] = mapped_column(LargeBinary)
    created_at: Mapped[datetime]
    deleted_at: Mapped[datetime | None]
