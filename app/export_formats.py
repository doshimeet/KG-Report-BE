"""The other export formats: HTML, Word and PowerPoint. The PDF is made in export.py. All of them read the snapshot of a version."""
import html
from io import BytesIO

from app import builders, catalog, db, looks, periods, structure

COVER = "#0067B1"
CONTENT_TYPES = {"pdf": "application/pdf", "html": "text/html; charset=utf-8",
                 "docx": "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
                 "pptx": "application/vnd.openxmlformats-officedocument.presentationml.presentation"}


def shown(number: dict) -> str:
    return number["display"] + ("" if number["verified"] else "*")


def text_of(children: list[dict]) -> str:
    return "".join(piece["text"] if "text" in piece else shown(piece) for piece in children)


def on_show(page: dict) -> list[dict]:
    return [widget for widget in page["widgets"] if widget["content"] is not None and widget["state"] != "hidden"]


def lines_of(content: dict) -> list[str]:
    """The words of a text, a paragraph each, and each line of a list with its mark."""
    return [f"{mark} {text}" if mark else text for block, mark in looks.marked(content["blocks"]) if (text := text_of(block["children"]))]


def html_text(content: dict) -> str:
    """A text as HTML: its headings, paragraphs and lists, in the format its author chose."""
    look, body, open_list = looks.css(content), [], None
    for block in content["blocks"]:
        text = text_of(block["children"])
        if not text:
            continue
        kind = {"bullet": "ul", "number": "ol"}.get(block["type"])
        if open_list and kind != open_list:
            body.append(f"</{open_list}>")
        if kind and kind != open_list:
            body.append(f"<{kind}{look}>")
        open_list = kind
        tag = "li" if kind else "h4" if block["type"] == "heading" else "p"
        body.append(f"<{tag}{'' if kind else look}>{html.escape(text)}</{tag}>")
    return "".join(body) + (f"</{open_list}>" if open_list else "")


def facts(report: dict, version: db.Version) -> list[tuple[str, str]]:
    """The economies, the years, the version and the date, as the cover prints them."""
    intake = report["intake"]
    return [("Economies", ", ".join(intake["economies"])), ("Period", " to ".join(periods.ends(intake["period"]))),
            ("Version", str(version.number)), ("Date", f"{version.created_at:%Y-%m-%d}")]


def rows_of(widget: dict) -> tuple[list[str], list[list[str]]]:
    """A chart, a table or a map as a header and rows of text. Word and HTML show a chart as the numbers behind it."""
    content = widget["content"]
    if widget["type"] == "table":
        columns = content["columns"]
        return [c["label"] for c in columns], [[shown(row[c["key"]]) if isinstance(row[c["key"]], dict) else str(row[c["key"]])
                                                 for c in columns] for row in content["rows"]]
    if widget["type"] == "chart":
        periods = sorted({point["x"] for line in content["series"] for point in line["points"]})
        by = {line["name"]: {point["x"]: shown(point) for point in line["points"]} for line in content["series"]}
        return [content["x"]["title"], *by], [[period, *(by[name].get(period, "") for name in by)] for period in periods]
    if widget["type"] == "map":
        return ["Economy", content["indicator"]["name"]], [[v["name"], shown(v)] for v in content["values"]]
    return [], []


def image_bytes(image_id: str | None) -> bytes | None:
    if not image_id:
        return None
    with db.open_session() as session:
        row = session.get(db.Image, image_id)
        return row.data if row else None


# ---------------------------------------------------------------- HTML

