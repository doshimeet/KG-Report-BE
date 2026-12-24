"""Writes the API reference: docs/api/<group>.md for each group of routes, docs/api/README.md, docs/api/openapi.json and
docs/api/examples.json.

    python -m scripts.make_docs

It walks the whole API once (scripts/api_tour.py) in this process, against a database of its own and the live Data360,
and keeps what each route answered as its example. Run it again when a route changes: tests/test_api_docs.py fails
while docs/api is out of date. It needs the network (Data360) and takes about half a minute.
"""
import json
import os
import re
import sys
import tempfile
from pathlib import Path

DOCS = Path(__file__).resolve().parents[1] / "docs" / "api"


def environment() -> None:
    """A database and a file folder of its own, the local queue, and certificates for Data360."""
    scratch = tempfile.mkdtemp(prefix="atlas-docs-")
    os.environ.setdefault("APP_ENV", "local")
    # The model is off, so that writing the reference never calls the company gateway.
    os.environ.update(MODEL_MODE="off", DATABASE_URL=f"sqlite:///{scratch}/docs.db", FILES_CONNECTION=f"folder:{scratch}/files",
                      QUEUE_CONNECTION="local")
    if "SSL_CERT_FILE" not in os.environ:
        import certifi
        os.environ["SSL_CERT_FILE"] = certifi.where()


def shorten(value, depth=0):
    """A reply cut down to what reads well: two items of a list, a dozen keys of an object, 160 characters of text."""
    if isinstance(value, dict):
        items = list(value.items())[:14]
        return {key: shorten(item, depth + 1) for key, item in items} | ({"…": f"{len(value) - 14} more"} if len(value) > 14 else {})
    if isinstance(value, list):
        return [shorten(item, depth + 1) for item in value[:2]] + (["…"] if len(value) > 2 else [])
    if isinstance(value, str) and len(value) > 160:
        return value[:157] + "…"
    return value


def record() -> dict:
    from fastapi.testclient import TestClient

    from app import queue, worker
    from app.main import API, app
    from scripts.api_tour import tour
    templates = [(re.compile("^" + re.sub(r"\{[^}]+\}", "[^/]+", path.removeprefix(API)) + "$"), method.upper(), path.removeprefix(API))
                 for path, ops in app.openapi()["paths"].items() for method in ops]
    templates.sort(key=lambda t: t[2].count("{"))
    found: dict[str, dict] = {}

    def keep(method, path, options, reply):
        plain = path.split("?")[0]
        route = next((t for pattern, m, t in templates if m == method and pattern.match(plain)), None)
        if route is None:
            return
        kind = reply.headers.get("content-type", "")
        if not reply.content:
            body = None
        elif kind.startswith(("application/json", "application/problem")):
            body = shorten(reply.json())
        elif kind.startswith("text/event-stream"):
            body = {"_event_stream": reply.text[:700]}
        else:
            body = {"_file": kind.split(";")[0], "bytes": len(reply.content)}
        request = options.get("json")
        if "files" in options:
            request = {"_multipart": {name: file[0] if isinstance(file, tuple) else str(file) for name, file in options["files"].items()}}
        entry = {"status": reply.status_code, "request": shorten(request) if request is not None else None,
                 "query": options.get("params"), "response": body}
        key = f"{method} {route}"
        # The first answer in the 2xx is the example. An error is kept beside it, one for each status.
        if key not in found or (found[key]["status"] >= 300 > reply.status_code):
            others = found.get(key, {}).get("errors", [])
            found[key] = entry | {"errors": others}
        if reply.status_code >= 400 and all(e["status"] != reply.status_code for e in found[key]["errors"]):
            found[key]["errors"].append({"status": reply.status_code, "response": body})

    with TestClient(app, base_url=f"http://testserver{API}") as client:
        def call(method, path, **options):
            reply = client.request(method, path, **options)
            keep(method, path, options, reply)
            return reply

        def wait_job(job_id):
            while (waiting := worker.claim(list(queue.NAMES))) is not None:
                try:
                    worker.run(waiting)
                finally:
                    worker.let_go(waiting)
        tour(call, wait_job)
    return found


