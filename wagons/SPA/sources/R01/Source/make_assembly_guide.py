"""Lay out the SPA assembly instructions with their actual CAD illustrations."""

from argparse import ArgumentParser
from io import BytesIO
import json
from pathlib import Path
from xml.sax.saxutils import escape

from PIL import Image as PILImage
from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle
from reportlab.lib.units import mm
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.platypus import (
    Image, KeepTogether, PageBreak, Paragraph, SimpleDocTemplate, Spacer,
    Table, TableStyle,
)


BLUE = colors.HexColor("#145176")
DARK = colors.HexColor("#202B32")
GREY = colors.HexColor("#4E606A")
GREY_LINE = colors.HexColor("#C8D2D8")
LIGHT = colors.HexColor("#EEF2F4")
RED = colors.HexColor("#B23828")
WIDTH = A4[0] - 38 * mm
PAGE_MARGIN = 19 * mm

def register_fonts():
    afm = Path("/usr/share/fonts/type1/urw-base35")
    pfb = Path("/usr/share/fonts/X11/Type1")
    variants = {suffix: f"SPA-{suffix}" for suffix in ("Regular", "Bold", "Italic", "BoldItalic")}
    if (afm / "NimbusSans-Regular.afm").is_file() and (pfb / "NimbusSans-Regular.pfb").is_file():
        for suffix, font_name in variants.items():
            asset = f"NimbusSans-{suffix}"
            face = pdfmetrics.EmbeddedType1Face(str(afm / f"{asset}.afm"),
                                                str(pfb / f"{asset}.pfb"))
            pdfmetrics.registerTypeFace(face)
            pdfmetrics.registerFont(pdfmetrics.Font(font_name, face.name, "WinAnsiEncoding"))
    else:
        paths = [Path("/usr/share/fonts/truetype/liberation2"), Path("/usr/share/fonts/truetype/liberation")]
        directory = next(path for path in paths if (path / "LiberationSans-Regular.ttf").is_file())
        for suffix, font_name in variants.items():
            pdfmetrics.registerFont(TTFont(font_name, str(directory / f"LiberationSans-{suffix}.ttf")))
    pdfmetrics.registerFontFamily(variants["Regular"], normal=variants["Regular"],
                                 bold=variants["Bold"], italic=variants["Italic"],
                                 boldItalic=variants["BoldItalic"])


register_fonts()
STYLES = {
    "title": ParagraphStyle("title", fontName="SPA-Bold", fontSize=32,
                            leading=35, textColor=BLUE, spaceAfter=7),
    "subtitle": ParagraphStyle("subtitle", fontName="SPA-Regular", fontSize=14,
                               leading=18, textColor=GREY, spaceAfter=16),
    "heading": ParagraphStyle("heading", fontName="SPA-Bold", fontSize=20,
                              leading=23, textColor=BLUE, spaceAfter=10),
    "subheading": ParagraphStyle("subheading", fontName="SPA-Bold",
                                 fontSize=12.8, leading=16, textColor=BLUE,
                                 keepWithNext=True, spaceBefore=7, spaceAfter=5),
    "body": ParagraphStyle("body", fontName="SPA-Regular", fontSize=10.4, leading=13.6,
                           textColor=DARK, spaceAfter=8, splitLongWords=False),
    "label": ParagraphStyle("label", fontName="SPA-Bold", fontSize=8.5,
                            leading=10, textColor=GREY),
    "table": ParagraphStyle("table", fontName="SPA-Regular", fontSize=9.2,
                            leading=11.5, textColor=DARK),
    "tablehead": ParagraphStyle("tablehead", fontName="SPA-Bold", fontSize=9.2,
                                leading=11.5, textColor=colors.white),
    "caption": ParagraphStyle("caption", fontName="SPA-Regular", fontSize=8.6,
                              leading=10.8, textColor=GREY, spaceBefore=5,
                              spaceAfter=5),
    "toc": ParagraphStyle("toc", fontName="SPA-Regular", fontSize=10.4,
                           leading=15.5, textColor=BLUE),
}


def paragraph(text, style="body"):
    return Paragraph(text, STYLES[style])


def table(block):
    head = [paragraph(escape(value), "tablehead") for value in block["header"]]
    rows = [[paragraph(value, "table") for value in row] for row in block["rows"]]
    widths = [WIDTH * ratio for ratio in block["fractions"]]
    result = Table([head, *rows], colWidths=widths, repeatRows=1, hAlign="LEFT")
    result.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, 0), BLUE),
        ("ROWBACKGROUNDS", (0, 1), (-1, -1), [LIGHT, colors.white]),
        ("VALIGN", (0, 0), (-1, -1), "TOP"),
        ("LEFTPADDING", (0, 0), (-1, -1), 8),
        ("RIGHTPADDING", (0, 0), (-1, -1), 8),
        ("TOPPADDING", (0, 0), (-1, -1), 6.5),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 6.5),
        ("LINEBELOW", (0, -1), (-1, -1), 0.5, GREY_LINE),
    ]))
    return result


