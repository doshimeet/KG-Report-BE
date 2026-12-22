import json
import logging
import re
import threading
from http.server import BaseHTTPRequestHandler, HTTPServer
from urllib.error import HTTPError

import pytest

from app import model, writer
from app.errors import Failure
from app.settings import settings
from tests.test_writer import KENYA, series, text

READER = {"audience": "Economists and analysts", "tone": "Analytical"}


@pytest.fixture
def server(monkeypatch):
    """A stand-in for the model service on this machine. server.reply is what it sends back to the next call."""
    class Handler(BaseHTTPRequestHandler):
        def do_POST(self):
            received.append((self.path, self.headers, json.loads(self.rfile.read(int(self.headers["Content-Length"])))))
            self.send_response(listening.status)
            self.end_headers()
            self.wfile.write(listening.reply.encode())

        def log_message(self, *args):
            pass

    received = []
    listening = HTTPServer(("127.0.0.1", 0), Handler)
    listening.status, listening.received = 200, received
    listening.reply = json.dumps({"choices": [{"message": {"content": '{"title": "T", "text": "Hello"}'}}],
                                  "usage": {"total_tokens": 150, "completion_tokens": 30}})
    threading.Thread(target=listening.serve_forever, daemon=True).start()
    monkeypatch.setattr(settings, "model_url", f"http://127.0.0.1:{listening.server_port}/v1/")
    monkeypatch.setattr(settings, "model_name", "writer-small")
    model.used.clear()
    yield listening
    listening.shutdown()


def test_no_model_is_set_up_in_the_tests():
    assert model.on() is False


def test_the_call_names_itself_so_that_a_service_behind_cloudflare_does_not_refuse_it(server):
    model.ask("the rules", "the request")
    assert server.received[0][1]["User-Agent"] == "atlas-studio-api/1.0"


def test_one_call_sends_the_rules_and_the_request_and_returns_the_reply(server):
    assert model.on() is True
    assert model.ask("the rules", "the request") == {"title": "T", "text": "Hello"}
    path, headers, body = server.received[0]
    assert path == "/v1/chat/completions"
    assert body["model"] == "writer-small" and body["response_format"] == {"type": "json_object"}
    assert body["messages"] == [{"role": "system", "content": "the rules"}, {"role": "user", "content": "the request"}]
    assert "Authorization" not in headers


def test_a_key_is_sent_when_there_is_one(server, monkeypatch):
    monkeypatch.setattr(settings, "model_key", "secret")
    model.ask("the rules", "the request")
    headers = server.received[0][1]
    assert (headers["Authorization"], headers["api-key"]) == ("Bearer secret", "secret")


def test_each_call_is_written_down_for_the_ledger(server):
    model.ask("the rules", "the request")
    assert [(call["model"], call["tokens_in"], call["tokens_out"]) for call in model.used] == [("writer-small", 120, 30)]


@pytest.mark.parametrize("status, reply, paid", [
    (200, "not json", 0), (200, "[]", 0), (200, '{"choices": []}', 1),
    (200, '{"choices": [{"message": {"content": "plain words"}}], "usage": {"total_tokens": 90, "completion_tokens": 40}}', 1),
    (200, '{"choices": [{"message": {"content": "[1, 2]"}}]}', 1), (500, "{}", 0), (401, "{}", 0),
], ids=["no json", "a list", "no choice", "words in place of json", "a list in place of an object", "a crash",
        "a refused key"])
def test_an_answer_that_cannot_be_used_is_a_failure_and_is_written_down_when_it_was_paid_for(server, status, reply, paid):
    server.status, server.reply = status, reply
    with pytest.raises(Failure) as failure:
        model.ask("the rules", "the request")
    assert failure.value.code == "model-unavailable" and len(model.used) == paid
    if "usage" in reply:
        assert (model.used[0]["tokens_in"], model.used[0]["tokens_out"]) == (50, 40)


def test_each_call_is_one_line_in_the_log(server, caplog):
    with caplog.at_level(logging.INFO, logger="app.model"):
        model.ask("the rules", "the request")
    [line] = [record.getMessage() for record in caplog.records if record.name == "app.model"]
    assert re.fullmatch(r"model writer-small answered in \d+\.\d s: 120 tokens in, 30 out", line)


def test_a_model_that_is_not_there_is_a_failure(monkeypatch):
    monkeypatch.setattr(settings, "model_url", "http://127.0.0.1:9/v1")
    with pytest.raises(Failure):
        model.ask("the rules", "the request")


