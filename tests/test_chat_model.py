"""The chat with the AI model: free wording is read by the model, the reply is written from the claims, and the rules answer whenever
the model may not be used or does not keep its rules. The model is a script here: nothing leaves this machine."""
import json

import pytest

from app import chat, chat_model, data_query, db, gateway, model, usage
from app.errors import Problem
from app.settings import settings
from sqlalchemy import select
from tests.test_chats import INFLATION, a_chat, last, send  # noqa: F401
from tests.test_parse import lists  # noqa: F401

# What the model says to the first of the two calls of a reply, and then to the second.
UNDERSTOOD = {"kind": "data", "economies": ["Kenya", "Uganda"], "topics": ["inflation"], "from": 2015, "to": 2020, "reply": ""}


@pytest.fixture(autouse=True)
def inline(monkeypatch):
    monkeypatch.setattr(chat, "INLINE", True)
    data_query.answers.clear()


@pytest.fixture
def scripted(monkeypatch):
    """A model on this machine that answers from a script. scripted.calls lists what it was asked, as (kind, request)."""
    monkeypatch.setattr(settings, "model_url", "http://127.0.0.1:9/v1")
    monkeypatch.setattr(settings, "model_name", "chat-small")
    monkeypatch.setattr(settings, "gateway_chat_url", "")
    monkeypatch.setattr(settings, "model_is_private", False)
    model.used.clear()

    def ask(system, user, ledger=None):
        which = "understand" if system == chat_model.UNDERSTAND else "explain"
        script.calls.append((which, user))
        said = script.said[which]
        reply = said.pop(0) if isinstance(said, list) else said
        (model.used if ledger is None else ledger).append({"model": "chat-small", "tokens_in": 100, "tokens_out": 20, "seconds": 0.1})
        return reply

    script = type("Script", (), {"calls": [], "said": {"understand": UNDERSTOOD, "explain": {"text": "Inflation in Kenya was [C1]."}}})()
    monkeypatch.setattr(model, "ask", ask)
    return script


def reply_to(client, chat_id, text):
    send(client, chat_id, text)
    return last(client, chat_id)


def test_free_wording_is_read_by_the_model_and_the_reply_is_written_from_the_claims(client, a_chat, scripted):
    reply = reply_to(client, a_chat["id"], "how have prices been moving in Kenya and Uganda lately?")
    assert [w["type"] for w in reply["widgets"]] == ["chart", "kpi", "table"] and reply["request"]["period"] == {"from": 2015, "to": 2020}
    assert reply["model"] == "chat-small" and reply["text"].startswith("Inflation in Kenya was ")
    # The value in the text is the value of a claim of the query, shown as a report shows it, and was never typed by the model.
    assert [call[0] for call in scripted.calls] == ["understand", "explain"]
    facts = scripted.calls[1][1]
    assert "[C1] " in facts and "Facts:" in facts


def test_a_value_the_model_types_is_refused_twice_and_the_template_writes(client, a_chat, scripted):
    scripted.said["explain"] = [{"text": "Inflation in Kenya was 7.5 percent."}, {"text": "Kenya had 7.5 percent."}]
    reply = reply_to(client, a_chat["id"], "how have prices been moving in Kenya and Uganda lately?")
    assert reply["text"].startswith("Here is the data you asked for:") and reply["model"] == "rules"
    assert [call[0] for call in scripted.calls] == ["understand", "explain", "explain"]
    assert "was refused" in scripted.calls[2][1]


def test_a_marker_that_is_not_among_the_facts_is_refused(client, a_chat, scripted):
    scripted.said["explain"] = [{"text": "It was [C99]."}, {"text": "Inflation in Kenya was [C1]."}]
    reply = reply_to(client, a_chat["id"], "how have prices been moving in Kenya and Uganda lately?")
    assert reply["model"] == "chat-small" and "was refused" in scripted.calls[2][1]


def test_a_greeting_gets_a_short_reply_with_no_data(client, a_chat, scripted):
    scripted.said["understand"] = {"kind": "other", "reply": "I can show World Bank data. Name a country and an indicator."}
    reply = reply_to(client, a_chat["id"], "hi, what can you do?")
    assert reply["text"].startswith("I can show") and reply["widgets"] == [] and reply["agent"] == "assistant"
    assert [call[0] for call in scripted.calls] == ["understand"]


def test_a_greeting_reply_that_states_a_figure_is_not_used(client, a_chat, scripted):
    scripted.said["understand"] = {"kind": "other", "reply": "Inflation is 5.1 percent."}
    reply = reply_to(client, a_chat["id"], "hello")
    assert reply["model"] == "rules" and reply["question"]["topic"] == "economies"


def test_the_earlier_conversation_is_sent_so_that_a_follow_up_keeps_its_topic(client, a_chat, scripted):
    send(client, a_chat["id"], INFLATION + " from 2015 to 2020")
    scripted.calls.clear()
    reply_to(client, a_chat["id"], "and Uganda?")
    sent = scripted.calls[0][1]
    assert "Person: and Uganda?" in sent and "Compare inflation in Kenya and Uganda" in sent


