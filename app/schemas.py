"""The payload models: the API contract in code."""
from datetime import date, datetime
from typing import Annotated, Literal

from pydantic import AfterValidator, BaseModel, ConfigDict, Field, PlainSerializer, StringConstraints, field_validator, model_serializer, model_validator
from pydantic_core import PydanticCustomError

from app import ids

Timestamp = Annotated[datetime, PlainSerializer(lambda t: t.strftime("%Y-%m-%dT%H:%M:%SZ"), return_type=str)]
ReportStatus = Literal["intake", "planning", "outline", "generating", "draft", "finalised"]


class Model(BaseModel):
    """A field that is not in the contract is an error, in a request and in a config file."""
    model_config = ConfigDict(extra="forbid")


class Sent(BaseModel):
    """A request that sends a whole object back. Only the fields named here are read."""
    model_config = ConfigDict(extra="ignore")


class User(Model):
    id: str
    name: str
    email: str
    roles: list[str]


class WidgetRecipe(Model):
    type: Literal["kpi", "narrative", "chart", "table", "map", "image"]
    width: Literal["full", "half", "third"]


class PageRecipe(Model):
    title: Annotated[str, StringConstraints(min_length=1, max_length=200)]
    columns: int = Field(ge=1, le=3)
    widgets: list[WidgetRecipe]


class ReportType(Model):
    """A kind of report and the pages a report of that kind starts with. A page with no widget starts empty."""
    id: str
    name: str
    enabled: bool
    min_economies: int = Field(1, ge=1)
    pages: list[PageRecipe] = Field(min_length=1)


class Source(Model):
    """A data source, and the module that speaks to it."""
    id: str
    name: str
    module: str
    enabled: bool


class ReportSection(Model):
    """A section offered for a report: a part of the document that is written around the widgets."""
    id: str
    title: str
    about: str
    # Before the widgets or after them, when the author does not say.
    place: Literal["front", "back"]
    # Chosen already in a form nobody has changed.
    suggested: bool


class Persona(Model):
    id: str
    version: int
    name: str
    audience: str
    tone: str
    length: str
    outline: list[str]


class PersonaRef(Model):
    id: str
    version: int


class IndicatorRef(Model):
    source: str = "data360"
    database: str
    id: str


class Period(Model):
    from_: int = Field(alias="from")
    to: int
    # The first and the last month, when the request names months. Left out, whole years.
    from_month: int | None = Field(None, ge=1, le=12)
    to_month: int | None = Field(None, ge=1, le=12)

    @field_validator("to")
    @classmethod
    def not_before_the_first_year(cls, to, info):
        if "from_" in info.data and to < info.data["from_"]:
            raise PydanticCustomError("period_order", "The last year cannot be before the first year.")
        return to

    @model_validator(mode="after")
    def not_before_the_first_month(self):
        if self.from_ == self.to and self.from_month and self.to_month and self.to_month < self.from_month:
            raise PydanticCustomError("period_order", "The last month cannot be before the first month.")
        return self

    @model_serializer(mode="wrap")
    def without_months(self, make):
        # A period in years is written with its two years alone.
        return {key: value for key, value in make(self).items() if value is not None or not key.endswith("_month")}


# What one text of several in a widget is about: what stands out, how it moved, or how the economies differ.
Topic = Literal["findings", "trend", "comparison"]


class Element(Model):
    """One part of a widget the author built. A chart names its style, and a key figure how many figures it shows."""
    type: Literal["kpi", "narrative", "chart", "table", "map", "image"]
    chart_type: Literal["line", "bar", "area", "pie", "scatter"] | None = None
    figures: Literal["one", "all"] | None = None
    # A text only. Left out, it says what the data show, as a text beside a chart does.
    topic: Topic | None = None
    # In the same row as the element before it, side by side. Left out, it starts a row of its own.
    beside: bool | None = None
    # What this element shows, when it is not the indicator of the widget: a widget can mix indicators.
    indicator: IndicatorRef | None = None


# The most elements side by side in one row.
MOST_BESIDE = 3


