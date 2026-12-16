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
    # Switch between LLM backends with one variable: "" (auto: key if model_url is set, else off), "off", "key", or "apim".
    model_mode: Literal["", "off", "key", "apim"] = ""
    # Corporate APIM gateway + Azure AD Client Credentials settings (used when model_mode="apim").
    apim_env: Literal["", "DEV", "QA", "PROD"] = ""
    apim_base_url: str = ""
    apim_scope: str = ""
    apim_base_urls: dict[str, str] = {}
    apim_scopes: dict[str, str] = {}
    apim_tenant_id: str = ""
    apim_client_id: str = ""
    apim_client_secret: str = ""
    apim_subscription_key: str = ""
    apim_provider: Literal["claude"] = "claude"
    apim_model_id: str = ""
    apim_anthropic_version: str = "bedrock-2023-05-31"
    apim_max_tokens: int = 1024
    apim_ssl_verify: bool = True
    # The one setting that has a default: a laptop in dev mode needs none. AUTH_MODE=token needs one of at least 24 characters.
    api_token: str = ""


def load() -> Settings:
    # APP_ENV picks the file: .env.local on a laptop, .env.azure in Azure. An environment variable wins over the file.
    return Settings(_env_file=f".env.{os.getenv('APP_ENV', 'local')}")


settings = load()
