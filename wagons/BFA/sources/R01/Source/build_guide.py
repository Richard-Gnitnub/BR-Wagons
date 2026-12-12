#!/usr/bin/python3
"""Produce the searchable A4 BFA assembly guide from its release renders and facts."""
from __future__ import annotations

import argparse
import json
from pathlib import Path
from tempfile import TemporaryDirectory

import cairo
import gi

gi.require_version("Pango", "1.0")
gi.require_version("PangoCairo", "1.0")
from gi.repository import Pango, PangoCairo


MM = 72 / 25.4
PAGE_W, PAGE_H = 210 * MM, 297 * MM
MARGIN = 18 * MM
WIDTH = PAGE_W - 2 * MARGIN
BLUE = "#174b6b"
DARK = "#1d262b"
MUTED = "#445963"
RED = "#ac3e36"
GREY = "#eaf0f2"
VIEW = "#e8ebeb"
RULE = "#c6d1d6"
WHITE = "#ffffff"
FONT = "Nimbus Sans"


def rgb(value):
    return tuple(int(value[i:i + 2], 16) / 255 for i in (1, 3, 5))


class Guide:
    def __init__(self, root, output):
        self.root = root
        self.output = output
        self.surface = cairo.PDFSurface(str(output), PAGE_W, PAGE_H)
        self.surface.set_metadata(cairo.PDFMetadata.TITLE, "BR BFA R01 | Engineering and assembly")
        self.surface.set_metadata(cairo.PDFMetadata.AUTHOR, "BR 3D Models")
        self.surface.set_metadata(cairo.PDFMetadata.SUBJECT, "British Rail BFA-S BF002A in OO, 1:76.2")
        self.surface.set_metadata(cairo.PDFMetadata.CREATE_DATE, "2026-11-28T00:00:00Z")
        self.cr = cairo.Context(self.surface)
        self.number = 0
        self.y = 0

    def layout(self, value, width, size, bold, align):
        layout = PangoCairo.create_layout(self.cr)
        font = Pango.FontDescription(FONT)
        font.set_absolute_size(size * Pango.SCALE)
        font.set_weight(Pango.Weight.BOLD if bold else Pango.Weight.NORMAL)
        layout.set_font_description(font)
        layout.set_width(int(width * Pango.SCALE))
        layout.set_wrap(Pango.WrapMode.WORD_CHAR)
        layout.set_alignment(align)
        layout.set_spacing(int(2.0 * Pango.SCALE))
        layout.set_text(str(value), -1)
        return layout

    def write(self, value, x, y, width, size=10.5, bold=False, colour=DARK, right=False):
        align = Pango.Alignment.RIGHT if right else Pango.Alignment.LEFT
        layout = self.layout(value, width, size, bold, align)
        self.cr.set_source_rgb(*rgb(colour))
        self.cr.move_to(x, y)
        PangoCairo.show_layout(self.cr, layout)
        return layout.get_size()[1] / Pango.SCALE

    def block(self, value, *, width=WIDTH, left=MARGIN, size=10.5, bold=False, colour=DARK, after=8):
        self.y += self.write(value, left, self.y, width, size, bold, colour) + after

    def rect(self, x, y, w, h, colour):
        self.cr.set_source_rgb(*rgb(colour))
        self.cr.rectangle(x, y, w, h)
        self.cr.fill()

    def line(self, y, colour=RULE):
        self.rect(MARGIN, y, WIDTH, .6, colour)

    def page(self, title, *, cover=False):
        if self.number:
            self.end()
        self.number += 1
        self.surface.add_outline(cairo.PDF_OUTLINE_ROOT, title, f"page={self.number}", 0)
        self.write("BR 3D MODELS", MARGIN, 33, WIDTH, 8.5, True, BLUE)
        self.write("WAGON ENGINEERING", MARGIN, 33, WIDTH, 8.5, True, BLUE, True)
        self.line(48, BLUE)
        self.line(PAGE_H - 44, BLUE)
        self.write("BR BFA R01    |    OO 1:76.2    |    Engineering and assembly",
                   MARGIN, PAGE_H - 37, WIDTH, 8.3, False, MUTED)
        self.write(f"{self.number:02d}", MARGIN, PAGE_H - 37, WIDTH, 8.3, True, MUTED, True)
        self.y = 62
        if not cover:
            self.rect(MARGIN, self.y, WIDTH, 37, BLUE)
            self.write(title, MARGIN + 12, self.y + 8, WIDTH - 24, 17.5, True, WHITE)
            self.y += 50

    def end(self):
        if self.y > PAGE_H - 54:
            raise ValueError(f"Page {self.number} content ends at {self.y:.1f} pt and exceeds the footer clearance.")
        self.cr.show_page()

    def heading(self, value):
        self.block(value, size=13, bold=True, colour=BLUE, after=5)

    def step(self, number, title, value):
        self.write(f"{number:02d}", MARGIN, self.y, 25, 10, True, RED)
        self.block(title, left=MARGIN + 27, width=WIDTH - 27, bold=True, after=3)
        self.block(value, left=MARGIN + 27, width=WIDTH - 27, after=9)

    def notice(self, title, value):
        left = MARGIN + 11
        width = WIDTH - 22
        title_h = self.layout(title, width, 10, True, Pango.Alignment.LEFT).get_size()[1] / Pango.SCALE
        body_h = self.layout(value, width, 10, False, Pango.Alignment.LEFT).get_size()[1] / Pango.SCALE
        height = title_h + body_h + 21
        self.rect(MARGIN, self.y, WIDTH, height, GREY)
        self.rect(MARGIN, self.y, 2.5, height, RED)
        self.write(title, left, self.y + 8, width, 10, True, RED)
        self.write(value, left, self.y + 11 + title_h, width, 10)
        self.y += height + 10

    def table(self, headings, rows, fractions):
        widths = [WIDTH * fraction for fraction in fractions]
        for number, row in enumerate((headings, *rows)):
            if len(row) != len(widths):
                raise ValueError(f"Table on page {self.number} has an inconsistent row.")
            head = number == 0
            cell_h = [self.layout(value, w - 14, 9.25, head, Pango.Alignment.LEFT).get_size()[1] / Pango.SCALE
                      for value, w in zip(row, widths, strict=True)]
            height = max(cell_h) + 12
            self.rect(MARGIN, self.y, WIDTH, height, BLUE if head else GREY if number % 2 else WHITE)
            x = MARGIN
            for value, width in zip(row, widths, strict=True):
                self.write(value, x + 7, self.y + 6, width - 14, 9.25, head, WHITE if head else DARK)
                x += width
            self.y += height
        self.line(self.y)
        self.y += 10

    def figures(self, views, height):
        gutter = 14
        column = (WIDTH - gutter * (len(views) - 1)) / len(views)
        caption_h = 0
        for index, (filename, label) in enumerate(views):
            image = cairo.ImageSurface.create_from_png(str(self.root / "views" / filename))
            w, h = image.get_width(), image.get_height()
            scale = min(column / w, height / h)
            x = MARGIN + index * (column + gutter)
            self.rect(x, self.y, column, height, VIEW)
            self.cr.save()
            self.cr.translate(x + (column - scale * w) / 2, self.y + (height - scale * h) / 2)
            self.cr.scale(scale, scale)
            self.cr.set_source_surface(image)
            self.cr.paint()
            self.cr.restore()
            caption_h = max(caption_h, self.write(label, x, self.y + height + 5, column, 8.75, False, MUTED))
        self.y += height + caption_h + 15

    def source(self, key, title, explanation, url):
        self.write(key, MARGIN, self.y, 24, 9, True, RED)
        self.cr.tag_begin(cairo.TAG_LINK, f"uri='{url}'")
        self.block(title, left=MARGIN + 27, width=WIDTH - 27, size=10, bold=True, colour=BLUE, after=3)
        self.cr.tag_end(cairo.TAG_LINK)
        self.block(explanation, left=MARGIN + 27, width=WIDTH - 27, size=9.5, colour=MUTED, after=8)

    def finish(self):
        self.end()
        self.surface.finish()


