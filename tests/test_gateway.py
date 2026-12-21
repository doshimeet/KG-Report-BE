"""The company AI gateway: the address with {model}, the login and the headers, and a model call through it."""
import json
import threading
import time
from http.server import BaseHTTPRequestHandler, HTTPServer

import pytest

from app import gateway, model
from app.errors import Failure
from app.settings import settings

REPLY = json.dumps({"choices": [{"message": {"content": '{"title": "T", "text": "Hello"}'}}],
                    "usage": {"total_tokens": 150, "completion_tokens": 30}})


@pytest.fixture
def server(monkeypatch):
    """A stand-in for the gateway and for the Azure AD login, on this machine. server.received lists (path, headers, body)."""
    class Handler(BaseHTTPRequestHandler):
        def do_POST(self):
            body = self.rfile.read(int(self.headers["Content-Length"]))
            received.append((self.path, self.headers, body.decode()))
            self.send_response(listening.status)
            self.end_headers()
            self.wfile.write(listening.token_reply.encode() if "/oauth2/" in self.path else REPLY.encode())

        def log_message(self, *args):
            pass

    received = []
    listening = HTTPServer(("127.0.0.1", 0), Handler)
    listening.status, listening.received = 200, received
    listening.token_reply = json.dumps({"access_token": "from-login", "expires_in": 3600})
    threading.Thread(target=listening.serve_forever, daemon=True).start()
    base = f"http://127.0.0.1:{listening.server_port}"
    for name, value in dict(model_url="", model_name="gpt-small", model_key="", gateway_token="", gateway_tenant_id="",
                            gateway_client_id="", gateway_client_secret="", gateway_scope="", gateway_subscription_key="",
                            gateway_ca_bundle="", gateway_chat_url=f"{base}/deployments/{{model}}/chat/completions?api-version=1").items():
        monkeypatch.setattr(settings, name, value)
    monkeypatch.setattr(gateway, "LOGIN", base)
    monkeypatch.setitem(gateway._token, "value", "")
    model.used.clear()
    yield listening
    listening.shutdown()


def test_no_gateway_is_set_up_in_the_tests():
    assert gateway.configured() is False


def test_the_address_gets_the_model_name_and_keeps_its_query(server):
    assert gateway.url("gpt-small").endswith("/deployments/gpt-small/chat/completions?api-version=1")


def test_a_call_goes_to_the_gateway_with_a_fixed_token_and_the_subscription_key(server, monkeypatch):
    monkeypatch.setattr(settings, "gateway_token", "fixed")
    monkeypatch.setattr(settings, "gateway_subscription_key", "sub")
    assert model.on() is True
    assert model.ask("the rules", "the request") == {"title": "T", "text": "Hello"}
    path, headers, body = server.received[0]
    assert path == "/deployments/gpt-small/chat/completions?api-version=1"
    assert (headers["Authorization"], headers["Ocp-Apim-Subscription-Key"]) == ("Bearer fixed", "sub")
    assert json.loads(body)["model"] == "gpt-small"


def test_without_a_fixed_token_the_login_makes_one_and_it_is_kept_until_it_is_about_to_expire(server, monkeypatch):
    for name, value in dict(gateway_tenant_id="tenant-1", gateway_client_id="client-1", gateway_client_secret="shh",
                            gateway_scope="api://x/.default").items():
        monkeypatch.setattr(settings, name, value)
    model.ask("the rules", "the request")
    model.ask("the rules", "the request")
    logins = [r for r in server.received if "/oauth2/" in r[0]]
    assert len(logins) == 1 and logins[0][0] == "/tenant-1/oauth2/v2.0/token"
    assert "grant_type=client_credentials" in logins[0][2] and "client_id=client-1" in logins[0][2]
    assert [r[1]["Authorization"] for r in server.received if "/oauth2/" not in r[0]] == ["Bearer from-login"] * 2
    # A token five minutes from its end is fetched again.
    gateway._token["expires"] = time.time() + 200
    model.ask("the rules", "the request")
    assert len([r for r in server.received if "/oauth2/" in r[0]]) == 2


def test_a_refused_login_is_a_model_failure_and_not_a_crash(server, monkeypatch):
    for name, value in dict(gateway_tenant_id="t", gateway_client_id="c", gateway_client_secret="s", gateway_scope="x").items():
        monkeypatch.setattr(settings, name, value)
    server.status = 401
    with pytest.raises(Failure) as failure:
        model.ask("the rules", "the request")
    assert failure.value.code == "model-unavailable"


def test_problems_names_what_is_missing_and_never_a_value(server, monkeypatch):
    assert gateway.problems() == ["GATEWAY_TENANT_ID is empty", "GATEWAY_CLIENT_ID is empty", "GATEWAY_CLIENT_SECRET is empty",
                                  "GATEWAY_SCOPE is empty"]
    monkeypatch.setattr(settings, "gateway_token", "fixed")
    assert gateway.problems() == []
    monkeypatch.setattr(settings, "model_name", "")
    monkeypatch.setattr(settings, "gateway_chat_url", "https://host/openai")
    assert gateway.problems() == ["MODEL_NAME is empty", "GATEWAY_CHAT_URL must end with /chat/completions (before any ?query)"]
    assert "fixed" not in " ".join(gateway.problems())
