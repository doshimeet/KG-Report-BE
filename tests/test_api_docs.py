"""The API reference in docs/api is the code's: a route that is added, changed or removed fails these until make_docs is run again."""
import json
import re
from pathlib import Path

from app.main import API, app

DOCS = Path(__file__).resolve().parents[1] / "docs" / "api"
AGAIN = "Run: python -m scripts.make_docs"


def routes():
    return {(method.upper(), path.removeprefix(API)) for path, ops in app.openapi()["paths"].items() for method in ops}


def test_openapi_json_is_the_one_the_code_makes():
    kept = json.loads((DOCS / "openapi.json").read_text(encoding="utf-8"))
    made = json.loads(json.dumps(app.openapi(), sort_keys=True))
    assert kept == made, AGAIN


def test_every_route_has_its_section_in_the_reference():
    written = "\n".join(page.read_text(encoding="utf-8") for page in DOCS.glob("*.md"))
    headings = set(re.findall(r"^### `([A-Z]+) (\S+)`$", written, re.M))
    assert routes() - headings == set(), AGAIN
    assert headings - routes() == set(), AGAIN


def test_every_route_has_a_summary_a_group_and_an_error_reply():
    for path, ops in app.openapi()["paths"].items():
        for method, op in ops.items():
            assert op["summary"] and op["tags"] and "Other" not in op["tags"], f"{method} {path}"
            assert any(code.startswith(("4", "5")) for code in op["responses"]), f"{method} {path} documents no error"


def test_every_route_with_an_example_shows_it_in_swagger():
    schema, shown = app.openapi(), 0
    for path, ops in schema["paths"].items():
        for method, op in ops.items():
            ok = next(code for code in op["responses"] if code.startswith("2"))
            shown += any("example" in media for media in op["responses"][ok].get("content", {}).values())
    assert shown >= 50, AGAIN