def test_the_model_is_not_used_when_it_may_not_receive_what_people_type(client, a_chat, scripted, monkeypatch):
    monkeypatch.setattr(settings, "model_url", "https://models.example.com/v1")
    reply = reply_to(client, a_chat["id"], INFLATION)
    assert scripted.calls == [] and reply["model"] == "rules" and reply["question"]["topic"] == "period"


def test_the_model_is_not_used_while_ai_work_is_stopped_or_the_allowance_is_used_up(client, a_chat, scripted, monkeypatch):
    def refuse(session, user_id):
        raise Problem(429, "usage-cap-reached", "x", "x")
    monkeypatch.setattr(usage, "allow", refuse)
    reply = reply_to(client, a_chat["id"], INFLATION)
    assert scripted.calls == [] and reply["model"] == "rules"


def test_a_model_that_fails_leaves_the_rules_to_read_the_request(client, a_chat, scripted, monkeypatch):
    from app.errors import Failure

    def broken(system, user, ledger=None):
        raise Failure("model-unavailable", "no answer")
    monkeypatch.setattr(model, "ask", broken)
    reply = reply_to(client, a_chat["id"], INFLATION)
    assert reply["model"] == "rules" and reply["question"]["topic"] == "period"


def test_each_call_of_a_reply_is_in_the_ledger_for_the_person_who_chatted(client, a_chat, scripted):
    reply_to(client, a_chat["id"], "how have prices been moving in Kenya and Uganda lately?")
    with db.open_session() as session:
        rows = session.scalars(select(db.Usage)).all()
    assert len(rows) == 2 and {row.tokens_in for row in rows} == {100} and all(row.widget_id is None for row in rows)
    assert model.used == []


def test_quotes_from_a_document_go_to_the_model_with_labels_and_come_back_as_a_pointer(client, scripted, monkeypatch):
    scripted.said["understand"] = {"kind": "data", "economies": [], "topics": [], "from": None, "to": None, "reply": ""}
    scripted.said["explain"] = {"text": "The document speaks to it, see [QA]."}
    doc = client.post("/documents", files={"file": ("note.txt", b"Prices were discussed at length in the annual review meeting.")}).json()
    chat_id = client.post("/chats", json={"document_id": doc["id"]}).json()["id"]
    reply = reply_to(client, chat_id, "what does the review say about prices")
    assert "[QA] Prices were discussed" in scripted.calls[1][1]
    assert reply["text"] == "The document speaks to it, see (quote A)." and reply["quotes"][0]["text"].startswith("Prices were discussed")


@pytest.mark.parametrize("url, gateway_url, flagged, expected", [
    ("", "", False, False), ("http://localhost:11434/v1", "", False, True), ("http://127.0.0.1:8080/v1", "", False, True),
    ("http://[::1]:8080/v1", "", False, True), ("https://api.example.com/v1", "", False, False),
    ("https://api.example.com/v1", "", True, True), ("", "https://gw.example.com/chat/completions", False, True)])
def test_a_model_is_private_when_it_is_the_gateway_a_local_one_or_marked_so(monkeypatch, url, gateway_url, flagged, expected):
    for name, value in dict(model_url=url, gateway_chat_url=gateway_url, model_is_private=flagged).items():
        monkeypatch.setattr(settings, name, value)
    assert model.private() is expected


APIM = dict(model_mode="apim", apim_base_url="https://apim.example.com", apim_scope="api://x/.default", apim_tenant_id="t",
            apim_client_id="c", apim_client_secret="s", apim_model_id="model-x")


def set_all(monkeypatch, **values):
    for name, value in ({"model_mode": "", "model_url": "", "gateway_chat_url": "", "model_is_private": False, "model_name": "m"} | values).items():
        monkeypatch.setattr(settings, name, value)


def test_the_mode_is_picked_from_what_is_set_up(monkeypatch):
    set_all(monkeypatch, model_url="http://127.0.0.1:9/v1", gateway_chat_url="https://gw.example.com/chat/completions")
    assert model.mode() == "gateway"
    monkeypatch.setattr(settings, "model_mode", "key")
    assert model.mode() == "key"
    monkeypatch.setattr(settings, "model_mode", "gateway")
    monkeypatch.setattr(settings, "gateway_chat_url", "")
    assert model.mode() == "off" and not model.on()
    set_all(monkeypatch, **APIM)
    assert model.mode() == "apim"


def test_the_apim_gateway_and_the_gateway_are_private_a_key_to_a_public_address_is_not(monkeypatch):
    set_all(monkeypatch, **APIM)
    assert model.on() and model.private()
    set_all(monkeypatch, model_url="https://api.example.com/v1")
    assert model.on() and not model.private()


def test_a_call_in_any_mode_can_be_written_in_the_callers_ledger(monkeypatch):
    import time
    mine = []
    model._record("m", 3, 4, time.monotonic(), mine)
    assert [(call["tokens_in"], call["tokens_out"]) for call in mine] == [(3, 4)] and model.used == []


def test_the_gateway_check_looks_at_the_apim_settings_in_apim_mode(monkeypatch):
    set_all(monkeypatch, **APIM)
    assert gateway.problems() == []
    monkeypatch.setattr(settings, "apim_client_secret", "")
    monkeypatch.setattr(settings, "apim_model_id", "")
    assert gateway.problems() == ["APIM_CLIENT_SECRET is empty", "APIM_MODEL_ID is empty"]
