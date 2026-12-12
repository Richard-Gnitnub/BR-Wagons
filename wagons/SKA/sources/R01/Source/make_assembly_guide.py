"""Build the SKA assembly guide from reviewed text, CAD PNGs and curve results."""

from argparse import ArgumentParser
from io import BytesIO
import json
from pathlib import Path
from xml.sax.saxutils import escape

from PIL import Image as PillowImage
from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle
from reportlab.lib.units import mm
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfgen import canvas
from reportlab.platypus import Image, Paragraph, Table, TableStyle


BLUE = colors.HexColor("#145176")
DARK = colors.HexColor("#222D34")
MID = colors.HexColor("#445861")
PAPER = colors.HexColor("#EFF3F5")
LINE = colors.HexColor("#C6D0D5")
RED = colors.HexColor("#A12D26")
PAGE_WIDTH, PAGE_HEIGHT = A4
MARGIN = 19 * mm
WIDTH = PAGE_WIDTH - 2 * MARGIN
BOTTOM = 20 * mm


def select_fonts():
    afm_dir = Path("/usr/share/fonts/type1/urw-base35")
    pfb_dir = Path("/usr/share/fonts/X11/Type1")
    assets = [(afm_dir / f"NimbusSans-{weight}.afm", pfb_dir / f"NimbusSans-{weight}.pfb")
              for weight in ("Regular", "Bold")]
    if not all(afm.is_file() and pfb.is_file() for afm, pfb in assets):
        return "Helvetica", "Helvetica-Bold"
    fonts = []
    for afm, pfb in assets:
        face = pdfmetrics.EmbeddedType1Face(str(afm), str(pfb))
        pdfmetrics.registerTypeFace(face)
        pdfmetrics.registerFont(pdfmetrics.Font(face.name, face.name, "WinAnsiEncoding"))
        fonts.append(face.name)
    return tuple(fonts)


REGULAR, BOLD = select_fonts()
pdfmetrics.registerFontFamily(REGULAR, normal=REGULAR, bold=BOLD)


def style(name, font, size, leading, colour):
    return ParagraphStyle(name, fontName=font, fontSize=size, leading=leading,
                          textColor=colour, splitLongWords=False)


STYLES = {
    "title": style("title", BOLD, 32, 35, colors.white),
    "subtitle": style("subtitle", REGULAR, 16, 20, colors.white),
    "section": style("section", BOLD, 24, 27, BLUE),
    "heading": style("heading", BOLD, 13, 16, BLUE),
    "body": style("body", REGULAR, 10.5, 13.6, DARK),
    "caption": style("caption", REGULAR, 8.7, 11.4, MID),
    "table": style("table", REGULAR, 9.2, 11.8, DARK),
    "table_head": style("table_head", BOLD, 9.2, 11.8, colors.white),
    "small": style("small", BOLD, 8.5, 10.8, MID),
}