def flat(schema: dict, components: dict, prefix="", depth=0, required=True) -> list[tuple]:
    """The fields of an object schema as (name, type, required, note), nested objects one dotted name deeper."""
    schema = resolve(schema, components)
    rows = []
    for name, field in (schema.get("properties") or {}).items():
        field_schema = resolve(field, components)
        note = [field.get("description") or field_schema.get("description") or ""]
        for key, label in (("minLength", "min length"), ("maxLength", "max length"), ("minimum", "min"), ("maximum", "max"),
                           ("pattern", "pattern")):
            if key in field_schema:
                note.append(f"{label} `{field_schema[key]}`")
        if field_schema.get("enum"):
            note.append("one of " + ", ".join(f"`{v}`" for v in field_schema["enum"]))
        label = type_of(field, components)
        rows.append((prefix + name, label, name in schema.get("required", []), "; ".join(n for n in note if n)))
        inner = items_of(field_schema, components)
        if depth < 2 and inner is not None:
            rows += flat(inner, components, prefix + name + ("[]." if field_schema.get("type") == "array" else "."), depth + 1)
    return rows


def resolve(schema: dict, components: dict) -> dict:
    while "$ref" in schema:
        schema = components[schema["$ref"].rsplit("/", 1)[1]]
    return schema


def items_of(schema: dict, components: dict):
    for option in schema.get("anyOf", []):
        inner = items_of(resolve(option, components), components)
        if inner is not None:
            return inner
    if schema.get("type") == "array":
        inner = resolve(schema.get("items", {}), components)
        return inner if inner.get("properties") else None
    return schema if schema.get("properties") else None


def type_of(schema: dict, components: dict) -> str:
    if "$ref" in schema:
        return type_of(resolve(schema, components), components) if not resolve(schema, components).get("properties") else resolve(
            schema, components).get("title", "object")
    if "anyOf" in schema:
        return " or ".join(dict.fromkeys(type_of(option, components) for option in schema["anyOf"]))
    kind = schema.get("type", "any")
    if kind == "array":
        return f"list of {type_of(schema.get('items', {}), components)}"
    return {"integer": "integer", "string": "text", "number": "number", "boolean": "true or false", "null": "null",
            "object": schema.get("title") or "object"}.get(kind, kind)


def table(rows: list[tuple], header=("Field", "Type", "Required", "What it is")) -> list[str]:
    out = ["| " + " | ".join(header) + " |", "|" + "|".join("---" for _ in header) + "|"]
    for row in rows:
        cells = [f"`{row[0]}`", row[1], *(["yes" if row[2] else "no"] if len(header) == 4 else []), row[-1].replace("|", "\\|")]
        out.append("| " + " | ".join(cells) + " |")
    return out


def json_block(value) -> list[str]:
    return ["```json", json.dumps(value, indent=2, ensure_ascii=False), "```"]