def shows_something(elements: list[Element]) -> list[Element]:
    if len(elements) > 1 and all(element.type == "image" for element in elements):
        raise PydanticCustomError("only_images", "Add an element that shows data or text.")
    if elements and elements[0].beside:
        raise PydanticCustomError("first_beside", "The first element starts a row: it cannot be beside another.")
    row = 0
    for element in elements:
        row = row + 1 if element.beside else 1
        if row > MOST_BESIDE:
            raise PydanticCustomError("too_many_beside", f"A row holds at most {MOST_BESIDE} elements.")
    return elements


# The parts of one widget, top to bottom.
Elements = Annotated[list[Element], Field(min_length=1, max_length=6), AfterValidator(shows_something)]


class WidgetLayout(Sent):
    """Layout only: it makes no new version of a widget. Sizes are in canvas units."""
    width_px: int | None = Field(None, ge=100, le=4000)
    height_px: int | None = Field(None, ge=100, le=4000)
    page_break_before: bool | None = None
    row_break_before: bool | None = None
    # The order and the format of the parts of a widget: title, description, content, source.
    sections: list[Annotated[str, StringConstraints(max_length=30)]] | None = Field(None, max_length=10)


class WidgetChoice(Model):
    """A widget the author built in the guided form. Its elements share one title, and one indicator unless they name their own."""
    title: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=200)] | None = None
    width: Literal["full", "half", "third"] = "half"
    elements: Elements
    # One of the indicators of the request. Left out, the next one in turn.
    indicator: IndicatorRef | None = None
    layout: WidgetLayout | None = None


class PageOfWidgets(Model):
    """A page of the guided form made of widgets the author built, in place of a template."""
    title: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=200)] | None = None
    layout: Literal["one-column", "two-columns", "three-columns"] = "one-column"
    widgets: list[WidgetChoice] = Field(min_length=1, max_length=20)


class PageChoice(Model):
    """A page the author picked in the guided form: a template of config/page-templates.json and one of its layouts."""
    template: str
    layout: str = "one-column"


class SectionChoice(Model):
    """A section of the report: one of GET /config/report-sections, or one of the author's own, whose ID starts with own-.
    findings marks the place of the widgets."""
    id: Annotated[str, StringConstraints(pattern=r"^[a-z0-9-]{1,40}$")]
    # Left out, the title of the configuration. A section of the author's own names one.
    title: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=120, pattern=r"^[^\n]*$")] | None = None
    # What the section should cover, in the author's words.
    about: Annotated[str, StringConstraints(strip_whitespace=True, max_length=500)] | None = None


def sections_fit(sections: list[SectionChoice] | None) -> list[SectionChoice] | None:
    named = [section.id for section in sections or []]
    if len(set(named)) < len(named):
        raise PydanticCustomError("section_twice", "Name each section once.")
    for section in sections or []:
        if section.id.startswith("own-") and not section.title:
            raise PydanticCustomError("section_title", "Give a section of your own a title.")
    return sections


Sections = Annotated[list[SectionChoice], Field(max_length=16), AfterValidator(sections_fit)]


class IntakeBase(Model):
    """The request of a report as it is stored and read. A cleared request has no economy, so nothing is required of it here."""
    request: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=2000)]
    report_type: str
    persona: PersonaRef
    # The role in the author's own words, when it is none of the personas.
    role: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=200)] | None = None
    audience: str
    tone: str
    length: str
    economies: list[str] = Field(max_length=50)
    indicators: list[IndicatorRef] = Field(max_length=50)
    period: Period
    # The source chips chosen (GET /config/sources). Empty: no choice was made.
    sources: list[str] = Field([], max_length=10)
    # True when the report is meant to leave the organisation. A source that is internal then cannot be chosen.
    external_publishing: bool = False
    # The pages picked in the guided form. null: the plan follows the report type.
    pages: list[PageChoice | PageOfWidgets] | None = Field(None, max_length=30)
    # The sections written around the widgets, in order. Left out: the report is its widgets alone.
    sections: Sections | None = None

    @model_serializer(mode="wrap")
    def without_empty(self, make):
        return {key: value for key, value in make(self).items() if key not in ("role", "sections") or value is not None}

    @field_validator("report_type")
    @classmethod
    def hyphens_are_underscores(cls, report_type):
        # The front end writes comparative-analysis where the configuration has comparative_analysis.
        return report_type.replace("-", "_")


