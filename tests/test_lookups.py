import json
import logging
import re
import threading
from http.server import BaseHTTPRequestHandler, HTTPServer

import pytest

from app import data360
from app.settings import settings

KENYA = ("WB_WDI", "WB_WDI_NY_GDP_PCAP_KD", ["KEN"], 2019, 2023)


# The two lookups, from saved replies

def test_an_economy_is_found_by_what_is_typed(client, example):
    reply = client.get("/lookup/economies", params={"q": "  Kenya "})
    assert reply.status_code == 200 and reply.json() == example("lookup-economies")
    assert (reply.json()[0]["code"], reply.json()[0]["score"], len(reply.json())) == ("KEN", 100, 5)


def test_a_group_of_economies_says_that_it_is_one(client):
    found = {match["code"]: match["is_group"] for match in client.get("/lookup/economies", params={"q": "east asia"}).json()}
    assert found["EAS"] is True and found["EASIA"] is False


def test_an_indicator_is_found_with_its_database_and_whether_the_economy_has_values(client, example):
    reply = client.get("/lookup/indicators", params={"q": "GDP per capita", "economy": "KEN"})
    assert reply.status_code == 200 and reply.json() == example("lookup-indicators")
    match = next(match for match in reply.json() if match["id"] == "WB_WDI_NY_GDP_PCAP_KD")
    assert {key: match[key] for key in ("database", "id", "name", "periodicity", "years", "available")} == {
        "database": {"id": "WB_WDI", "name": "World Development Indicators (WDI)"},
        "id": "WB_WDI_NY_GDP_PCAP_KD", "name": "GDP per capita (constant 2015 US$)",
        "periodicity": "Annual", "years": "1960-2024", "available": True}
    assert match["available_years"] == {"from": 1960, "to": 2024} and match["unit"] is None


def test_without_an_economy_nothing_is_said_about_values(client):
    found = client.get("/lookup/indicators", params={"q": "gdp per capita"}).json()
    assert len(found) == 10 and {match["available"] for match in found} == {None}


def test_a_search_that_finds_nothing_gives_an_empty_list(client):
    reply = client.get("/lookup/indicators", params={"q": "zzzzqq"})
    assert (reply.status_code, reply.json()) == (200, [])


@pytest.mark.parametrize("address", ["/lookup/economies", "/lookup/economies?q=k", "/lookup/indicators?q=", "/lookup/indicators",
                                     "/lookup/economies?q=" + "k" * 101])
def test_a_lookup_needs_two_characters_at_least(client, address):
    reply = client.get(address)
    assert (reply.status_code, reply.headers["content-type"]) == (422, "application/problem+json")
    assert reply.json()["errors"][0]["field"] == "q"


def test_a_lookup_the_source_cannot_answer_is_a_502(client):
    reply = client.get("/lookup/economies", params={"q": "atlantis"})
    assert (reply.status_code, reply.headers["content-type"]) == (502, "application/problem+json")
    assert reply.json()["type"].endswith("/source-unavailable")


# Live calls, against a stand-in for the endpoint on this machine

def rpc(result, stream=True):
    body = json.dumps({"jsonrpc": "2.0", "id": 2, "result": result})
    return ("event: message\ndata: " + body + "\n\n") if stream else body


def tool_reply(content, **more):
    return {"content": [], "structuredContent": content, "isError": False} | more