def operation(method: str, path: str, op: dict, components: dict, example: dict | None) -> list[str]:
    full = f"/api/v1{path}"
    lines = [f"### `{method.upper()} {path}`", "", f"**{op['summary']}.**", ""]
    text = (op.get("description") or "").strip()
    rest = text[len(op["summary"]):].lstrip(". \n") if text.startswith(op["summary"]) else text
    if rest:
        lines += [rest, ""]
    params = op.get("parameters", [])
    if params:
        lines += ["**Parameters**", ""]
        lines += table([(p["name"], f"{type_of(p['schema'], components)} ({p['in']})", p.get("required", False),
                         p.get("description") or "") for p in params], ("Name", "Type (where)", "Required", "What it is"))
        lines.append("")
    body = op.get("requestBody")
    if body:
        media = next(iter(body["content"].items()))
        lines += [f"**Request body** (`{media[0]}`)", ""]
        if "properties" in resolve(media[1]["schema"], components):
            lines += table(flat(media[1]["schema"], components)) + [""]
    ok = next((c for c in op["responses"] if c.startswith("2")), "200")
    reply = op["responses"][ok]
    shape = next(iter(reply.get("content", {}).values()), {}).get("schema")
    lines += [f"**Answer** `{ok}` {reply.get('description', '')}".rstrip(), ""]
    if shape and (resolve(shape, components).get("properties") or items_of(resolve(shape, components), components)):
        inner = resolve(shape, components) if resolve(shape, components).get("properties") else items_of(shape, components)
        if inner:
            lines += (["A list of:", ""] if resolve(shape, components).get("type") == "array" else []) + table(flat(inner, components),
                                                                                                           ("Field", "Type", "Required", "What it is")) + [""]
    if example:
        query = f"?{'&'.join(f'{k}={v}' for k, v in example['query'].items())}" if example.get("query") else ""
        lines += ["**Example**", "", "```sh", f"curl -X {method.upper()} 'http://localhost:8000{full.replace('{', '<').replace('}', '>')}{query}'" + (
            " \\\n  -H 'content-type: application/json' \\\n  -d '" + json.dumps(example["request"], ensure_ascii=False) + "'"
            if example.get("request") and "_multipart" not in example["request"] else
            f" \\\n  -F file=@{next(iter(example['request']['_multipart'].values()))}" if example.get("request") else ""), "```", ""]
        lines += [f"Answer `{example['status']}`:", ""] + json_block(example["response"]) + [""]
    errors = [(c, r["description"]) for c, r in op["responses"].items() if c.startswith(("4", "5"))]
    if errors:
        lines += ["**Errors**", ""] + [f"- `{code}`: {why}" for code, why in errors] + [""]
        for seen in (example or {}).get("errors", []):
            lines += [f"Example of `{seen['status']}`:", ""] + json_block(seen["response"]) + [""]
    return lines


def write(schema: dict, found: dict) -> None:
    from app.openapi_docs import GROUPS
    components = schema["components"]["schemas"]
    by_group: dict[str, list] = {tag: [] for tag, _, _ in GROUPS}
    for path, ops in schema["paths"].items():
        for method, op in ops.items():
            by_group[op["tags"][0]].append((path.removeprefix("/api/v1"), method, op))
    index = ["# Development DataWorkBench API reference", "",
             "Every route of the API, with its request, its answer and a real example. Generated from the code by "
             "`python -m scripts.make_docs`: do not edit these files by hand. The same text is in Swagger UI at "
             "`/api/v1/docs`, and the machine-readable form is [openapi.json](openapi.json).", "",
             "Base path `/api/v1`. Conventions, errors and where the numbers come from: see the start of any page, or Swagger UI.", ""]
    for tag, text, _ in GROUPS:
        routes = sorted(by_group[tag], key=lambda r: (r[0], r[1]))
        slug = re.sub(r"[^a-z]+", "-", tag.lower()).strip("-")
        page = [f"# {tag}", "", text, "", "[All groups](README.md)", ""]
        index += [f"## [{tag}]({slug}.md)", "", text, "", "| Route | What it does |", "|---|---|"]
        for path, method, op in routes:
            page += operation(method, path, op, components, found.get(f"{method.upper()} {path}")) + ["---", ""]
            index.append(f"| [`{method.upper()} {path}`]({slug}.md#{anchor(method, path)}) | {op['summary']} |")
        index.append("")
        (DOCS / f"{slug}.md").write_text("\n".join(page).rstrip("-\n ") + "\n", encoding="utf-8")
    (DOCS / "README.md").write_text("\n".join(index) + "\n", encoding="utf-8")


def anchor(method: str, path: str) -> str:
    return re.sub(r"[^a-z0-9 _-]", "", f"{method} {path}".lower()).replace(" ", "-")


def main() -> None:
    environment()
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
    DOCS.mkdir(parents=True, exist_ok=True)
    found = record()
    (DOCS / "examples.json").write_text(json.dumps(found, indent=2, ensure_ascii=False, sort_keys=True) + "\n", encoding="utf-8")
    from app.main import app
    app.openapi_schema = None
    schema = app.openapi()
    (DOCS / "openapi.json").write_text(json.dumps(schema, indent=2, ensure_ascii=False, sort_keys=True) + "\n", encoding="utf-8")
    write(schema, found)
    print(f"{sum(len(ops) for ops in schema['paths'].values())} routes written to {DOCS}")


if __name__ == "__main__":
    main()
