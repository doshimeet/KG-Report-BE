"""AUTH_MODE=entra: the user's Microsoft Entra ID access token, signed here with a key made for the test."""
import json
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

import jwt
import pytest
from cryptography.hazmat.primitives.asymmetric import rsa

from app import auth, entra
from app.settings import settings

TENANT, CLIENT = "11111111-1111-1111-1111-111111111111", "22222222-2222-2222-2222-222222222222"
KEY = rsa.generate_private_key(public_exponent=65537, key_size=2048)
OTHER_KEY = rsa.generate_private_key(public_exponent=65537, key_size=2048)
ASHA, BEN = "aaaaaaaa-0000-0000-0000-000000000001", "bbbbbbbb-0000-0000-0000-000000000002"


def token(key=KEY, kid="one", algorithm="RS256", leave_out=(), **changed):
    now = int(time.time())
    claims = {"iss": f"https://login.microsoftonline.com/{TENANT}/v2.0", "aud": CLIENT, "tid": TENANT, "oid": ASHA,
              "name": "Asha Rao", "preferred_username": "asha@example.org", "scp": "access_as_user",
              "iat": now, "exp": now + 3600, **changed}
    return jwt.encode({k: v for k, v in claims.items() if k not in leave_out}, key, algorithm=algorithm, headers={"kid": kid})


def bearer(value):
    return {"Authorization": f"Bearer {value}"}


@pytest.fixture
def registered(monkeypatch):
    monkeypatch.setattr(settings, "auth_mode", "entra")
    monkeypatch.setattr(settings, "entra_tenant_id", TENANT)
    monkeypatch.setattr(settings, "entra_client_id", CLIENT)


@pytest.fixture
def signed_in(registered, monkeypatch):
    monkeypatch.setattr(entra, "_signing_key", lambda tenant, value: KEY.public_key())


def test_a_good_token_names_the_user(client, signed_in):
    assert client.get("/me", headers=bearer(token())).json() == {
        "id": f"usr_{ASHA}", "name": "Asha Rao", "email": "asha@example.org", "roles": ["author"]}


def test_a_version_1_token_is_accepted_too(client, signed_in):
    old = token(iss=f"https://sts.windows.net/{TENANT}/", aud=f"api://{CLIENT}", leave_out=("preferred_username",),
                upn="asha@example.org")
    assert client.get("/me", headers=bearer(old)).json()["email"] == "asha@example.org"


@pytest.mark.parametrize("changed", [
    {"exp": int(time.time()) - 600},
    {"aud": "33333333-3333-3333-3333-333333333333"},
    {"iss": "https://login.microsoftonline.com/44444444-4444-4444-4444-444444444444/v2.0"},
    {"tid": "44444444-4444-4444-4444-444444444444"},
    {"scp": "User.Read"},
    {"leave_out": ("scp",)},                              # an ID token, or an app-only token
    {"leave_out": ("oid",)},
    {"leave_out": ("exp",)},
    {"key": OTHER_KEY},
    {"key": "a-shared-secret-that-is-long-enough-for-hs256", "algorithm": "HS256"},
    {"key": None, "algorithm": "none"},
])
def test_a_token_that_does_not_pass_is_401(client, signed_in, changed):
    reply = client.get("/reports", headers=bearer(token(**changed)))
    assert (reply.status_code, reply.json()["code"], reply.headers["www-authenticate"]) == (401, "unauthenticated", "Bearer")


@pytest.mark.parametrize("headers", [{}, bearer("not-a-token"), {"Authorization": "Basic abc"}])
def test_no_token_or_no_jwt_is_401(client, signed_in, headers):
    assert client.get("/reports", headers=headers).status_code == 401


def test_a_refused_token_is_not_in_the_log_or_the_reply(client, signed_in, caplog):
    bad = token(aud="someone-else")
    reply = client.get("/reports", headers=bearer(bad))
    assert bad not in reply.text and bad not in caplog.text and "asha@example.org" not in caplog.text
    assert "sign-in refused" in caplog.text


def test_each_person_sees_only_their_own_reports(client, signed_in, intake_request):
    asha, ben = bearer(token()), bearer(token(oid=BEN, name="Ben", preferred_username="ben@example.org"))
    made = client.post("/reports", headers={**asha, "Idempotency-Key": "one"}, json=intake_request)
    assert made.status_code in (200, 201, 202), made.text
    assert len(client.get("/reports", headers=asha).json()) == 1
    assert client.get("/reports", headers=ben).json() == []


def test_only_the_app_role_turns_the_ai_switch(client, signed_in):
    change = {"stopped": False, "reason": "checking"}
    assert client.put("/admin/ai-work", headers=bearer(token()), json=change).status_code == 403
    owner = bearer(token(roles=["product_owner"]))
    assert client.put("/admin/ai-work", headers=owner, json=change).status_code == 200


class Keys(BaseHTTPRequestHandler):
    fetched: list[str] = []

    def do_GET(self):
        Keys.fetched.append(self.path)
        public = json.loads(jwt.algorithms.RSAAlgorithm.to_jwk(KEY.public_key()))
        body = json.dumps({"keys": [{**public, "kid": "one", "use": "sig"}]}).encode()
        self.send_response(200)
        self.send_header("Content-Type", "application/json")
        self.end_headers()
        self.wfile.write(body)

    def log_message(self, *args):
        pass


def test_the_keys_are_fetched_from_the_tenant_and_kept(client, registered, monkeypatch):
    server = ThreadingHTTPServer(("127.0.0.1", 0), Keys)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    monkeypatch.setattr(entra, "LOGIN", f"http://127.0.0.1:{server.server_port}")
    monkeypatch.setattr(entra, "_keys", {})
    Keys.fetched.clear()
    try:
        for _ in range(3):
            assert client.get("/me", headers=bearer(token())).status_code == 200
        assert client.get("/me", headers=bearer(token(kid="unknown"))).status_code == 401
    finally:
        server.shutdown()
    assert Keys.fetched == [f"/{TENANT}/discovery/v2.0/keys"]


def test_keys_that_cannot_be_fetched_are_503_and_not_a_way_in(client, registered, monkeypatch):
    monkeypatch.setattr(entra, "LOGIN", "http://127.0.0.1:9")
    monkeypatch.setattr(entra, "_keys", {})
    reply = client.get("/me", headers=bearer(token()))
    assert (reply.status_code, reply.json()["code"]) == (503, "sign_in_unavailable")


def test_without_the_two_ids_nobody_gets_in(client, monkeypatch):
    monkeypatch.setattr(settings, "auth_mode", "entra")
    assert client.get("/me", headers=bearer(token())).status_code == 401


@pytest.mark.parametrize("tenant, registration", [("", CLIENT), (TENANT, ""), ("contoso.onmicrosoft.com", CLIENT)])
def test_missing_or_wrong_ids_stop_the_start(monkeypatch, tenant, registration):
    monkeypatch.setattr(settings, "auth_mode", "entra")
    monkeypatch.setattr(settings, "entra_tenant_id", tenant)
    monkeypatch.setattr(settings, "entra_client_id", registration)
    with pytest.raises(SystemExit):
        auth.check_settings()
