"""The AI model: one call that sends a request and returns the reply. The only module that talks to it.

It speaks the chat completions API, which the model service in Azure and a model server on a laptop both answer.
"""
import json
import logging
import time
import urllib.parse
import urllib.request

from app import gateway
from app.errors import Failure
from app.settings import settings

log = logging.getLogger(__name__)
# Seconds to wait for one reply.
PATIENCE = 120
# One entry for each call since the list was last emptied: what the ledger needs to know.
used = []
# Set by the worker for the length of one job while the switch that stops AI work is on.
stopped = False


def on() -> bool:
    """False when no model is set up, or while AI work is stopped. The template writes then."""
    return (bool(settings.model_url) or gateway.configured()) and not stopped


def private() -> bool:
    """True when what a person types and the text of their documents may be sent to the model: the company gateway, a model on this
    machine, or an address that MODEL_IS_PRIVATE says is the company's own. The chat uses the model only then."""
    if gateway.configured() or settings.model_is_private:
        return True
    host = (urllib.parse.urlsplit(settings.model_url).hostname or "").lower()
    return host == "localhost" or host == "::1" or host.startswith("127.")


def ask(system: str, user: str, ledger: list | None = None) -> dict:
    """The model's reply to one request, which must be a JSON object. The call is written down in ledger, or in used."""
    body = {"model": settings.model_name, "temperature": 0, "response_format": {"type": "json_object"},
            "messages": [{"role": "system", "content": system}, {"role": "user", "content": user}]}
    started = time.monotonic()
    try:
        headers = {"Content-Type": "application/json"}
        if gateway.configured():
            # The company gateway: its address, its login and its headers (app/gateway.py).
            address, context = gateway.url(settings.model_name), gateway.context()
            headers |= gateway.headers()
        else:
            address, context = settings.model_url.rstrip("/") + "/chat/completions", None
            if settings.model_key:
                # A gateway may ask for the key under another name. Both common ones are sent.
                headers |= {"Authorization": f"Bearer {settings.model_key}", "api-key": settings.model_key}
        request = urllib.request.Request(address, json.dumps(body).encode(), headers)
        with urllib.request.urlopen(request, timeout=PATIENCE, context=context) as reply:
            answer = json.load(reply)
        # Written down before the answer is read, because an answer that cannot be used was paid for too.
        tokens = answer.get("usage") or {}
        written = tokens.get("completion_tokens", 0)
        (used if ledger is None else ledger).append({"model": settings.model_name, "tokens_in": tokens.get("total_tokens", written) - written,
                     "tokens_out": written, "seconds": round(time.monotonic() - started, 1)})
        log.info("model %s answered in %.1f s: %d tokens in, %d out", settings.model_name, round(time.monotonic() - started, 1),
                 tokens.get("total_tokens", written) - written, written)
        said = json.loads(answer["choices"][0]["message"]["content"])
        if not isinstance(said, dict):
            raise ValueError("the reply is not an object")
    except (OSError, ValueError, LookupError, TypeError, AttributeError) as error:
        raise Failure("model-unavailable", "The AI model gave no usable answer.") from error
    return said
