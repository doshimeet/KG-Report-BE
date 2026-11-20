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


def call(tool: str, arguments: dict) -> dict:
    key = hashlib.sha256(json.dumps([tool, arguments], sort_keys=True).encode()).hexdigest()[:10]
    saved = REPLIES / f"{tool}.{key}.json"
    if not saved.exists():
        raise Data360Error("no-saved-reply", f"No saved reply for {tool} with {arguments}.")
    return json.loads(saved.read_text())["reply"]


def indicator(database: str, id: str) -> dict:
    """The metadata of one indicator: name, unit, periodicity and about sixty more fields."""
    reply = call("data360_get_metadata", {"database_id": database, "indicator_id": id, "fetch_disaggregation": False})
    # Data360 reports an unknown indicator inside a reply that looks like a success.
    if reply.get("error") or not reply.get("indicator_metadata"):
        raise Data360Error("indicator-not-found", reply.get("error") or f"Data360 has no indicator {id}.")
    return reply["indicator_metadata"]