def svg_chart(content: dict) -> str:
    """A small chart as an SVG: bars for a bar chart, lines for anything else."""
    colors, series = catalog.BRAND.colors.chart, content["series"]
    periods = sorted({point["x"] for line in series for point in line["points"]})
    values = [point["y"] for line in series for point in line["points"]]
    low, high = min(0, min(values)), max(values)
    span = (high - low) or 1
    width, height, left, bottom = 560, 220, 40, 24

    def x(period):
        return left + (periods.index(period) + 0.5) * (width - left) / len(periods)

    def y(value):
        return height - bottom - (value - low) / span * (height - bottom - 10)

    parts = [f'<svg viewBox="0 0 {width} {height}" role="img" aria-label="{html.escape(content["description"])}">',
             f'<line x1="{left}" y1="{y(0)}" x2="{width}" y2="{y(0)}" stroke="#ced4de"/>']
    for at, period in enumerate(periods):
        parts.append(f'<text x="{x(period)}" y="{height - 6}" font-size="10" text-anchor="middle" fill="#666">{html.escape(period)}</text>')
    for number, line in enumerate(series):
        color = colors[number % len(colors)]
        if content["chart_type"] == "bar":
            bar = (width - left) / len(periods) / (len(series) + 1)
            for point in line["points"]:
                top = y(max(point["y"], 0))
                parts.append(f'<rect x="{x(point["x"]) - bar * len(series) / 2 + number * bar:.1f}" y="{top:.1f}" width="{bar:.1f}" '
                             f'height="{abs(y(0) - y(point["y"])):.1f}" fill="{color}"/>')
        else:
            path = " ".join(f"{x(point['x']):.1f},{y(point['y']):.1f}" for point in line["points"])
            parts.append(f'<polyline points="{path}" fill="none" stroke="{color}" stroke-width="2"/>')
    parts.append("</svg>")
    return "".join(parts)


def render_html(version: db.Version) -> bytes:
    report, esc = version.snapshot["report"], html.escape
    colors = catalog.BRAND.colors
    count = report["verified"] or {"n": 0, "m": 0}
    entries = "<ol>" + "".join(f'<li><a href="#{key}">{esc(title)}</a></li>' for title, key in structure.contents(report)) + "</ol>"
    body = [f'<header class="cover"><p class="brand">{esc(catalog.BRAND.name)}</p><h1>{esc(report["title"])}</h1>'
            f'<dl>{"".join(f"<dt>{esc(k)}</dt><dd>{esc(v)}</dd>" for k, v in facts(report, version))}</dl></header>',
            f'<p class="note">{count["n"]} of {count["m"]} numbers verified against their source.</p>',
            "" if builders.holds_contents(report) else f"<nav><h2>Contents</h2>{entries}</nav>"]
    for page in report["pages"]:
        if not on_show(page):
            continue
        # A page of sections has no title of its own: each section has a heading.
        body.append(f'<section id="{page["id"]}">' + ("" if builders.names_itself(page) else f'<h2>{esc(page["title"])}</h2>') + '<div class="grid">')
        for widget in on_show(page):
            if widget.get("section"):
                body.append(f'<section class="part" id="{widget["id"]}"><h2>{esc(widget["title"])}</h2>' +
                            (f"<nav>{entries}</nav>" if widget["section"]["id"] == "contents" else html_text(widget["content"])) +
                            (f'<p class="cap">{esc(builders.foot(widget))}</p>' if builders.foot(widget) else "") + "</section>")
                continue
            body.append(f'<article class="{widget["width"]}">')
            if title := builders.heading(widget):
                body.append(f"<h3>{esc(title)}</h3>")
            # Elements side by side share a row; each row runs across the widget.
            for group in builders.rows(widget):
                body.append('<div class="row">')
                for part in group:
                    body.append("<div>")
                    content = part["content"]
                    if part["type"] == "narrative":
                        body.append(html_text(content))
                    elif part["type"] == "kpi":
                        body += [f'<p class="big">{esc(shown(i["value"]))}</p><p class="cap">{esc(i["label"])}, {esc(i["unit"])}</p>'
                                 for i in content["items"]]
                    elif part["type"] == "image":
                        data = image_bytes(content.get("image_id"))
                        if data:
                            import base64
                            body.append(f'<img alt="{esc(content.get("alt") or "")}" src="data:image/png;base64,{base64.b64encode(data).decode()}">')
                    else:
                        if part["type"] == "chart":
                            body.append(svg_chart(content))
                        head, rows = rows_of(part)
                        body.append("<table><thead><tr>" + "".join(f"<th>{esc(h)}</th>" for h in head) + "</tr></thead><tbody>" +
                                    "".join("<tr>" + "".join(f"<td>{esc(c)}</td>" for c in row) + "</tr>" for row in rows) + "</tbody></table>")
                    body.append("</div>")
                body.append("</div>")
            if widget["insight"]:
                body.append(f'<p class="insight">{esc(text_of(widget["insight"]["children"]))}</p>')
            if line := builders.foot(widget):
                body.append(f'<p class="cap">{esc(line)}</p>')
            body.append("</article>")
        body.append("</div></section>")
    style = (f"body{{font:15px/1.5 system-ui,sans-serif;color:{colors.text};margin:0;background:#fff}}"
             f".cover{{background:{COVER};color:#fff;padding:48px 8vw}}.cover h1{{font-size:34px;margin:8px 0 24px}}"
             ".cover dl{display:grid;grid-template-columns:max-content 1fr;gap:4px 16px}.cover dt{opacity:.8}.cover dd{margin:0}"
             "main,nav,.note{margin:0 8vw}main nav{margin:0}.part{flex:1 1 100%}.part p{max-width:75ch}.grid{display:flex;flex-wrap:wrap;gap:16px}article{border:1px solid "
             f"{colors.line};border-radius:6px;padding:12px 16px;flex:1 1 100%;box-sizing:border-box}}"
             "article.half{flex:1 1 calc(50% - 16px)}article.third{flex:1 1 calc(33% - 16px)}table{border-collapse:collapse;width:100%}"
             ".row{display:flex;gap:16px}.row>div{flex:1 1 0;min-width:0}"
             f"th{{background:{colors.table_head};text-align:left}}th,td{{padding:4px 8px;border-bottom:1px solid {colors.line}}}"
             f".big{{font-size:28px;margin:0}}.cap{{color:{colors.muted};font-size:12px;margin:2px 0}}"
             f".insight{{background:{colors.note_fill};border-left:3px solid {colors.note_line};padding:6px 10px}}svg{{width:100%;height:auto}}"
             "img{max-width:100%}")
    return (f'<!doctype html><html lang="en"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">'
            f'<title>{esc(report["title"])}</title><style>{style}</style><body>{body[0]}<main>{"".join(body[1:])}</main></body></html>').encode()


