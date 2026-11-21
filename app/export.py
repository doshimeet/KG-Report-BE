"""The export job: one version of a report as a PDF file in the file store."""
from io import BytesIO
from xml.sax.saxutils import escape

from reportlab.graphics.charts.barcharts import VerticalBarChart
from reportlab.graphics.charts.lineplots import LinePlot
from reportlab.graphics.shapes import Drawing
from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import mm
from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle

from app import db, files

STYLES = getSampleStyleSheet()
SMALL = ParagraphStyle("small", parent=STYLES["BodyText"], fontSize=8, textColor=colors.grey)
CELL = ParagraphStyle("cell", parent=STYLES["BodyText"], fontSize=8, leading=10)
BIG = ParagraphStyle("big", parent=STYLES["Title"], alignment=0, spaceAfter=2)
# A heading stays on the page of what it heads.
STYLES["Heading1"].keepWithNext = STYLES["Heading2"].keepWithNext = 1
GRID = TableStyle([("GRID", (0, 0), (-1, -1), 0.25, colors.grey), ("BACKGROUND", (0, 0), (-1, 0), colors.whitesmoke),
                   ("FONTSIZE", (0, 0), (-1, -1), 8), ("VALIGN", (0, 0), (-1, -1), "TOP")])
LINES = (colors.HexColor("#00538A"), colors.HexColor("#B8860B"), colors.HexColor("#2E7D32"), colors.HexColor("#8E24AA"))
# 0 leaves the text of the file readable, which the tests use.
COMPRESS = 1


def shown(number: dict) -> str:
    """A number as the file prints it. One that did not pass the check carries a star."""
    return number["display"] + ("" if number["verified"] else "*")


def words(children: list[dict]) -> str:
    return "".join(escape(piece["text"]) if "text" in piece else shown(piece) for piece in children)


def picture(content: dict) -> Drawing:
    drawing, series = Drawing(170 * mm, 70 * mm), content["series"]
    periods = sorted({point["x"] for line in series for point in line["points"]})
    if content["chart_type"] == "bar":
        chart = VerticalBarChart()
        chart.data = [[point["y"] for point in line["points"]] for line in series]
        chart.categoryAxis.categoryNames = periods
        marks = chart.bars
    else:
        chart = LinePlot()
        # A period that is not a year is placed by its position.
        place = {period: int(period) if period.isdigit() else position for position, period in enumerate(periods)}
        chart.data = [[(place[point["x"]], point["y"]) for point in line["points"]] for line in series]
        chart.xValueAxis.valueSteps = sorted(place.values())
        chart.xValueAxis.labelTextFormat = "%d"
        marks = chart.lines
    chart.x, chart.y, chart.width, chart.height = 20 * mm, 8 * mm, 140 * mm, 55 * mm
    for position in range(len(series)):
        marks[position].strokeColor = marks[position].fillColor = LINES[position % len(LINES)]
    drawing.add(chart)
    return drawing


def body(widget: dict) -> list:
    """What one widget puts on the page."""
    content, type = widget["content"], widget["type"]
    if type == "kpi":
        return [part for item in content["items"]
                for part in (Paragraph(shown(item["value"]), BIG), Paragraph(escape(f"{item['label']}, {item['unit']}"), SMALL))]
    if type == "narrative":
        return [Paragraph(words(block["children"]), STYLES["Heading3" if block["type"] == "heading" else "BodyText"])
                for block in content["blocks"]]
    if type == "chart":
        named = ", ".join(line["name"] for line in content["series"])
        return [picture(content), Paragraph(escape(f"{content['y']['title']}: {named}"), SMALL)]
    rows = [[column["label"] for column in content["columns"]]]
    rows += [[shown(row[column["key"]]) if isinstance(row[column["key"]], dict) else row[column["key"]]
              for column in content["columns"]] for row in content["rows"]]
    return [Table(rows, style=GRID, hAlign="LEFT", repeatRows=1)]


def render(version: db.Version) -> bytes:
    """The version as a PDF: every widget on show, then the evidence behind each number."""
    report, claims = version.snapshot["report"], version.snapshot["claims"]
    count = report["verified"] or {"n": 0, "m": 0}
    flow = [Paragraph(escape(report["title"]), STYLES["Title"]),
            Paragraph(escape(f"{report['owner']['name']}. Version {version.number}, {version.created_at:%Y-%m-%d}. "
                             f"{count['n']} of {count['m']} numbers verified against their source."), SMALL)]
    for page in report["pages"]:
        on_show = [widget for widget in page["widgets"] if widget["content"] is not None and widget["state"] != "hidden"]
        if on_show:
            flow.append(Paragraph(escape(page["title"]), STYLES["Heading1"]))
        for widget in on_show:
            flow.append(Paragraph(escape(widget["title"]), STYLES["Heading2"]))
            flow += body(widget)
            if widget["insight"]:
                flow.append(Paragraph(words(widget["insight"]["children"]), STYLES["Italic"]))
            if widget["source_line"]:
                flow.append(Paragraph(escape(widget["source_line"]), SMALL))
            flow.append(Spacer(1, 4 * mm))
    if count["n"] < count["m"]:
        flow.append(Paragraph("* A number with a star does not match its source. A number typed into the text by hand "
                              "has no source and counts as not verified.", SMALL))
    flow.append(Paragraph("Evidence", STYLES["Heading1"]))
    rows = [["Value", "Indicator", "Economy", "Period", "Source", "Retrieved", "Fingerprint"]]
    rows += [[claim["value"], Paragraph(escape(claim["indicator"]["name"]), CELL), claim["economy"]["name"],
              claim["period"], Paragraph(escape(claim["source"]["name"]), CELL), claim["retrieved_at"][:10],
              claim["fingerprint"][7:15]] for claim in sorted(claims, key=lambda claim: (
                  claim["indicator"]["id"], claim["economy"]["code"], claim["period"]))]
    flow.append(Table(rows, style=GRID, hAlign="LEFT", repeatRows=1,
                      colWidths=[24 * mm, 45 * mm, 24 * mm, 14 * mm, 30 * mm, 20 * mm, 18 * mm]))
    file = BytesIO()
    SimpleDocTemplate(file, pagesize=A4, title=report["title"], author=report["owner"]["name"],
                      pageCompression=COMPRESS, leftMargin=18 * mm, rightMargin=18 * mm).build(flow)
    return file.getvalue()


def apply(session, report: db.Report, job: db.Job) -> None:
    export = session.get(db.Export, job.export_id)
    data = render(session.get(db.Version, export.version_id))
    files.put(export.name, data)
    export.status, export.size, job.done = "ready", len(data), 1
