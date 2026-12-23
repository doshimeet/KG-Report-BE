"""The AI model: one call that sends a request and returns the reply. The only module that talks to it.

Four modes (settings.model_mode, see mode()): off, key (a direct OpenAI-compatible chat completions endpoint), gateway (the company
gateway in the OpenAI format, app/gateway.py) and apim (a corporate APIM gateway authenticated with Azure AD Client Credentials +
subscription key, Bedrock Converse).
"""
import json
import logging
import re
import ssl
import threading
import time
import urllib.error
import urllib.parse
import urllib.request
from contextvars import ContextVar

from app import gateway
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
# A list of its own for the calls of one request to the API, which must not mix with those of another (usage.charged).
apart: ContextVar[list | None] = ContextVar("apart", default=None)
# Set by the worker for the length of one job while the switch that stops AI work is on.
stopped = False
# Seconds before the second try of a call that failed for a passing reason.
RETRY_AFTER = 2
PASSING = (429, 500, 502, 503, 504)
# Why calls failed (kind()), one entry for each, when the caller wants to know: the chat tells the person.
trouble: ContextVar[list | None] = ContextVar("trouble", default=None)
_token_lock = threading.Lock()
_token_cache: dict = {"key": None, "token": "", "expires_at": 0.0}


def _apim_base_url() -> str:
    return (settings.apim_base_url or settings.apim_base_urls.get(settings.apim_env, "")).strip()


def _apim_scope() -> str:
    return (settings.apim_scope or settings.apim_scopes.get(settings.apim_env, "")).strip()


def mode() -> str:
    """Active model mode: 'off', 'key', 'gateway' or 'apim'. Empty settings.model_mode picks the gateway when GATEWAY_CHAT_URL is set,
    else key when MODEL_URL is set, else off."""
    chosen = settings.model_mode
    if chosen == "off":
        return "off"
    if chosen == "apim":
        ready = all((_apim_base_url(), _apim_scope(), settings.apim_tenant_id, settings.apim_client_id,
                     settings.apim_client_secret, settings.apim_model_id))
        return "apim" if ready else "off"
    if chosen == "gateway" or (chosen == "" and gateway.configured()):
        return "gateway" if gateway.configured() else "off"
    if chosen in ("key", ""):
        return "key" if settings.model_url else "off"
    return "off"


def name() -> str:
    """The ID of the model that answers now."""
    return settings.apim_model_id if mode() == "apim" else settings.model_name


def on() -> bool:
    """False when no model is set up, or while AI work is stopped. The template writes then."""
    return mode() != "off" and not stopped


def private() -> bool:
    """True when what a person types and the text of their documents may be sent to the model: a company gateway (mode gateway or apim),
    a model on this machine, or an address that MODEL_IS_PRIVATE says is the company's own. The chat uses the model only then."""
    active = mode()
    if active in ("gateway", "apim") or (active == "key" and settings.model_is_private):
        return True
    host = (urllib.parse.urlsplit(settings.model_url).hostname or "").lower()
    return active == "key" and (host == "localhost" or host == "::1" or host.startswith("127."))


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


def _record(model_name: str, tokens_in: int, tokens_out: int, started: float, ledger: list | None = None) -> None:
    seconds = round(time.monotonic() - started, 1)
    (used if ledger is None else ledger).append({"model": model_name, "tokens_in": tokens_in, "tokens_out": tokens_out, "seconds": seconds})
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


def _chat_completions(address: str, headers: dict, context, system: str, user: str, ledger: list | None, patience: float = PATIENCE) -> dict:
    """One call to an OpenAI-format chat completions address."""
    body = {"model": settings.model_name, "temperature": 0, "response_format": {"type": "json_object"},
            "messages": [{"role": "system", "content": system}, {"role": "user", "content": user}]}
    # A name of our own: some services (behind Cloudflare, like Groq) refuse the default "Python-urllib" with a 403.
    request = urllib.request.Request(address, json.dumps(body).encode(),
                                     {"Content-Type": "application/json", "User-Agent": "atlas-studio-api/1.0"} | headers)
    started = time.monotonic()
    with urllib.request.urlopen(request, timeout=patience, context=context) as reply:
        answer = json.load(reply)
    # Written down before the answer is read, because an answer that cannot be used was paid for too.
    tokens = answer.get("usage") or {}
    written = tokens.get("completion_tokens", 0)
    _record(settings.model_name, tokens.get("total_tokens", written) - written, written, started, ledger)
    return _extract_json(answer["choices"][0]["message"]["content"])


def _ask_key(system: str, user: str, ledger: list | None = None, patience: float = PATIENCE) -> dict:
    headers = {}
    if settings.model_key:
        # A gateway may ask for the key under another name. Both common ones are sent.
        headers = {"Authorization": f"Bearer {settings.model_key}", "api-key": settings.model_key}
    return _chat_completions(settings.model_url.rstrip("/") + "/chat/completions", headers, None, system, user, ledger, patience)