class Guide:
    def __init__(self, pdf, root):
        self.pdf = pdf
        self.root = root
        self.y = 0

    def page(self, key, title, *, first=False):
        self.pdf.bookmarkPage(key)
        self.pdf.addOutlineEntry(title, key)
        number = self.pdf.getPageNumber()
        top = PAGE_HEIGHT - 19 * mm
        self.pdf.setFont(BOLD, 8.5)
        self.pdf.setFillColor(BLUE)
        self.pdf.drawString(MARGIN, top, "BR 3D MODELS")
        self.pdf.setFont(REGULAR, 8.5)
        self.pdf.setFillColor(MID)
        self.pdf.drawRightString(PAGE_WIDTH - MARGIN, top, "ASSEMBLY GUIDE  /  R01")
        self.pdf.setStrokeColor(BLUE)
        self.pdf.setLineWidth(1.7)
        self.pdf.line(MARGIN, top - 8, PAGE_WIDTH - MARGIN, top - 8)
        self.pdf.setStrokeColor(LINE)
        self.pdf.setLineWidth(0.6)
        self.pdf.line(MARGIN, 16 * mm, PAGE_WIDTH - MARGIN, 16 * mm)
        self.pdf.drawString(MARGIN, 11.5 * mm, "SKA 460659   /   OO 1:76.2")
        self.pdf.drawRightString(PAGE_WIDTH - MARGIN, 11.5 * mm, f"{number} / 4")
        self.y = top - 27
        if not first:
            self.text(title, "section", gap=13)

    def draw(self, flowable, gap=0):
        width, height = flowable.wrap(WIDTH, self.y - BOTTOM)
        self.y -= height
        if self.y < BOTTOM or width > WIDTH + 0.01:
            raise RuntimeError(f"Content overrun on page {self.pdf.getPageNumber()}")
        flowable.drawOn(self.pdf, MARGIN + (WIDTH - width) * 0.5, self.y)
        self.y -= gap

    def text(self, value, kind="body", gap=6):
        self.draw(Paragraph(value, STYLES[kind]), gap)

    def title_band(self, title, subtitle):
        height = 72
        self.pdf.setFillColor(BLUE)
        self.pdf.rect(MARGIN, self.y - height, WIDTH, height, stroke=0, fill=1)
        self.pdf.setFillColor(RED)
        self.pdf.rect(MARGIN, self.y - height, 3, height, stroke=0, fill=1)
        for line, kind, descent in ((title, "title", 9), (subtitle, "subtitle", 43)):
            paragraph = Paragraph(line, STYLES[kind])
            _, line_height = paragraph.wrap(WIDTH - 26, height)
            paragraph.drawOn(self.pdf, MARGIN + 14, self.y - descent - line_height)
        self.y -= height + 12

    def illustration(self, figure):
        with PillowImage.open(self.root / figure["file"]) as source:
            image = source.convert("RGBA")
            if crop := figure.get("crop"):
                width, height = image.size
                image = image.crop(tuple(round(scale * edge) for scale, edge in
                                         zip(crop, (width, height, width, height), strict=True)))
            width, height = image.size
            rgb = PillowImage.new("RGB", image.size, "white")
            rgb.paste(image, mask=image.getchannel("A"))
            buffer = BytesIO()
            rgb.save(buffer, format="JPEG", quality=95, subsampling=0)
            buffer.seek(0)
        draw_width = min(WIDTH, figure["height_mm"] * mm * width / height)
        self.draw(Image(buffer, width=draw_width, height=draw_width * height / width), gap=4)
        self.text(figure["caption"], "caption", gap=11)

    def table(self, headers, rows, fractions, *, gap=10):
        styled_rows = [[Paragraph(value, STYLES[kind]) for value in row]
                       for kind, row in [("table_head", headers)] + [("table", row) for row in rows]]
        widths = [WIDTH * fraction for fraction in fractions]
        table = Table(styled_rows, colWidths=widths)
        commands = [
            ("BACKGROUND", (0, 0), (-1, 0), BLUE),
            ("ROWBACKGROUNDS", (0, 1), (-1, -1), [PAPER, colors.white]),
            ("VALIGN", (0, 0), (-1, -1), "TOP"),
            ("LEFTPADDING", (0, 0), (-1, -1), 8),
            ("RIGHTPADDING", (0, 0), (-1, -1), 8),
            ("TOPPADDING", (0, 0), (-1, -1), 4.6),
            ("BOTTOMPADDING", (0, 0), (-1, -1), 4.6),
            ("LINEBELOW", (0, -1), (-1, -1), 0.55, LINE),
        ]
        table.setStyle(TableStyle(commands))
        self.draw(table, gap)

    def callout(self, label, text, *, open_item=False):
        content = Paragraph(f"<b>{label}</b> {text}", STYLES["table"])
        box = Table([[content]], colWidths=[WIDTH])
        box.setStyle(TableStyle([
            ("BACKGROUND", (0, 0), (-1, -1), PAPER),
            ("LINEBEFORE", (0, 0), (0, 0), 2.4, RED if open_item else BLUE),
            ("LEFTPADDING", (0, 0), (-1, -1), 11),
            ("RIGHTPADDING", (0, 0), (-1, -1), 11),
            ("TOPPADDING", (0, 0), (-1, -1), 8.5),
            ("BOTTOMPADDING", (0, 0), (-1, -1), 8.5),
        ]))
        self.draw(box, gap=9)

    def end_page(self):
        self.pdf.showPage()


def outcome(entry, radius):
    if radius in entry["candidates_mm"]:
        return "Candidate"
    if radius in entry["restricted_mm"]:
        return '<font color="#A12D26"><b>Restrict</b></font>'
    raise ValueError(f"Missing nominal curve classification at {radius} mm")