@pytest.fixture
def endpoint(monkeypatch):
    """endpoint.replies maps a tool to what the stand-in answers. endpoint.calls lists what it was sent."""
    class Handler(BaseHTTPRequestHandler):
        def do_POST(self):
            message = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
            listening.calls.append((message, self.headers))
            method = message["method"]
            if listening.down:
                status, kind, body = 503, "text/plain", "down"
            elif method == "initialize":
                status, kind, body = 200, "text/event-stream", rpc({"protocolVersion": "2025-06-18"})
            elif method == "notifications/initialized":
                status, kind, body = 202, "application/json", ""
            else:
                answer = listening.replies[message["params"]["name"]]
                answer = answer(message["params"]["arguments"]) if callable(answer) else answer
                status, kind, body = 200, "text/event-stream" if listening.stream else "application/json", rpc(answer, listening.stream)
            # send_response would add a date of its own in front of the one below.
            self.send_response_only(status)
            self.send_header("Content-Type", kind)
            self.send_header("Date", "Sat, 21 Nov 2026 03:58:23 GMT")
            self.end_headers()
            self.wfile.write(body.encode())

        def log_message(self, *args):
            pass

    listening = HTTPServer(("127.0.0.1", 0), Handler)
    listening.calls, listening.replies, listening.down, listening.stream = [], {}, False, True
    threading.Thread(target=listening.serve_forever, daemon=True).start()
    monkeypatch.setattr(settings, "data360_url", f"http://127.0.0.1:{listening.server_port}/mcp")
    monkeypatch.setattr(data360, "PAUSE", 0)
    monkeypatch.setattr(data360, "RETRY_WAITS", (0, 0))
    data360.session.clear()
    yield listening
    listening.shutdown()
    data360.session.clear()


def sent(endpoint):
    return [message["method"] for message, _ in endpoint.calls]


@pytest.mark.parametrize("stream", [True, False], ids=["as an event stream", "as plain json"])
def test_a_live_call_shakes_hands_once_and_returns_the_reply_with_its_time(endpoint, stream):
    endpoint.stream = stream
    endpoint.replies["data360_find_codelist_value"] = tool_reply({"result": [{"id": "TZA", "name": "Tanzania", "score": 100, "is_group": False}]})
    assert data360.economies("tanz") == [{"code": "TZA", "name": "Tanzania", "is_group": False, "score": 100, "members": None}]
    assert data360.fetch("data360_find_codelist_value", {"query": "tanz"})["saved_at"] == "2026-11-21T03:58:23Z"
    assert sent(endpoint) == ["initialize", "notifications/initialized", "tools/call", "tools/call"]
    message, headers = endpoint.calls[2]
    assert message["params"] == {"name": "data360_find_codelist_value",
                                 "arguments": {"codelist_type": "REF_AREA", "query": "tanz", "limit": 10}}
    assert headers["MCP-Protocol-Version"] == "2025-06-18" and headers["User-Agent"] == "mcp-client/0.1"
    assert "Authorization" not in headers


def test_each_live_call_is_one_line_in_the_log(endpoint, caplog):
    endpoint.replies["data360_find_codelist_value"] = tool_reply({"result": []})
    with caplog.at_level(logging.INFO, logger="app.data360"):
        data360.fetch("data360_find_codelist_value", {"query": "tanz"})
    [line] = [record.getMessage() for record in caplog.records if record.name == "app.data360"]
    assert re.fullmatch(r"Data360 data360_find_codelist_value answered in \d+ ms", line)


def test_rows_that_come_in_several_replies_are_all_fetched(endpoint):
    def page(arguments):
        start = arguments.get("offset", 0)
        rows = [{"OBS_VALUE": str(year), "REF_AREA": "KEN", "TIME_PERIOD": str(year)} for year in range(2000 + start, 2000 + min(start + 2, 5))]
        return tool_reply({"data": rows, "has_more": start + 2 < 5, "next_offset": start + 2, "error": None})
    endpoint.replies["data360_get_data"] = page
    rows = data360.rows("WB_WDI", "X", ["KEN"], 2000, 2004)
    assert [row["TIME_PERIOD"] for row in rows] == ["2000", "2001", "2002", "2003", "2004"]
    asked = [message["params"]["arguments"] for message, _ in endpoint.calls if message["method"] == "tools/call"]
    assert [(a.get("offset"), a.get("limit")) for a in asked] == [(None, None), (2, 100), (4, 100)]
    assert {row["retrieved_at"] for row in rows} == {"2026-11-21T03:58:23Z"}


def test_an_empty_last_reply_ends_the_rows(endpoint):
    first = [{"OBS_VALUE": "1", "REF_AREA": "KEN", "TIME_PERIOD": "2000"}]
    endpoint.replies["data360_get_data"] = lambda arguments: tool_reply(
        {"data": [] if arguments.get("offset") else first, "has_more": not arguments.get("offset"), "error": None})
    assert [row["TIME_PERIOD"] for row in data360.rows("WB_WDI", "X", ["KEN"], 2000, 2004)] == ["2000"]


