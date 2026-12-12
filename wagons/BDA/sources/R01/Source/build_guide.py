#!/usr/bin/env python3
"""Build the A4 BDA R01 engineering guide from the final release views and facts."""
from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path
from xml.sax.saxutils import escape

from PIL import Image
from reportlab.lib.colors import HexColor, white
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle
from reportlab.lib.units import mm
from reportlab.lib.utils import ImageReader
from reportlab.pdfgen.canvas import Canvas
from reportlab.platypus import Paragraph


PAGE_W, PAGE_H = A4
LEFT = 18 * mm
WIDTH = PAGE_W - 2 * LEFT
RIGHT = PAGE_W - LEFT
BLUE = HexColor("#154D70")
RED = HexColor("#AB3D37")
INK = HexColor("#232B32")
GREY = HexColor("#50616B")
PALE = HexColor("#EAF0F2")
RULE = HexColor("#CCD6DA")
VIEWS = ('assembled', 'exploded', 'underside', 'bogie', 'loaded', 'side')
VIEW_BG = HexColor("#E8EBEB")
REGULAR, BOLD = "Helvetica", "Helvetica-Bold"
BODY = ParagraphStyle("Body", fontName=REGULAR, fontSize=10.25, leading=13.4, textColor=INK)
CAPTION = ParagraphStyle("Caption", parent=BODY, fontSize=8.6, leading=10.8, textColor=GREY)
LABEL = ParagraphStyle("Label", parent=BODY, fontName=BOLD, fontSize=9.25, leading=11.4, textColor=white)
CELL = ParagraphStyle("Cell", parent=BODY, fontSize=9.2, leading=11.7)

DEFAULT = {
    "native": "native/BR_BDA_R01.FCStd",
    "prototype_record": "research and dimensions records",
    "supplier_record": "manufacturing and parts records",
    "release_record": "verification and checksums",
    "role_swing": "Body-mounted swing arm with NEM-style socket. Kadee No. 17 candidate. Design target ±35°.",
    "axle_hardware": "Alan Gibson 4002 candidate. 12 mm tread, 26 mm × 2 mm pinpoint axle. 14.4 mm back-to-back target.",
    "bearing_hardware": "3SMR MU23 candidate. Ø2.00 mm body, Ø3.00 mm rim, 2.50 mm listed length.",
    "bearing_fit": "Measure cup and wheel samples. Test 2.00, 2.05, 2.10 and 2.15 mm bearing holes in order of one to four pips. Test Ø3.05, 3.10, 3.20 and 3.30 mm pivot fits.",
    "stake_fit": "Test the 1.00, 1.12 and 1.24 mm stanchion holes against the 0.95 mm peg. Confirm the hole after resin cure and paint.",
    "load_fit": "Seat the two chocks on the bolsters at X = ±50.00 mm. Add foil binding bands to the 140 mm rolled-channel pack. Check that the load lifts out as one unit.",
    "bolster_fit": "Place the six timber bolsters at X = ±16.67, ±50.00 and ±83.66 mm. Each has eleven transverse socket positions. The assembled view uses one outer pair per bolster. Trial the pegs before painting and keep them removable.",
    "headstock_mm": "208.00",
    "buffer_length_mm": "221.65",
    "buffer_head_mm": "6.00",
    "bogie_centres_mm": "160.00",
    "bogie_base_mm": "23.62",
    "deck_datums": "X runs along the wagon, Y across it and Z up from railhead. The origin is at wagon mid-length on the track centreline.",
    "prototype_limit": "The BR BD006C Issue 1 diagram confirms the principal dimensions and original fittings. The model uses the exact 52 ft datum, which the diagram rounds to 15,850 mm. The number and diagram of the donor remain unresolved.",
    "lettering_limit": "The dated photograph supports the general finish. Panel position, type, minor inscriptions and exact paint shade remain unresolved.",
    "components": [
        ["Chassis and mountings", "X1C FDM", "Structural frame, bogie pivots and coupling carriers. Six load winches per side. Each brake lever and guide is one cosmetic unit."],
        ["Truss, solebars and deck", "Fine resin / FDM as scheduled", "Three plank deck tiles, four handed solebar halves and eight truss halves. Keep pivot access open."],
        ["Bolsters and stanchions", "Fine resin or brass", "Six timber-style bolsters and twelve removable stakes. Fit stakes after selecting the coupon clearance."],
        ["Bogie and brakes", "Mixed", "Functional printed carrier, resin sideframes and brake details, metal wheelsets and cup bearings."],
        ["Steel load and packing", "Fine resin or FDM", "Remove as a separate unit. Use the empty arrangement for the Tom Young photograph condition."],
    ],
    "running_summary": "On a steady 505 mm arc the nominal BDA needs 9.12° bogie yaw. The body centre moves 6.52 mm inward. The buffer-plane centre moves 5.76 mm outward. See the curve report for mixed consists and reversals.",
    "verification_rows": [
        ["Physical prints and curing", "NOT RUN", "Inspect walls, warp, socket size and support removal."],
        ["Holes, wheels and bearings", "NOT RUN", "Measure hardware and test the coupons before fixing parts."],
        ["Bogie and coupler fit", "NOT RUN", "Check swing, endfloat, retention and coupler centring on the assembled wagon."],
        ["505 mm and larger curves", "NOT RUN", "Run both directions and include reverse curves with BAA and BBA."],
    ],
}

