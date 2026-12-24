"""The Data360 connector: the only module that talks to Data360.

With DATA360_URL set it calls the Data360 MCP endpoint, and uses a saved reply when the call fails and one exists.
Without it, it answers from the saved replies in data360-replies/ alone, which is how the tests run.
Save one more reply with: python -m app.data360 TOOL 'ARGUMENTS AS JSON'
"""
import hashlib
import json
import logging
import sys
import threading
import time
import urllib.request
from collections import Counter
from contextvars import ContextVar
from datetime import UTC, datetime, timedelta
from email.utils import parsedate_to_datetime
from pathlib import Path

from sqlalchemy import delete, insert, update
from sqlalchemy.exc import IntegrityError, SQLAlchemyError

from app import db, periods, steps
from app.claims import from_row
from app.errors import Failure
from app.settings import settings

log = logging.getLogger(__name__)
REPLIES = Path(__file__).resolve().parents[1] / "data360-replies"
# Seconds to wait for one reply, and seconds between two calls at least. The endpoint publishes no limit.
PATIENCE, PAUSE = 30, 1.0
# Rows asked for in each reply after the first (Data360 gives no more), and how many replies one request may take while a
# person waits for it: about 2,000 values and half a minute.
PAGE, MOST_PAGES = 100, 20
# The same for a job, which nobody waits for: about 5,000 values and a minute. More would make a report too heavy to open.
MOST_PAGES_JOB = 51
in_job: ContextVar[bool] = ContextVar("in_job", default=False)
lock = threading.Lock()
# What the handshake gave, sent with every later call of this process.
session = {}
last_call = 0.0
# Replies to read-only calls, kept for CACHE seconds: the data changes rarely, and each call to the endpoint costs a second.
CACHE = 600
kept: dict[str, tuple[float, dict]] = {}
# The most replies this process keeps by itself. All of them are in the database for STORED, for every process (db.SourceReply).
MOST_KEPT = 500
STORED = timedelta(hours=24)
last_cleared = 0.0
# The names of the indicators read so far, by ID, so that a step can say which one a call was for.
names: dict[str, str] = {}
# Seconds the endpoint took to answer the last message, after the pause between calls.
took = 0.0
# Seconds to wait before each new try of a call that failed for a passing reason: Data360 timing out
# on its side ("The data request timed out. Please try again."), a network error, or the endpoint
# being down for a moment. Two more tries, so one call takes three at most.
RETRY_WAITS = (3.0, 8.0)
PASSING = ("timed out", "timeout", "try again", "temporarily", "overloaded", "too many requests")


class Data360Error(Failure):
    def __init__(self, code: str, message: str, passing: bool = False):
        super().__init__(code, message)
        # True when trying the same call again later may well work.
        self.passing = passing


class Busy(ValueError):
    """The tool answered with an error that says to try again later."""


def path(tool: str, arguments: dict) -> Path:
    key = hashlib.sha256(json.dumps([tool, arguments], sort_keys=True).encode()).hexdigest()[:10]
    return REPLIES / f"{tool}.{key}.json"


def load(tool: str, arguments: dict) -> dict:
    """One saved call: the reply and the time it was saved."""
    saved = path(tool, arguments)
    if not saved.exists():
        raise Data360Error("no-saved-reply", f"No saved reply for {tool} with {arguments}.")
    return json.loads(saved.read_text())


