"""Who is calling. Every route depends on current_user, so the token check has one home.

AUTH_MODE=dev: every request is one fixed local user, no token. For a laptop that nobody else can reach.
AUTH_MODE=token: a request must send the shared token API_TOKEN as "Authorization: Bearer <token>", the way the PRISM back end
does it. For an API that other people reach through a tunnel. Everyone who holds the token acts as one author (usr_api_token),
never as the product owner, so the token cannot flip the switch that stops AI work. Change or remove the token to revoke it.
AUTH_MODE=entra: a request must send the user's own Microsoft Entra ID access token (app/entra.py).
"""
import hmac
from typing import Annotated

from fastapi import Depends
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer

from app import entra
from app.errors import Problem
from app.schemas import User
from app.settings import settings

DEV_USER = User(id="usr_dev", name="Dev Author", email="dev.author@example.org", roles=["author", "product_owner"])
TOKEN_USER = User(id="usr_api_token", name="Shared token", email="api-token@atlas.invalid", roles=["author"])
# A shorter token is refused at start, so that a typo cannot open the API with a token that is easy to guess.
TOKEN_MIN_LENGTH = 24
# Declares the bearer scheme, so that Swagger UI shows an Authorize button. It reads the header and refuses nothing.
bearer = HTTPBearer(auto_error=False, description="As AUTH_MODE says: the Microsoft Entra ID access token of the user, "
                                              "or the shared token, the value of API_TOKEN of the server.")


def check_settings() -> None:
    """Stops the start when the mode lacks what it needs."""
    if settings.auth_mode == "entra":
        entra.check_settings()
    if settings.auth_mode == "token" and len(settings.api_token.strip()) < TOKEN_MIN_LENGTH:
        raise SystemExit(f"AUTH_MODE=token needs API_TOKEN of at least {TOKEN_MIN_LENGTH} characters. Make one with: "
                         "python -c \"import secrets; print(secrets.token_urlsafe(32))\"")


def current_user(credentials: Annotated[HTTPAuthorizationCredentials | None, Depends(bearer)] = None) -> User:
    if settings.auth_mode == "dev":
        return DEV_USER
    supplied = credentials.credentials.strip() if credentials and credentials.scheme.lower() == "bearer" else ""
    if settings.auth_mode == "token":
        # Compared in constant time. The token is never logged.
        if supplied and hmac.compare_digest(supplied.encode(), settings.api_token.strip().encode()):
            return TOKEN_USER
        raise Problem(401, "not-signed-in", "A token is required",
                      "Send the shared token as 'Authorization: Bearer <token>'.")
    return entra.user(supplied)


Caller = Annotated[User, Depends(current_user)]