class Guide:
    def __init__(self, path: Path, root: Path, facts: dict):
        self.canvas = Canvas(str(path), pagesize=A4, invariant=1, pageCompression=1)
        self.canvas.setTitle("BR BDA R01 — Engineering and assembly")
        self.canvas.setAuthor("BR 3D Models")
        self.canvas.setSubject("British Rail BDA 950423 in OO, 1:76.2")
        self.number = 0
        self.y = PAGE_H
        self.root = root
        self.facts = facts
        self.figures = []

    def text(self, value, x, y, size=10, font=REGULAR, colour=INK, right=False):
        self.canvas.setFont(font, size)
        self.canvas.setFillColor(colour)
        if right:
            self.canvas.drawRightString(x, y, value)
        else:
            self.canvas.drawString(x, y, value)

    def rule(self, y, colour=RULE, weight=.5):
        self.canvas.setStrokeColor(colour)
        self.canvas.setLineWidth(weight)
        self.canvas.line(LEFT, y, RIGHT, y)

    def paragraph(self, value, style=BODY, gap=7, left=LEFT, width=WIDTH):
        p = Paragraph(escape(str(value)), style)
        _, height = p.wrap(width, PAGE_H)
        p.drawOn(self.canvas, left, self.y - height)
        self.y -= height + gap

    def header(self, value):
        self.text(value, LEFT, self.y - 12, 12.75, BOLD, BLUE)
        self.y -= 19

    def band(self, value):
        self.canvas.setFillColor(BLUE)
        self.canvas.rect(LEFT, self.y - 31, WIDTH, 31, fill=1, stroke=0)
        self.text(value, LEFT + 10, self.y - 21, 17, BOLD, white)
        self.y -= 44

    def start(self, title, key, chapter=True):
        if self.number:
            self.end()
            self.canvas.showPage()
        self.number += 1
        self.canvas.bookmarkPage(key)
        self.canvas.addOutlineEntry(title, key)
        self.text("BR 3D MODELS", LEFT, PAGE_H - 14 * mm, 8.2, BOLD, BLUE)
        self.text("WAGON ENGINEERING", RIGHT, PAGE_H - 14 * mm, 8.2, BOLD, BLUE, True)
        self.rule(PAGE_H - 17 * mm, BLUE, .8)
        self.rule(15.5 * mm, BLUE, .55)
        self.text("BR BDA R01     |     OO 1:76.2     |     Engineering and assembly", LEFT, 10.8 * mm, 8.2, REGULAR, GREY)
        self.text(f"{self.number:02d}", RIGHT, 10.8 * mm, 8.2, BOLD, GREY, True)
        self.y = PAGE_H - 23 * mm
        if chapter:
            self.band(title)

    def end(self):
        if self.y < 21 * mm:
            raise ValueError(f"Content exceeds page {self.number} margin: {self.y/mm:.1f} mm")

    def finish(self):
        self.end()
        self.canvas.save()

    def table(self, headings, rows, fractions):
        widths = [WIDTH * f for f in fractions]
        for i, row in enumerate((headings, *rows)):
            if len(row) != len(widths):
                raise ValueError(f"Bad table row on page {self.number}")
            style = LABEL if i == 0 else CELL
            cells = [Paragraph(escape(str(value)), style) for value in row]
            heights = [cell.wrap(width - 14, PAGE_H)[1] for width, cell in zip(widths, cells)]
            height = max(heights) + 10
            self.canvas.setFillColor(BLUE if i == 0 else PALE if i % 2 else white)
            self.canvas.rect(LEFT, self.y - height, WIDTH, height, fill=1, stroke=0)
            x = LEFT
            for width, cell, cell_height in zip(widths, cells, heights):
                cell.drawOn(self.canvas, x + 7, self.y - cell_height - 5)
                x += width
            self.y -= height
        self.rule(self.y)
        self.y -= 10

    def step(self, index, title, value):
        self.text(f"{index:02d}", LEFT, self.y - 12, 10.5, BOLD, RED)
        self.text(title, LEFT + 24, self.y - 12, 10.7, BOLD)
        self.y -= 17
        self.paragraph(value, left=LEFT + 24, width=WIDTH - 24)

    def images(self, names, captions, max_height):
        gutter = 7 * mm if len(names) > 1 else 0
        panel_width = (WIDTH - (len(names) - 1) * gutter) / len(names)
        self.canvas.setFillColor(VIEW_BG)
        value_heights = []
        for i, (name, label) in enumerate(zip(names, captions, strict=True)):
            x = LEFT + i * (panel_width + gutter)
            path = self.root / "views" / f"{name}.png"
            with Image.open(path) as source:
                ratio = source.width / source.height
                display_w = min(panel_width, max_height * ratio)
                display_h = display_w / ratio
                self.canvas.rect(x, self.y - max_height, panel_width, max_height, fill=1, stroke=0)
                self.canvas.drawImage(ImageReader(source), x + (panel_width - display_w) / 2,
                                      self.y - (max_height + display_h) / 2, display_w, display_h,
                                      preserveAspectRatio=True)
            p = Paragraph(escape(label), CAPTION)
            _, height = p.wrap(panel_width, PAGE_H)
            p.drawOn(self.canvas, x, self.y - max_height - 4 - height)
            value_heights.append(height)
            self.figures.append(name)
        self.y -= max_height + max(value_heights) + 11

    def source_link(self, number, title, body, url):
        top = self.y
        self.text(number, LEFT, self.y - 11, 9.2, BOLD, RED)
        self.text(title, LEFT + 25, self.y - 11, 10.4, BOLD, BLUE)
        self.y -= 15
        self.paragraph(body, CAPTION, 7, LEFT + 25, WIDTH - 25)
        self.canvas.linkURL(url, (LEFT + 25, top - 14, LEFT + 25 + WIDTH - 25, top),
                            relative=False, thickness=0)