def test_an_indicator_without_values_for_the_economy_says_so(endpoint):
    endpoint.replies["data360_search_indicators"] = tool_reply({"indicators": [
        {"idno": "X", "database_id": "DB", "database_name": "A database", "name": "An indicator", "covers_country": {"KEN": False}}]})
    assert data360.indicators("an indicator", "KEN") == [{
        "database": {"id": "DB", "name": "A database"}, "id": "X", "name": "An indicator", "description": None,
        "unit": None, "periodicity": None, "years": None, "available": False, "available_years": None,
        "dimensions": None}]


def test_rows_without_an_end_are_refused(endpoint, monkeypatch):
    monkeypatch.setattr(data360, "MOST_PAGES", 3)
    endpoint.replies["data360_get_data"] = tool_reply({"data": [{"OBS_VALUE": "1", "REF_AREA": "KEN", "TIME_PERIOD": "2000"}],
                                                       "has_more": True, "error": None})
    with pytest.raises(data360.Data360Error) as error:
        data360.rows("WB_WDI", "X", ["KEN"], 2000, 2004)
    assert error.value.code == "too-many-rows"
    assert sent(endpoint).count("tools/call") == 3


def test_when_the_endpoint_is_down_a_saved_reply_answers(endpoint):
    endpoint.down = True
    rows = data360.rows(*KENYA)
    assert (rows[-1]["OBS_VALUE"], rows[-1]["retrieved_at"]) == ("1811.216518", "2026-11-16T16:07:17Z")


@pytest.mark.parametrize("answer", [None, tool_reply({}, isError=True), {"content": []}],
                         ids=["down", "an error from the tool", "no structured content"])
def test_with_no_saved_reply_a_failed_call_is_a_failure_to_try_again(endpoint, answer):
    endpoint.down = answer is None
    endpoint.replies["data360_find_codelist_value"] = answer
    with pytest.raises(data360.Data360Error) as error:
        data360.economies("atlantis")
    assert error.value.code == "source-unavailable"


def test_after_a_failed_call_the_next_one_shakes_hands_again(endpoint):
    endpoint.replies["data360_find_codelist_value"] = tool_reply({"result": []})
    data360.economies("tanz")
    data360.kept.clear()
    endpoint.down = True
    with pytest.raises(data360.Data360Error):
        data360.economies("tanz")
    endpoint.down = False
    data360.economies("tanz")
    # The failed call: its first try, then two more that each start with a handshake (RETRY_WAITS).
    assert sent(endpoint) == ["initialize", "notifications/initialized", "tools/call", "tools/call",
                              "initialize", "initialize",
                              "initialize", "notifications/initialized", "tools/call"]


def test_two_calls_are_kept_apart(endpoint, monkeypatch):
    waited = []
    monkeypatch.setattr(data360, "PAUSE", 5.0)
    monkeypatch.setattr(data360.time, "sleep", waited.append)
    endpoint.replies["data360_find_codelist_value"] = tool_reply({"result": []})
    data360.last_call = 0.0
    data360.economies("tanz")
    assert waited[0] == 0.0 and all(4.0 < pause <= 5.0 for pause in waited[1:]) and len(waited) == 3


def test_a_reply_is_saved_under_the_name_it_is_loaded_by(tmp_path, monkeypatch):
    monkeypatch.setattr(data360, "REPLIES", tmp_path)
    data360.save("data360_find_codelist_value", {"query": "x"}, {"result": []}, "2026-11-21T03:58:23Z")
    assert data360.load("data360_find_codelist_value", {"query": "x"}) == {
        "tool": "data360_find_codelist_value", "arguments": {"query": "x"}, "saved_at": "2026-11-21T03:58:23Z",
        "reply": {"result": []}}


# Whole reports from the other saved replies

def generated(client, run_jobs, intake_request, **intake):
    intake_request["intake"] |= intake
    report = client.post("/reports", json=intake_request).json()
    for step in ("outline", "generate"):
        client.post(f"/reports/{report['id']}/{step}")
        run_jobs()
    return client.get(f"/reports/{report['id']}").json()