def running_table(guide, results):
    pair_names = ["SKA–SKA", "SKA–SPA", "SKA–SDA"]
    nominal = [results["summary_limits"][pair]["nominal"] for pair in pair_names]
    rows = []
    for radius in (505, 572, 600, 900, 1200):
        rows.append([f"{radius:,}", *[
            f"{outcome(pair['steady_curve'], radius)} / {outcome(pair['immediate_reversal'], radius)}"
            for pair in nominal
        ]])
    guide.table(["Radius (mm)", *pair_names], rows, [0.20, 0.267, 0.267, 0.266])


def make_guide(root, content, results, target):
    target.parent.mkdir(parents=True, exist_ok=True)
    pdf = canvas.Canvas(str(target), pagesize=A4, pageCompression=True, invariant=True, initialFontName=REGULAR)
    pdf.setTitle("SKA 460659 - Assembly guide")
    pdf.setAuthor("BR 3D Models")
    pdf.setCreator("BR SKA R01 assembly guide source")
    pdf.setSubject("BR SKA R01 OO rod-coil carrier")
    guide = Guide(pdf, root)

    guide.page("prototype", "SKA 460659", first=True)
    guide.title_band("SKA 460659", "‘Coil O’ rod-coil carrier")
    guide.text("BRIERLEY HILL   /   29 MARCH 1989   /   OO 1:76.2", "small", gap=10)
    guide.illustration(content["cover_figure"])
    guide.text("Photographed condition", "heading", gap=5)
    guide.text(content["prototype"])
    guide.callout("Evidence limits.", content["evidence_limits"], open_item=True)
    guide.text("In this guide", "heading", gap=5)
    for section, label, page in (("assembly", "Print and assemble", 2),
                                 ("interfaces", "Check the fit and edit the model", 3),
                                 ("running", "Running limits and trial order", 4)):
        guide.text(f'<link href="#{section}" color="#145176">{label}  /  {page}</link>', gap=3)
    guide.end_page()

    guide.page("assembly", "Print and assemble")
    guide.illustration(content["assembly_figure"])
    guide.text(content["print_files"], gap=8)
    guide.table(["Process", "Parts and preparation"], content["process"], [0.26, 0.74])
    guide.text("Assembly sequence", "heading", gap=5)
    for index, (label, text) in enumerate(content["assembly"], start=1):
        guide.text(f"<b>{index}. {label}</b> {text}", gap=7)
    guide.end_page()

    guide.page("interfaces", "Check the fit and edit the model")
    guide.illustration(content["interface_figure"])
    guide.table(["Coupon", "Bench check"], content["coupons"], [0.27, 0.73])
    guide.text("FreeCAD edits", "heading", gap=5)
    for text in content["edits"]:
        guide.text(text)
    guide.callout("Drawing datums.", content["datums"])
    guide.end_page()

    guide.page("running", "Running limits and trial order")
    guide.text("Digital results at the nominal coupling offsets. Each cell reads steady curve / immediate reversal.")
    running_table(guide, results)
    guide.text(content["running_limits"])
    guide.callout("Physical trials  /  NOT RUN.",
                  "Record wheelsets, coupler heads, load state, direction, radius and transition geometry.",
                  open_item=True)
    guide.text("Trial order", "heading", gap=5)
    for index, text in enumerate(content["trials"], start=1):
        guide.text(f"<b>{index}.</b> {text}", gap=5)
    guide.text("Prototype sources", "heading", gap=5)
    for label, url in content["sources"]:
        guide.text(f'<link href="{escape(url)}" color="#145176">{escape(label)}</link>', "caption", gap=3)
    guide.end_page()

    pdf.save()


def main():
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("root", type=Path, nargs="?", default=Path(__file__).resolve().parents[1])
    parser.add_argument("--content", type=Path)
    parser.add_argument("--running", type=Path)
    parser.add_argument("--output", type=Path)
    args = parser.parse_args()
    root = args.root
    content_path = args.content or root / "source/assembly_guide_content.json"
    running_path = args.running or root / "verification/running_verification.json"
    target = args.output or root / "docs/BR_SKA_R01_Assembly_Guide.pdf"
    make_guide(root, json.loads(content_path.read_text(encoding="utf-8")),
               json.loads(running_path.read_text(encoding="utf-8")), target)


if __name__ == "__main__":
    main()
