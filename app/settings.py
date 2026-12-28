"""The only module that reads the environment."""
import os
from typing import Literal

from pydantic_settings import BaseSettings


class Settings(BaseSettings):
    # No defaults: a setting that is missing or misspelled stops the app at start.
    # dev: every request is the fixed local user. token: a request must carry the shared token API_TOKEN as a bearer token.
    # entra: a request must carry the user's Microsoft Entra ID access token.
    auth_mode: Literal["dev", "token", "entra"]
    cors_origins: list[str]
    database_url: str
    # A Service Bus connection string, "local" (the jobs wait in the database and one worker reads them: no container needed) or "memory" (tests).
    queue_connection: str
    # The local queue only: how many jobs run at once, each in a process of its own. With Service Bus, start more workers.
    workers: int = 2
    # Where exported files go: a Blob Storage connection string, or folder:<path> for a folder on this machine.
    files_connection: str
    # The three below may be empty. Without an address no model is called and the template writes.
    model_url: str
    # May be empty too. Without it Data360 answers from saved replies only.
    data360_url: str
    model_name: str
    model_key: str
    # The company AI gateway, all optional (app/gateway.py). With gateway_chat_url set, the model is reached through it and not through
    # model_url. gateway_token is a fixed bearer token; without it the four of the Azure AD login are needed.
    # True when model_url is a model that report content and chat text may be sent to (the company's own, not a public service). The
    # company gateway and a model on this machine need no word from here (app/model.py, private()).
    model_is_private: bool = False
    gateway_chat_url: str = ""
    gateway_token: str = ""
    gateway_tenant_id: str = ""
    gateway_client_id: str = ""
    gateway_client_secret: str = ""
    gateway_scope: str = ""
    gateway_subscription_key: str = ""
    gateway_ca_bundle: str = ""
    # Switch between LLM backends with one variable: "" (auto: the company gateway if gateway_chat_url is set, else key if model_url is
    # set, else off), "off", "key" (model_url), "gateway" (gateway_chat_url, OpenAI format) or "apim" (the APIM below).
    model_mode: Literal["", "off", "key", "gateway", "apim"] = ""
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
    # Room for the longest answers: the widgets of a chat reply, or every economy of a changed report. An answer cut short is no JSON.
    apim_max_tokens: int = 4096
    apim_ssl_verify: bool = True
    # The one setting that has a default: a laptop in dev mode needs none. AUTH_MODE=token needs one of at least 24 characters.
    api_token: str = ""
    # AUTH_MODE=entra needs both: the Directory (tenant) ID and the Application (client) ID of the app registration. Not secrets.
    entra_tenant_id: str = ""
    entra_client_id: str = ""
    # on: Swagger UI and openapi.json are served at /api/v1/docs and /api/v1/openapi.json, without a token. off: they are not served.
    api_docs: Literal["on", "off"] = "on"


def load() -> Settings:
    # APP_ENV picks the file: .env.local on a laptop, .env.azure in Azure. An environment variable wins over the file.
    return Settings(_env_file=f".env.{os.getenv('APP_ENV', 'local')}")


settings = load()