class Intake(IntakeBase):
    """The request of a report as it is sent: the checks that a new or changed request must pass."""

    @field_validator("economies")
    @classmethod
    def at_least_one_economy(cls, economies):
        if not economies:
            raise PydanticCustomError("no_economy", "Pick at least one economy.")
        if len(set(economies)) < len(economies):
            raise PydanticCustomError("economy_twice", "Name each economy once.")
        return economies

    @field_validator("indicators")
    @classmethod
    def each_indicator_once(cls, indicators):
        # The plan makes a key figure, a chart and a table for each indicator, so one named twice would show twice.
        named = [(one.source, one.database, one.id) for one in indicators]
        if len(set(named)) < len(named):
            raise PydanticCustomError("indicator_twice", "Name each indicator once.")
        return indicators


class CreateReport(Model):
    title: Annotated[str, StringConstraints(strip_whitespace=True, max_length=200)] | None = None
    intake: Intake


class Owner(Model):
    id: str
    name: str


class Verified(Model):
    n: int
    m: int


class VersionRef(Model):
    id: str
    number: int
    event: str


class CheckSummary(Model):
    run_id: str
    decision: Literal["pass", "fail"]
    blocking: int
    warn: int
    info: int


class Version(VersionRef):
    created_at: Timestamp
    verified: Verified | None
    checks: CheckSummary | None = None


class VersionDetail(Version):
    """One version with the report as it was, and the claims it was written from."""
    report: dict
    claims: list[dict]


class WidgetVersion(Model):
    version: VersionRef
    created_at: Timestamp
    widget: dict


class Finding(Model):
    rule: str
    severity: Literal["info", "warn", "blocking"]
    message: str
    widget_id: str | None
    claim_id: str | None


class CheckRun(Model):
    id: str
    version_id: str
    rules_version: int
    enforced: bool
    decision: Literal["pass", "fail"]
    created_at: Timestamp
    counts: dict[str, int]
    findings: list[Finding]


class Rule(Model):
    id: str
    severity: Literal["info", "warn", "blocking"]
    title: str


class Checks(Model):
    version: int
    # Off: the checks report. On: a blocking finding stops the export of the version.
    enforce: bool
    rules: list[Rule]


class Proposal(Model):
    """What the AI model made of a widget on request. title, content and insight are null where nothing would change."""
    id: str
    widget_id: str
    instruction: str
    status: Literal["pending", "accepted", "rejected"]
    title: str | None
    content: dict | None
    insight: dict | None
    verified: Verified | None
    created_at: Timestamp
    decided_at: Timestamp | None


class IndicatorPlan(IndicatorRef):
    name: str


class WidgetPlan(Model):
    indicator: IndicatorPlan
    economies: list[str]
    period: Period


class PlannedElement(Element):
    # Its own for good: it stays when the elements move or are filled again.
    id: str | None = None
    indicator: IndicatorPlan | None = None


class BuiltPlan(WidgetPlan):
    """The plan of a widget the author built: what it shows, and its elements."""
    elements: list[PlannedElement]


class SectionOfReport(Model):
    id: str
    title: str
    about: str | None = None
    # What the editor of the report asked its writer to cover.
    covers: str | None = None
    # The widgets on show when it was written. Others on show now: the text is older than the report. null: not written yet.
    from_: list[str] | None = Field(None, alias="from")


class Named(Model):
    id: str
    name: str


class Coded(Model):
    code: str
    name: str


Operation = Literal["add", "subtract", "average", "minimum", "maximum", "growth", "share", "rank"]


class ComputedPoint(Model):
    year: int
    # As the source has it, 2023 or 2023-Q4. A result over several periods has the first and the last: 2019/2023.
    period: str
    value: float
    claim: str
    display: str
    verified: bool


class ComputedSeries(Model):
    id: str
    # null for the one result of all the economies together.
    name: str | None
    economy: Coded | None
    points: list[ComputedPoint]


class LeftOut(Model):
    period: str
    series: list[str]
    reason: Literal["no-value", "covers-less", "base-not-positive"]


class Note(Model):
    code: Literal["rates-added", "includes-group"]
    text: str


