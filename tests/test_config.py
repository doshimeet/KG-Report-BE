import pytest
from pydantic import ValidationError

from app import catalog
from app.schemas import ReportType


@pytest.mark.parametrize("path, name", [
    ("/me", "me"),
    ("/config/report-types", "report-types"),
    ("/config/personas", "personas"),
])
def test_reply_equals_the_example(client, example, path, name):
    reply = client.get(path)
    assert reply.status_code == 200
    assert reply.json() == example(name)


def test_a_config_file_with_an_unknown_field_is_refused(tmp_path):
    bad = tmp_path / "report-types.json"
    bad.write_text('[{"id": "x", "name": "X", "enabled": true, "colour": "red"}]')
    with pytest.raises(ValidationError):
        catalog.load(bad, ReportType)
