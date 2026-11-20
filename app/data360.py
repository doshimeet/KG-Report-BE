"""The Data360 connector: the only module that talks to Data360.

For now it answers from the saved replies in data360-replies/. Live calls come with the report pipeline.
"""
import hashlib
import json
from pathlib import Path

from app.errors import Failure

REPLIES = Path(__file__).resolve().parents[1] / "data360-replies"


class Data360Error(Failure):
    pass


def load(tool: str, arguments: dict) -> dict:
    """One saved call: the reply and the time it was saved."""
    key = hashlib.sha256(json.dumps([tool, arguments], sort_keys=True).encode()).hexdigest()[:10]
    saved = REPLIES / f"{tool}.{key}.json"
    if not saved.exists():
        raise Data360Error("no-saved-reply", f"No saved reply for {tool} with {arguments}.")
    return json.loads(saved.read_text())


def call(tool: str, arguments: dict) -> dict:
    return load(tool, arguments)["reply"]


def indicator(database: str, id: str) -> dict:
    """The metadata of one indicator: name, unit, periodicity and about sixty more fields."""
    reply = call("data360_get_metadata", {"database_id": database, "indicator_id": id, "fetch_disaggregation": False})
    # Data360 reports an unknown indicator inside a reply that looks like a success.
    if reply.get("error") or not reply.get("indicator_metadata"):
        raise Data360Error("indicator-not-found", reply.get("error") or f"Data360 has no indicator {id}.")
    return reply["indicator_metadata"]


def asked(database: str, indicator: str, economies: list[str], first: int, last: int) -> dict:
    return {"database_id": database, "indicator_id": indicator, "country_code": ";".join(economies),
            "start_year": first, "end_year": last}


def rows(database: str, indicator: str, economies: list[str], first: int, last: int) -> list[dict]:
    """The values of one indicator for some economies and years, oldest first. A value stays the text Data360 sent."""
    saved = load("data360_get_data", asked(database, indicator, economies, first, last))
    reply = saved["reply"]
    if reply.get("error") or not reply.get("data"):
        raise Data360Error("no-data", reply.get("error") or f"Data360 has no values for {indicator}, {first} to {last}.")
    # One reply holds a limited number of rows. A report built from a part of them would miss years and not say so.
    if reply.get("has_more"):
        raise Data360Error("too-many-rows", f"Data360 has more values for {indicator} than one reply holds.")
    found = [{**row, "retrieved_at": saved["saved_at"]} for row in reply["data"]]
    return sorted(found, key=lambda row: (row["REF_AREA"], row["TIME_PERIOD"]))


def link(database: str, indicator: str, economies: list[str], first: int, last: int) -> str:
    """The public address that returns the same rows. The evidence panel shows it."""
    return call("data360_get_data_api_url", asked(database, indicator, economies, first, last))["result"]
