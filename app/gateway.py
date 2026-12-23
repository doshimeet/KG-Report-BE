"""The company AI gateway (the World Bank's): where its chat route is, the login it wants and the headers it asks for.

Every setting is optional. With GATEWAY_CHAT_URL empty the model is whatever MODEL_URL says, as before. With it set, app/model.py
sends its chat calls here: to that address with {model} replaced by MODEL_NAME, with a bearer token (GATEWAY_TOKEN, or one from the
Azure AD login that GATEWAY_TENANT_ID, GATEWAY_CLIENT_ID, GATEWAY_CLIENT_SECRET and GATEWAY_SCOPE name, renewed five minutes before it
expires) and with GATEWAY_SUBSCRIPTION_KEY as Ocp-Apim-Subscription-Key when there is one. GATEWAY_CA_BUNDLE is the company's own
certificate file, used for the login and for the chat calls.
"""
import json
import ssl
import threading
import time
import urllib.parse
import urllib.request

from app.settings import settings

# Where the Azure AD login is. A name of its own so that a test can point it at this machine.
LOGIN = "https://login.microsoftonline.com"
_token = {"value": "", "expires": 0.0, "key": None}
_lock = threading.Lock()


def configured() -> bool:
    return bool(settings.gateway_chat_url.strip())


def problems() -> list[str]:
    """What is not set up yet, as short sentences with the names of the settings, never their values. Empty when the gateway can be used.
    With MODEL_MODE=apim it is the settings of the APIM mode (app/model.py) that are checked."""
    if settings.model_mode == "apim":
        base = settings.apim_base_url or settings.apim_base_urls.get(settings.apim_env, "")
        scope = settings.apim_scope or settings.apim_scopes.get(settings.apim_env, "")
        wanted = {"APIM_BASE_URL (or APIM_ENV with APIM_BASE_URLS)": base, "APIM_SCOPE (or APIM_ENV with APIM_SCOPES)": scope,
                  "APIM_TENANT_ID": settings.apim_tenant_id, "APIM_CLIENT_ID": settings.apim_client_id,
                  "APIM_CLIENT_SECRET": settings.apim_client_secret, "APIM_MODEL_ID": settings.apim_model_id}
        return [f"{name} is empty" for name, value in wanted.items() if not value.strip()]
    wanted = {"GATEWAY_CHAT_URL": settings.gateway_chat_url, "MODEL_NAME": settings.model_name}
    if not settings.gateway_token.strip():
        wanted |= {"GATEWAY_TENANT_ID": settings.gateway_tenant_id, "GATEWAY_CLIENT_ID": settings.gateway_client_id,
                   "GATEWAY_CLIENT_SECRET": settings.gateway_client_secret, "GATEWAY_SCOPE": settings.gateway_scope}
    found = [f"{name} is empty" for name, value in wanted.items() if not value.strip()]
    chat = urllib.parse.urlsplit(settings.gateway_chat_url.strip()).path.rstrip("/")
    if chat and not chat.endswith("/chat/completions"):
        found.append("GATEWAY_CHAT_URL must end with /chat/completions (before any ?query)")
    return found


def context() -> ssl.SSLContext:
    """The certificates to trust: the company's file when GATEWAY_CA_BUNDLE names one, else the usual ones."""
    return ssl.create_default_context(cafile=settings.gateway_ca_bundle.strip() or None)


def token() -> str:
    """The bearer token: the fixed one, or one from the Azure AD login."""
    if settings.gateway_token.strip():
        return settings.gateway_token.strip()
    tenant, client, scope = (settings.gateway_tenant_id.strip(), settings.gateway_client_id.strip(), settings.gateway_scope.strip())
    with _lock:
        if _token["value"] and _token["key"] == (tenant, client, scope) and time.time() < _token["expires"] - 300:
            return _token["value"]
        form = urllib.parse.urlencode({"grant_type": "client_credentials", "client_id": client, "scope": scope,
                                       "client_secret": settings.gateway_client_secret.strip()}).encode()
        request = urllib.request.Request(f"{LOGIN}/{tenant}/oauth2/v2.0/token", form,
                                         {"Content-Type": "application/x-www-form-urlencoded"})
        with urllib.request.urlopen(request, timeout=30, context=context()) as reply:
            answer = json.load(reply)
        _token.update(value=answer["access_token"], expires=time.time() + float(answer.get("expires_in", 3600)),
                      key=(tenant, client, scope))
        return _token["value"]


def forget() -> bool:
    """Drops the token of the Azure AD login, so that the next call logs in again. False when none was kept."""
    with _lock:
        kept = bool(_token["value"])
        _token.update(value="", expires=0.0, key=None)
    return kept


def url(model: str) -> str:
    """The chat address for a model: {model} in GATEWAY_CHAT_URL is replaced by its name."""
    return settings.gateway_chat_url.strip().replace("{model}", model)


def headers() -> dict[str, str]:
    """The headers of a call: the bearer token and, when there is one, the subscription key."""
    found = {"Authorization": f"Bearer {token()}"}
    if settings.gateway_subscription_key.strip():
        found["Ocp-Apim-Subscription-Key"] = settings.gateway_subscription_key.strip()
    return found