GOOD = {"title": "Income per person", "text": "It stood at [C5] in 2023, after [C1] in 2019.\n\nThe low point was [C2]."}


def test_the_model_gets_the_facts_with_markers_and_the_reader(answers):
    answers(GOOD)
    writer.write(KENYA[::-1], READER)
    request = answers.asked[0].split("\n")
    assert request[:6] == ["Facts:"] + [f"[C{n}] GDP per capita (constant 2015 US$), Kenya, {2018 + n}: {shown}" for n, shown
                                        in enumerate(("1,645.71", "1,609.33", "1,698.90", "1,747.53", "1,811.22"), 1)]
    assert "Tone: Analytical." in request and any(line.startswith("Audience: Economists and analysts.") for line in request)


def test_a_marker_becomes_a_number_that_names_its_claim(answers):
    answers(GOOD)
    made = writer.write(KENYA, READER)
    assert text(made) == ["It stood at [1,811.22] in 2023, after [1,645.71] in 2019.", "The low point was [1,609.33]."]
    assert [piece["claim"] for block in made["blocks"] for piece in block["children"] if "claim" in piece] == [
        "clm_KEN2023", "clm_KEN2019", "clm_KEN2020"]


@pytest.mark.parametrize("bad, reason", [
    ({"text": "It stood at 1,811.22 in 2023."}, "The value 1,811.22 was typed in."),
    ({"text": "It rose by 10.1% since 2019."}, "The value 10.1 was typed in."),
    ({"text": "It stood at [C9] in 2023."}, "The marker [C9] is not among the facts."),
    ({"text": "  "}, "The answer had no text"),
    ({"title": "No text at all"}, "The answer had no text"),
    ({"text": "x" * 4001}, "The answer had no text, or too much of it."),
], ids=["a value typed in", "a value worked out", "an unknown marker", "blank", "no text", "too long"])
def test_an_answer_that_breaks_a_rule_goes_back_once_with_the_reason(answers, bad, reason):
    answers(bad, GOOD)
    assert text(writer.write(KENYA, READER))[1] == "The low point was [1,609.33]."
    assert len(answers.asked) == 2 and reason in answers.asked[1]
    assert answers.asked[1].startswith(answers.asked[0])


def test_after_two_refusals_the_template_writes(answers):
    answers({"text": "It stood at 1,811.22."}, {"text": "It stood at 1,811.22 again."})
    assert text(writer.write(KENYA, READER))[0].startswith("GDP per capita (constant 2015 US$) in Kenya was [1,811.22]")
    assert len(answers.asked) == 2


def test_when_the_model_does_not_answer_the_template_writes(answers):
    answers(Failure("model-unavailable", "The AI model gave no usable answer."))
    assert text(writer.write(KENYA, READER))[0].startswith("GDP per capita (constant 2015 US$) in Kenya was [1,811.22]")
    answers(Failure("model-unavailable", "The AI model gave no usable answer."))
    assert writer.insight("chart", KENYA)["origin"] == "template"


def test_a_number_in_the_name_of_an_indicator_may_be_typed(answers):
    poverty = series("36.1", "35.0", indicator=("SI_POV", "Poverty headcount ratio at $2.15 a day (% of population)"))
    answers({"text": "The share of people living on less than $2.15 a day was [C2] in 2020."})
    assert text(writer.write(poverty))[0] == "The share of people living on less than $2.15 a day was [35.00] in 2020."
    answers({"text": "The share of people living on less than $3.65 a day was [C2]."}, {"text": "It was [C2]."})
    assert text(writer.write(poverty)) == ["It was [35.00]."]


def test_an_insight_by_the_model_says_so_and_may_carry_numbers(answers):
    answers({"text": "The latest value, [C5], is the highest of the five years."})
    made = writer.insight("kpi", KENYA, READER)
    assert made["origin"] == "model"
    assert [piece.get("display") for piece in made["children"]] == [None, "1,811.22", None]
    assert "key figure" in answers.asked[0] and "one sentence" in answers.asked[0]


@pytest.mark.parametrize("title, kept", [("Income per person", "Income per person"), ("  Income  ", "Income"),
                                         ("Up to 1,811.22", None), ("", None), (None, None), ("x" * 201, None),
                                         ("Kenya since 2019", "Kenya since 2019")])
def test_a_title_by_the_model_is_kept_only_when_it_holds_no_value(answers, title, kept):
    answers({"title": title, "text": "It was [C1]."})
    assert writer.by_model("text", KENYA)[0] == kept


