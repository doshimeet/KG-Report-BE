"""The export job: one version of a report as a PDF file in the file store, in the look of config/brand.json."""
from io import BytesIO
from xml.sax.saxutils import escape

from reportlab.graphics.charts.barcharts import VerticalBarChart
from reportlab.graphics.charts.lineplots import LinePlot
from reportlab.graphics.shapes import Drawing
from reportlab.lib.colors import HexColor, white
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle
from reportlab.lib.units import mm
from reportlab.lib.utils import ImageReader
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.platypus import Image, KeepTogether, Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle
from reportlab.platypus.tableofcontents import TableOfContents

from app import builders, catalog, db, files, looks, structure

# 0 leaves the text of the file readable, which the tests use: no compression and no font file.
COMPRESS = 1
MARGIN, BAR = 18 * mm, 14 * mm
WIDTH = A4[0] - 2 * MARGIN


def fonts() -> tuple[str, str]:
    """The regular and the bold font: the files of the brand when both are there, Helvetica otherwise."""
    brand = catalog.BRAND
    paths = [catalog.CONFIG / brand.fonts.regular, catalog.CONFIG / brand.fonts.bold]
    if not COMPRESS or not all(path.is_file() for path in paths):
        return "Helvetica", "Helvetica-Bold"
    for name, path in zip(("Brand", "Brand-Bold"), paths):
        pdfmetrics.registerFont(TTFont(name, str(path)))
    return "Brand", "Brand-Bold"


def look() -> dict[str, ParagraphStyle]:
    """The text styles. Sizes are the steps of the brand's scale for screens, as points on paper."""
    colors, (regular, bold) = catalog.BRAND.colors, fonts()
    text, heading, muted = HexColor(colors.text), HexColor(colors.heading), HexColor(colors.muted)

    def style(name, font, size, leading, color, **more):
        return ParagraphStyle(name, fontName=font, fontSize=size, leading=leading, textColor=color, **more)

    return {
        "title": style("title", bold, 18, 24, heading, spaceAfter=2),
        # A heading stays on the page of what it heads.
        "page": style("page", bold, 13.5, 18, heading, spaceBefore=10, spaceAfter=2, keepWithNext=1),
        "widget": style("widget", bold, 12, 18, heading, spaceBefore=4, spaceAfter=2, keepWithNext=1),
        "heading": style("heading", bold, 10.5, 15, heading, spaceBefore=4),
        "body": style("body", regular, 10.5, 15, text, spaceAfter=4),
        "caption": style("caption", regular, 9, 13, muted),
        "big": style("big", regular, 21, 27, heading),
        # Smaller than the scale goes, so that the seven columns of the evidence fit the page.
        "cell": style("cell", regular, 8, 10, text),
        "head": style("head", bold, 8, 10, heading),
        "head_right": style("head_right", bold, 8, 10, heading, alignment=2),
    }


def formatted(content: dict, style: ParagraphStyle, mark: str | None) -> ParagraphStyle:
    """The style of a text with the format its author chose, and room for the mark of a list."""
    more = {"leftIndent": 14, "bulletIndent": 2} if mark else {}
    if looks.chosen(content):
        look = looks.of(content)
        bold = look["bold"] or style.name == "heading"
        size = style.fontSize * look["size"] / looks.PLAIN["size"]
        more |= {"fontSize": size, "leading": size * style.leading / style.fontSize, "textColor": HexColor(looks.color(look)),
                 "alignment": {"start": 0, "center": 1, "end": 2, "justify": 4}[look["align"]]}
        # The fonts every PDF reader has hold only the Latin letters, so other words keep the brand's font.
        text = "".join(piece.get("text") or "" for block in content["blocks"] for piece in block["children"])
        latin = text.encode("cp1252", "ignore").decode("cp1252") == text
        if look["family"] != "sans" and latin or look["italic"] and (latin or fonts()[0] == "Helvetica"):
            name = {"sans": "Helvetica", "serif": "Times", "mono": "Courier"}[look["family"]]
            slant = ("Italic" if name == "Times" else "Oblique") if look["italic"] else ""
            ending = ("Bold" if bold else "") + slant or ("Roman" if name == "Times" else "")
            more["fontName"] = f"{name}-{ending}" if ending else name
        else:
            more["fontName"] = fonts()[1 if bold else 0]
        more["bulletFontName"], more["bulletFontSize"] = more["fontName"], size
    elif mark:
        more |= {"bulletFontName": style.fontName, "bulletFontSize": style.fontSize}
    return ParagraphStyle(f"{style.name}-own", parent=style, **more) if more else style


