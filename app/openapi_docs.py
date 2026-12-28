"""The OpenAPI document: groups, summaries, the error replies of every route, and a real example of each call.

The examples are recorded by scripts/make_docs.py from one walk through the API (scripts/api_tour.py) and kept in
docs/api/examples.json. They show in Swagger UI (/api/v1/docs) beside each route.
"""
import json
import re
from pathlib import Path

from fastapi.openapi.utils import get_openapi

DOCS = Path(__file__).resolve().parents[1] / "docs" / "api"

DESCRIPTION = """
The back end of Development DataWorkBench, the report builder. The browser only calls this API. The API calls Data360, the public data
service of the World Bank, and the AI model service when one is set up (`MODEL_URL`). With none set up, what the author types is
only looked up in Data360. A file the author uploads never leaves the organisation.

**Conventions**

- Base path `/api/v1`. JSON, UTF-8, `snake_case` names, times in ISO 8601 UTC, IDs as opaque strings.
- Numbers are numbers (`5.4`, not `"5.4%"`). The unit is a field of its own.
- A write that changes a report or a widget carries the `row_version` it was based on. A stale one answers `409` with the
  current version.
- Slow work (plan, generate, assist, export) answers `202` with a `job_id`. Read `GET /jobs/{id}`, or stream
  `GET /jobs/{id}/events`, until the status is `succeeded`, `failed` or `cancelled`.
- Errors are problem details (`application/problem+json`): `type`, `title`, `status`, `code`, `detail` and a `correlation_id`
  that finds the request in the logs. The front end maps `code` to its own text (`not_found`, `conflict`, `validation`,
  `data_source_unavailable`, `kill_switch`, `rate_limited`, `unauthenticated`, `access`, ...). A `422` lists `errors`:
  `[{field, message}]`.
- Every number a widget shows names a **claim**: the Data360 row it came from. `GET /claims/{id}` is the evidence.

**Where the numbers come from.** Every value is a row of Data360's `data360_get_data`. No AI model writes a number.
The chat and the request parser match words against Data360's own lists. When an AI model is set up, it reads the chat message
first, corrects spelling (`POST /requests/correct`) and writes the words around the numbers.
""".strip()

# (tag, what it is, [(method or None, path regex)]). The first group that matches a route is the route's group.
GROUPS = [
    ("Chats", "A conversation that asks for data. Replies stream. The widgets of a reply go to a report.", [(None, r"^/chats"), (None, r"^/reports/[^/]+/widgets/from-chat$")]),
    ("Documents", "Files the author uploads. Their text is searched here and never leaves the organisation.", [(None, r"^/documents")]),
    ("Images", "The pictures of image widgets.", [(None, r"^/images")]),
    ("Data and requests", "The numbers behind every chart, and the reading of a request typed in words.", [(None, r"^/data/"), (None, r"^/requests/")]),
    ("Lookups and indicators", "Economies and indicators of Data360: search, details, dimensions and coverage.", [(None, r"^/lookup/"), (None, r"^/indicators/")]),
    ("Account and configuration", "Who is signed in, and the lists that fill the forms.", [(None, r"^/me$"), (None, r"^/config/"), (None, r"^/sources$"), (None, r"^/usage/"), (None, r"^/admin/")]),
    ("Claims and checks", "The evidence behind a number, and the governance checks of a version.", [(None, r"^/claims/"), (None, r"^/grace-runs/"), (None, r"^/versions/[^/]+/grace$"), (None, r"^/widgets/[^/]+/claims$")]),
    ("Versions and exports", "A report as it was at one moment, and the files made of it (pdf, html, docx, pptx).", [(None, r"^/versions/"), (None, r"^/exports/"), (None, r"^/widgets/[^/]+/versions$")]),
    ("Jobs", "The progress of slow work.", [(None, r"^/jobs/")]),
    ("Pages and widgets", "The canvas: pages, widgets, their layout, edits by hand and the proposals of the AI model.", [(None, r"^/pages/"), (None, r"^/widgets"), (None, r"^/proposals/")]),
    ("Reports", "Create a report, its request and plan, generate it, finalise it.", [(None, r"^/reports")]),
]
PROBLEM = {"type": "object", "required": ["type", "title", "status", "code", "detail", "correlation_id"], "properties": {
    "type": {"type": "string", "example": "https://atlas.example/problems/not-found"}, "title": {"type": "string"},
    "status": {"type": "integer"}, "code": {"type": "string", "description": "What the front end maps to its own text."},
    "detail": {"type": "string"}, "correlation_id": {"type": "string", "description": "Finds the request in the logs."},
    "errors": {"type": "array", "description": "On 422: one entry for each field to change.",
               "items": {"type": "object", "properties": {"field": {"type": "string"}, "message": {"type": "string"}}}}}}
