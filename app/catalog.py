"""What is read from config/ when the app starts."""
from pathlib import Path

from pydantic import TypeAdapter

from app.schemas import Brand, Checks, Limits, Persona, ReportType, Source

CONFIG = Path(__file__).resolve().parent.parent / "config"


def load(path: Path, model: type) -> list:
    return TypeAdapter(list[model]).validate_json(path.read_bytes())


REPORT_TYPES: list[ReportType] = load(CONFIG / "report-types.json", ReportType)
PERSONAS: list[Persona] = load(CONFIG / "personas.json", Persona)
SOURCES: list[Source] = load(CONFIG / "sources.json", Source)
# What the AI model may be used for, set by the product owner.
LIMITS: Limits = Limits.model_validate_json((CONFIG / "limits.json").read_bytes())
# The governance checks: which rules run and how severe a finding of each is.
CHECKS: Checks = Checks.model_validate_json((CONFIG / "checks.json").read_bytes())
# The look of an exported file.
BRAND: Brand = Brand.model_validate_json((CONFIG / "brand.json").read_bytes())
