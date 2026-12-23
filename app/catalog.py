"""What is read from config/ when the app starts."""
from pathlib import Path

from pydantic import TypeAdapter

from app.schemas import Brand, Checks, Limits, Persona, ReportSection, ReportType, Source
from app.schemas_data import PageTemplate, SourceChip

CONFIG = Path(__file__).resolve().parent.parent / "config"


def load(path: Path, model: type) -> list:
    return TypeAdapter(list[model]).validate_json(path.read_bytes())


REPORT_TYPES: list[ReportType] = load(CONFIG / "report-types.json", ReportType)
# The sections offered around the widgets of a report.
REPORT_SECTIONS: list[ReportSection] = load(CONFIG / "report-sections.json", ReportSection)
PERSONAS: list[Persona] = load(CONFIG / "personas.json", Persona)
SOURCES: list[Source] = load(CONFIG / "sources.json", Source)
# What the sources chips show, and the page templates of the guided form.
SOURCE_CHIPS: list[SourceChip] = load(CONFIG / "source-chips.json", SourceChip)
PAGE_TEMPLATES: list[PageTemplate] = load(CONFIG / "page-templates.json", PageTemplate)
# What the AI model may be used for, set by the product owner.
LIMITS: Limits = Limits.model_validate_json((CONFIG / "limits.json").read_bytes())
# The governance checks: which rules run and how severe a finding of each is.
CHECKS: Checks = Checks.model_validate_json((CONFIG / "checks.json").read_bytes())
# The look of an exported file.
BRAND: Brand = Brand.model_validate_json((CONFIG / "brand.json").read_bytes())