def _ask_gateway(system: str, user: str, ledger: list | None = None, patience: float = PATIENCE) -> dict:
    """The company gateway in the OpenAI format: its address, its login and its headers (app/gateway.py)."""
    return _chat_completions(gateway.url(settings.model_name), gateway.headers(), gateway.context(), system, user, ledger, patience)


def _ask_apim_claude(system: str, user: str, ledger: list | None = None, patience: float = PATIENCE) -> dict:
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
    with urllib.request.urlopen(request, timeout=patience, context=_ssl_context()) as reply:
        answer = json.load(reply)
    tokens = answer.get("usage") or {}
    _record(model_id, tokens.get("inputTokens", 0), tokens.get("outputTokens", 0), started, ledger)
    content = answer["output"]["message"]["content"]
    text = "".join(item["text"] for item in content if isinstance(item, dict) and "text" in item)
    return _extract_json(text)


def kind(error: BaseException) -> str:
    """Why a call failed, in one word: login, access, busy, timeout, unreachable, service or answer."""
    if isinstance(error, urllib.error.HTTPError):
        # The Azure login answers 400 as well as 401 to a wrong ID, secret or scope.
        if error.code == 401 or "/oauth2/" in (error.url or ""):
            return "login"
        return {403: "access", 429: "busy"}.get(error.code, "service")
    if isinstance(error, TimeoutError) or isinstance(getattr(error, "reason", None), TimeoutError):
        return "timeout"
    return "unreachable" if isinstance(error, OSError) else "answer"


def _forget_login() -> bool:
    """Drops the bearer tokens kept for the next calls. False when none was kept, so that a new login would change nothing."""
    with _token_lock:
        kept = bool(_token_cache["token"])
        _token_cache.update(key=None, token="", expires_at=0.0)
    return gateway.forget() or kept


def _again(error: BaseException, pause: float = RETRY_AFTER) -> bool:
    """True when a second try can help: the token was withdrawn before its time, or the service was busy or away for a moment. A call
    that took all its time is not repeated, because the person waits."""
    why = kind(error)
    if why == "login":
        # A login that was refused keeps no token, so a wrong secret is not tried twice.
        return "/oauth2/" not in (getattr(error, "url", "") or "") and _forget_login()
    if why == "busy" or why == "service" and error.code in PASSING or why == "unreachable":
        time.sleep(pause)
        return True
    return False


def reason(error: BaseException) -> str:
    """Why a call failed, for the log and app/model_check.py: the kind of error and what to do, never the reply or a setting."""
    if isinstance(error, urllib.error.HTTPError):
        return {401: "the login was refused (401). Check the token, or the client ID, secret and scope.",
                403: "access was refused (403). The IP address of this computer may not be on the gateway's allowlist, or the model is not allowed for this login.",
                404: "the address or the model name is not known (404).", 429: "too many requests (429). Try again later."}.get(
                    error.code, f"the service answered with an error ({error.code}).")
    if isinstance(error, TimeoutError) or isinstance(getattr(error, "reason", None), TimeoutError):
        return "no answer in time. A gateway that does not have this computer's IP address on its allowlist can also stay silent."
    if isinstance(error, OSError):
        return f"the service cannot be reached ({type(getattr(error, 'reason', None) or error).__name__}). Check the address, the VPN and the IP allowlist."
    return "the answer was not the JSON object that was asked for."


# How often a call is sent again after "too many requests" (429).
MOST_RETRIES = 2


def pause_before(error: urllib.error.HTTPError, attempt: int) -> float:
    """Seconds to wait before sending a refused call again: what the service asks for, else 5 and then 10."""
    try:
        return max(float(error.headers["Retry-After"]), 0.5)
    except (KeyError, TypeError, ValueError):
        return 5.0 * attempt


def ask(system: str, user: str, patience: float = PATIENCE, ledger: list | None = None) -> dict:
    """The model's reply to one request, which must be a JSON object. patience is the seconds to wait for it. The call is written
    down in ledger, else in the list of its own for the request (usage.charged), else in used.

    A service that answers "too many requests" is asked again, as long as the pauses together fit in patience."""
    active = mode()
    calls = ledger if ledger is not None else (used if apart.get() is None else apart.get())
    send = {"apim": _ask_apim_claude, "gateway": _ask_gateway}.get(active, _ask_key)
    waited, attempt = 0.0, 1
    while True:
        try:
            return send(system, user, calls, patience)
        except (OSError, ValueError, LookupError, TypeError, AttributeError) as error:
            busy = kind(error) == "busy"
            pause = pause_before(error, attempt) if busy else RETRY_AFTER
            if attempt <= (MOST_RETRIES if busy else 1) and waited + pause <= patience and _again(error, pause):
                log.info("the AI model is asked again: %s", reason(error))
                waited, attempt = waited + pause, attempt + 1
                continue
            log.warning("the AI model was not used: %s", reason(error))
            if (told := trouble.get()) is not None:
                told.append(kind(error))
            raise Failure("model-unavailable", "The AI model gave no usable answer.") from error