def save(tool: str, arguments: dict, reply: dict, saved_at: str) -> Path:
    saved = path(tool, arguments)
    kept = {"tool": tool, "arguments": arguments, "saved_at": saved_at, "reply": reply}
    saved.write_text(json.dumps(kept, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    return saved


def shared() -> bool:
    """False in the tests, where one process does everything and has nothing to share."""
    return settings.queue_connection != "memory"


def turn() -> float:
    """Seconds to wait before this process may call, so that the API and all workers together keep PAUSE between two calls."""
    if not shared():
        return 0.0
    try:
        for _ in range(20):
            now = time.time()
            with db.open_session() as session:
                row = session.get(db.SourceTurn, 1)
                if row is None:
                    session.add(db.SourceTurn(id=1, next_at=now + PAUSE))
                    try:
                        session.commit()
                        return 0.0
                    except IntegrityError:
                        continue
                # A time far ahead is from a clock that was wrong, and not from a queue of callers.
                before, at = row.next_at, max(now, row.next_at) if row.next_at < now + 60 else now
                taken = session.execute(update(db.SourceTurn).where(db.SourceTurn.id == 1, db.SourceTurn.next_at == before)
                                        .values(next_at=at + PAUSE))
                session.commit()
                if taken.rowcount == 1:
                    return at - now
    except SQLAlchemyError as error:
        log.warning("the turn of a call to Data360 was not kept: %s", error)
    return 0.0


def post(message: dict) -> tuple[dict | None, str]:
    """One JSON-RPC message to the endpoint: its answer, and the time on the endpoint's clock."""
    global last_call, took
    time.sleep(max(0.0, last_call + PAUSE - time.monotonic(), turn()))
    started = time.monotonic()
    headers = {"Accept": "application/json, text/event-stream", "Content-Type": "application/json",
               "User-Agent": "mcp-client/0.1", **session}
    request = urllib.request.Request(settings.data360_url, json.dumps(message).encode(), headers)
    try:
        with urllib.request.urlopen(request, timeout=PATIENCE) as reply:
            body, kind, sent = reply.read().decode(), reply.headers.get("Content-Type", ""), reply.headers.get("Date")
            if reply.headers.get("Mcp-Session-Id"):
                session["Mcp-Session-Id"] = reply.headers["Mcp-Session-Id"]
    finally:
        last_call = time.monotonic()
        took = last_call - started
    if "text/event-stream" in kind:
        # The answer arrives as one event of a stream.
        body = next((line[5:] for line in reversed(body.splitlines()) if line.startswith("data:") and line[5:].strip()), "")
    at = parsedate_to_datetime(sent).astimezone(UTC) if sent else datetime.now(UTC)
    return (json.loads(body) if body.strip() else None), at.strftime("%Y-%m-%dT%H:%M:%SZ")


def live(tool: str, arguments: dict) -> dict:
    """One tool call on the endpoint, shaped like a saved one: the reply and the time it was given."""
    with lock:
        try:
            if "MCP-Protocol-Version" not in session:
                hello, _ = post({"jsonrpc": "2.0", "id": 1, "method": "initialize", "params": {
                    "protocolVersion": "2025-06-18", "capabilities": {},
                    "clientInfo": {"name": "mcp-client", "version": "0.1"}}})
                session["MCP-Protocol-Version"] = hello["result"]["protocolVersion"]
                post({"jsonrpc": "2.0", "method": "notifications/initialized"})
            answer, at = post({"jsonrpc": "2.0", "id": 2, "method": "tools/call",
                               "params": {"name": tool, "arguments": arguments}})
            log.info("Data360 %s answered in %d ms", tool, took * 1000)
            result = answer["result"]
            if result.get("isError"):
                said = " ".join(part.get("text", "") for part in result.get("content") or [] if isinstance(part, dict))
                if any(word in said.lower() for word in PASSING):
                    raise Busy(said)
                raise ValueError("the endpoint reports an error")
            return {"reply": result["structuredContent"], "saved_at": at}
        except (OSError, ValueError, LookupError, TypeError) as error:
            # The next call starts with a new handshake.
            session.clear()
            passing = isinstance(error, (OSError, Busy))
            raise Data360Error("source-unavailable", "Data360 gave no usable answer.", passing) from error


def patient(tool: str, arguments: dict) -> dict:
    """live, tried again after a pause when it failed for a passing reason (RETRY_WAITS)."""
    for wait in (*RETRY_WAITS, None):
        try:
            return live(tool, arguments)
        except Data360Error as error:
            if wait is None or not error.passing:
                raise
            log.warning("Data360 %s failed for a passing reason (%s), trying again in %g s", tool,
                        error.__cause__ or error.message, wait)
            time.sleep(wait)
    raise AssertionError("unreachable")


def subject(arguments: dict) -> str | None:
    """What a call is about: the words searched for, the group, or the indicator by its name once that is known."""
    id = arguments.get("indicator_id")
    return names.get(id, id) or arguments.get("query") or arguments.get("group_code")


def size(reply: dict) -> int | None:
    """How many values or matches a reply holds. None for a reply that is not a list."""
    return next((len(reply[key]) for key in ("data", "indicators", "result", "countries") if isinstance(reply.get(key), list)), None)


def fetch(tool: str, arguments: dict) -> dict:
    """One call with the time of its reply, listed as a step of the work it is made for."""
    with steps.step("source", once=json.dumps([tool, arguments], sort_keys=True), tool=tool, subject=subject(arguments)) as step:
        found, step["source"] = answer(tool, arguments)
        reply = found["reply"]
        step["count"] = size(reply)
        about = reply.get("indicator_metadata")
        for id, name in [(about.get("idno"), about.get("name"))] if about else \
                [(one.get("idno"), one.get("name")) for one in reply.get("indicators") or []]:
            if id and name:
                names[id] = name
        step["subject"] = subject(arguments)
        return found


def stored(key: str) -> dict | None:
    """The reply another request or another process got in the last STORED."""
    if not shared():
        return None
    try:
        with db.open_session() as session:
            row = session.get(db.SourceReply, hashlib.sha256(key.encode()).hexdigest())
            return row.data if row and row.created_at > db.now() - STORED else None
    except SQLAlchemyError as error:
        log.warning("the kept replies of Data360 cannot be read: %s", error)
        return None


def store(key: str, tool: str, made: dict) -> None:
    """Keeps a reply for every process, and clears out the old ones once an hour. A reply that is an error is asked for again."""
    global last_cleared
    if not shared() or made["reply"].get("error"):
        return
    id = hashlib.sha256(key.encode()).hexdigest()
    try:
        with db.open_session() as session:
            if not last_cleared or time.monotonic() - last_cleared > 3600:
                session.execute(delete(db.SourceReply).where(db.SourceReply.created_at < db.now() - STORED))
                last_cleared = time.monotonic()
            session.execute(delete(db.SourceReply).where(db.SourceReply.id == id))
            session.execute(insert(db.SourceReply).values(id=id, tool=tool, data=made, created_at=db.now()))
            session.commit()
    except IntegrityError:
        pass        # another process stored the same reply a moment before
    except SQLAlchemyError as error:
        log.warning("a reply of Data360 was not kept: %s", error)


def answer(tool: str, arguments: dict, since: str = "") -> tuple[dict, str]:
    """The reply, and where it came from: live, kept (from a moment ago, or from another process) or saved. Live when an address is
    set. A reply given before since is not taken from what is kept."""
    if not settings.data360_url:
        return load(tool, arguments), "saved"
    key = json.dumps([tool, arguments], sort_keys=True)
    held = kept[key][1] if key in kept and time.monotonic() - kept[key][0] < CACHE else stored(key)
    if held and held["saved_at"] >= since:
        return held, "kept"
    try:
        made = patient(tool, arguments)
        while len(kept) >= MOST_KEPT:
            kept.pop(next(iter(kept)), None)
        kept[key] = (time.monotonic(), made)
        store(key, tool, made)
        return made, "live"
    except Data360Error:
        if not path(tool, arguments).exists():
            raise
        log.warning("Data360 gave no answer to %s, so a saved reply is used", tool)
        return load(tool, arguments), "saved"


def call(tool: str, arguments: dict) -> dict:
    return fetch(tool, arguments)["reply"]


def indicator(database: str, id: str) -> dict:
    """The metadata of one indicator: name, unit, periodicity and about sixty more fields."""
    reply = call("data360_get_metadata", {"database_id": database, "indicator_id": id, "fetch_disaggregation": False})
    # Data360 reports an unknown indicator inside a reply that looks like a success.
    if reply.get("error") or not reply.get("indicator_metadata"):
        raise Data360Error("indicator-not-found", reply.get("error") or f"Data360 has no indicator {id}.")
    return reply["indicator_metadata"]


def asked(database: str, indicator: str, economies: list[str], first: int, last: int, filters: dict | None = None) -> dict:
    return {"database_id": database, "indicator_id": indicator, "country_code": ";".join(economies),
            "start_year": first, "end_year": last} | ({"disaggregation_filters": filters} if filters else {})


def rows(database: str, indicator: str, economies: list[str], first: int, last: int, filters: dict | None = None) -> list[dict]:
    """The values of one indicator for some economies and years, oldest first. A value stays the text Data360 sent.

    filters picks one value of a dimension (SEX, AGE and so on). Left out, Data360 answers with the totals."""
    tool, wanted, found, since = "data360_get_data", asked(database, indicator, economies, first, last, filters), [], ""
    # All its replies are one step of the work, whose count grows as they arrive.
    with steps.step("source", once=json.dumps([tool, wanted], sort_keys=True), tool=tool, subject=subject(wanted)) as step:
        for page in range(MOST_PAGES_JOB if in_job.get() else MOST_PAGES):
            if page:
                steps.going_on()
            # Kept replies older than the first one are not mixed with it: the source may have changed in between.
            saved, source = answer(tool, wanted | ({"offset": len(found), "limit": PAGE} if found else {}), since)
            reply, since = saved["reply"], since or saved["saved_at"]
            step["source"] = "live" if "live" in (source, step.get("source")) else source
            if reply.get("error") or not (reply.get("data") or found):
                raise Data360Error("no-data", reply.get("error") or f"Data360 has no values for {indicator}, {first} to {last}.")
            found += [{**row, "retrieved_at": saved["saved_at"]} for row in reply["data"]]
            step["count"] = len(found)
            if not reply.get("has_more"):
                return sorted(found, key=lambda row: (row["REF_AREA"], row["TIME_PERIOD"]))
    # A report built from a part of the rows would miss years and not say so.
    raise Data360Error("too-many-rows", f"Data360 has more than {len(found)} values for {indicator}. Narrow the request.")


def link(database: str, indicator: str, economies: list[str], first: int, last: int, filters: dict | None = None) -> str:
    """The public address that returns the same rows. The evidence panel shows it."""
    return call("data360_get_data_api_url", asked(database, indicator, economies, first, last, filters))["result"]


def once(found: list[dict]) -> list[dict]:
    """The rows without their copies. Some databases, such as the Macro Poverty Outlook, send a value once for each edition, and nothing
    in the row names the edition. Where the copies differ, the value sent most often is kept, and the first of those sent as often."""
    copies: dict[tuple, list[dict]] = {}
    for row in found:
        about = tuple(sorted((name, str(value)) for name, value in row.items() if name not in ("OBS_VALUE", "claim_id", "retrieved_at")))
        copies.setdefault(about, []).append(row)
    out = []
    for same in copies.values():
        counts = Counter(row["OBS_VALUE"] for row in same)
        if len(counts) > 1:
            log.info("%s %s has %d values in Data360, and the one sent most often is used", same[0]["REF_AREA"], same[0]["TIME_PERIOD"], len(counts))
        most = max(counts.values())
        out.append(next(row for row in same if counts[row["OBS_VALUE"]] == most))
    return out


def claims(about: dict, economies: list[str], first: int, last: int, filters: dict | None = None,
           months: tuple[int, int] | None = None) -> list[dict]:
    """The values of one indicator as claims, oldest first. about is what indicator() gave.

    months is the first and the last month of the request, when it names months. The values are then the monthly ones, or
    the quarterly or yearly ones of an indicator that has no monthly ones."""
    wanted = (about["database_id"], about["idno"], economies, first, last, filters)
    address = link(*wanted)
    found = periods.pick(once(rows(*wanted)), first, last, months)
    if not found:
        raise Data360Error("no-data", f"Data360 has no values for {about['idno']} in these months.")
    return [from_row(row, about, address) for row in found]


def members(code: str) -> list[dict] | None:
    """The economies of a group such as LIC or SSF. None when Data360 does not say."""
    try:
        found = call("data360_expand_country_group", {"group_code": code})
    except Failure as error:
        log.warning("group %s was not expanded: %s", code, error.message)
        return None
    return [{"code": one["code"], "name": one["name"]} for one in found.get("countries") or []] or None


def economies(text: str, expand: bool = True) -> list[dict]:
    """Economies and groups of economies whose name or code matches the text, best match first.

    A group carries its members, for the best three groups of the answer, unless expand is False."""
    found = call("data360_find_codelist_value", {"codelist_type": "REF_AREA", "query": text, "limit": 10})
    matches = [{"code": match["id"], "name": match["name"], "is_group": match["is_group"], "score": match["score"],
                "members": None} for match in found.get("result") or []]
    # Data360 lists some economies twice, with the numeric code first (404 and KEN for Kenya). The values are kept under the letters.
    lettered = {match["name"] for match in matches if not match["code"].isdigit()}
    matches = [match for match in matches if not (match["code"].isdigit() and match["name"] in lettered)]
    for match in [match for match in matches if match["is_group"]][:3] if expand else []:
        match["members"] = members(match["code"])
    return matches


def years(span: str | None) -> tuple[int, int] | None:
    """The first and the last year of a range Data360 writes as "1960-2024"."""
    first, _, last = (span or "").partition("-")
    return (int(first), int(last)) if first.isdigit() and last.isdigit() else None


def indicators(text: str, economy: str | None = None, first: int | None = None, last: int | None = None) -> list[dict]:
    """Indicators that match the text. With an economy, each says whether it has values for it, and for which years.

    first and last narrow "available" to the indicators that have values in those years."""
    arguments = {"query": text, "limit": 10} | ({"required_country": economy} if economy else {})
    found = call("data360_search_indicators", arguments)
    out = []
    for match in found.get("indicators") or []:
        span = years(match.get("time_period_range"))
        # Data360 names the economies it has values for. Left out, nothing is claimed.
        covered = (match.get("covers_country") or {}).get(economy) if economy else None
        if covered and span and first is not None and last is not None and (span[1] < first or span[0] > last):
            covered = False
        latest = match.get("latest_data")
        dimensions = match.get("dimensions")
        out.append({"database": {"id": match["database_id"], "name": match["database_name"]}, "id": match["idno"],
                    "name": match["name"], "description": match.get("truncated_definition"), "unit": None,
                    "periodicity": match.get("periodicity"), "years": match.get("time_period_range"),
                    "available": covered,
                    "available_years": {"from": span[0], "to": int(latest) if str(latest).isdigit() else span[1]}
                    if span and economy else None,
                    "dimensions": sorted(dimensions) if isinstance(dimensions, dict) else dimensions})
    return out


def metadata(database: str, id: str) -> dict:
    """What Data360 says about one indicator, with its stale flag. Raises when it has none."""
    reply = call("data360_get_metadata", {"database_id": database, "indicator_id": id, "fetch_disaggregation": False})
    if reply.get("error") or not reply.get("indicator_metadata"):
        raise Data360Error("indicator-not-found", reply.get("error") or f"Data360 has no indicator {id}.")
    return reply


def disaggregation(database: str, id: str) -> list[dict]:
    """The dimensions of one indicator and the values each can take."""
    return call("data360_get_disaggregation", {"database_id": database, "indicator_id": id}).get("dimensions") or []


if __name__ == "__main__":
    tool, arguments = sys.argv[1], json.loads(sys.argv[2])
    made = live(tool, arguments)
    print(save(tool, arguments, made["reply"], made["saved_at"]))
