"""Versions: the report as it was at one moment, kept with the claims it was written from."""
from app import db, schemas


def create(report: db.Report, event: str) -> db.Version:
    version = db.Version(id=db.new_id("ver"), number=len(report.versions) + 1, event=event, created_at=db.now(),
                         verified=report.verified, snapshot={})
    report.versions.append(version)
    shown = schemas.Report.model_validate(report, from_attributes=True)
    version.snapshot = {"report": shown.model_dump(mode="json", by_alias=True),
                        "claims": [row.data | {"verdict": row.verdict} for row in report.claim_rows]}
    return version