def shown(number: dict) -> str:
    """A number as the file prints it. One that did not pass the check carries a star."""
    return number["display"] + ("" if number["verified"] else "*")


def words(children: list[dict]) -> str:
    return "".join(escape(piece["text"]) if "text" in piece else shown(piece) for piece in children)


def series_color(position: int) -> HexColor:
    chart = catalog.BRAND.colors.chart
    return HexColor(chart[position % len(chart)])


def picture(content: dict) -> Drawing:
    colors, (regular, _) = catalog.BRAND.colors, fonts()
    drawing, series = Drawing(170 * mm, 70 * mm), content["series"]
    periods = sorted({point["x"] for line in series for point in line["points"]})
    if content["chart_type"] == "bar":
        chart = VerticalBarChart()
        chart.data = [[point["y"] for point in line["points"]] for line in series]
        chart.categoryAxis.categoryNames = periods
        # A bar is read by its length, so the bars start at zero.
        chart.valueAxis.valueMin = min(0, *(value for row in chart.data for value in row))
        marks, across, up = chart.bars, chart.categoryAxis, chart.valueAxis
    else:
        chart = LinePlot()
        # A period that is not a year is placed by its position.
        place = {period: int(period) if period.isdigit() else position for position, period in enumerate(periods)}
        chart.data = [[(place[point["x"]], point["y"]) for point in line["points"]] for line in series]
        chart.xValueAxis.valueSteps = sorted(place.values())
        chart.xValueAxis.labelTextFormat = "%d"
        marks, across, up = chart.lines, chart.xValueAxis, chart.yValueAxis
    chart.x, chart.y, chart.width, chart.height = 20 * mm, 8 * mm, 140 * mm, 55 * mm
    for position in range(len(series)):
        marks[position].strokeColor = marks[position].fillColor = series_color(position)
        marks[position].strokeWidth = 0 if content["chart_type"] == "bar" else 1.5
    for axis in (across, up):
        axis.strokeColor = HexColor(colors.chart_grid)
        axis.labels.fontName, axis.labels.fontSize, axis.labels.fillColor = regular, 8, HexColor(colors.chart_text)
    up.visibleGrid, up.gridStrokeColor, up.gridStrokeDashArray = True, HexColor(colors.chart_grid), (2, 2)
    up.labelTextFormat = lambda value: f"{value:,.0f}" if abs(value) >= 1000 else f"{value:g}"
    drawing.add(chart)
    return drawing


def table(rows: list[list], styles: dict, right: tuple = (), **more) -> Table:
    """A table with the header of the brand. right are the columns that hold numbers."""
    colors = catalog.BRAND.colors
    rows = [[Paragraph(escape(str(label)), styles["head_right" if column in right else "head"])
             for column, label in enumerate(rows[0])], *rows[1:]]
    style = [("LINEBELOW", (0, 0), (-1, -1), 0.5, HexColor(colors.line)),
             ("BACKGROUND", (0, 0), (-1, 0), HexColor(colors.table_head)),
             ("FONTNAME", (0, 1), (-1, -1), styles["cell"].fontName), ("FONTSIZE", (0, 1), (-1, -1), 8),
             ("TEXTCOLOR", (0, 1), (-1, -1), HexColor(colors.text)), ("VALIGN", (0, 0), (-1, -1), "TOP")]
    style += [("ALIGN", (column, 1), (column, -1), "RIGHT") for column in right]
    return Table(rows, style=TableStyle(style), hAlign="LEFT", repeatRows=1, **more)


def note(text: str, styles: dict) -> Table:
    """The insight of a widget, set apart from what the source says."""
    colors = catalog.BRAND.colors
    return Table([[Paragraph(text, styles["body"])]], colWidths=[WIDTH], style=TableStyle([
        ("BACKGROUND", (0, 0), (-1, -1), HexColor(colors.note_fill)),
        ("LINEBEFORE", (0, 0), (0, -1), 2, HexColor(colors.note_line)),
        ("LEFTPADDING", (0, 0), (-1, -1), 8), ("TOPPADDING", (0, 0), (-1, -1), 4),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 2)]))