def cover(guide):
    facts = guide.facts
    guide.start("BR BDA R01", "overview", chapter=False)
    guide.canvas.setFillColor(BLUE)
    guide.canvas.rect(LEFT, guide.y - 114, WIDTH, 114, fill=1, stroke=0)
    guide.text("BR BDA R01", LEFT + 14, guide.y - 30, 13.8, BOLD, white)
    guide.text("Bogie Bolster D", LEFT + 14, guide.y - 63, 31, BOLD, white)
    guide.text("950423   •   Kensington Olympia   •   2 May 1987", LEFT + 14, guide.y - 90, 12.4, REGULAR, white)
    guide.y -= 127
    guide.images(["assembled"], ["1. Empty BDA 950423. The render shows the final model geometry."], 78 * mm)
    guide.header("Prototype and scale")
    guide.table(["Record", "Prototype", "OO model"], [
        ["Length over headstocks", "15,850 mm (52 ft nominal)", f"{facts['headstock_mm']} mm"],
        ["Bogie centres", "12,192 mm (40 ft)", f"{facts['bogie_centres_mm']} mm"],
        ["Length over buffers", "16,890 mm", f"{facts['buffer_length_mm']} mm"],
        ["Hydraulic buffer heads", "Ø457 mm", f"Ø{facts['buffer_head_mm']} mm"],
        ["Floor above rail", "1,258 mm", "16.51 mm"],
        ["Stanchion top above rail", "2,438 mm", "31.99 mm"],
        ["Bogie type and axle centres", "Fabricated Y25C, 1,800 mm nominal", f"{facts['bogie_base_mm']} mm"],
        ["Rebuild series", "BR Shildon, lot 3925, BD006C", "Lever-brake wagon"],
    ], (.34, .38, .28))
    guide.paragraph("The model represents the six timber bolsters and weathered reddish-brown solebars seen on the early Shildon wagons. Tom Young’s dated photograph shows 950423 empty.")
    guide.paragraph(facts["prototype_limit"], CAPTION)