# ---------------------------------------------------------------- Word

def render_docx(version: db.Version) -> bytes:
    from docx import Document
    from docx.enum.text import WD_ALIGN_PARAGRAPH
    from docx.oxml import OxmlElement
    from docx.oxml.ns import qn
    from docx.shared import Inches, Pt, RGBColor

    report = version.snapshot["report"]
    doc = Document()
    doc.core_properties.title, doc.core_properties.author = report["title"], report["owner"]["name"]

    def shade(cell, color):
        shading = OxmlElement("w:shd")
        shading.set(qn("w:val"), "clear")
        shading.set(qn("w:fill"), color.lstrip("#"))
        cell._tc.get_or_add_tcPr().append(shading)

    band = doc.add_table(rows=1, cols=1)
    cell = band.rows[0].cells[0]
    shade(cell, COVER)
    for text, size, bold in ((catalog.BRAND.name, 11, False), (report["title"], 26, True)):
        run = cell.add_paragraph().add_run(text)
        run.font.size, run.bold, run.font.color.rgb = Pt(size), bold, RGBColor(255, 255, 255)
    for label, value in facts(report, version):
        doc.add_paragraph(f"{label}: {value}")
    count = report["verified"] or {"n": 0, "m": 0}
    doc.add_paragraph(f"{count['n']} of {count['m']} numbers verified against their source.")

    def list_parts():
        for title, _ in structure.contents(report):
            doc.add_paragraph(title, style="List Number")

    def put_text(content):
        """A text with its headings and lists, in the format its author chose."""
        look = looks.of(content)
        for block, mark in looks.marked(content["blocks"]):
            text = text_of(block["children"])
            if not text:
                continue
            if block["type"] == "heading":
                line = doc.add_heading(text, 3)
            elif block["type"] == "bullet":
                line = doc.add_paragraph(text, style="List Bullet")
            else:
                line = doc.add_paragraph(f"{mark}\t{text}" if mark else text)
                if mark:
                    # Word would count on from the list before this one, so the number is written out.
                    line.paragraph_format.left_indent, line.paragraph_format.first_line_indent = Inches(0.25), Inches(-0.25)
            if not looks.chosen(content):
                continue
            line.alignment = {"start": WD_ALIGN_PARAGRAPH.LEFT, "center": WD_ALIGN_PARAGRAPH.CENTER,
                              "end": WD_ALIGN_PARAGRAPH.RIGHT, "justify": WD_ALIGN_PARAGRAPH.JUSTIFY}[look["align"]]
            for run in line.runs:
                run.font.size, run.italic = Pt(look["size"] * 0.75), look["italic"]
                run.bold = look["bold"] or block["type"] == "heading"
                run.font.color.rgb = RGBColor.from_string(looks.color(look).lstrip("#").upper())
                if look["family"] in looks.FAMILIES:
                    run.font.name = looks.FAMILIES[look["family"]]

    if not builders.holds_contents(report):
        doc.add_heading("Contents", 1)
        list_parts()
    doc.add_page_break()
    for page in report["pages"]:
        if not on_show(page):
            continue
        if not builders.names_itself(page):
            doc.add_heading(page["title"], 1)
        for widget in on_show(page):
            if widget.get("section"):
                doc.add_heading(widget["title"], 1)
                if widget["section"]["id"] == "contents":
                    list_parts()
                put_text(widget["content"])
                if line := builders.foot(widget):
                    doc.add_paragraph(line).runs[0].font.size = Pt(9)
                continue
            if title := builders.heading(widget):
                doc.add_heading(title, 2)
            for part in builders.parts(widget):
                content = part["content"]
                if part["type"] == "narrative":
                    put_text(content)
                elif part["type"] == "kpi":
                    for item in content["items"]:
                        doc.add_paragraph().add_run(shown(item["value"])).font.size = Pt(22)
                        doc.add_paragraph(f"{item['label']}, {item['unit']}")
                elif part["type"] == "image":
                    if data := image_bytes(content.get("image_id")):
                        doc.add_picture(BytesIO(data), width=Inches(5.5))
                        doc.paragraphs[-1].alignment = WD_ALIGN_PARAGRAPH.CENTER
                else:
                    head, rows = rows_of(part)
                    table = doc.add_table(rows=1, cols=len(head))
                    table.style = "Light Grid Accent 1"
                    for at, label in enumerate(head):
                        table.rows[0].cells[at].text = label
                    for row in rows:
                        for at, value in enumerate(table.add_row().cells):
                            value.text = row[at]
            if widget["insight"]:
                doc.add_paragraph(text_of(widget["insight"]["children"])).italic = True
            if line := builders.foot(widget):
                doc.add_paragraph(line).runs[0].font.size = Pt(9)
    out = BytesIO()
    doc.save(out)
    return out.getvalue()