class Computation(Model):
    """Figures worked out from other figures by a fixed operation, with everything needed to do it again."""
    id: str
    type: Literal["computation"]
    operation: Operation
    across: Literal["series", "periods"]
    over: Literal["year", "whole"] | None
    order: Literal["highest", "lowest"] | None
    first: Named | None
    second: Named | None
    # How the author has it drawn. null: as fits.
    chart: Literal["bar", "line", "table"] | None
    unit: Coded
    method: str
    # The series and the periods it was worked out from.
    of: list[Named]
    periods: list[str]
    series: list[ComputedSeries]
    missing: list[LeftOut]
    notes: list[Note]
    inputs: list[str]
    citation: str


class WidgetComputation(Computation):
    element_id: str


class Widget(Model):
    id: str
    # combined: several elements in one widget. Its content is {"elements": [{"id", "type", "content"}]}.
    type: Literal["kpi", "narrative", "chart", "table", "map", "image", "combined"]
    title: str
    state: Literal["planned", "generating", "failed", "draft", "finalised", "hidden"]
    width: Literal["full", "half", "third"]
    row_version: int
    schema_version: int
    source_line: str | None = None
    verified: Verified | None = None
    failure: dict | None = None
    plan: BuiltPlan | WidgetPlan | None = None
    content: dict | None = None
    insight: dict | None = None
    proposal: Proposal | None = None
    # Layout only: width_px, height_px, page_break_before, row_break_before, sections. It makes no new version.
    layout: dict | None = None
    # Which section of the report this text is. Left out for any other widget.
    section: SectionOfReport | None = None
    # What it shows in place of the figures of an element. Left out for a widget without one.
    computations: list[WidgetComputation] | None = None

    @model_serializer(mode="wrap")
    def as_shown(self, make):
        # Each element and each series has an ID, also in a widget made before they did.
        return {key: value for key, value in ids.identified(make(self)).items() if key not in ("section", "computations") or value is not None}


class Page(Model):
    id: str
    title: str
    columns: int
    widgets: list[Widget]


class ReportSummary(Model):
    id: str
    title: str
    status: ReportStatus
    updated_at: Timestamp
    verified: Verified | None = None


class Place(Sent):
    """Where a widget is on the canvas: the IDs of its page and of its section, which is a row of widgets. The canvas works both
    out from the widgets, so it keeps their IDs here, and a page that moves stays the same page (owner request 2026-12-24)."""
    page_id: str = Field(pattern=r"^pag_[A-Za-z0-9_]{1,60}$")
    section_id: str = Field(pattern=r"^sec_[A-Za-z0-9_]{1,60}$")


PageId = Annotated[str, StringConstraints(pattern=r"^pag_[A-Za-z0-9_]{1,60}$")]
# An address inside the application, such as /gdp-per-capita. The product that shows the report puts its own address before it.
PagePath = Annotated[str, StringConstraints(max_length=80, pattern=r"^/[a-z0-9]+(-[a-z0-9]+)*$")]


class Places(Sent):
    places: dict[str, Place] = Field(max_length=1000)
    # Left out, the addresses stay as they are.
    page_paths: dict[PageId, PagePath] | None = Field(None, max_length=1000)

    @field_validator("page_paths")
    @classmethod
    def one_page_each(cls, paths):
        if paths and len(set(paths.values())) < len(paths):
            raise PydanticCustomError("same_path", "Two pages cannot have the same address.")
        return paths


class AppTheme(Model):
    name: Literal["ocean", "forest", "plum"]
    mode: Literal["light", "dark"]


class AppSettings(Model):
    """The settings of the report as an application of its own (owner request 2026-12-24). Only what the author chose: one that
    is null follows the default of the workbench. A key, a token or a password is never a setting."""
    theme: AppTheme | None = None
    # The language of the texts, which are written in English.
    language: Literal["en"] | None = None
    # The page that opens first. null: the first one.
    start_page: PageId | None = None
    # fixed: the figures as they were when it was published. live: read from the source again.
    data: Literal["fixed", "live"] | None = None

    @model_validator(mode="before")
    @classmethod
    def without_number_format(cls, sent):
        # It was a setting for a short while (taken out by the owner, 2026-12-24). A report saved with it still opens.
        return {k: v for k, v in sent.items() if k != "number_format"} if isinstance(sent, dict) else sent


