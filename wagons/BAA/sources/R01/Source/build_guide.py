#!/usr/bin/env python3
"""Build the BAA engineering guide from the packaged views and release records."""
import argparse
import hashlib
import json
from collections import Counter
from pathlib import Path
from xml.sax.saxutils import escape

from PIL import Image
from reportlab.lib.colors import HexColor, white
from reportlab.lib.enums import TA_LEFT
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle
from reportlab.lib.units import mm
from reportlab.lib.utils import ImageReader
from reportlab.pdfgen.canvas import Canvas
from reportlab.platypus import Paragraph

PAGE_W, PAGE_H = A4
LEFT = 19 * mm
RIGHT = PAGE_W - LEFT
WIDTH = RIGHT - LEFT
BLUE = HexColor("#154D70")
RED = HexColor("#AC352F")
INK = HexColor("#20242A")
GREY = HexColor("#50606B")
PALE = HexColor("#EAF0F3")
RULE = HexColor("#CDD7DB")
MUTED_RED = HexColor("#F6EAE8")
FONT = "Helvetica"
BOLD = "Helvetica-Bold"
STATUSES = ("PASS", "FAIL", "NOT RUN", "NOT APPLICABLE")
CAPTION = ParagraphStyle("Caption", fontName=FONT, fontSize=8.3, leading=11, textColor=GREY)
BODY = ParagraphStyle("Body", fontName=FONT, fontSize=10.3, leading=13.4, textColor=INK, alignment=TA_LEFT)
CELL = ParagraphStyle("Cell", fontName=FONT, fontSize=9.15, leading=11.7, textColor=INK)
TH = ParagraphStyle("Table header", fontName=BOLD, fontSize=9.15, leading=11.7, textColor=white)

