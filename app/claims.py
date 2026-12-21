"""Claims: one value with what is needed to say where it came from."""
import hashlib
import json
from decimal import ROUND_HALF_UP, Decimal

from app import db, periods

SOURCE = {"id": "data360", "name": "Data360, public MCP endpoint", "version": None}
# The columns of a Data360 row that have a field of their own in a claim.
FIELDS = {"OBS_VALUE", "OBS_STATUS", "UNIT_MULT", "UNIT_MEASURE", "UNIT_MEASURE_NAME", "REF_AREA", "REF_AREA_NAME",
          "TIME_PERIOD", "claim_id", "retrieved_at"}


def from_row(row: dict, indicator: dict, link: str) -> dict:
    """One Data360 row as a claim. indicator is its metadata, link the address that returns the same rows."""
    sent = {column: value for column, value in row.items() if column != "retrieved_at"}
    licences = indicator.get("license") or []
    return {
        "id": db.new_id("clm"),
        "origin": "platform_from_source",
        "kind": "observed",
        "value": row["OBS_VALUE"],
        "unit": {"code": row["UNIT_MEASURE"], "name": row["UNIT_MEASURE_NAME"]},
        "multiplier": row["UNIT_MULT"],
        "observation_status": row.get("OBS_STATUS"),
        "indicator": {"id": indicator["idno"], "name": indicator["name"]},
        "database": {"id": indicator["database_id"], "name": indicator["database_name"]},
        "economy": {"code": row["REF_AREA"], "name": row["REF_AREA_NAME"]},
        "period": periods.clean(row["TIME_PERIOD"]),
        # A row split by sex, age and so on keeps those columns here, so two such rows never look the same.
        "disaggregations": {column: value for column, value in row.items() if column not in FIELDS},
        # source_row_id names the row by what it is about, and mcp_claim_id is the short hash Data360 gave the row.
        "source": SOURCE | {"source_row_id": "|".join([indicator["database_id"], indicator["idno"], row["REF_AREA"],
                                                       row["TIME_PERIOD"]]), "mcp_claim_id": row["claim_id"]},
        "retrieved_at": row["retrieved_at"],
        # Of the row as Data360 sent it. It changes when the source revises the value, and not when the row is fetched again.
        "fingerprint": "sha256:" + hashlib.sha256(json.dumps(sent, sort_keys=True).encode()).hexdigest(),
        # The page of Data360 that shows the value, and the address of the data call that returns the same rows.
        "evidence_url": f"https://data360.worldbank.org/en/indicator/{indicator['idno']}?country={row['REF_AREA']}",
        "api_url": link,
        "methodology": indicator.get("methodology"),
        "license": ", ".join(licence["name"] for licence in licences) or None,
    }


def display(value: str) -> str:
    """The value as a report shows it: two decimals, rounded half up, with a comma between thousands."""
    return f"{Decimal(value).quantize(Decimal('0.01'), rounding=ROUND_HALF_UP):,}"


def ref(claim: dict) -> dict:
    """A number in a widget. It names its claim, and verified stays false until the verifier has compared the two."""
    return {"claim": claim["id"], "display": display(claim["value"]), "verified": False}
