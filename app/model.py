"""The AI model: one call that sends a request and returns the reply. The only module that talks to it.

Supports both a direct OpenAI-compatible chat completions endpoint (API key mode) and a corporate APIM gateway
authenticated with Azure AD Client Credentials + subscription key (Claude Bedrock Converse).
"""
import json
import logging
import re
import ssl
import threading
import time
import urllib.parse
import urllib.request

from app.errors import Failure
from app.settings import settings

log = logging.getLogger(__name__)
# Seconds to wait for one reply.
PATIENCE = 120
# Refresh AAD bearer tokens 60 seconds before expiry.
TOKEN_BUFFER = 60
AAD_TOKEN_URL = "https://login.microsoftonline.com/{tenant_id}/oauth2/v2.0/token"
FENCE = re.compile(r"^```(?:json)?\s*\n?(.*?)\n?```\s*$", re.DOTALL | re.IGNORECASE)
# One entry for each call since the list was last emptied: what the ledger needs to know.
used = []
# Set by the worker for the length of one job while the switch that stops AI work is on.
stopped = False
_token_lock = threading.Lock()
_token_cache: dict = {"key": None, "token": "", "expires_at": 0.0}


def _apim_base_url() -> str:
    return (settings.apim_base_url or settings.apim_base_urls.get(settings.apim_env, "")).strip()


def _apim_scope() -> str:
    return (settings.apim_scope or settings.apim_scopes.get(settings.apim_env, "")).strip()


def mode() -> str:
    """Active model mode: 'off', 'key', or 'apim'."""
    chosen = settings.model_mode
    if chosen == "off":
        return "off"
    if chosen == "apim":
        ready = all((_apim_base_url(), _apim_scope(), settings.apim_tenant_id, settings.apim_client_id,
                     settings.apim_client_secret, settings.apim_model_id))
        return "apim" if ready else "off"
    if chosen in ("key", ""):
        return "key" if settings.model_url else "off"
    return "off"


def on() -> bool:
    """False when no model is set up, or while AI work is stopped. The template writes then."""
    return mode() != "off" and not stopped


def _ssl_context():
    if settings.apim_ssl_verify:
        return None
    return ssl._create_unverified_context()


def _get_aad_token() -> str:
    """Obtain and cache an Azure AD Bearer token using the OAuth2 Client Credentials flow."""
    scope = _apim_scope()
    cache_key = (settings.apim_tenant_id, settings.apim_client_id, settings.apim_client_secret, scope)
    now = time.monotonic()
    with _token_lock:
        if _token_cache["key"] == cache_key and _token_cache["token"] and now < _token_cache["expires_at"] - TOKEN_BUFFER:
            return _token_cache["token"]
        form = urllib.parse.urlencode({
            "client_id": settings.apim_client_id,
            "client_secret": settings.apim_client_secret,
            "scope": scope,
            "grant_type": "client_credentials",
        }).encode()
        url = AAD_TOKEN_URL.format(tenant_id=urllib.parse.quote(settings.apim_tenant_id, safe=""))
        req = urllib.request.Request(url, form, {"Content-Type": "application/x-www-form-urlencoded"})
        with urllib.request.urlopen(req, timeout=PATIENCE, context=_ssl_context()) as reply:
            payload = json.load(reply)
        token = payload["access_token"]
        expires_in = float(payload.get("expires_in", 3600))
        _token_cache.update(key=cache_key, token=token, expires_at=time.monotonic() + expires_in)
        return token


def _record(model_name: str, tokens_in: int, tokens_out: int, started: float) -> None:
    seconds = round(time.monotonic() - started, 1)
    used.append({"model": model_name, "tokens_in": tokens_in, "tokens_out": tokens_out, "seconds": seconds})
    log.info("model %s answered in %.1f s: %d tokens in, %d out", model_name, seconds, tokens_in, tokens_out)


def _extract_json(text: str) -> dict:
    cleaned = text.strip()
    match = FENCE.match(cleaned)
    if match:
        cleaned = match.group(1).strip()
    said = json.loads(cleaned)
    if not isinstance(said, dict):
        raise ValueError("the reply is not an object")
    return said


def _ask_key(system: str, user: str) -> dict:
    body = {"model": settings.model_name, "temperature": 0, "response_format": {"type": "json_object"},
            "messages": [{"role": "system", "content": system}, {"role": "user", "content": user}]}
    headers = {"Content-Type": "application/json"}
    if settings.model_key:
        # A gateway may ask for the key under another name. Both common ones are sent.
        headers |= {"Authorization": f"Bearer {settings.model_key}", "api-key": settings.model_key}
    request = urllib.request.Request(settings.model_url.rstrip("/") + "/chat/completions", json.dumps(body).encode(),
                                     headers)
    started = time.monotonic()
    with urllib.request.urlopen(request, timeout=PATIENCE) as reply:
        answer = json.load(reply)
    # Written down before the answer is read, because an answer that cannot be used was paid for too.
    tokens = answer.get("usage") or {}
    written = tokens.get("completion_tokens", 0)
    _record(settings.model_name, tokens.get("total_tokens", written) - written, written, started)
    return _extract_json(answer["choices"][0]["message"]["content"])


def _ask_apim_claude(system: str, user: str) -> dict:
    started = time.monotonic()
    token = _get_aad_token()
    headers = {"Authorization": f"Bearer {token}", "Content-Type": "application/json"}
    if settings.apim_subscription_key:
        headers["Ocp-Apim-Subscription-Key"] = settings.apim_subscription_key
    model_id = settings.apim_model_id
    url = f"{_apim_base_url().rstrip('/')}/bedrock/model/{urllib.parse.quote(model_id, safe=':.-_')}/converse"
    body = {
        "anthropic_version": settings.apim_anthropic_version,
        "max_tokens": settings.apim_max_tokens,
        "temperature": 0,
        "system": [{"text": system}],
        "messages": [{"role": "user", "content": [{"text": user}]}],
    }
    request = urllib.request.Request(url, json.dumps(body).encode(), headers)
    with urllib.request.urlopen(request, timeout=PATIENCE, context=_ssl_context()) as reply:
        answer = json.load(reply)
    tokens = answer.get("usage") or {}
    _record(model_id, tokens.get("inputTokens", 0), tokens.get("outputTokens", 0), started)
    content = answer["output"]["message"]["content"]
    text = "".join(item["text"] for item in content if isinstance(item, dict) and "text" in item)
    return _extract_json(text)


def ask(system: str, user: str) -> dict:
    """The model's reply to one request, which must be a JSON object."""
    active = mode()
    try:
        if active == "apim":
            return _ask_apim_claude(system, user)
        return _ask_key(system, user)
    except (OSError, ValueError, LookupError, TypeError, AttributeError) as error:
        raise Failure("model-unavailable", "The AI model gave no usable answer.") from error