class Guide:
    def __init__(self, path, root, facts):
        self.output_path = path
        self.out = Canvas(str(path), pagesize=A4, invariant=1, pageCompression=1)
        self.out.setTitle("BR BAA R01 | Engineering and assembly")
        self.out.setAuthor("BR 3D Models")
        self.root = root
        self.facts = facts
        self.number = 0
        self.y = PAGE_H
        self.views = {}

    def plain(self, text, x, y, colour=INK, font=FONT, size=10):
        self.out.setFillColor(colour)
        self.out.setFont(font, size)
        self.out.drawString(x, y, text)

    def rule(self, y, color=RULE, width=0.5):
        self.out.setStrokeColor(color)
        self.out.setLineWidth(width)
        self.out.line(LEFT, y, RIGHT, y)

    def paragraph(self, text, style=BODY, width=WIDTH, x=LEFT, gap=7):
        p = Paragraph(escape(str(text)), style)
        _, height = p.wrap(width, 1000)
        p.drawOn(self.out, x, self.y - height)
        self.y -= height + gap

    def new_page(self, title, key):
        if self.number:
            if self.y < 21 * mm:
                raise ValueError(f"Page {self.number} crosses the content margin: {self.y / mm:.1f} mm")
            self.out.showPage()
        self.number += 1
        self.out.bookmarkPage(key)
        self.out.addOutlineEntry(title, key, level=0)
        self.plain("BR 3D MODELS  /  FREIGHT ENGINEERING", LEFT, PAGE_H - 15 * mm, BLUE, BOLD, 8)
        self.out.setFont(BOLD, 8)
        self.out.setFillColor(BLUE)
        self.out.drawRightString(RIGHT, PAGE_H - 15 * mm, "BR BAA R01")
        self.rule(PAGE_H - 18 * mm, BLUE, 1)
        self.rule(17 * mm, BLUE)
        self.plain("BR BAA R01    |    1:76.2 OO    |    Engineering and assembly", LEFT, 12 * mm, GREY, FONT, 8)
        self.out.setFont(BOLD, 8)
        self.out.drawRightString(RIGHT, 12 * mm, f"{self.number:02d}")
        self.y = PAGE_H - 27 * mm
        if self.number > 1:
            self.out.setFillColor(BLUE)
            self.out.rect(LEFT, self.y - 26, WIDTH, 31, fill=1, stroke=0)
            self.plain(title, LEFT + 10, self.y - 15, white, BOLD, 16)
            self.y -= 39

    def headings(self, title):
        self.plain(title, LEFT, self.y - 13, BLUE, BOLD, 12.5)
        self.y -= 20

    def table(self, labels, rows, widths, red_rows=()):
        red_rows = set(red_rows)
        for row_number, content in enumerate([labels] + list(rows)):
            style = TH if row_number == 0 else CELL
            cells = [Paragraph(escape(str(value)), style) for value in content]
            heights = [cell.wrap(w - 14, 1000)[1] for cell, w in zip(cells, widths)]
            height = max(heights) + 10
            background = BLUE if row_number == 0 else MUTED_RED if row_number - 1 in red_rows else PALE if row_number % 2 else white
            self.out.setFillColor(background)
            self.out.rect(LEFT, self.y - height, WIDTH, height, fill=1, stroke=0)
            x = LEFT
            for cell, w, h in zip(cells, widths, heights):
                cell.drawOn(self.out, x + 7, self.y - h - 5)
                x += w
            self.y -= height
        self.rule(self.y)
        self.y -= 11

    def step(self, number, title, text):
        self.plain(f"{number:02d}", LEFT + 2, self.y - 11, RED, BOLD, 11)
        self.plain(title, LEFT + 25, self.y - 11, INK, BOLD, 10.7)
        self.y -= 17
        self.paragraph(text, width=WIDTH - 25, x=LEFT + 25, gap=9)

    def figure(self, key, default_name, caption, height, pad=2 * mm):
        relpath = self.facts.get("views", {}).get(key, "views/" + default_name)
        path = self.root / relpath
        if not path.is_file():
            raise FileNotFoundError(f"Required view '{key}' missing at {path}")
        with Image.open(path) as img:
            w, h = img.size
            scaled = min((WIDTH - 2 * pad) / w, (height - 2 * pad) / h)
            img_w = w * scaled
            img_h = h * scaled
            self.out.setFillColor(PALE)
            self.out.rect(LEFT, self.y - height, WIDTH, height, fill=1, stroke=0)
            self.out.drawImage(ImageReader(img), LEFT + (WIDTH - img_w) / 2,
                               self.y - (height + img_h) / 2, img_w, img_h, mask="auto")
        self.views[key] = {"file": relpath, "sha256": hashlib.sha256(path.read_bytes()).hexdigest()}
        self.y -= height + 5
        self.paragraph(caption, CAPTION, gap=10)

    def link(self, label, url):
        text = Paragraph(f'<link href="{escape(url)}" color="#154D70">{escape(label)}</link>', BODY)
        _, used = text.wrap(WIDTH, 1000)
        text.drawOn(self.out, LEFT, self.y - used)
        self.y -= used + 4

    def close(self, want_qa):
        if self.y < 21 * mm:
            raise ValueError("Final page crosses the content margin")
        self.out.save()
        if want_qa:
            native = self.root / "native/BR_BAA_R01.FCStd"
            packaged_reports = [self.root / path for path in self.facts.get("verification_files", {}).values()]
            want_qa.write_text(json.dumps({"page_count": self.number, "embedded_views": self.views,
                                          "pdf_sha256": hashlib.sha256(self.output_path.read_bytes()).hexdigest(),
                                          "native_sha256": hashlib.sha256(native.read_bytes()).hexdigest() if native.is_file() else None,
                                          "records_sha256": {str(path.relative_to(self.root)): hashlib.sha256(path.read_bytes()).hexdigest()
                                                             for path in packaged_reports if path.is_file()},
                                          "font_faces": [FONT, BOLD], "blue": "#154D70",
                                          "red": "#AC352F"}, indent=2) + "\n", encoding="utf-8")