def figure(block, previews):
    file = previews / block["file"]
    with PILImage.open(file) as source:
        width, height = source.size
        # Preserve the aspect ratio and avoid packing the source PNG into the
        # PDF twice. Native full-resolution PNGs remain available separately.
        image_data = BytesIO()
        source.convert("RGB").save(image_data, format="JPEG", quality=93, subsampling=0)
    image_data.seek(0)
    max_height = block.get("max_height_mm", 110) * mm
    draw_width = min(WIDTH, max_height * width / height)
    image = Image(image_data, width=draw_width, height=draw_width * height / width)
    image.hAlign = "CENTER"
    return KeepTogether([image, paragraph(block["caption"], "caption")])


def note(block):
    message = paragraph(f'<b>{escape(block["label"])}</b> &nbsp;{block["text"]}', "table")
    panel = Table([[message]], colWidths=[WIDTH], hAlign="LEFT")
    panel.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, -1), LIGHT),
        ("LINEBEFORE", (0, 0), (0, 0), 2, RED if block.get("open") else BLUE),
        ("LEFTPADDING", (0, 0), (0, 0), 11),
        ("RIGHTPADDING", (0, 0), (0, 0), 11),
        ("TOPPADDING", (0, 0), (0, 0), 9),
        ("BOTTOMPADDING", (0, 0), (0, 0), 9),
    ]))
    return panel


def section_items(page, previews):
    for block in page["blocks"]:
        kind = block["kind"]
        if kind == "heading":
            yield paragraph(escape(block["text"]), "subheading")
        elif kind == "text":
            yield from (paragraph(value) for value in block["paragraphs"])
        elif kind == "figure":
            yield figure(block, previews)
        elif kind == "table":
            yield table(block)
            yield Spacer(1, 8)
        elif kind == "note":
            yield note(block)
            yield Spacer(1, 8)
        else:
            raise ValueError(f"Unknown layout block {kind}")


def page_chrome(canvas, document):
    width, height = A4
    canvas.saveState()
    canvas.setStrokeColor(BLUE)
    canvas.setLineWidth(1.4)
    canvas.line(PAGE_MARGIN, height - 16 * mm, width - PAGE_MARGIN, height - 16 * mm)
    canvas.setStrokeColor(GREY_LINE)
    canvas.setLineWidth(0.5)
    canvas.line(PAGE_MARGIN, 16 * mm, width - PAGE_MARGIN, 16 * mm)
    canvas.setFillColor(GREY)
    canvas.setFont("SPA-Regular", 8)
    canvas.drawString(PAGE_MARGIN, 11.8 * mm, "BR 3D Models   /   SPA R01   /   Assembly guide")
    canvas.drawRightString(width - PAGE_MARGIN, 11.8 * mm, str(document.page))
    canvas.restoreState()


def make_pdf(content, previews, pdf):
    doc = SimpleDocTemplate(str(pdf), pagesize=A4, leftMargin=PAGE_MARGIN - 6,
                            rightMargin=PAGE_MARGIN - 6, topMargin=21 * mm,
                            bottomMargin=19 * mm, title=content["title"],
                            author="BR 3D Models", allowSplitting=True)
    cover = content["cover"]
    story = [
        paragraph(escape(content["title"]), "title"),
        paragraph(escape(cover["subtitle"]), "subtitle"),
        *section_items(cover, previews),
        paragraph("Assembly guide contents", "subheading"),
    ]
    for index, page in enumerate(content["pages"], 2):
        story.append(paragraph(
            f'<link href="#{escape(page["anchor"])}">{escape(page["title"])}</link>'
            f" &nbsp;&nbsp;{index}", "toc"))
    for page in content["pages"]:
        story.append(PageBreak())
        story.append(paragraph(f'<a name="{escape(page["anchor"])}"/>'
                               f'{escape(page["title"])}', "heading"))
        story.extend(section_items(page, previews))
    doc.build(story, onFirstPage=page_chrome, onLaterPages=page_chrome)
    expected = 1 + len(content["pages"])
    if doc.page != expected:
        raise RuntimeError(f"Content overrun: expected {expected} pages, got {doc.page}")


def main():
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("content", type=Path)
    parser.add_argument("previews", type=Path)
    parser.add_argument("pdf", type=Path)
    args = parser.parse_args()
    args.pdf.parent.mkdir(parents=True, exist_ok=True)
    make_pdf(json.loads(args.content.read_text()), args.previews, args.pdf)


if __name__ == "__main__":
    main()
