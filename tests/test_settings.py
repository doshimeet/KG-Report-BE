import pytest
from pydantic import ValidationError
from sqlalchemy import create_engine, text

from app import db
from app.settings import load

LAPTOP = ('AUTH_MODE=dev\nCORS_ORIGINS=["http://localhost:3000"]\nDATABASE_URL=sqlite:///atlas.db\n'
          'QUEUE_CONNECTION=Endpoint=sb://localhost:5673;SharedAccessKeyName=name;SharedAccessKey=key\n'
          'MODEL_URL=\nMODEL_NAME=\nMODEL_KEY=\nDATA360_URL=\nFILES_CONNECTION=folder:exports\n')
AZURE = ('AUTH_MODE=entra\nCORS_ORIGINS=["https://studio.example"]\n'
         'DATABASE_URL=mssql+mssqlpython://sql.example/atlas\n'
         'QUEUE_CONNECTION=Endpoint=sb://atlas.servicebus.example;SharedAccessKeyName=name;SharedAccessKey=key\n'
         'MODEL_URL=https://model.example/v1\nMODEL_NAME=writer\nMODEL_KEY=key\nDATA360_URL=https://data.example/mcp\n'
         'FILES_CONNECTION=DefaultEndpointsProtocol=https;AccountName=atlas;AccountKey=key\n')


@pytest.fixture
def folder(tmp_path, monkeypatch):
    """An empty working folder, with none of the settings in the environment."""
    monkeypatch.chdir(tmp_path)
    for name in ("APP_ENV", "AUTH_MODE", "CORS_ORIGINS", "DATABASE_URL", "QUEUE_CONNECTION", "MODEL_URL", "MODEL_NAME",
                 "MODEL_KEY", "MODEL_MODE", "APIM_ENV", "APIM_BASE_URL", "APIM_SCOPE", "APIM_BASE_URLS", "APIM_SCOPES",
                 "APIM_TENANT_ID", "APIM_CLIENT_ID", "APIM_CLIENT_SECRET", "APIM_SUBSCRIPTION_KEY", "APIM_PROVIDER",
                 "APIM_MODEL_ID", "APIM_SSL_VERIFY", "DATA360_URL", "FILES_CONNECTION"):
        monkeypatch.delenv(name, raising=False)
    return tmp_path


def test_app_env_picks_the_settings_file(folder, monkeypatch):
    (folder / ".env.local").write_text(LAPTOP)
    (folder / ".env.azure").write_text(AZURE)
    assert (load().auth_mode, load().database_url) == ("dev", "sqlite:///atlas.db")
    monkeypatch.setenv("APP_ENV", "azure")
    assert (load().auth_mode, load().cors_origins) == ("entra", ["https://studio.example"])
    assert load().database_url == "mssql+mssqlpython://sql.example/atlas"
    assert load().queue_connection.startswith("Endpoint=sb://atlas.servicebus.example;")


def test_an_environment_variable_wins_over_the_file(folder, monkeypatch):
    (folder / ".env.local").write_text(LAPTOP)
    monkeypatch.setenv("CORS_ORIGINS", '["https://from-the-environment.example"]')
    assert load().cors_origins == ["https://from-the-environment.example"]


def test_settings_without_a_sign_in_mode_are_refused(folder):
    (folder / ".env.local").write_text(LAPTOP.replace("AUTH_MODE=dev\n", ""))
    with pytest.raises(ValidationError):
        load()


@pytest.mark.parametrize("name", ["DATABASE_URL", "QUEUE_CONNECTION"])
def test_settings_without_an_address_are_refused(folder, name):
    (folder / ".env.local").write_text("".join(line for line in LAPTOP.splitlines(True) if not line.startswith(name)))
    with pytest.raises(ValidationError):
        load()


def test_an_unknown_sign_in_mode_is_refused(folder):
    (folder / ".env.local").write_text(LAPTOP.replace("dev", "off"))
    with pytest.raises(ValidationError):
        load()


def test_a_misspelled_name_in_the_settings_file_is_refused(folder):
    (folder / ".env.local").write_text(LAPTOP + "AUTH_MOD=entra\n")
    with pytest.raises(ValidationError):
        load()


def test_a_database_made_by_older_code_stops_the_start(tmp_path):
    old = create_engine(f"sqlite:///{tmp_path}/old.db")
    with old.begin() as connection:
        connection.execute(text("create table jobs (id varchar(40) primary key)"))
    with pytest.raises(SystemExit) as stop:
        db.check(old)
    assert "jobs" in str(stop.value)


def test_an_empty_database_and_a_current_one_start(tmp_path):
    db.check(create_engine(f"sqlite:///{tmp_path}/new.db"))
    db.check(db.engine)


def test_model_mode_and_apim_settings_load(folder):
    (folder / ".env.local").write_text(
        LAPTOP + 'MODEL_MODE=apim\nAPIM_ENV=QA\n'
        'APIM_BASE_URLS={"QA":"https://apim.example/qa"}\n'
        'APIM_SCOPES={"QA":"api://qa/.default"}\n'
        'APIM_TENANT_ID=ten\nAPIM_CLIENT_ID=cli\nAPIM_CLIENT_SECRET=sec\n'
        'APIM_SUBSCRIPTION_KEY=sub\nAPIM_MODEL_ID=anthropic.claude-3-5-sonnet\n'
    )
    loaded = load()
    assert loaded.model_mode == "apim"
    assert loaded.apim_env == "QA"
    assert loaded.apim_base_urls["QA"] == "https://apim.example/qa"
    assert loaded.apim_scopes["QA"] == "api://qa/.default"
    assert loaded.apim_model_id == "anthropic.claude-3-5-sonnet"