def test_the_text_as_it_stands_and_what_the_author_asks_go_to_the_model(answers):
    answers({"text": "Shorter: [C5]."})
    now = [[{"text": "It was "}, {"claim": "clm_KEN2023", "display": "1,811.22", "verified": True},
            {"text": ", not "}, {"claim": "clm_gone", "display": "7.00", "verified": False}, {"text": "."}]]
    writer.by_model("text", KENYA, instruction="Make it shorter.", now=now)
    assert "The text now:\nIt was [C5], not 7.00." in answers.asked[0]
    assert answers.asked[0].endswith("The author asks: Make it shorter.")


def test_with_too_many_facts_the_telling_ones_are_sent(answers, monkeypatch):
    monkeypatch.setattr(writer, "MOST_FACTS", 4)
    answers({"text": "It was [C3] in 2023."})
    assert text(writer.write(KENYA)) == ["It was [1,811.22] in 2023."]
    facts = [line for line in answers.asked[0].split("\n") if line.startswith("[C")]
    # The first, the lowest and the last, which is the highest as well.
    assert [line.split(", ")[-1].split(":")[0] for line in facts] == ["2019", "2020", "2023"]
    assert "first, the lowest, the highest and the last" in answers.asked[0]


def test_with_far_too_many_only_the_two_ends_of_the_ranking_are_sent(monkeypatch):
    monkeypatch.setattr(writer, "MOST_FACTS", 8)
    made = [claim for number in range(10) for claim in series("1", str(number + 2), economy=(f"E{number}", f"Economy {number}"))]
    kept, said = writer.telling(made)
    assert {claim["economy"]["code"] for claim in kept} == {"E0", "E1", "E8", "E9"} and len(kept) == 8
    assert "more economies" in said


def test_a_report_written_by_the_model_is_checked_like_any_other(client, planned, run_jobs, answers):
    answers(*[{"text": "The latest value, [C5], is the highest."}] * 3, GOOD)
    client.post(f"/reports/{planned['id']}/generate")
    run_jobs()
    now = client.get(f"/reports/{planned['id']}").json()
    widgets = {widget["type"]: widget for widget in now["pages"][0]["widgets"]}
    assert len(widgets["narrative"]["content"]["blocks"]) == 2
    assert {type: widget["insight"] and widget["insight"]["origin"] for type, widget in widgets.items()} == {
        "kpi": "model", "narrative": None, "chart": "model", "table": "model"}
    assert now["verified"] == {"n": 17, "m": 17}
    assert "Audience: Economists and analysts." in answers.asked[0] and "Tone: Analytical." in answers.asked[0]


def test_model_mode_off_disables_even_with_url(server, monkeypatch):
    monkeypatch.setattr(settings, "model_mode", "off")
    assert model.on() is False


def test_apim_claude_fetches_caches_token_and_parses_fenced_json(monkeypatch):
    calls = []

    class Handler(BaseHTTPRequestHandler):
        def do_POST(self):
            raw = self.rfile.read(int(self.headers["Content-Length"])).decode()
            calls.append((self.path, dict(self.headers), raw))
            self.send_response(200)
            self.end_headers()
            if self.path.endswith("/oauth2/v2.0/token"):
                self.wfile.write(json.dumps({"access_token": f"tok-{len(calls)}", "expires_in": 3600}).encode())
            else:
                reply = {
                    "output": {"message": {"content": [{"text": '```json\n{"title": "T", "text": "From Claude"}\n```'}]}},
                    "usage": {"inputTokens": 80, "outputTokens": 20},
                }
                self.wfile.write(json.dumps(reply).encode())

        def log_message(self, *args):
            pass

    srv = HTTPServer(("127.0.0.1", 0), Handler)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    try:
        base = f"http://127.0.0.1:{srv.server_port}"
        monkeypatch.setattr(model, "AAD_TOKEN_URL", f"{base}/{{tenant_id}}/oauth2/v2.0/token")
        monkeypatch.setattr(model, "_token_cache", {"key": None, "token": "", "expires_at": 0.0})
        monkeypatch.setattr(settings, "model_mode", "apim")
        monkeypatch.setattr(settings, "apim_env", "QA")
        monkeypatch.setattr(settings, "apim_base_urls", {"QA": f"{base}/apim"})
        monkeypatch.setattr(settings, "apim_scopes", {"QA": "api://qa/.default"})
        monkeypatch.setattr(settings, "apim_tenant_id", "tenant-1")
        monkeypatch.setattr(settings, "apim_client_id", "client-1")
        monkeypatch.setattr(settings, "apim_client_secret", "secret-1")
        monkeypatch.setattr(settings, "apim_subscription_key", "sub-key-1")
        monkeypatch.setattr(settings, "apim_model_id", "anthropic.claude-3-5-sonnet")
        model.used.clear()

        assert model.on() is True
        assert model.ask("the rules", "the request") == {"title": "T", "text": "From Claude"}
        # Second call reuses cached AAD token (only 1 token request total).
        assert model.ask("the rules", "second request") == {"title": "T", "text": "From Claude"}

        token_calls = [c for c in calls if c[0].endswith("/oauth2/v2.0/token")]
        model_calls = [c for c in calls if "/bedrock/model/" in c[0]]
        assert len(token_calls) == 1
        assert len(model_calls) == 2
        path, headers, raw = model_calls[0]
        assert path == "/apim/bedrock/model/anthropic.claude-3-5-sonnet/converse"
        assert headers["Authorization"] == "Bearer tok-1"
        assert headers["Ocp-Apim-Subscription-Key"] == "sub-key-1"
        body = json.loads(raw)
        assert body["system"] == [{"text": "the rules"}]
        assert body["messages"] == [{"role": "user", "content": [{"text": "the request"}]}]
        assert [(u["model"], u["tokens_in"], u["tokens_out"]) for u in model.used] == [
            ("anthropic.claude-3-5-sonnet", 80, 20),
            ("anthropic.claude-3-5-sonnet", 80, 20),
        ]
    finally:
        srv.shutdown()


