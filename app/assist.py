"""The assist job: has the AI model change one widget the way the author asked. What comes out is a proposal.

Only the widget's own text and facts go to the model. Nothing in the widget changes until the proposal is accepted.
"""
from app import db, model, verifier, writer
from app.errors import Failure


def facts(widget: db.Widget, report: db.Report) -> list[dict]:
    """The claims the model may use: those the widget shows. A text may use every claim of the report."""
    rows = {row.id: row.data for row in report.source_rows}
    if widget.type == "narrative":
        return list(rows.values())
    shown = dict.fromkeys(id for id, _ in verifier.marks([widget.content, widget.insight]))
    return [rows[id] for id in shown if id in rows]


def apply(session, report: db.Report, job: db.Job) -> None:
    if not model.on():
        raise Failure("ai-work-stopped", "AI work was stopped before this request was reached.")
    widget = session.get(db.Widget, job.widget_id)
    made, text = facts(widget, report), widget.type == "narrative"
    now = [block["children"] for block in widget.content["blocks"]] if text else \
        [widget.insight["children"]] if widget.insight else None
    # A combined widget takes its insight for its first element that shows data.
    lead = next((element["type"] for element in widget.content["elements"] if element["type"] in writer.TASKS), "text") \
        if widget.type == "combined" else widget.type
    title, paragraphs, chart_type = writer.by_model("text" if text else lead, made, report.intake,
                                                    job.instruction, now)
    proposal = db.Proposal(id=db.new_id("prp"), report_id=report.id, instruction=job.instruction, status="pending",
                           based_on=widget.row_version, title=title, created_at=db.now())
    if text:
        proposal.content = {"blocks": [{"type": "paragraph", "children": pieces} for pieces in paragraphs]}
    else:
        proposal.insight = {"children": paragraphs[0], "origin": "model"}
        if widget.type == "chart" and chart_type in widget.content["allowed_chart_types"]:
            proposal.content = {"chart_type": chart_type}
    known = {claim["id"]: claim for claim in made}
    proposal.content, count = verifier.check(proposal.content, known)
    proposal.insight, more = verifier.check(proposal.insight, known)
    proposal.verified = {key: count[key] + more[key] for key in count}
    widget.proposals.append(proposal)
    widget.state, widget.stage, job.done = "draft", None, 1
