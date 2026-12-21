"""The only module that reads the environment."""
import os
from typing import Literal

from pydantic_settings import BaseSettings


class Settings(BaseSettings):
    # No defaults: a setting that is missing or misspelled stops the app at start.
    # dev: every request is the fixed local user. token: a request must carry the shared token API_TOKEN as a bearer token. entra: not built.
    auth_mode: Literal["dev", "token", "entra"]
    cors_origins: list[str]
    database_url: str
    # A Service Bus connection string, "local" (the jobs wait in the database and one worker reads them: no container needed) or "memory" (tests).
    queue_connection: str
    # Where exported files go: a Blob Storage connection string, or folder:<path> for a folder on this machine.
    files_connection: str
    # The three below may be empty. Without an address no model is called and the template writes.
    model_url: str
    # May be empty too. Without it Data360 answers from saved replies only.
    data360_url: str
    model_name: str
    model_key: str
    # The one setting that has a default: a laptop in dev mode needs none. AUTH_MODE=token needs one of at least 24 characters.
    api_token: str = ""
    # on: Swagger UI and openapi.json are served at /api/v1/docs and /api/v1/openapi.json, without a token. off: they are not served.
    api_docs: Literal["on", "off"] = "on"


def load() -> Settings:
    # APP_ENV picks the file: .env.local on a laptop, .env.azure in Azure. An environment variable wins over the file.
    return Settings(_env_file=f".env.{os.getenv('APP_ENV', 'local')}")


settings = load()