class Report(Model):
    id: str
    title: str
    status: ReportStatus
    row_version: int
    created_at: Timestamp
    updated_at: Timestamp
    owner: Owner
    intake: IntakeBase
    verified: Verified | None = None
    current_version: VersionRef | None = None
    pages: list[Page] = []
    claims: dict = {}
    places: dict[str, Place] | None = None
    page_paths: dict[str, str] | None = None
    settings: AppSettings | None = None


class EconomyMatch(Coded):
    is_group: bool
    score: int
    # The economies of a group. null for an economy, and for a group that Data360 did not expand.
    members: list[Coded] | None = None


class YearSpan(Model):
    from_: int = Field(alias="from")
    to: int


class IndicatorMatch(Model):
    database: Named
    id: str
    name: str
    # The start of Data360's definition, cut short.
    description: str | None = None
    # null in a search: Data360 gives the unit in the metadata of one indicator (GET /indicators/{database}/{id}).
    unit: str | None = None
    periodicity: str | None
    # The first and the last year with values, as Data360 writes them: "1960-2024".
    years: str | None
    # Whether the economy asked about has values. null when no economy was named.
    available: bool | None
    # The years the economy asked about has values for. null when no economy was named.
    available_years: YearSpan | None = None
    # The dimensions the indicator is split by (SEX, AGE ...). null when no economy was named.
    dimensions: list[str] | None = None


class ClaimSource(Named):
    version: str | None
    # database|indicator|economy|period
    source_row_id: str
    # The short hash Data360 gave the row. It is kept beside the claim's own ID and not used as one.
    mcp_claim_id: str | None = None


class Verdict(Model):
    status: str
    policy: dict
    verifier: dict
    checked_at: Timestamp


class ClaimCalculation(Model):
    computation_id: str
    operation: Operation
    # The claims it was worked out from. Each can be read with GET /claims/{id}.
    inputs: list[str]


class Claim(Model):
    """One value with what is needed to say where it came from."""
    id: str
    origin: str
    type: str
    value: str
    unit: Coded
    multiplier: int
    observation_status: str | None
    indicator: Named
    database: Named
    economy: Coded
    period: str
    disaggregations: dict
    source: ClaimSource
    retrieved_at: Timestamp
    fingerprint: str
    evidence_url: str
    api_url: str | None = None
    methodology: str | None
    license: str | None
    verdict: Verdict | None = None
    # Only on a figure that was calculated (origin calculated). Left out for a value of the source.
    calculation: ClaimCalculation | None = None

    _typed = model_validator(mode="before")(ids.typed)

    @model_serializer(mode="wrap")
    def as_shown(self, make):
        return {key: value for key, value in make(self).items() if key != "calculation" or value is not None}


class WidgetRef(Sent):
    id: str


class PageRef(Sent):
    id: str
    widgets: list[WidgetRef] = Field(max_length=200)


class PageEdit(Sent):
    title: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=200)] | None = None
    columns: int | None = Field(None, ge=1, le=3)
    # Where the page goes in the report, counted from 0.
    position: int | None = Field(None, ge=0, le=200)


class ReportLayout(Sent):
    """The pages of the report in their new order."""
    pages: list[WidgetRef] = Field(max_length=200)


class NewPage(Sent):
    title: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=200)] = "New page"
    columns: int = Field(2, ge=1, le=3)
    before: str | None = Field(None, description="The ID of the page it goes before. Without it, the page goes after the last one.")


class Placed(Sent):
    id: str
    width: Literal["full", "half", "third"] | None = None
    layout: WidgetLayout | None = None


class WidgetPatch(Sent):
    """Layout and title of a widget. It touches no content, so it makes no new version and needs no row version."""
    title: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=200)] | None = None
    width: Literal["full", "half", "third"] | None = None
    layout: WidgetLayout | None = None


class LayoutEdit(Sent):
    title: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=200)] | None = None
    columns: int | None = Field(None, ge=1, le=3)
    widgets: list[Placed] | None = Field(None, max_length=200)


class OutlineEdit(Sent):
    row_version: int
    pages: list[PageRef] = Field(max_length=50)


class Text(Model):
    text: Annotated[str, StringConstraints(max_length=5000)]


class Number(Model):
    """A number in text. It names its claim. The server decides verified, whatever is sent."""
    claim: Annotated[str, StringConstraints(max_length=40)]
    display: Annotated[str, StringConstraints(max_length=40)]
    verified: bool = False