def overview(guide, facts):
    guide.page("Wagon and scale", cover=True)
    guide.rect(MARGIN, guide.y, WIDTH, 107, BLUE)
    guide.rect(MARGIN, guide.y + 103, 70, 4, RED)
    guide.write("BR BFA R01", MARGIN + 15, guide.y + 14, WIDTH - 30, 11.5, True, WHITE)
    guide.write("Steel-bar carrier", MARGIN + 15, guide.y + 33, WIDTH - 30, 33, True, WHITE)
    guide.write(facts["subtitle"], MARGIN + 16, guide.y + 76, WIDTH - 32, 11.5, False, WHITE)
    guide.y += 119
    guide.figures([("assembled.png", "Figure 1. Empty wagon, rendered from the R01 model.")], 225)
    guide.heading("Principal dimensions")
    guide.table(("Datum", "Prototype", "OO model"), facts["dimensions"], (.41, .33, .26))
    guide.notice(facts["evidence_heading"], facts["evidence_summary"])


def fabrication(guide, facts):
    guide.page("Parts and preparation")
    guide.figures([("underframe.png", "Figure 2. Underframe showing the running gear, buffer ends and body-mounted coupling assemblies.")], 187)
    guide.table(("Part group", "Starting process", "Assembly considerations"), facts["process"], (.27, .23, .50))
    guide.heading("Print the coupons first")
    guide.table(("Changed interface", "Coupon variants in model mm"), facts["coupon_dimensions"], (.40, .60))
    guide.block(facts["new_coupons"])
    guide.block(facts["donor_coupons"])
    guide.block(facts["slicing"])
    guide.block("Use the production material, orientation and curing schedule for coupons. Measure after cure or cooling. Keep resin supports clear of register faces and clean mating holes before painting.")