def narrowed(flowable, wide: float):
    """A chart or a picture made to fit a narrower place, with its shape kept. Words wrap by themselves."""
    if isinstance(flowable, Drawing) and flowable.width > wide:
        scale = wide / flowable.width
        flowable.width, flowable.height = wide, flowable.height * scale
        flowable.scale(scale, scale)
    elif isinstance(flowable, Image) and flowable.drawWidth > wide:
        scale = wide / flowable.drawWidth
        flowable.drawWidth, flowable.drawHeight = wide, flowable.drawHeight * scale
    return flowable


class Document(SimpleDocTemplate):
    """A document that tells its table of contents the page each part starts on."""
    def afterFlowable(self, flowable):
        if entry := getattr(flowable, "entry", None):
            title, key = entry
            self.canv.bookmarkPage(key)
            self.notify("TOCEntry", (0, escape(title), self.page, key))


def part(title: str, key: str | None, styles: dict) -> Paragraph:
    """The title of a part of the report. One with a key is listed in the table of contents."""
    made = Paragraph(escape(title), styles["page"])
    if key:
        made.entry = (title, key)
    return made


def list_of_parts(styles: dict) -> TableOfContents:
    made = TableOfContents()
    made.levelStyles, made.dotsMinLevel = [styles["body"]], 0
    return made


def body(widget: dict, styles: dict) -> list:
    """What one widget puts on the page."""
    content, type = widget["content"], widget["type"]
    if type == "kpi":
        return [part for item in content["items"]
                for part in (Paragraph(shown(item["value"]), styles["big"]),
                             Paragraph(escape(f"{item['label']}, {item['unit']}"), styles["caption"]))]
    if type == "narrative":
        return [Paragraph(words(block["children"]), formatted(content, styles["heading" if block["type"] == "heading" else "body"], mark),
                          bulletText=mark) for block, mark in looks.marked(content["blocks"])]
    if type == "chart":
        # Each name is in the color of its line, so the chart needs no legend.
        named = ", ".join(f'<font color="#{series_color(position).hexval()[2:]}">{escape(line["name"])}</font>'
                          for position, line in enumerate(content["series"]))
        return [picture(content), Paragraph(f"{escape(content['y']['title'])}: {named}", styles["caption"])]
    if type == "image":
        from app.export_formats import image_bytes
        data = image_bytes(content.get("image_id"))
        if not data:
            return []
        wide, tall = ImageReader(BytesIO(data)).getSize()
        scale = min(WIDTH / wide, 90 * mm / tall)
        return [Image(BytesIO(data), width=wide * scale, height=tall * scale, hAlign="LEFT")]
    if type == "map":
        from app.export_formats import rows_of
        head, found = rows_of(widget)
        return [table([head, *found], styles, (1,))]
    columns = content["columns"]
    rows = [[column["label"] for column in columns]]
    rows += [[shown(row[column["key"]]) if isinstance(row[column["key"]], dict) else row[column["key"]]
              for column in columns] for row in content["rows"]]
    numbers = tuple(position for position, column in enumerate(columns)
                    if any(isinstance(row[column["key"]], dict) for row in content["rows"]))
    return [table(rows, styles, numbers)]


def frame(foot: str):
    """Draws what every page carries: the bar with the name, and the foot with the number of the page."""
    brand, (regular, bold) = catalog.BRAND, fonts()
    logo = catalog.CONFIG / brand.logo

    def draw(canvas, doc):
        width, height = A4
        canvas.saveState()
        canvas.setFillColor(HexColor(brand.colors.bar))
        canvas.rect(0, height - BAR, width, BAR, stroke=0, fill=1)
        left = MARGIN
        if logo.is_file():
            # Half the height of the bar, so the logo keeps clear space of half its own height.
            image, tall = ImageReader(str(logo)), BAR / 2
            wide = tall * image.getSize()[0] / image.getSize()[1]
            canvas.drawImage(image, left, height - BAR + (BAR - tall) / 2, width=wide, height=tall, mask="auto")
            left += wide + tall / 2
        canvas.setFillColor(white)
        canvas.setFont(bold, 10.5)
        canvas.drawString(left, height - BAR / 2 - 3.7, brand.name)
        canvas.setStrokeColor(HexColor(brand.colors.line))
        canvas.setLineWidth(0.5)
        canvas.line(MARGIN, 14 * mm, width - MARGIN, 14 * mm)
        canvas.setFillColor(HexColor(brand.colors.muted))
        canvas.setFont(regular, 8)
        canvas.drawString(MARGIN, 9.5 * mm, foot)
        canvas.drawRightString(width - MARGIN, 9.5 * mm, f"Page {doc.page}")
        canvas.restoreState()

    return draw


