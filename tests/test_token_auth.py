"""AUTH_MODE=token: the shared bearer token, as in the PRISM back end."""
import pytest

from app import auth
from app.settings import settings

TOKEN = "t" * 12 + "k" * 20


@pytest.fixture
def locked(monkeypatch):
    monkeypatch.setattr(settings, "auth_mode", "token")
    monkeypatch.setattr(settings, "api_token", TOKEN)


def test_a_request_without_a_token_is_401_with_a_challenge(client, locked):
    reply = client.get("/reports")
    assert (reply.status_code, reply.json()["code"], reply.headers["www-authenticate"]) == (401, "unauthenticated", "Bearer")


@pytest.mark.parametrize("header", ["Bearer wrong-token-wrong-token-wrong", "Basic " + TOKEN, "Bearer", TOKEN, "Bearer "])
def test_a_wrong_token_is_401(client, locked, header):
    assert client.get("/reports", headers={"Authorization": header}).status_code == 401


def test_the_right_token_is_let_in_and_acts_as_one_author_never_the_product_owner(client, locked):
    headers = {"Authorization": f"Bearer {TOKEN}"}
    assert client.get("/reports", headers=headers).status_code == 200
    me = client.get("/me", headers=headers).json()
    assert me["id"] == "usr_api_token" and "product_owner" not in me["roles"]
    assert client.put("/admin/ai-work", headers=headers, json={"stopped": True}).status_code == 403


def test_every_route_but_health_asks_for_the_token(client, locked):
    from app.main import app
    open_routes = []
    for path, ops in app.openapi()["paths"].items():
        for method, op in ops.items():
            if not any("HTTPBearer" in scheme for scheme in (s for s in op.get("security", []))):
                open_routes.append(f"{method} {path}")
    assert open_routes == []
    assert client.get("/health").status_code == 200


def test_the_token_is_not_in_the_openapi_document_or_a_reply(client, locked):
    assert TOKEN not in client.get("/openapi.json").text
    assert TOKEN not in client.get("/reports").text


def test_a_cors_preflight_needs_no_token(client, locked):
    reply = client.options("/reports", headers={"Origin": "http://localhost:3000", "Access-Control-Request-Method": "GET",
                                                "Access-Control-Request-Headers": "authorization,idempotency-key"})
    assert reply.status_code == 200 and "authorization" in reply.headers["access-control-allow-headers"].lower()


@pytest.mark.parametrize("token", ["", "short", "x" * 23])
def test_a_token_that_is_too_short_stops_the_start(monkeypatch, token):
    monkeypatch.setattr(settings, "auth_mode", "token")
    monkeypatch.setattr(settings, "api_token", token)
    with pytest.raises(SystemExit):
        auth.check_settings()


def test_dev_mode_needs_no_token(client):
    assert client.get("/reports").status_code == 200