def parts(guide):
    facts = guide.facts
    guide.start("Parts and manufacture", "parts")
    guide.images(["exploded"], ["2. Exploded view. Locate matching parts in the master tree and export manifest before printing."], 84 * mm)
    guide.table(["Work group", "Starting process", "Assembly notes"], facts["components"], (.25, .26, .49))
    guide.header("Use the fit coupons first")
    guide.paragraph(facts["bearing_fit"])
    guide.paragraph(facts["stake_fit"])
    guide.paragraph("Check the M1.6 pilot before assembly. Trial the intended shank in the three pocket coupons, from 3.10 × 1.75 mm through 3.30 × 1.95 mm. Select the pocket that retains the shank while allowing removal.")
    guide.paragraph("Print coupons in the same material, orientation and process as the mating parts. Cure resin before measuring. Record finished hole sizes and select the allowance that gives the required fit.")
    guide.paragraph("Start the X1C at 0.2 mm nozzle and 0.08 mm layers. Lay the chassis on its broad top face. Print the two bearing rows with the cup openings up. Inspect the support paths and keep supports out of the seats.", CAPTION)


def assembly(guide):
    facts = guide.facts
    guide.start("Chassis and running gear", "assembly")
    guide.images(["underside", "bogie"], [
        "3. Underframe and brake equipment. Check tool access before adding detail.",
        "4. Exploded Y25C bogie. Use metal wheelsets in the running model.",
    ], 53 * mm)
    guide.step(1, "Dry-fit the underframe", "Square the deck and headstocks to the chassis. Trial-fit the trusses, equipment and side details. Leave the deck and pivot access open until the running gear passes a free-swing check.")
    guide.step(2, "Build the bogies", "Fit the brass cups in the two carrier rows. Install both axles and attach each row from below with one M1.6 screw. Set the rows in their transverse slots for free rotation. Check back-to-back and actual endfloat before fitting the resin details.")
    guide.table(["Hardware candidate", "Nominal basis"], [
        ["Wheelset", facts["axle_hardware"]],
        ["Cup bearing", facts["bearing_hardware"]],
        ["Mounting", "12.25 mm support above railhead. Ø3.00 mm shoulder in Ø3.20 mm bore. M1.6 retention with 0.15 mm nominal axial play."],
        ["Coupling", facts["role_swing"]],
    ], (.31, .69))
    guide.step(3, "Mount both bogies", "Secure each bogie without squeezing the swivel. Preserve bearing access and make one cosmetic end-tie joint removable. Check rotation and clearance to the underside at full yaw.")
    guide.step(4, "Set buffers and couplers", "Dry-fit both buffer sets and the coupling arms. Check coupling height on level track and confirm the arms return to centre. Leave final paint and adhesive clear of moving surfaces.")
    guide.paragraph("For two bogies, allow four wheelsets, eight cup bearings and four carrier screws, plus two body pivot screws.", CAPTION)
    guide.paragraph("The CAD bearing stack allows about 0.14 mm total endfloat. Measure actual points, flange thickness and cup depth. Keep paint away from seats and cone surfaces.", CAPTION)


def service(guide):
    facts = guide.facts
    guide.start("Bolsters, load and running", "running")
    guide.images(["loaded"], ["5. Optional period steel-load interpretation. The photographed wagon was empty."], 70 * mm)
    guide.step(5, "Fit bolsters and stanchions", facts["bolster_fit"])
    guide.step(6, "Fit the optional steel load", facts["load_fit"])
    guide.header("Running trials")
    guide.paragraph(facts["running_summary"])
    guide.paragraph("Start on straight level track. Test 505 mm Hornby third radius, then 600, 900 and 1,200 mm radii. Include both transitions and immediate reversals. Push and pull empty and loaded. Repeat with BAA and BBA at either end. Check bogie swing and body overhang at every transition.")
    guide.paragraph("Watch the inside buffers during compression. Stop if a head can pass behind another, the wheels lift or the coupling approaches its travel limit. Record the pairing, route, direction, actual buffer gap and hardware used.")
    guide.table(["Physical check", "Status", "What to record"], facts["verification_rows"], (.34, .18, .48))


