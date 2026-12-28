"""AUTH_MODE=entra: checks a Microsoft Entra ID access token and says who it is for.

The front end signs the user in and sends the access token it got for the scope access_as_user of this app registration.
Nothing here signs anyone in, and no client secret is needed: the token is checked against Microsoft's public keys.
Who may sign in at all is set in Entra ("Assignment required"), so no list of people is kept here.
"""
import logging
import threading
import uuid

import jwt

from app.errors import Problem
from app.schemas import User
from app.settings import settings

# A name of its own so that a test can point the keys at this machine. The issuers below are not changed by that.
LOGIN = "https://login.microsoftonline.com"
SCOPE = "access_as_user"
# The app role of the registration that may turn the switch for AI work. Its value in Entra must be exactly this.
OWNER_ROLE = "product_owner"
# How far this machine's clock and Microsoft's may differ, in seconds.
LEEWAY = 60
log = logging.getLogger(__name__)
_keys: dict[str, jwt.PyJWKClient] = {}
_lock = threading.Lock()


def check_settings() -> None:
    """Stops the start when the tenant or the client ID is missing, or is not an ID. A domain name would match no token."""
    for name, value in (("ENTRA_TENANT_ID", settings.entra_tenant_id), ("ENTRA_CLIENT_ID", settings.entra_client_id)):
        try:
            uuid.UUID(value.strip())
        except ValueError:
            raise SystemExit(f"AUTH_MODE=entra needs {name}: the ID from the app registration, "
                             "such as 00000000-0000-0000-0000-000000000000.") from None


def _refused(detail: str, why: str) -> Problem:
    # The reason is for the log. The token and what is in it are never written there.
    log.warning("sign-in refused: %s", why)
    return Problem(401, "not-signed-in", "Sign-in is required", detail)


def _signing_key(tenant: str, token: str):
    url = f"{LOGIN}/{tenant}/discovery/v2.0/keys"
    with _lock:
        # Kept for an hour. A key that is not known is fetched again, at most twice a minute (PyJWKClient).
        client = _keys.get(url) or _keys.setdefault(url, jwt.PyJWKClient(url, lifespan=3600, timeout=10))
    return client.get_signing_key_from_jwt(token).key


def user(token: str) -> User:
    """The user a token names. Raises 401 for a token that does not pass, 503 when Microsoft's keys cannot be fetched."""
    tenant, client = settings.entra_tenant_id.strip().lower(), settings.entra_client_id.strip().lower()
    if not token or not tenant or not client:
        raise _refused("Send the Microsoft access token as 'Authorization: Bearer <token>'.", "no token or no registration")
    try:
        claims = jwt.decode(
            token, _signing_key(tenant, token), algorithms=["RS256"], leeway=LEEWAY,
            # A registration issues version 1 or version 2 tokens, as its manifest says. Both are of this tenant and this app.
            audience=[client, f"api://{client}"],
            issuer=[f"https://login.microsoftonline.com/{tenant}/v2.0", f"https://sts.windows.net/{tenant}/"],
            options={"require": ["exp", "iss", "aud", "tid", "oid"]})
    except jwt.PyJWKClientConnectionError as error:
        log.error("Microsoft's signing keys could not be fetched: %s", error)
        raise Problem(503, "sign-in-unavailable", "Sign-in cannot be checked", "Try again in a moment.") from None
    except jwt.ExpiredSignatureError:
        raise _refused("The sign-in has expired. Sign in again.", "expired") from None
    except jwt.PyJWTError as error:
        raise _refused("The sign-in could not be checked.", type(error).__name__) from None
    if claims["tid"] != tenant:
        raise _refused("The sign-in could not be checked.", "another tenant")
    # A token for a signed-in person has this scope. An ID token and an app-only token do not.
    if SCOPE not in str(claims.get("scp", "")).split():
        raise _refused(f"Send an access token with the scope {SCOPE}.", "no scope")
    email = claims.get("preferred_username") or claims.get("email") or claims.get("upn") or claims.get("unique_name") or ""
    roles = ["author"] + ([OWNER_ROLE] if OWNER_ROLE in (claims.get("roles") or []) else [])
    return User(id=f"usr_{claims['oid']}", name=str(claims.get("name") or email or "Signed-in user")[:200],
                email=str(email), roles=roles)
