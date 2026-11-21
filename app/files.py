"""The file store: where exported files are kept. Blob Storage, or a folder on this machine for the tests."""
from pathlib import Path

from azure.core.exceptions import ResourceExistsError
from azure.storage.blob import BlobServiceClient

from app.settings import settings

CONTAINER = "exports"


def folder() -> Path | None:
    kind, _, where = settings.files_connection.partition(":")
    return Path(where) if kind == "folder" else None


def container():
    client = BlobServiceClient.from_connection_string(settings.files_connection).get_container_client(CONTAINER)
    try:
        client.create_container()
    except ResourceExistsError:
        pass
    return client


def put(name: str, data: bytes) -> None:
    if (local := folder()) is not None:
        local.mkdir(parents=True, exist_ok=True)
        (local / name).write_bytes(data)
    else:
        container().upload_blob(name, data, overwrite=True)


def get(name: str) -> bytes:
    if (local := folder()) is not None:
        return (local / name).read_bytes()
    return container().download_blob(name).readall()