def verification_rows(root, facts):
    key_categories = facts.get("verification_files", {"Native CAD and exports": "records/native_verification.json",
                                                       "Running geometry": "records/running_verification.json"})
    rows = []
    for key, rel in key_categories.items():
        path = root / rel
        if not path.is_file():
            rows.append((key, "NOT RUN", f"Required results are unavailable in {rel}."))
            continue
        data = json.loads(path.read_text(encoding="utf-8"))
        statuses = Counter()
        if "scenarios" in data:
            statuses.update(row["buffer_screen"] for row in data["scenarios"] if row.get("buffer_screen") in STATUSES)
            summary = ", ".join(f"{statuses[status]} {status}" for status in STATUSES if statuses[status])
            rows.append((key, summary, "Buffer screens across modelled combinations. " + rel))
            continue
        def collect(item):
            if isinstance(item, dict):
                if "status" in item and item["status"] in STATUSES:
                    statuses[item["status"]] += 1
                for value in item.values():
                    collect(value)
            if isinstance(item, list):
                for value in item:
                    collect(value)
        if isinstance(data, dict):
            for data_key, value in data.items():
                if data_key != "status":
                    collect(value)
        else:
            collect(data)
        if not statuses and isinstance(data, dict) and data.get("status") in STATUSES:
            statuses[data["status"]] = 1
        summary = ", ".join(f"{statuses[status]} {status}" for status in STATUSES if statuses[status])
        rows.append((key, summary or "See record", rel))
    rows.append(("Resin slicing, physical fit and running", "NOT RUN", "Requires the selected resin profile and a built wagon."))
    return rows