class Block(Model):
    # bullet and number are one line of a list each.
    type: Literal["paragraph", "heading", "bullet", "number"]
    children: list[Number | Text] = Field(max_length=500)


class TextStyle(Model):
    """The format of a text, for all of its words. What is left out is as every other text. The size is in canvas units."""
    size: int | None = Field(None, ge=8, le=96)
    family: Literal["sans", "serif", "mono"] | None = None
    bold: bool | None = None
    italic: bool | None = None
    align: Literal["start", "center", "end", "justify"] | None = None
    color: Literal["ink", "muted", "primary", "navy"] | None = None


class TextContent(Model):
    blocks: list[Block] = Field(max_length=200)
    style: TextStyle | None = None


class ChartEdit(Model):
    chart_type: str


class ImageEdit(Model):
    """The picture of an image widget: one of the author's uploads (POST /images), or none."""
    image_id: Annotated[str, StringConstraints(max_length=40)] | None = None
    alt: Annotated[str, StringConstraints(max_length=500)] = ""
    fit: Literal["contain", "cover"] = "contain"


class FiguresEdit(Model):
    figures: Literal["one", "all"]


class ElementEdit(Model):
    """A change to one element of a combined widget: its place, from 0, and what a widget of its type would take."""
    index: int = Field(ge=0)
    content: dict


class ElementSlot(Element):
    """One element of a widget whose elements change: the place, from 0, of an element it has now, or a new one."""
    index: int | None = Field(None, ge=0)


class ElementsEdit(Model):
    """The elements of a widget, top to bottom, as they should be. One that is kept keeps what it shows."""
    row_version: int
    elements: Annotated[list[ElementSlot], Field(min_length=1, max_length=6), AfterValidator(shows_something)]


class ElementsChanged(Model):
    """The widget with its new elements. job_id names the job that fills a new element with data, or is null."""
    widget: Widget
    job_id: str | None = None


class CombinedEdit(Model):
    elements: list[ElementEdit] = Field(max_length=6)


class Insight(Model):
    children: list[Number | Text] = Field(max_length=100)


class DraftEdit(Model):
    """What the author changed in one widget. A field that is left out stays as it is."""
    row_version: int
    title: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=200)] | None = None
    state: Literal["draft", "hidden"] | None = None
    # Text: {"blocks": [...]}. Chart: {"chart_type": ...}. Checked against the type of the widget.
    content: dict | None = None
    # null removes the insight.
    insight: Insight | None = None


Instruction = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=1000)]


class Assist(Model):
    instruction: Instruction


class NewWidget(Model):
    """A widget to add at the end of a page. by_hand makes an empty text for the author to write in."""
    page_id: str
    type: Literal["kpi", "narrative", "chart", "table", "map", "image", "combined"]
    # What a combined widget is made of. With one element it becomes a plain widget of that type.
    elements: Elements | None = None
    title: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=200)] | None = None
    width: Literal["full", "half", "third"] = "half"
    by_hand: bool = False
    # One of the report's indicators. Left out, the first one is used.
    indicator: IndicatorRef | None = None
    # What the AI model should make of it. Needs a model.
    instruction: Instruction | None = None
    # An image widget: {"image_id", "alt", "fit"}. It is ready at once and no job fills it.
    content: dict | None = None
    layout: WidgetLayout | None = None

    @model_validator(mode="after")
    def elements_go_with_combined(self):
        if (self.type == "combined") != (self.elements is not None):
            raise PydanticCustomError("elements", "Send elements with type combined, and only then.")
        return self


class Created(Model):
    widget: Widget
    job_id: str | None


class SectionsEdit(Model):
    """The sections a draft is to have, all of them, in order. rewrite: true writes the ones it has again as well."""
    sections: Sections
    rewrite: bool = False


class JobAccepted(Model):
    job_id: str


class SectionsAccepted(Model):
    report: Report
    # null when nothing is to be written.
    job_id: str | None


Color = Annotated[str, StringConstraints(pattern=r"^#[0-9a-fA-F]{6}$")]


class BrandFonts(Model):
    # Paths under config/. A file that is not there leaves the PDF in Helvetica.
    regular: str
    bold: str