def render(version: db.Version) -> bytes:
    """The version as a PDF: every widget on show, then the evidence behind each number."""
    report, claims, styles = version.snapshot["report"], version.snapshot["claims"], look()
    count = report["verified"] or {"n": 0, "m": 0}
    stamp = f"Version {version.number}, {version.created_at:%Y-%m-%d}"
    flow = [Paragraph(escape(report["title"]), styles["title"]),
            Paragraph(escape(f"{report['owner']['name']}. {stamp}. {count['n']} of {count['m']} numbers verified "
                             "against their source."), styles["caption"])]
    listed = {key for _, key in structure.contents(report)}
    # One part alone needs no list of parts.
    if len(listed) > 1 and not builders.holds_contents(report):
        flow += [part("Contents", None, styles), list_of_parts(styles), Spacer(1, 4 * mm)]
    for page in report["pages"]:
        on_show = [widget for widget in page["widgets"]
                   if widget["content"] is not None and widget["state"] != "hidden"]
        if on_show and not builders.names_itself(page):
            flow.append(part(page["title"], page["id"] if page["id"] in listed else None, styles))
        for widget in on_show:
            if widget.get("section"):
                flow.append(part(widget["title"], widget["id"] if widget["id"] in listed else None, styles))
                flow += [list_of_parts(styles)] if widget["section"]["id"] == "contents" else body(widget, styles)
                if line := builders.foot(widget):
                    flow.append(Paragraph(escape(line), styles["caption"]))
                flow.append(Spacer(1, 4 * mm))
                continue
            if title := builders.heading(widget):
                flow.append(Paragraph(escape(title), styles["widget"]))
            for row in builders.rows(widget):
                if len(row) == 1:
                    flow += body(row[0], styles)
                    continue
                # Elements side by side: one cell each, every one drawn to the width of its cell.
                wide = WIDTH / len(row)
                cells = [[narrowed(part_flow, wide - 4 * mm) for part_flow in body(part, styles)] for part in row]
                flow.append(Table([cells], colWidths=[wide] * len(row), style=[("VALIGN", (0, 0), (-1, -1), "TOP"),
                                  ("LEFTPADDING", (0, 0), (-1, -1), 0), ("RIGHTPADDING", (0, 0), (-1, -1), 4 * mm)]))
            # The insight and the source line stay on one page.
            foot = [Spacer(1, 2 * mm), note(words(widget["insight"]["children"]), styles)] if widget["insight"] else []
            if line := builders.foot(widget):
                foot.append(Paragraph(escape(line), styles["caption"]))
            flow += [KeepTogether(foot), Spacer(1, 4 * mm)]
    if count["n"] < count["m"]:
        flow.append(Paragraph("* A number with a star does not match its source. A number typed into the text by hand "
                              "has no source and counts as not verified.", styles["caption"]))
    flow.append(Paragraph("Evidence", styles["page"]))
    rows = [["Value", "Indicator", "Economy", "Period", "Source", "Retrieved", "Fingerprint"]]
    rows += [[claim["value"], Paragraph(escape(claim["indicator"]["name"]), styles["cell"]),
              claim["economy"]["name"],
              claim["period"], Paragraph(escape(claim["source"]["name"]), styles["cell"]), claim["retrieved_at"][:10],
              claim["fingerprint"][7:15]] for claim in sorted(claims, key=lambda claim: (
                  claim["indicator"]["id"], claim["economy"]["code"], claim["period"]))]
    flow.append(table(rows, styles, (0,), colWidths=[22 * mm, 44 * mm, 24 * mm, 14 * mm, 28 * mm, 20 * mm, 22 * mm]))
    file, draw = BytesIO(), frame(catalog.BRAND.footer or f"{report['title'][:90]}. {stamp}.")
    Document(file, pagesize=A4, title=report["title"], author=report["owner"]["name"],
                      pageCompression=COMPRESS, leftMargin=MARGIN, rightMargin=MARGIN, topMargin=BAR + 10 * mm,
                      bottomMargin=20 * mm).multiBuild(flow, onFirstPage=draw, onLaterPages=draw)
    return file.getvalue()


def apply(session, report: db.Report, job: db.Job) -> None:
    from app.export_formats import RENDERERS
    export = session.get(db.Export, job.export_id)
    version = session.get(db.Version, export.version_id)
    data = RENDERERS[export.format](version) if export.format in RENDERERS else render(version)
    files.put(export.name, data)
    export.status, export.size, job.done = "ready", len(data), 1
