"""Who is calling. Every route depends on current_user, so the token check has one home."""
from typing import Annotated

from fastapi import Depends

from app.errors import Problem
from app.schemas import User
from app.settings import settings

DEV_USER = User(id="usr_dev", name="Dev Author", email="dev.author@example.org", roles=["author", "product_owner"])


def current_user() -> User:
    if settings.auth_mode == "dev":
        return DEV_USER
    # entra: the token check goes here. Until it exists, nobody gets in.
    raise Problem(401, "not-signed-in", "Sign-in is required", "Sign-in with Entra ID is not built yet.")


Caller = Annotated[User, Depends(current_user)]