class BrandColors(Model):
    bar: Color
    heading: Color
    text: Color
    muted: Color
    table_head: Color
    line: Color
    note_fill: Color
    note_line: Color
    chart_grid: Color
    chart_text: Color
    # One per series of a chart, in order.
    chart: list[Color] = Field(min_length=1)


class Brand(Model):
    """How an exported file looks."""
    name: Annotated[str, StringConstraints(min_length=1)]
    # A path under config/, or empty for no logo.
    logo: str
    # A line at the foot of every page, such as a classification. Empty prints the title and the version there.
    footer: str
    fonts: BrandFonts
    colors: BrandColors


class Limits(Model):
    version: int
    tokens_per_person_per_day: int = Field(gt=0)


class Spent(Model):
    calls: int
    tokens: int


class UsageToday(Spent):
    day: date
    cap: int
    ai_work_stopped: bool


class AiWork(Model):
    stopped: bool
    reason: str | None
    changed_by: str | None
    changed_at: Timestamp | None


class SwitchChange(Model):
    stopped: bool
    reason: str | None = Field(None, max_length=300)


class ExportAccepted(JobAccepted):
    export_id: str


class ExportRequest(Model):
    """The file to make of a version. Left out, a PDF."""
    format: Literal["pdf", "html", "docx", "pptx"] = "pdf"


class ExportOut(Model):
    id: str
    version_id: str
    status: Literal["queued", "ready", "failed"]
    format: Literal["pdf", "html", "docx", "pptx"]
    file_name: str
    size_bytes: int | None
    created_at: Timestamp


class Progress(Model):
    done: int
    total: int


class JobWidget(Model):
    widget_id: str
    state: str
    stage: str | None


class JobError(Model):
    code: str
    message: str


class Suggestion(Model):
    """A widget the AI model suggests adding, and why. type and indicator go to POST /widgets as they are."""
    type: Literal["kpi", "chart", "table"]
    indicator: IndicatorRef
    name: str
    reason: str


class Step(Model):
    """One thing the work did, listed as it happened."""
    id: int
    # source: a call to a data source. understand, plan, build, write and check: what is made of the answers.
    type: Literal["understand", "source", "plan", "build", "write", "check"]
    status: Literal["running", "done", "failed"]
    # The MCP tool of Data360 that was called.
    tool: str | None = None
    # What the step is about: an indicator, a search or the title of a widget.
    subject: str | None = None
    # Who wrote the words: the AI model, or the templates.
    by: Literal["model", "rules"] | None = None
    # live: answered now. kept: answered a moment ago. saved: from a reply saved earlier.
    source: Literal["live", "kept", "saved"] | None = None
    # Values, matches, widgets or figures, by the type of the step.
    count: int | None = None
    at: Timestamp | str
    ms: int | None = None

    _typed = model_validator(mode="before")(ids.typed)


class Job(Model):
    id: str
    type: Literal["plan", "generate", "sections", "assist", "suggest", "export"]
    status: Literal["queued", "running", "succeeded", "failed", "cancelled"]
    report_id: str
    widget_id: str | None = None
    export_id: str | None = None
    progress: Progress
    widgets: list[JobWidget] = []
    error: JobError | None = None
    steps: list[Step] = []
    created_at: Timestamp
    updated_at: Timestamp


class ChatLine(Model):
    role: Literal["user", "assistant"]
    text: Annotated[str, StringConstraints(max_length=4000)]


class ParseContext(Model):
    """The report a chat sits beside: its economies and years hold until the person names others."""
    economies: list[str] = []
    period: Period | None = None


class ParseRequest(Model):
    messages: list[ChatLine] = Field(min_length=1, max_length=50)
    context: ParseContext | None = None


class ReportTitle(Model):
    title: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=200)]


class CorrectRequest(Model):
    """Texts the author typed, each under a name of the caller's choice."""
    texts: dict[Annotated[str, StringConstraints(max_length=40)], Annotated[str, StringConstraints(max_length=2000)]] = Field(min_length=1, max_length=10)


class CorrectReply(Model):
    # False when no AI model read the texts. They then come back unchanged.
    available: bool
    texts: dict[str, str]
    # False when the text named request asks for something other than a data report. None when that was not judged.
    on_topic: bool | None = None
    # The type of report that suits the text named request, as the model reads it.
    report_type: Literal["country_profile", "comparative_analysis", "thematic_brief"] | None = None


