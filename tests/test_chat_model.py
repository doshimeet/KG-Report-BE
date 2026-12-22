"""The chat with the AI model: what the model may be used for in the chat, and the rules that answer when it may not be used or does
not keep its rules. The model is a script here: nothing leaves this machine."""
import pytest

from app import chat, chat_model, changes, data_query, gateway, model, usage
from app.errors import Failure
from app.settings import settings
from tests.test_chats import INFLATION, a_chat, last, send  # noqa: F401
from tests.test_parse import lists  # noqa: F401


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

    def ask(system, user, patience=None, ledger=None):
        which = "explain" if system == chat_model.EXPLAIN else "read" if system == changes.MODEL_RULES else "write"
        script.calls.append((which, user))
        if which not in script.said:
            raise Failure("model-unavailable", "no script")
        said = script.said[which]
        reply = said.pop(0) if isinstance(said, list) else said
        (model.used if ledger is None else ledger).append({"model": "chat-small", "tokens_in": 100, "tokens_out": 20, "seconds": 0.1})
        return reply

    script = type("Script", (), {"calls": [], "said": {"read": {}}})()
    monkeypatch.setattr(model, "ask", ask)
    return script


def reply_to(client, chat_id, text):
    send(client, chat_id, text)
    return last(client, chat_id)


def test_a_greeting_gets_a_short_reply_with_no_data(client, a_chat, scripted):
    scripted.said["read"] = {"reply": "I can show World Bank data. Name a country and an indicator."}
    reply = reply_to(client, a_chat["id"], "hi, what can you do?")
    assert reply["text"].startswith("I can show") and reply["widgets"] == [] and reply["agent"] == "assistant"
    assert [call[0] for call in scripted.calls] == ["read"]


def test_a_greeting_reply_that_states_a_figure_is_not_used(client, a_chat, scripted):
    scripted.said["read"] = {"reply": "Inflation is 5.1 percent."}
    reply = reply_to(client, a_chat["id"], "hello")
    assert reply["model"] == "rules" and reply["question"]["topic"] == "economies"


def test_the_model_is_not_used_when_it_may_not_receive_what_people_type(client, a_chat, scripted, monkeypatch):
    monkeypatch.setattr(settings, "model_url", "https://models.example.com/v1")
    reply = reply_to(client, a_chat["id"], INFLATION)
    assert scripted.calls == [] and reply["model"] == "rules" and reply["question"]["topic"] == "period"


def test_the_correction_of_the_form_is_not_asked_of_a_model_that_may_not_receive_it(client, scripted, monkeypatch):
    monkeypatch.setattr(settings, "model_url", "https://models.example.com/v1")
    sent = client.post("/requests/correct", json={"texts": {"request": "Compair inflation"}})
    assert sent.json() == {"available": False, "texts": {"request": "Compair inflation"}, "on_topic": None, "report_type": None} and scripted.calls == []


def test_the_model_is_not_used_while_the_allowance_is_used_up(client, a_chat, scripted, monkeypatch):
    monkeypatch.setattr(usage.catalog.LIMITS, "tokens_per_person_per_day", 0)
    reply = reply_to(client, a_chat["id"], INFLATION)
    assert scripted.calls == [] and reply["model"] == "rules"


def test_quotes_from_a_document_go_to_the_model_with_labels_and_come_back_as_a_pointer(client, scripted):
    scripted.said["explain"] = {"text": "The document speaks to it, see [QA]."}
    doc = client.post("/documents", files={"file": ("note.txt", b"Prices were discussed at length in the annual review meeting.")}).json()
    chat_id = client.post("/chats", json={"document_id": doc["id"]}).json()["id"]
    reply = reply_to(client, chat_id, "what does the review say about prices")
    assert "[QA] Prices were discussed" in scripted.calls[-1][1]
    assert reply["text"] == "The document speaks to it, see (quote A)." and reply["quotes"][0]["text"].startswith("Prices were discussed")


def test_a_reply_about_a_document_is_the_template_when_the_model_breaks_its_rules(client, scripted):
    scripted.said["explain"] = [{"text": "It says 7.5 percent."}, {"text": "It says 7.5 percent."}]
    doc = client.post("/documents", files={"file": ("note.txt", b"Prices were discussed at length in the annual review meeting.")}).json()
    chat_id = client.post("/chats", json={"document_id": doc["id"]}).json()["id"]
    reply = reply_to(client, chat_id, "what does the review say about prices")
    assert reply["text"] == "Here is what the document says about it." and reply["model"] == "rules"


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