def build(root, facts, output, qa_path):
    guide = Guide(output, root, facts)
    guide.new_page("Engineering and assembly", "cover")
    guide.out.setFillColor(BLUE)
    guide.out.rect(LEFT, guide.y - 100, WIDTH, 103, fill=1, stroke=0)
    guide.out.setFillColor(RED)
    guide.out.rect(LEFT, guide.y - 100, 6, 103, fill=1, stroke=0)
    guide.plain("BR BAA bogie steel carrier", LEFT + 19, guide.y - 28, white, BOLD, 27)
    guide.plain("Engineering and assembly", LEFT + 20, guide.y - 53, white, FONT, 16)
    cover_subtitle = f'{facts["number"]}   /   {facts["condition_short"]}   /   OO 1:76.2'
    guide.plain(cover_subtitle, LEFT + 20, guide.y - 79, white, FONT, 10.7)
    guide.y -= 113
    guide.figure("assembled", "assembled.png",
                 facts.get("hero_caption", "Assembled CAD render. Refer to prototype records for inferred detail."),
                 99 * mm)
    guide.headings("Release scope")
    guide.paragraph(facts["scope"])
    guide.table(("Datum", "Baseline", "Use"),
                facts["baseline"],
                (WIDTH * .38, WIDTH * .23, WIDTH * .39))
    guide.paragraph("R01 | 27 November 2026", CAPTION)

    guide.new_page("Prototype and native master", "prototype")
    guide.headings("Dated subject")
    for paragraph in facts["prototype"]:
        guide.paragraph(paragraph)
    guide.figure("side", "side_left.png",
                 "Side elevation of the native model. Photo interpretation and dimensional evidence accompany the release.",
                 71 * mm)
    guide.headings("FreeCAD controls")
    guide.paragraph("Use the native master for edits. Work in a copy. Open the model's parameters, change one driving value, and recompute. Inspect the affected assembly links before exporting the changed component. Use the linked views to inspect the assembly and the exploded layouts from the same part definitions.")
    guide.paragraph("X runs along the wagon, Y across the wagon and Z above rail. End A is negative X. End B is positive X. Left and right use the signed Y convention defined in the component records.")
    guide.headings("Evidence for the reconstruction")
    for source in facts["prototype_sources"]:
        guide.link(source["label"], source["url"])

    guide.new_page("Manufacturing and coupon sequence", "manufacturing")
    guide.table(("Process", "Use", "Starting settings"),
                [("Form Studio 1", "Visible frame, end structures and small detail", "50 µm Alpha Model Resin trial on supported standard tank"),
                 ("Bambu Lab X1C", "Concealed mechanical parts and fittings", "Unfilled PETG, 0.2 mm nozzle and 0.08 mm layers"),
                 ("Etched metal / wire", "Deck apertures, wire handholds and shafts", "Measure purchased material before making fit adjustments"),
                 ("Bought hardware", "Steel wheelsets, brass cups and fixings", "Use the bill of materials and measure the actual batch")],
                (WIDTH * .25, WIDTH * .34, WIDTH * .41))
    guide.paragraph("3MF plates carry geometry and placement. Nominal envelopes are 200 × 125 × 235 mm for the Form Studio 1 and 256 mm cubed for the X1C. Confirm the selected material and orientation in the slicer. Keep support contact away from visible faces, bearing bores and pivot thrust faces.")
    guides = facts.get("coupon_steps", [
        ["Locate joints", "Try the tab and socket samples before bonding. Record the real gap and keep mating faces clear of primer."],
        ["Fit the deck", "Trial the mesh slot with measured stock, then repeat after finishing. Select a slot with insertion clearance and room for removal."],
        ["Fit the bearings and pivot", "Use actual brass cups, axles and fixings. Measure the cup bore fit, free axle rotation, end float and pivot play."],
        ["Test the coupling pocket", "Fit the actual head. Check the latch, swing, height and recovery. Compare available reach variants before painting."],
    ])
    for index, (title, paragraph) in enumerate(guides, start=1):
        guide.step(index, title, paragraph)
    guide.headings("Machine references")
    guide.link("Formlabs | Form Studio 1 specifications and resin system", "https://formlabs.com/uk/products/form-studio-1-complete-founders-edition/")
    guide.link("Formlabs | Form Studio 1 resin tank types", "https://formlabs.com/support/resin-tank-types-form-studio-1/")
    guide.link("Bambu Lab | X1 Carbon technical specifications", "https://public-cdn.bambulab.com/store/bambulab-X1-carbon-tech-specs.pdf")

    guide.new_page("Frame and deck assembly", "frame")
    guide.figure("exploded", "exploded.png",
                 "Vehicle exploded view. Align the named components against the linked assembled view before bonding.",
                 93 * mm)
    frame_steps = facts.get("frame_steps", [
        ["Prepare the structural frame", "Check the frame against a flat datum. Remove support residues from bogie seats, locating faces and the deck rebate."],
        ["Dry-fit the solebar and end details", "Identify each handed part from its label. Seat visible parts on their location features. Keep fixings and coupling travel exposed until the mechanical tests pass."],
        ["Seat the deck and install mesh", "Dry-fit deck sections first. Cut the etched mesh to the installed opening using the measured stock and trialled clearance. Bond sparingly outside the apertures."],
        ["Finish removable fittings separately", "Paint buffers, wire, load fittings and bogie cosmetics before final assembly where access improves. Protect tapped fixings, cup bores and bearing areas from paint."],
    ])
    for index, (title, paragraph) in enumerate(frame_steps, start=1):
        guide.step(index, title, paragraph)

    if facts.get("load_steps"):
        guide.new_page("Photographed coil configuration", "load")
        guide.figure("loaded", "loaded.png",
                     "Loaded native view interpreted from the visible coil envelopes at Llanwern.",
                     105 * mm)
        for index, (title, paragraph) in enumerate(facts["load_steps"], start=1):
            guide.step(index, title, paragraph)
        guide.paragraph("Trial the empty wagon first, then assess support and running with the fitted load. Keep the separate load removable for deck inspection.")

    guide.new_page("Bogie, coupling and servicing", "mechanical")
    guide.figure("bogie", "bogie_exploded.png",
                 "Bogie exploded view. The wheelsets and cups shown in CAD represent bought parts.",
                 88 * mm)
    bogie_steps = facts.get("bogie_steps", [
        ["Prepare the bearings", "Seat brass cups before fitting the carrier. Measure cup depth and check the actual axle length. Use the bearing adjustment to give free rotation with slight end float."],
        ["Assemble one bogie", "Fit both axles and close the bearing carriers with their mechanical fasteners. Leave brakes clear of the wheel envelope and check rotation before adding fragile fittings."],
        ["Mount and articulate", "Set the forward orientation at both ends with each brake handwheel facing its nearest headstock. Fit the pivot stack and turn the bogie through its checked range."],
        ["Verify coupling and access", "Fit the chosen coupling heads. Confirm their return, height and side swing. Withdraw the bogie from below. Remove its bearing carrier to replace cups or wheelsets."],
    ])
    for index, (title, paragraph) in enumerate(bogie_steps, start=1):
        guide.step(index, title, paragraph)
    guide.table(("Service interface", "Nominal fit", "Check on the built wagon"),
                [("Bogie seat", "3.00 / 3.20 mm", "Shoulder versus bore, 0.20 mm diametral clearance"),
                 ("Brass cup", "2.00 / 2.16 mm", "Barrel versus seat, 0.16 mm diametral clearance"),
                 ("Coupler pocket", "8.50 mm", "Nominal pocket roof above rail, verify with installed head")],
                (WIDTH * .27, WIDTH * .23, WIDTH * .50))

    guide.new_page("Verification and running trials", "verification")
    guide.figure("underframe", "underframe.png",
                 "Underframe inspection view for wheel, brake, coupling and pivot access.",
                 73 * mm)
    rows = verification_rows(root, facts)
    guide.table(("Check", "Status", "Evidence"),
                rows, (WIDTH * .31, WIDTH * .24, WIDTH * .45),
                red_rows=[i for i, row in enumerate(rows) if "FAIL" in row[1] or row[1] == "NOT RUN"])
    guide.headings("First physical trial")
    guide.paragraph("Start with low-speed pulls and pushes on straight track. Check each wheelset, full bogie swing and coupler return before coupling to the BBA and a representative short wagon. Test Hornby R609 third radius, 600, 900 and 1,200 mm curves and reverse curves. Record the actual head and direction.")
    running_path = root / "records" / "running_geometry.json"
    if running_path.is_file():
        running = json.loads(running_path.read_text(encoding="utf-8"))
        cases = running.get("isolated_analytic_geometry", [])
        row = next((item for item in cases if item.get("radius_mm") == 505), None)
        if row:
            guide.paragraph(f'On the 505 mm arc the isolated BAA needs {row["bogie_yaw_deg"]:.2f}° bogie yaw. The body midpoint moves {row["body_midpoint_inside_throw_mm"]:.2f} mm inside the track centreline. The buffer plane moves {row["buffer_plane_centre_outside_throw_mm"]:.2f} mm outside it.')
    if facts.get("running_note"):
        guide.paragraph(facts["running_note"])
    guide.paragraph("Geometric checks assume nominal track, set centre lines and rigid CAD envelopes. Follow the reported buffer and articulation limits when choosing test curves. Observe body roll, slack, axle side play and buffer locking. Record the exact tested geometry and any changed parts.")
    guide.link("Hornby | R609 Double Curve, third-radius 505 mm track", "https://uk.hornby.com/products/double-curve-3rd-radius-r609")
    guide.close(qa_path)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("root", type=Path)
    parser.add_argument("facts", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("--qa", type=Path)
    args = parser.parse_args()
    facts = json.loads(args.facts.read_text(encoding="utf-8"))
    build(args.root, facts, args.output, args.qa)

if __name__ == "__main__":
    main()
