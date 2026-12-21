"""The AI model: one call that sends a request and returns the reply. The only module that talks to it.

It speaks the chat completions API, which the model service in Azure and a model server on a laptop both answer.
"""
import json
import logging
import time
import urllib.request
from contextvars import ContextVar

from app.errors import Failure
from app.settings import settings

log = logging.getLogger(__name__)
# Seconds to wait for one reply.
PATIENCE = 120
# One entry for each call since the list was last emptied: what the ledger needs to know.
used = []
# A list of its own for the calls of one request to the API, which must not mix with those of another (usage.charged).
apart: ContextVar[list | None] = ContextVar("apart", default=None)
# Set by the worker for the length of one job while the switch that stops AI work is on.
stopped = False


def on() -> bool:
    """False when no model is set up, or while AI work is stopped. The template writes then."""
    return bool(settings.model_url) and not stopped


def ask(system: str, user: str, patience: float = PATIENCE) -> dict:
    """The model's reply to one request, which must be a JSON object. patience is the seconds to wait for it."""
    calls = used if apart.get() is None else apart.get()
    body = {"model": settings.model_name, "temperature": 0, "response_format": {"type": "json_object"},
            "messages": [{"role": "system", "content": system}, {"role": "user", "content": user}]}
    # A name of our own: some services (behind Cloudflare, like Groq) refuse the default "Python-urllib" with a 403.
    headers = {"Content-Type": "application/json", "User-Agent": "atlas-studio-api/1.0"}
    if settings.model_key:
        # A gateway may ask for the key under another name. Both common ones are sent.
        headers |= {"Authorization": f"Bearer {settings.model_key}", "api-key": settings.model_key}
    request = urllib.request.Request(settings.model_url.rstrip("/") + "/chat/completions", json.dumps(body).encode(),
                                     headers)
    started = time.monotonic()
    try:
        with urllib.request.urlopen(request, timeout=patience) as reply:
            answer = json.load(reply)
        # Written down before the answer is read, because an answer that cannot be used was paid for too.
        tokens = answer.get("usage") or {}
        written = tokens.get("completion_tokens", 0)
        calls.append({"model": settings.model_name, "tokens_in": tokens.get("total_tokens", written) - written,
                     "tokens_out": written, "seconds": round(time.monotonic() - started, 1)})
        log.info("model %s answered in %.1f s: %d tokens in, %d out", settings.model_name, calls[-1]["seconds"],
                 calls[-1]["tokens_in"], written)
        said = json.loads(answer["choices"][0]["message"]["content"])
        if not isinstance(said, dict):
            raise ValueError("the reply is not an object")
    except (OSError, ValueError, LookupError, TypeError, AttributeError) as error:
        raise Failure("model-unavailable", "The AI model gave no usable answer.") from error
    return said