ERRORS = {"404": "The ID names nothing, or it belongs to another author.", "409": "The state does not allow it, or the row version is stale.",
          "422": "The request is not valid. `errors` names each field.", "503": "Data360 or the AI model gave no answer."}


# What a field means, for the fields whose name does not say it. "Model.field". Added to the schemas when the document is built.
FIELDS = {
    "IndicatorEstimate.values": "At most about this many values. Data360 does not say how many it holds, so the real number is often lower.",
    "IndicatorEstimate.seconds": "About how long reading them takes, when none of them is kept from before.",
    "IndicatorEstimate.background": "true when it is too large to wait for. A report still reads it while it is made.",
    "IndicatorEstimate.too_large": "true when a report cannot hold that many. Ask for fewer economies or years.",
    "DataEstimate.most_values": "The most values of one indicator a report can hold.",
    "DataQuery.indicators": "The indicators to read, each as a database and an indicator ID (see GET /lookup/indicators).",
    "DataQuery.economies": "Economy codes (ISO 3166 alpha-3 such as KEN, or a group code such as LIC). Name each once.",
    "DataQuery.period": "The first and the last year, both included. from_month and to_month narrow it to months, for the indicators that have monthly values.",
    "DataQuery.filters": "One value of a dimension, for example {\"SEX\": \"_T\"}. Left out, the totals. The values: GET /indicators/{database_id}/{indicator_id}/dimensions.",
    "DataQuery.latest_only": "true gives the last year with a value for each economy, for a key figure.",
    "DataReply.series": "One series for each indicator and economy that has values. Every point carries a claim ID.",
    "DataReply.coverage": "The first and the last year with a value inside the period, for each economy that has one.",
    "DataReply.missing": "The years of the period without a value. A gap is never drawn as zero.",
    "DataReply.citation": "How to cite the database.", "DataReply.source_url": "The Data360 page of the first indicator.",
    "DataReply.retrieved_at": "When the newest value was fetched from Data360.",
    "DataReply.query_id": "Names this query. The claims of its points belong to it.",
    "ComputeQuery.operation": "What to work out. There is a fixed list, and no formula can be sent.",
    "ComputeQuery.claim_ids": "The values to work from: claims of your reports, or of your data queries. Send these or query.",
    "ComputeQuery.query": "A data query whose values are read and then worked with.",
    "Computation.id": "The same for the same operation on the same values.",
    "Computation.unit": "The unit of the results. Growth of percentages is in percentage points.",
    "Computation.method": "How a figure was worked out, in words.",
    "Computation.missing": "What was left out, and why: no-value, base-not-positive, or covers-less for a result that is given but covers fewer values.",
    "Computation.inputs": "Every claim that went into it. The claim of a result names its own inputs.",
    "Widget.computations": "What the widget shows in place of the figures of an element, set with PUT /widgets/{id}/computation.",
    "DataReply.stale": "true when Data360 answered from its snapshot, so the values may be out of date.",
    "DataPoint.year": "The year of the value.", "DataPoint.period": "The period as the source has it: 2023, 2023-Q4 or 2023-12.", "DataPoint.value": "The value as a number, multiplied by its unit multiplier.",
    "DataPoint.claim_id": "The claim of this value: GET /claims/{id} gives its source, the date it was fetched and the method.",
    "ParseRequest.messages": "The conversation so far, oldest first. Later answers fill the gaps the first message left.",
    "ParseRequest.context": "The report the chat sits beside. Its economies and years hold until the person names others.",
    "ParseReply.complete": "true when the economies, the indicators and the years are all known.",
    "ParseReply.question": "What to ask next while the request is incomplete: economies first, then indicators, then years.",
    "ParseReply.assumed": "The topics the person left to the assistant (\"you choose\").",
    "ParseReply.from_report": "The topics taken from the report the chat sits beside.",
    "ParseReply.limited": "true when the years were cut to those the indicators have values for.",
    "ParseReply.unresolved": "Names that matched nothing in Data360. They are never guessed.",
    "ParseQuestion.unclear": "true when the last message added nothing readable, so the same question is asked again.",
    "Intake.request": "What the author asked for, in words.", "Intake.report_type": "An ID of GET /config/report-types. A hyphen is read as an underscore.",
    "Intake.persona": "The preset (audience, tone, length) of GET /config/personas.", "Intake.economies": "Economy codes. At least one, each once.",
    "Intake.indicators": "The indicators of the report: source, database and indicator ID.",
    "Intake.period": "The first and the last year of the report, and its months when it names any.",
    "Intake.sources": "The source chips chosen (GET /config/sources).",
    "Intake.external_publishing": "true when the report is meant to leave the organisation. An internal source cannot then be chosen.",
    "Intake.pages": "The pages of the guided form: each a template (GET /config/page-templates) or the widgets the author built. null: the plan follows the report type.",
    "Intake.sections": "The sections written around the widgets, in order (GET /config/report-sections), with findings for the place of the widgets. Left out: the report is its widgets alone.",
    "SectionChoice.id": "An ID of GET /config/report-sections, findings, or own- and an ID you make for a section of the author's own.",
    "SectionChoice.about": "What the section should cover, in the author's words.",
    "SectionOfReport.covers": "What the editor step asked the writer of the section to cover.",
    "SectionOfReport.from": "The widgets on show when the section was written. Others on show now: its text is older than the report. null: not written yet.",
    "SectionsEdit.sections": "All the sections the report is to have, in order. One that is left out is removed.",
    "SectionsEdit.rewrite": "true writes the sections the report has again, as after widgets were added.",
    "WidgetChoice.elements": "The parts of the widget, top to bottom. One makes a plain widget of its type, several a combined one.",
    "WidgetChoice.indicator": "One of the indicators of the request. Left out, the next one in turn.",
    "Element.indicator": "What this element shows, when it is not the indicator of the widget. One of the request; a widget can mix several.",
    "Element.chart_type": "The style of a chart: line, bar, area, pie or scatter.", "Element.figures": "one shows the first key figure, all one for each economy.",
    "NewWidget.elements": "What a combined widget is made of. Send it with type combined, and only then.",
    "RequestEdit.clear": "true puts the defaults back. The widgets stay.", "RequestEdit.row_version": "The version of the report the edit is based on.",
    "Widget.type": "kpi (key figures), narrative (text), chart, table, map, image or combined (several elements in one widget).",
    "Widget.state": "planned (no data yet), generating, failed, draft, finalised or hidden.",
    "Widget.width": "full, half or third of the page.", "Widget.row_version": "Send it back with an edit. A stale one answers 409.",
    "Widget.source_line": "Where the numbers come from and when they were fetched.",
    "Widget.verified": "n numbers match their claim, of m numbers shown.", "Widget.failure": "Why the widget could not be built, and whether another try may help.",
    "Widget.plan": "The indicator, the economies and the years the widget shows.", "Widget.content": "What the widget shows. Its shape depends on the type.",
    "Widget.insight": "What stands out, in a sentence or two, and who wrote it.", "Widget.proposal": "A change the AI model proposed that waits for a yes or a no.",
    "Widget.section": "Which section of the report this text is, such as the introduction. Its heading is the title. Left out for any other widget.",
    "Widget.layout": "width_px, height_px, page_break_before, row_break_before and sections. Layout only: it makes no new version.",
    "WidgetLayout.width_px": "Width in canvas units (304 to 960 in the editor).", "WidgetLayout.height_px": "Height in canvas units (240 to 784 in the editor).",
    "WidgetLayout.sections": "The order of the parts of a widget: title, description, content, source.",
    "Report.status": "intake, planning, outline, generating, draft or finalised.", "Report.row_version": "Send it back with an edit. A stale one answers 409.",
    "Report.verified": "n numbers match their claim, of m numbers on show. null before anything is filled in.",
    "Report.claims": "Each claim in short, enough to label a number without another call.",
    "Report.places": "The IDs of the page and the section of the canvas each widget is on, by the ID of the widget. null until the editor saved them.",
    "Report.page_paths": "The address of each page of the canvas inside the application, by the ID of the page.",
    "Report.settings": "What the author chose for the application the report is published as. null until something was chosen.",
    "Job.type": "plan, generate, sections, assist, suggest or export.", "Job.status": "queued, running, succeeded, failed or cancelled.",
    "Job.progress": "done of total steps.", "Job.error": "Why it failed: a code and a message.",
    "Claim.value": "The value as Data360 sent it, as text.", "Claim.multiplier": "The power of ten Data360 gives the value (UNIT_MULT).",
    "Claim.fingerprint": "A hash of the row as Data360 sent it. It changes when the source revises the value.",
    "Claim.evidence_url": "The page of Data360 that shows the value.", "Claim.api_url": "The address of the data call that returns the same rows.",
    "Claim.verdict": "What the verifier found when it compared the number a widget shows with this claim.",
    "ClaimSource.source_row_id": "database|indicator|economy|period.", "ClaimSource.mcp_claim_id": "The short hash Data360 gave the row.",
    "IndicatorDetail.unit": "The unit of measurement.", "IndicatorDetail.citation": "How to cite the indicator.",
    "IndicatorDetail.stale": "true when Data360 answered from its snapshot, so the text may be out of date.",
    "IndicatorMatch.available": "Whether the economy asked about has values. null when no economy was named.",
    "IndicatorMatch.available_years": "The years that economy has values for.", "IndicatorMatch.unit": "null in a search. See GET /indicators/{database_id}/{indicator_id}.",
    "EconomyMatch.members": "The economies of a group. null for an economy and for a group Data360 did not expand.",
    "SourceChip.access": "public: the content may leave the organisation. internal: it may not.",
    "SourceChip.databases": "The databases a search may return when the chip is chosen. Empty: no limit.",
    "ChatOut.title": "Empty until the first message, which gives the chat its title.", "ChatOut.archived": "true when the chat is in the archive.",
    "MessageOut.status": "streaming while the reply is made, then done, stopped or failed.",
    "MessageOut.question": "The question of the parser while the request is incomplete: topic, suggestions, unclear.",
    "MessageOut.closing": "The last paragraph of text, when it closes a reply with data. null when the reply has none.",
    "MessageOut.request": "The request the reply was made for: economies, indicators and period.",
    "MessageOut.widgets": "Widgets in the shape of the canvas, so that one moves to a report unchanged.",
    "MessageOut.added": "Which reports each widget went to, so that \"Added to ...\" survives a reload.",
    "MessageOut.quotes": "Sentences of the document, word for word.", "Quote.verdict": "verified: the text is word for word in the document.",
    "NewMessage.document_id": "A document to search for quotes. Left out, the chat keeps the one it has.",
    "FromChat.widget_ids": "The widgets of the message to add. Their claims go with them and nothing is fetched again.",
    "DocumentOut.status": "processing, ready or failed.", "DocumentOut.failure_code": "unreadable, too_large or unsupported_type when the status is failed.",
    "ExportRequest.format": "pdf (the default), html, docx or pptx.", "ExportOut.status": "queued, ready or failed.",
    "NewWidget.by_hand": "true makes an empty text for the author to write in. No job runs.",
    "NewWidget.content": "An image widget: image_id, alt (the text alternative) and fit (contain or cover).",
    "NewWidget.instruction": "What the AI model should make of the widget. Needs a model.",
    "DraftEdit.row_version": "The version of the widget the edit is based on.", "DraftEdit.content": "Text: {blocks}. Chart: {chart_type}. Image: {image_id, alt, fit}; image_id must be one of the author's own uploads, or the call answers 404. Checked against the type.",
    "PageEdit.position": "Where the page goes in the report, counted from 0.",
    "WidgetPatch.layout": "Merged into the layout the widget has. A value of null takes it away.",
}