def assembly(guide, facts):
    guide.page("Chassis and running gear")
    guide.figures([("exploded.png", "Figure 3. Assembly groups spread apart for orientation. Use the native tree to identify matching parts.")], 245)
    guide.step(1, "Check the frame and deck", facts["step_frame"])
    guide.step(2, "Build two tread-braked Y25 bogies", facts["step_bogies"])
    guide.step(3, "Mount the bogies and preserve access", facts["step_mount"])
    guide.step(4, "Fit buffers and coupling arms", facts["step_coupling"])
    guide.notice("Hardware to measure", facts["hardware"])
    guide.block(facts["native_service"])


def load_and_conversion(guide, facts):
    guide.page("Bolsters and removable load")
    guide.figures([("loaded.png", "Figure 4. Removable billet load fitted to the wagon. See the evidence register for load interpretation.")], 172)
    guide.figures([("bolster_detail.png", "Figure 5. Four conversion bolsters. The inboard stakes carry welded stub extensions.")], 139)
    guide.table(("Model setting", "Nominal fit"), facts["load_dimensions"], (.40, .60))
    guide.step(5, "Seat the conversion bolsters", facts["step_bolsters"])
    guide.step(6, "Fit the stakes and load", facts["step_load"])
    guide.notice("Packing and restraint evidence", facts["load_evidence"])


def verification(guide, facts):
    guide.page("Verification and track trials")
    guide.heading("Digital findings")
    guide.block(facts["digital_summary"])
    guide.block(facts["running_summary"])
    guide.table(("505 mm pairing", "Steady arc edge gap (mm)", "Immediate reverse registration (mm)"), facts["running_dimensions"], (.29, .31, .40))
    guide.block(facts["running_review"])
    guide.heading("Bench and track checks")
    guide.table(("Check", "Status", "Observation to record"), facts["physical"], (.27, .16, .57))
    guide.block("Run empty first, then with the load fitted. Push and pull in both directions. Swap wagon ends, use the intended coupler heads and repeat with BFA, BDA, BAA and BBA mates. Start slowly and log the tightest buffer separation at each transition.")
    guide.notice("Stop a physical trial on interference", "Stop if a wheel lifts, a flange touches a truss, the coupler binds or a buffer head can pass behind its mate. Record the location, direction, load and hardware before changing any settings.")


def records(guide, facts):
    guide.page("Records and prototype references")
    guide.figures([("top.png", "Figure 6. Plan of the empty wagon. The archive includes separate side and end orthographic views.")], 140)
    guide.heading("Using the native master")
    guide.block(facts["native_usage"])
    guide.block("Use STEP for solid exchange and the individual STLs or geometry-only 3MF files for slicing. Set your machine and material profile in the slicer, then check dimensions and supported areas on import.")
    guide.table(("Record", "Contents"), facts["record_paths"], (.48, .52))
    guide.heading("Prototype references")
    for key, title, explanation, url in facts["references"]:
        guide.source(key, title, explanation, url)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, default=Path(__file__).resolve().parents[1])
    parser.add_argument("--output", type=Path)
    args = parser.parse_args()
    facts = json.loads((args.root / "source" / "guide_facts.json").read_text(encoding="utf-8"))
    output = args.output or args.root / "docs" / "BR_BFA_R01_Assembly_Guide.pdf"
    output.parent.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(dir=output.parent) as tmp:
        candidate = Path(tmp) / output.name
        guide = Guide(args.root, candidate)
        for render in (overview, fabrication, assembly, load_and_conversion, verification, records):
            render(guide, facts)
        guide.finish()
        candidate.replace(output)
    print(output)


if __name__ == "__main__":
    main()