def test_a_report_on_two_economies(client, run_jobs, intake_request):
    report = generated(client, run_jobs, intake_request, economies=["KEN", "USA"])
    widgets = {widget["type"]: widget for widget in report["pages"][0]["widgets"]}
    assert [item["label"] for item in widgets["kpi"]["content"]["items"]] == ["Kenya, 2023", "United States, 2023"]
    assert [(line["name"], len(line["points"])) for line in widgets["chart"]["content"]["series"]] == [("Kenya", 5), ("United States", 5)]
    assert len(widgets["table"]["content"]["rows"]) == 10 and len(widgets["narrative"]["content"]["blocks"]) == 2
    assert report["verified"] == {"n": 28, "m": 28} and len(report["claims"]) == 10
    assert widgets["chart"]["insight"] is None


def test_a_report_on_two_indicators(client, run_jobs, intake_request):
    report = generated(client, run_jobs, intake_request, indicators=[
        {"database": "WB_WDI", "id": "WB_WDI_NY_GDP_PCAP_KD"}, {"database": "WB_WDI", "id": "WB_WDI_SP_POP_TOTL"}])
    widgets = report["pages"][0]["widgets"]
    assert [widget["type"] for widget in widgets] == ["kpi", "narrative", "chart", "table", "kpi", "chart", "table"]
    assert widgets[4]["content"]["items"][0]["value"]["display"] == "55,339,003.00"
    assert len(widgets[1]["content"]["blocks"]) == 2 and report["verified"] == {"n": 27, "m": 27}
    assert {widget["state"] for widget in widgets} == {"draft"}


def tool_error(text):
    return {"content": [{"type": "text", "text": text}], "isError": True}


TIMED_OUT = tool_error("Error calling tool 'data360_get_data': The data request timed out. Please try again.")


def test_a_page_that_timed_out_is_asked_for_again(endpoint, caplog):
    tries = []

    def page(arguments):
        tries.append(arguments.get("offset"))
        if arguments.get("offset") and tries.count(arguments["offset"]) == 1:
            return TIMED_OUT
        start = arguments.get("offset", 0)
        rows = [{"OBS_VALUE": str(year), "REF_AREA": "KEN", "TIME_PERIOD": str(year)} for year in range(2000 + start, 2000 + min(start + 2, 4))]
        return tool_reply({"data": rows, "has_more": start + 2 < 4, "error": None})
    endpoint.replies["data360_get_data"] = page
    with caplog.at_level(logging.WARNING, logger="app.data360"):
        rows = data360.rows("WB_WDI", "X", ["KEN"], 2000, 2003)
    assert [row["TIME_PERIOD"] for row in rows] == ["2000", "2001", "2002", "2003"]
    assert tries == [None, 2, 2]
    assert any("trying again" in record.getMessage() for record in caplog.records)


def test_a_call_that_keeps_timing_out_fails_after_three_tries(endpoint):
    endpoint.replies["data360_find_codelist_value"] = TIMED_OUT
    with pytest.raises(data360.Data360Error) as error:
        data360.economies("atlantis")
    assert (error.value.code, error.value.passing) == ("source-unavailable", True)
    assert sent(endpoint).count("tools/call") == 3


def test_an_error_that_will_not_pass_is_not_tried_again(endpoint):
    endpoint.replies["data360_find_codelist_value"] = tool_error("Unknown database")
    with pytest.raises(data360.Data360Error) as error:
        data360.economies("atlantis")
    assert error.value.passing is False
    assert sent(endpoint).count("tools/call") == 1


def test_a_short_outage_is_tried_again(endpoint, monkeypatch):
    endpoint.replies["data360_find_codelist_value"] = tool_reply({"result": []})
    endpoint.down = True
    waits = []

    def wait(seconds):
        waits.append(seconds)
        endpoint.down = False
    monkeypatch.setattr(data360.time, "sleep", lambda seconds: wait(seconds) if seconds else None)
    monkeypatch.setattr(data360, "RETRY_WAITS", (3, 8))
    assert data360.economies("atlantis") == []
    assert waits == [3]
