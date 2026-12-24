"""The payload models of the data endpoints: sources, indicator details, coverage and the data query."""
from typing import Annotated

from pydantic import Field, StringConstraints

from app.schemas import Coded, Model, Named, Period, WidgetRecipe, YearSpan

Code = Annotated[str, StringConstraints(pattern=r"^[A-Za-z0-9_]{2,12}$")]
IndicatorId = Annotated[str, StringConstraints(pattern=r"^[A-Za-z0-9_.\-]{2,100}$", max_length=100)]
DatabaseId = Annotated[str, StringConstraints(pattern=r"^[A-Za-z0-9_.\-]{2,60}$", max_length=60)]


class SourceChip(Model):
    id: str
    label: str
    # public: the content may leave the organisation. internal: it may not, so a report that uses it is not for external publishing.
    access: str
    # The databases a search may return when the chip is chosen. Empty: no limit.
    databases: list[str]


class PageTemplate(Model):
    id: str
    label: str
    layouts: list[str]
    widgets: list[WidgetRecipe]


class IndicatorDetail(Model):
    database: Named
    id: str
    name: str
    unit: str | None
    definition: str | None
    methodology: str | None
    source_organisation: str | None
    citation: str
    source_url: str
    license: str | None
    last_updated: str | None
    # True when Data360 answered from its snapshot, so the text may be out of date.
    stale: bool


class EconomyCoverage(Model):
    economy: str
    from_: int = Field(alias="from")
    to: int


class CoverageReply(Model):
    coverage: list[EconomyCoverage]


class IndicatorKey(Model):
    database_id: DatabaseId
    indicator_id: IndicatorId


class DataQuery(Model):
    indicators: list[IndicatorKey] = Field(min_length=1, max_length=20)
    economies: list[Code] = Field(min_length=1, max_length=50)
    period: Period
    # One value of a dimension, such as {"SEX": "_T"}. Left out, the totals. Valid values: GET /indicators/{database}/{id}/dimensions.
    filters: dict[str, str] | None = None
    # The last year with a value, for each economy, in the period.
    latest_only: bool = False


class IndicatorEstimate(IndicatorKey):
    # At most about this many values: the source does not say how many it holds.
    values: int
    seconds: int
    # Too large to wait for. A report still reads it while it is made.
    background: bool
    # More than a report can hold: fewer economies or years are needed, unless the source has far fewer values than it could.
    too_large: bool


class DataEstimate(Model):
    indicators: list[IndicatorEstimate]
    # The most values of one indicator a report can hold.
    most_values: int


class DataPoint(Model):
    year: int
    # The period as the source has it: 2023, 2023-Q4 or 2023-12.
    period: str
    value: float
    claim_id: str


class DataIndicator(Model):
    database_id: str
    id: str
    name: str


class DataSeries(Model):
    indicator: DataIndicator
    economy: Coded
    unit: str | None
    points: list[DataPoint]


class MissingYears(Model):
    economy: str
    years: list[int]


class DataReply(Model):
    series: list[DataSeries]
    # The first and the last year with a value in the period, for each economy that has one.
    coverage: list[EconomyCoverage]
    # The years of the period without a value. A gap is never drawn as zero.
    missing: list[MissingYears]
    citation: str
    source_url: str
    retrieved_at: str
    query_id: str
    stale: bool = False


class Dimension(Model):
    field_name: str
    label_name: str | None = None
    count: int | None = None
    sample: list[str] | None = None
    field_value: list[str] | None = None
