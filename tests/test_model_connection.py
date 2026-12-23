"""The AI model stays connected through the whole app: a new chat, a report made and written, and the chat beside that report.
A stand-in for the company gateway (login and model) runs on this machine, so every call goes over HTTP as the real ones do."""
import json
import threading
from http.server import BaseHTTPRequestHandler, HTTPServer

import pytest

from app import catalog, changes, chat, data_query, model
from app.settings import settings
from tests.test_chats import INFLATION, a_chat, last, send  # noqa: F401
from tests.test_parse import lists  # noqa: F401

NAME = "us.anthropic.claude-sonnet-4-5-20250929-v1:0"


@pytest.fixture
def company(monkeypatch):
    """company.valid is the token it takes now, company.status what the model route answers, company.said the answer to a chat message,
    company.seen the kinds of call it got."""
    class Handler(BaseHTTPRequestHandler):
        def answer(self, status, body):
            self.send_response(status)
            self.end_headers()
            self.wfile.write(json.dumps(body).encode())

        def do_POST(self):
            raw = self.rfile.read(int(self.headers["Content-Length"]))
            if self.path.endswith("/oauth2/v2.0/token"):
                srv.seen.append("login")
                if srv.wrong_secret:
                    return self.answer(srv.wrong_secret, {"error": "invalid_client"})
                srv.valid = f"tok-{srv.seen.count('login')}"
                return self.answer(200, {"access_token": srv.valid, "expires_in": 3600})
            if self.headers["Authorization"] != f"Bearer {srv.valid}":
                srv.seen.append("refused")
                return self.answer(401, {})
            status = srv.status.pop(0) if srv.status else 200
            if status != 200:
                srv.seen.append(str(status))
                return self.answer(status, {})
            asked = json.loads(raw)
            read = asked["system"][0]["text"] == changes.MODEL_RULES
            srv.seen.append("read" if read else "write")
            said = srv.said if read else {"title": "In short", "text": "The values are shown."}
            if isinstance(said, list):
                said = said.pop(0)
            self.answer(200, {"output": {"message": {"content": [{"text": json.dumps(said)}]}}, "usage": {"inputTokens": 90, "outputTokens": 10}})

        def log_message(self, *args):
            pass

    srv = HTTPServer(("127.0.0.1", 0), Handler)
    srv.valid, srv.status, srv.seen, srv.wrong_secret = "", [], [], 0
    srv.said = {"reply": "Name a country and an indicator, or a change to make."}
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    base = f"http://127.0.0.1:{srv.server_port}"
    monkeypatch.setattr(model, "AAD_TOKEN_URL", base + "/{tenant_id}/oauth2/v2.0/token")
    monkeypatch.setattr(model, "_token_cache", {"key": None, "token": "", "expires_at": 0.0})
    monkeypatch.setattr(model, "RETRY_AFTER", 0)
    for name, value in {"model_mode": "apim", "apim_base_url": base, "apim_scope": "api://x/.default", "apim_tenant_id": "t", "apim_client_id": "c",
                        "apim_client_secret": "s", "apim_model_id": NAME}.items():
        monkeypatch.setattr(settings, name, value)
    monkeypatch.setattr(chat, "INLINE", True)
    data_query.answers.clear()
    model.used.clear()
    yield srv
    srv.shutdown()


def said_by(client, chat_id, text="hello"):
    send(client, chat_id, text)
    reply = last(client, chat_id)
    return reply["model"], reply["model_note"]


@pytest.fixture
def beside(client, company, draft):
    """The chat of a report that the model has just written, as after the guided flow."""
    return client.post("/chats", json={"report_id": draft["id"], "introduce": True}).json()


def test_a_new_chat_and_the_chat_after_a_guided_report_are_both_answered_by_the_model(client, company, a_chat, beside):
    assert "write" in company.seen, "the report was written by the model too"
    assert said_by(client, a_chat["id"]) == (NAME, None)
    assert said_by(client, beside["id"]) == (NAME, None)
    assert said_by(client, a_chat["id"]) == (NAME, None)
    assert company.seen.count("login") == 1


def test_the_first_message_after_a_guided_report_does_not_say_that_there_is_no_model(client, beside):
    first = last(client, beside["id"])
    assert first["text"].startswith("Your report is ready") and first["model"] is None and first["model_note"] is None


def test_a_token_withdrawn_while_the_app_runs_is_renewed(client, company, beside):
    company.valid = "another"
    assert said_by(client, beside["id"]) == (NAME, None)
    assert company.seen[-3:] == ["refused", "login", "read"]


@pytest.mark.parametrize("status", [429, 500, 503])
def test_a_moment_of_trouble_does_not_drop_the_model(client, company, beside, status):
    company.status = [status]
    assert said_by(client, beside["id"]) == (NAME, None)


@pytest.mark.parametrize("status, note", [(429, "busy"), (503, "service"), (403, "access"), (404, "service")])
def test_trouble_that_lasts_is_named(client, company, beside, status, note):
    company.status = [status] * 4
    assert said_by(client, beside["id"]) == ("rules", note)


@pytest.mark.parametrize("status", [400, 401])
def test_a_wrong_secret_is_named_and_not_tried_twice_in_one_call(client, company, a_chat, status):
    company.wrong_secret = status
    assert said_by(client, a_chat["id"]) == ("rules", "login")
    assert company.seen == ["login"]


def test_the_model_is_back_as_soon_as_the_service_is(client, company, a_chat):
    company.wrong_secret = 401
    assert said_by(client, a_chat["id"])[0] == "rules"
    company.wrong_secret = 0
    assert said_by(client, a_chat["id"]) == (NAME, None)


def test_a_change_that_cannot_be_made_goes_back_to_the_model_once(client, company, beside):
    bad = {"changes": [{"action": "rename", "widget": 99, "value": "No such widget"}]}
    company.said = [bad, {"changes": [{"action": "rename_report", "value": "Kenya at a glance"}]}]
    assert said_by(client, beside["id"], "call it Kenya at a glance") == (NAME, None)
    assert last(client, beside["id"])["changes"][0]["value"] == "Kenya at a glance"
    company.said = [bad, bad]
    assert said_by(client, beside["id"], "something odd") == ("rules", "answer")


def test_a_used_up_allowance_a_stop_and_a_missing_model_are_named(client, company, a_chat, monkeypatch):
    with monkeypatch.context() as small:
        small.setattr(catalog.LIMITS, "tokens_per_person_per_day", 0)
        assert said_by(client, a_chat["id"]) == ("rules", "allowance")
    client.put("/admin/ai-work", json={"stopped": True, "reason": "test"})
    assert said_by(client, a_chat["id"]) == ("rules", "stopped")
    client.put("/admin/ai-work", json={"stopped": False, "reason": "test"})
    monkeypatch.setattr(settings, "model_mode", "off")
    assert said_by(client, a_chat["id"]) == ("rules", "not_set_up")