class ParseEconomy(Model):
    code: str
    name: str


class FormElement(Model):
    """One element of a widget in the guided form. It names its indicator in words, as the form lists it."""
    type: Literal["kpi", "narrative", "chart", "table", "map", "image"]
    chart_type: Literal["line", "bar", "area", "pie", "scatter"] | None = None
    figures: Literal["one", "all"] | None = None
    topic: Topic | None = None
    indicator: Annotated[str, StringConstraints(max_length=300)] | None = None


class FormWidget(Model):
    # The form's own ID, which comes back unchanged. null: a new widget.
    id: Annotated[str, StringConstraints(max_length=1000)] | None = None
    title: Annotated[str, StringConstraints(max_length=200)] = ""
    elements: list[FormElement] = Field([], max_length=6)


class WidgetsPlan(Model):
    economies: list[ParseEconomy] = Field(max_length=50)
    indicators: list[Annotated[str, StringConstraints(max_length=300)]] = Field(max_length=10)
    period: Period | None = None
    widgets: list[FormWidget] = Field([], max_length=20)


class WidgetsRequest(WidgetsPlan):
    """The answers of the guided form, and what the author typed in the Widgets step."""
    text: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=1000)]
    # What the report is about, for the AI model.
    request: Annotated[str, StringConstraints(max_length=2000)] = ""


class DataHeld(Model):
    """How much data the form found for one indicator."""
    indicator: Annotated[str, StringConstraints(min_length=1, max_length=300)]
    values: int = Field(ge=0)
    economies: int = Field(ge=0)
    # Different years, quarters or months.
    years: int = Field(ge=0)


class SuggestionsRequest(Model):
    """The answers of the guided form, and how much data each of its indicators has."""
    request: Annotated[str, StringConstraints(max_length=2000)] = ""
    audience: Annotated[str, StringConstraints(max_length=300)] = ""
    economies: list[Annotated[str, StringConstraints(max_length=200)]] = Field(max_length=50)
    period: Period | None = None
    data: list[DataHeld] = Field(min_length=1, max_length=10)


class FormSuggestion(Model):
    # figures: key figures, charts and tables. text: several texts. map: a map with its values.
    theme: Literal["figures", "text", "map"]
    title: str
    elements: list[FormElement]


class SuggestionsReply(Model):
    # False when no model is set up, its use is stopped or it gave no usable answer. The form then suggests by its own rules.
    available: bool
    widgets: list[FormSuggestion]


class WidgetsReply(WidgetsPlan):
    # True when the AI model read the text.
    available: bool
    changed: bool
    # What was done, or what to type instead when nothing was.
    text: str


class ParseIndicator(Model):
    database_id: str
    id: str
    name: str


class ParseFields(Model):
    economies: list[ParseEconomy]
    indicators: list[ParseIndicator]
    period: Period | None


class ParseQuestion(Model):
    # economies, indicators or period
    topic: Literal["economies", "indicators", "period"]
    suggestions: list[str]
    # True when the last message added nothing readable, so the same question is asked again.
    unclear: bool


class Unresolved(Model):
    type: Literal["economy", "indicator"]
    name: str


class ParseReply(Model):
    complete: bool
    fields: ParseFields
    question: ParseQuestion | None = None
    # The topics the person left to the assistant.
    assumed: list[str] = []
    # The topics taken from the report the chat sits beside.
    from_report: list[str] = []
    # True when the years were cut to those that have values.
    limited: bool = False
    unresolved: list[Unresolved] = []


class IntakePatch(Model):
    request: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=2000)] | None = None
    report_type: str | None = None
    persona: PersonaRef | None = None
    role: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=200)] | None = None
    audience: str | None = None
    tone: str | None = None
    length: str | None = None
    economies: list[str] | None = None
    indicators: list[IndicatorRef] | None = None
    period: Period | None = None
    sources: list[str] | None = None
    external_publishing: bool | None = None
    pages: list[PageChoice] | None = None
    sections: Sections | None = None


class RequestEdit(IntakePatch):
    """Any part of the request, changed: send only the fields that change. clear: true puts the defaults back and keeps the widgets."""
    row_version: int | None = None
    clear: bool = False