def describe(components: dict) -> None:
    for name, fields in ((model.split("-")[0], schema) for model, schema in components.items()):
        for field, schema in (fields.get("properties") or {}).items():
            text = FIELDS.get(f"{name}.{field}")
            if text and not schema.get("description"):
                schema["description"] = text


def group_of(path: str) -> str:
    for tag, _, patterns in GROUPS:
        if any(re.match(pattern, path) for _, pattern in patterns):
            return tag
    return "Other"


def examples() -> dict:
    found = DOCS / "examples.json"
    return json.loads(found.read_text(encoding="utf-8")) if found.exists() else {}


def build(app) -> dict:
    schema = get_openapi(title=app.title, version=app.version, openapi_version=app.openapi_version, routes=app.routes,
                         description=DESCRIPTION)
    schema["tags"] = [{"name": tag, "description": text} for tag, text, _ in GROUPS]
    schema["components"].setdefault("schemas", {})["Problem"] = PROBLEM
    describe(schema["components"]["schemas"])
    recorded = examples()
    for path, operations in schema["paths"].items():
        short = path.removeprefix("/api/v1")
        for method, op in operations.items():
            op["tags"] = [group_of(short)]
            text = (op.get("description") or "").strip()
            # The first sentence of the docstring is the summary. The whole docstring stays the description.
            op["summary"] = re.split(r"(?<=[.!?])\s", text.replace("\n", " "), maxsplit=1)[0].rstrip(".") if text else op["summary"]
            responses = op["responses"]
            responses.pop("422", None)
            has_body, has_param = "requestBody" in op, any(p["in"] == "path" for p in op.get("parameters", []))
            codes = (["404"] if has_param else []) + (["422"] if has_body or op.get("parameters") else []) + ["409"] * (method != "get" and has_param) + ["503"]
            for code in dict.fromkeys(codes):
                responses.setdefault(code, {"description": ERRORS[code], "content": {"application/problem+json": {
                    "schema": {"$ref": "#/components/schemas/Problem"}}}})
            example = recorded.get(f"{method.upper()} {short}")
            if example:
                if example.get("request") is not None and "requestBody" in op:
                    for media in op["requestBody"]["content"].values():
                        media["example"] = example["request"]
                reply = responses.get(str(example["status"]))
                if reply is not None and example.get("response") is not None:
                    reply.setdefault("content", {}).setdefault("application/json", {})["example"] = example["response"]
    return schema