def test_map_insight_uses_model_without_key_error(answers):
    answers({"text": "The latest value is [C5]."})
    made = writer.insight("map", KENYA, READER)
    assert made["origin"] == "model"
    assert [piece.get("display") for piece in made["children"]] == [None, "1,811.22", None]


def test_cancelling_assist_job_resets_widget_to_draft(client, draft, server):
    widget_id = draft["pages"][0]["widgets"][0]["id"]
    job_id = client.post(f"/widgets/{widget_id}/assist", json={"instruction": "Shorten it."}).json()["job_id"]
    cancelled = client.post(f"/jobs/{job_id}/cancel").json()
    assert cancelled["status"] == "cancelled"
    now = client.get(f"/reports/{draft['id']}").json()
    assert now["pages"][0]["widgets"][0]["state"] == "draft"


def busy(monkeypatch, times, after="2"):
    """The service refuses the first calls with "too many requests". Returns the pauses made."""
    calls, pauses = [], []

    def send(system, user, ledger, patience):
        calls.append(user)
        if len(calls) <= times:
            raise HTTPError("http://x", 429, "busy", {"Retry-After": after} if after else {}, None)
        return {"text": "Hello"}

    monkeypatch.setattr(model, "_ask_key", send)
    monkeypatch.setattr(model.time, "sleep", pauses.append)
    monkeypatch.setattr(settings, "model_url", "http://127.0.0.1:9/v1")
    return pauses


@pytest.mark.parametrize("after, waited", [("2", [2.0, 2.0]), (None, [5.0, 10.0])], ids=["as asked", "no time named"])
def test_a_busy_model_is_asked_again(monkeypatch, after, waited):
    pauses = busy(monkeypatch, 2, after)
    assert model.ask("the rules", "the request") == {"text": "Hello"}
    assert pauses == waited


@pytest.mark.parametrize("times, after, patience", [(3, "2", 30), (1, "40", 30)], ids=["still busy", "too long to wait"])
def test_a_model_that_stays_busy_is_a_failure(monkeypatch, times, after, patience):
    pauses = busy(monkeypatch, times, after)
    with pytest.raises(Failure):
        model.ask("the rules", "the request", patience)
    assert sum(pauses) <= patience


LONG = {"text": "The value was high " * 12 + "[C5]."}


def test_a_caption_that_is_too_long_goes_back_once(answers):
    answers(LONG, {"text": "The latest value was [C5]."})
    made = writer.insight("map", KENYA)
    assert made["origin"] == "model" and len(answers.asked) == 2 and "at most 25 words" in answers.asked[1]


def test_a_caption_that_stays_too_long_is_not_used(answers):
    answers(LONG, LONG)
    assert writer.insight("chart", KENYA)["origin"] == "template"


def test_the_main_text_and_what_the_author_asks_may_be_longer(answers):
    answers(LONG)
    assert len(writer.by_model("text", KENYA)[1]) == 1
    answers(LONG)
    assert writer.insight("chart", KENYA, instruction="Say more.")["origin"] == "model"