# ---------------------------------------------------------------- PowerPoint

def render_pptx(version: db.Version) -> bytes:
    from pptx import Presentation
    from pptx.chart.data import CategoryChartData
    from pptx.dml.color import RGBColor
    from pptx.enum.chart import XL_CHART_TYPE
    from pptx.enum.shapes import MSO_SHAPE
    from pptx.util import Emu, Inches, Pt

    report = version.snapshot["report"]
    deck = Presentation()
    # One slide for each page of the report, in the shape of a page.
    deck.slide_width, deck.slide_height = Inches(10), Inches(7.5)
    W, H = deck.slide_width, deck.slide_height
    blank = deck.slide_layouts[6]
    blue = RGBColor.from_string(COVER.lstrip("#"))
    # A section is a slide of its own. The table of contents is the second slide in any report.
    pages = [each for page in report["pages"] if on_show(page) for each in
             ([{**page, "title": widget["title"], "widgets": [widget]} for widget in on_show(page) if widget["section"]["id"] != "contents"]
              if builders.names_itself(page) else [page])]
    total = len(pages) + 2

    def textbox(slide, x, y, w, h, text, size=12, bold=False, color=None):
        box = slide.shapes.add_textbox(x, y, w, h)
        frame = box.text_frame
        frame.word_wrap = True
        run = frame.paragraphs[0].add_run()
        run.text, run.font.size, run.font.bold = text, Pt(size), bold
        if color:
            run.font.color.rgb = color
        return box

    def frame(slide, number, title):
        top = slide.shapes.add_shape(MSO_SHAPE.RECTANGLE, 0, 0, W, Inches(0.55))
        top.fill.solid()
        top.fill.fore_color.rgb = blue
        top.line.fill.background()
        textbox(slide, Inches(0.3), Inches(0.08), Inches(5), Inches(0.4), catalog.BRAND.name, 12, True, RGBColor(255, 255, 255))
        textbox(slide, W - Inches(5.3), Inches(0.08), Inches(5), Inches(0.4), report["title"][:70], 10, False, RGBColor(255, 255, 255))
        textbox(slide, Inches(0.3), H - Inches(0.45), Inches(6), Inches(0.3), "Source: Data360, World Bank", 9)
        textbox(slide, W - Inches(2.3), H - Inches(0.45), Inches(2), Inches(0.3), f"Page {number} of {total}", 9)
        textbox(slide, Inches(0.3), Inches(0.7), W - Inches(0.6), Inches(0.5), title, 20, True)

    cover = deck.slides.add_slide(blank)
    band = cover.shapes.add_shape(MSO_SHAPE.RECTANGLE, 0, 0, W, int(H * 0.58))
    band.fill.solid()
    band.fill.fore_color.rgb = blue
    band.line.fill.background()
    textbox(cover, Inches(0.6), Inches(0.6), Inches(8), Inches(0.5), catalog.BRAND.name, 14, False, RGBColor(255, 255, 255))
    textbox(cover, Inches(0.6), Inches(1.8), Inches(8.8), Inches(1.6), report["title"], 34, True, RGBColor(255, 255, 255))
    for at, (label, value) in enumerate(facts(report, version)):
        textbox(cover, Inches(0.6 + (at % 2) * 4.5), Inches(5.2 + (at // 2) * 0.7), Inches(4.2), Inches(0.6), f"{label}: {value}", 13)
    contents = deck.slides.add_slide(blank)
    frame(contents, 2, "Contents")
    for at, page in enumerate(pages):
        textbox(contents, Inches(0.6), Inches(1.5 + at * 0.45), Inches(8), Inches(0.4), f"{at + 1}. {page['title']}", 14)
    for number, page in enumerate(pages, 3):
        slide = deck.slides.add_slide(blank)
        frame(slide, number, page["title"])
        if builders.names_itself(page):
            textbox(slide, Inches(0.6), Inches(1.4), W - Inches(1.2), H - Inches(2.2), "\n\n".join(lines_of(page["widgets"][0]["content"])), 14)
            continue
        widgets, columns = on_show(page), max(1, min(page["columns"], 3))
        cell_w, cell_h = (W - Inches(0.6)) // columns, Inches(2.6)
        notes = []
        for at, widget in enumerate(widgets):
            x, y = Inches(0.3) + (at % columns) * cell_w, Inches(1.3) + (at // columns) * (cell_h + Inches(0.1))
            w = cell_w - Inches(0.1) if widget["width"] != "full" or columns == 1 else cell_w * columns - Inches(0.1)
            # A widget has its title over it. One element has none, and its line goes under it.
            title, line = builders.heading(widget), builders.foot(widget)
            top = Inches(0.35) if title else 0
            if title:
                textbox(slide, x, y, w, Inches(0.3), title, 11, True)
            elif line:
                textbox(slide, x, y + cell_h - Inches(0.35), w, Inches(0.3), line, 9)
            rows = builders.rows(widget)
            # The elements of a combined widget share its box: in rows, and side by side within a row.
            tall = (cell_h - Inches(0.4)) // len(rows)
            placed = [(part, (x + column * (w // len(row)), y + top + place * tall, w // len(row), tall))
                      for place, row in enumerate(rows) for column, part in enumerate(row)]
            for part, area in placed:
                content = part["content"]
                if part["type"] == "chart":
                    data = CategoryChartData()
                    periods = sorted({p["x"] for line in content["series"] for p in line["points"]})
                    data.categories = periods
                    for line in content["series"]:
                        values = {p["x"]: p["y"] for p in line["points"]}
                        data.add_series(line["name"], [values.get(period) for period in periods])
                    kind = {"bar": XL_CHART_TYPE.COLUMN_CLUSTERED, "area": XL_CHART_TYPE.AREA, "pie": XL_CHART_TYPE.PIE,
                            "scatter": XL_CHART_TYPE.LINE_MARKERS}.get(content["chart_type"], XL_CHART_TYPE.LINE_MARKERS)
                    shape = slide.shapes.add_chart(kind, *area, data)
                    shape.chart.has_legend = len(content["series"]) > 1
                    shape._element.nvGraphicFramePr.cNvPr.set("descr", content["description"])
                elif part["type"] in ("table", "map"):
                    head, rows = rows_of(part)
                    # As many rows as the box holds, at most eight.
                    rows = rows[:min(8, max(1, int(Emu(tall).inches / 0.28) - 1))]
                    table = slide.shapes.add_table(len(rows) + 1, len(head), *area).table
                    for c, label in enumerate(head):
                        table.cell(0, c).text = label
                    for r, row in enumerate(rows, 1):
                        for c, value in enumerate(row):
                            table.cell(r, c).text = value
                    for cell in (table.cell(r, c) for r in range(len(rows) + 1) for c in range(len(head))):
                        for p in cell.text_frame.paragraphs:
                            for run in p.runs:
                                run.font.size = Pt(9)
                elif part["type"] == "kpi":
                    text = "\n".join(f"{shown(i['value'])}  {i['label']}" for i in content["items"][:4])
                    textbox(slide, *area, text, 14)
                elif part["type"] == "image":
                    if data := image_bytes(content.get("image_id")):
                        slide.shapes.add_picture(BytesIO(data), *area[:2], width=area[2])
                else:
                    # The words fit the box: what runs past it is left out.
                    listed = any(mark for _, mark in looks.marked(content["blocks"]))
                    text = ("\n" if listed else " ").join(lines_of(content))
                    limit = max(120, int(Emu(area[2]).inches * Emu(area[3]).inches * 38))
                    box = textbox(slide, *area, text if len(text) <= limit else text[:limit].rsplit(" ", 1)[0], 11)
                    if looks.chosen(content):
                        look, run = looks.of(content), box.text_frame.paragraphs[0].runs[0]
                        # The box stays as it is, so a larger text is only a little larger here.
                        run.font.size = Pt(max(8, min(18, round(11 * look["size"] / looks.PLAIN["size"]))))
                        run.font.bold, run.font.italic = look["bold"], look["italic"]
                        run.font.color.rgb = RGBColor.from_string(looks.color(look).lstrip("#").upper())
                        if look["family"] in looks.FAMILIES:
                            run.font.name = looks.FAMILIES[look["family"]]
            notes.append(widget["title"] + (": " + text_of(widget["insight"]["children"]) if widget["insight"] else ""))
        slide.notes_slide.notes_text_frame.text = "\n".join(notes)
    out = BytesIO()
    deck.save(out)
    return out.getvalue()


RENDERERS = {"html": render_html, "docx": render_docx, "pptx": render_pptx}