def records(guide):
    facts = guide.facts
    guide.start("Files and evidence", "records")
    guide.images(["side"], ["6. Orthographic side view of the unlettered master. Optional white transfers are supplied separately."], 36 * mm)
    guide.header("Master and production files")
    guide.paragraph(f"Open {facts['native']} in FreeCAD. {facts['deck_datums']}")
    guide.paragraph(facts.get("editing", "Use the named dimensions and component definitions for edits. Recompute and check the corresponding assembled, loaded and exploded links before exporting."))
    guide.paragraph("Use STEP for solid exchange. Use the part STLs or geometry-only 3MF as slicer inputs. Set a machine and material profile in the slicer. Check orientation and scale on import.")
    guide.table(["Record", "Where to check"], [
        ["Prototype and dimensions", facts["prototype_record"]],
        ["Parts, fits and manufacture", facts["supplier_record"]],
        ["Digital checks and checksums", facts["release_record"]],
    ], (.39, .61))
    guide.header("Prototype references")
    guide.source_link("01", "British Rail freight diagram BD006C, Issue 1", "Barrowmore MRG scan of BR Book 320 part 1, PDF page 92. Principal dimensions, fittings and load arrangements.",
                      "http://www.barrowmoremrg.co.uk/BRBDocuments/Book320Part1Issue.pdf")
    guide.source_link("02", "LTSV Profile 25", "BDA family, dates, main dimensions and Tom Young’s 2 May 1987 photograph of 950423.",
                      "https://www.ltsv.com/downloads/w_profile_025.pdf")
    guide.source_link("03", "LTSV lot 3925", "Shildon range and BD006C design code.",
                      "https://www.ltsv.com/rd/lot_detail.php?id=LBW-3925")
    guide.source_link("04", "Paul Bartlett’s lever-brake gallery", "Photographic comparisons for the lever-brake wagon family.",
                      facts.get("bartlett_url", "https://paulbartlett.zenfolio.com/bdalever"))
    guide.source_link("05", "Alan Gibson catalogue", "Rolling stock page 2. Candidate Alan Gibson 4002 three-hole OO wheelset.",
                      "https://www.alangibsonworkshop.com/Catalogue.pdf")
    guide.source_link("06", "3SMR wheels and bearings", "Candidate MU23 cup bearing listing.",
                      "https://www.3smr.co.uk/wheelstock.html")
    guide.paragraph(facts["lettering_limit"], CAPTION)
    guide.paragraph("The optional white identity transfers in artwork use only BDA and 950423. Print the scale proof at 100% and measure its 10 mm rule.", CAPTION)


def sha256(path: Path) -> str:
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def verify_render_inputs(root: Path, facts: dict) -> str:
    manifest = json.loads((root / "views" / "render_manifest.json").read_text())
    source_hash = manifest["native"]["native_sha256"]
    if source_hash != sha256(root / facts["native"]):
        raise ValueError("Guide renders were not produced from the supplied native master")
    recorded = {item["view"]: item for item in manifest["views"]}
    for view in VIEWS:
        if recorded[view]["png_sha256"] != sha256(root / "views" / f"{view}.png"):
            raise ValueError(f"Guide render hash mismatch for {view}")
    return source_hash


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("release", type=Path)
    parser.add_argument("--facts", type=Path)
    parser.add_argument("--output", type=Path)
    parser.add_argument("--verified-renders", action="store_true")
    args = parser.parse_args()
    root = args.release
    facts = DEFAULT | (json.loads(args.facts.read_text()) if args.facts else {})
    native_digest = verify_render_inputs(root, facts) if args.verified_renders else None
    path = args.output or root / "docs" / "BR_BDA_R01_Engineering_Guide.pdf"
    path.parent.mkdir(parents=True, exist_ok=True)
    guide = Guide(path, root, facts)
    for page in (cover, parts, assembly, service, records):
        page(guide)
    guide.finish()
    print(json.dumps({"file": path.name, "sha256": sha256(path), "pages": guide.number,
                      "native_sha256": native_digest,
                      "views": guide.figures, "font_families": ["Helvetica", "Helvetica-Bold"]}))


if __name__ == "__main__":
    main()
