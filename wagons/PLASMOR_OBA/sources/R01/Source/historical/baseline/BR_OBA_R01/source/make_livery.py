#!/usr/bin/env python3
"""Regenerate BR OBA R01's observed-side vector artwork.

All dimensions are model millimetres. Text is converted directly from an
installed OpenType font to SVG paths using fontTools; no font dependency remains
in the delivered SVGs. Run: python3 source/make_livery.py
"""
from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path
import subprocess
import xml.etree.ElementTree as ET

from fontTools.ttLib import TTFont
from fontTools.pens.svgPathPen import SVGPathPen
from fontTools.pens.boundsPen import BoundsPen

SVG = "http://www.w3.org/2000/svg"
INK = "http://www.inkscape.org/namespaces/inkscape"
ET.register_namespace("", SVG)
ET.register_namespace("inkscape", INK)

PROJECT = Path(__file__).resolve().parents[1]
SCALE = 76.2
PARAM = {
    "DoorPanelWidth": 32.55, "DoorPitch": 34.35,
    "DeckHeight": 16.902887, "DoorHeight": 11.55,
    "DoorBaseZ": 17.052887, "JointClearance": 0.15,
    "DoorCentreX": -51.525, "OuterFaceY": -16.6667,
    "HeadstockLength": 137.139108, "Wheelbase": 82.939633,
    "OverallHeight": 34.330709, "WheelDiameter": 12.0,
    "EndPosition": 68.925853, "EndThickness": 0.75,
}
PHOTO_A = "https://ukrailwaypics.smugmug.com/UKRailRollingstock/O/OBA-drop-side-open-wagons/i-NWNPhCs"
PHOTO_B = "https://ukrailwaypics.smugmug.com/UKRailRollingstock/O/OBA-drop-side-open-wagons/i-QDvm6H7"
BOXES = {
    "br_emblem": {"x": -61.50, "z_bottom": 24.50, "width": 6.40, "height": 3.40},
    "railfreight": {"x": -54.45, "z_bottom": 24.50, "width": 14.55, "height": 3.40},
    "tops_panel": {"x": -60.80, "z_bottom": 19.00, "width": 7.80, "height": 4.05},
}


def current_body_parameters():
    """Read scalar datums and derive the few required native expressions.

    This schematic is tied to the delivered baseline. It does not evaluate
    arbitrary FreeCAD expressions or change the observed decal positions.
    """
    path = PROJECT / "records" / "build_manifest.json"
    if not path.exists():
        return
    rows = {r[0]: r[1] for r in json.loads(path.read_text())["parameters"]}
    def value(name, default):
        try:
            return float(rows.get(name, default))
        except (ValueError, TypeError):
            return default
    for key in ("DoorPanelWidth", "DoorHeight", "DeckHeight", "Wheelbase",
                "OverallHeight", "WheelDiameter", "EndThickness", "JointClearance"):
        PARAM[key] = value(key, PARAM[key])
    PARAM["HeadstockLength"] = value("FrameLength", PARAM["HeadstockLength"])
    PARAM["DoorPitch"] = (PARAM["DoorPanelWidth"] + value("StanchionWidth", 1.5)
                          + 2 * value("JointClearance", 0.15))
    PARAM["DoorCentreX"] = -1.5 * PARAM["DoorPitch"]
    PARAM["DoorBaseZ"] = PARAM["DeckHeight"] + PARAM["JointClearance"]
    PARAM["OuterFaceY"] = -value("BodyWidth", 2540 / SCALE) / 2
    inside = PARAM["HeadstockLength"] - 60 / SCALE
    PARAM["EndPosition"] = inside / 2 + PARAM["EndThickness"]


def add(parent, tag, **attrs):
    return ET.SubElement(parent, "{" + SVG + "}" + tag,
                         {k.replace("_", "-"): str(v) for k, v in attrs.items()})


class PathFont:
    def __init__(self, filename):
        self.filename = Path(filename)
        self.font = TTFont(str(filename))
        self.glyphs = self.font.getGlyphSet()
        self.cmap = self.font.getBestCmap()

    def text(self, parent, text, x, y, width, height, colour="white", ident=None):
        """Fit visible glyph outlines to an explicitly dimensioned box."""
        records, cursor = [], 0.0
        xmin = ymin = float("inf")
        xmax = ymax = float("-inf")
        for ch in text:
            name = self.cmap.get(ord(ch))
            if name is None:
                raise ValueError("Font has no glyph for " + repr(ch))
            glyph = self.glyphs[name]
            pen = SVGPathPen(self.glyphs)
            glyph.draw(pen)
            bounds = BoundsPen(self.glyphs)
            glyph.draw(bounds)
            if bounds.bounds:
                x0, y0, x1, y1 = bounds.bounds
                xmin, xmax = min(xmin, cursor+x0), max(xmax, cursor+x1)
                ymin, ymax = min(ymin, y0), max(ymax, y1)
                records.append((cursor, pen.getCommands()))
            cursor += self.font["hmtx"].metrics[name][0]
        sx, sy = width/(xmax-xmin), height/(ymax-ymin)
        group = add(parent, "g", fill=colour,
                    transform=f"translate({x-xmin*sx:.8f},{y+ymax*sy:.8f}) scale({sx:.8f},{-sy:.8f})")
        if ident:
            group.set("id", ident)
        title = add(group, "title")
        title.text = text
        for dx, data in records:
            add(group, "path", d=data, transform=f"translate({dx:.4f},0)")
        return group


def doc(width, height, title):
    root = ET.Element("{" + SVG + "}svg", {
        "width": f"{width}mm", "height": f"{height}mm",
        "viewBox": f"0 0 {width} {height}", "version": "1.1",
    })
    add(root, "title").text = title
    add(root, "desc").text = (
        "BR OBA 110678, Taynuilt, 3 September 1988; observed side only. "
        "One SVG user unit equals one model millimetre at 1:76.2. "
        "All lettering consists of vector paths. White print artwork is "
        "separate from labelled registration and nonprinting guide layers."
    )
    # Generic SVG has no interoperable per-layer 'nonprinting' flag. The
    # placement guide is labelled and kept visible for review; the dedicated
    # print sheet is the unambiguous production output. A hidden preview remains
    # hidden in both viewing and export. Do not rely on renderer-specific CSS
    # media handling, which can hide every guide during an ordinary SVG preview.
    return root


def layer(root, ident, label, nonprinting=False, hidden=False):
    g = add(root, "g", id=ident)
    g.set("{" + INK + "}groupmode", "layer")
    g.set("{" + INK + "}label", label)
    if nonprinting:
        g.set("class", "nonprinting")
        g.set("data-print-purpose", "guide-only; exclude from decal output")
    if hidden:
        g.set("style", "display:none")
    return g


def frame(parent, w, h, line=0.10):
    # Insets preserve the nominal outer box width and height, including stroke.
    add(parent, "rect", x=line/2, y=line/2, width=w-line,
        height=h-line, fill="none", stroke="white", stroke_width=line)


def emblem(parent, w, h):
    frame(parent, w, h, 0.11)
    # Manual idealised trace of the photographed opposing arrows.
    # Two bars and two diagonal bands, deliberately editable polygons.
    aw, ah = 5.12, 2.55
    g = add(parent, "g", transform=f"translate({(w-aw)/2},{(h-ah)/2}) scale({aw/80},{ah/46})",
            fill="white")
    add(g, "rect", x=0, y=13, width=80, height=6)
    add(g, "rect", x=0, y=28, width=80, height=6)
    add(g, "path", d="M20 0 H32 L56 16 L32 32 H20 L44 16 Z")
    add(g, "path", d="M60 14 H48 L24 30 L48 46 H60 L36 30 Z")


def wordmark(parent, w, h, font):
    frame(parent, w, h, 0.11)
    font.text(parent, "Railfreight", 0.52, 0.50, w-1.04, h-1.00)


def tops(parent, w, h, font):
    frame(parent, w, h, 0.10)
    for y in [1.45, 2.59]:
        add(parent, "path", d=f"M0.05 {y} H{w-0.05}", fill="none",
            stroke="white", stroke_width=0.075)
    font.text(parent, "OBA", 0.47, 0.26, 3.16, 0.94)
    font.text(parent, "31.0t Tare 14 850kg", 0.20, 1.67, w-0.40, 0.70)
    font.text(parent, "110678", 1.00, 2.82, w-2.00, 0.98)


def decal(parent, name, x, y, font, ident):
    b = BOXES[name]
    g = add(parent, "g", id=ident, transform=f"translate({x:.6f},{y:.6f})")
    add(g, "title").text = name.replace("_", " ")
    if name == "br_emblem":
        emblem(g, b["width"], b["height"])
    elif name == "railfreight":
        wordmark(g, b["width"], b["height"], font)
    else:
        tops(g, b["width"], b["height"], font)


def print_sheet(font):
    root = doc(100, 45, "BR OBA R01 — 1:1 model decal sheet, white artwork")
    artwork = layer(root, "WHITE_PRINT_ARTWORK", "WHITE PRINT — one observed set and two unassigned spares")
    for index, x in enumerate([5, 36, 67]):
        decal(artwork, "br_emblem", x, 6, font, f"set{index+1}_br")
        decal(artwork, "railfreight", x+7.05, 6, font, f"set{index+1}_rf")
        decal(artwork, "tops_panel", x, 13, font, f"set{index+1}_tops")
    reg = layer(root, "REGISTRATION_NOT_WAGON_ARTWORK", "REGISTRATION / 50 mm CALIBRATION — hide for transfers if required")
    for x, label in [(5, "OBSERVED SIDE L"), (36, "SPARE A / UNASSIGNED"), (67, "SPARE B / UNASSIGNED")]:
        font.text(reg, label, x, 3.5, 22.0, 0.85, "#555555")
    for x, y in [(2.5, 2.5), (97.5, 2.5), (2.5, 28), (97.5, 28)]:
        add(reg, "path", d=f"M{x-1} {y} H{x+1} M{x} {y-1} V{y+1}",
            fill="none", stroke="#555555", stroke_width=0.10)
    add(reg, "path", d="M5 35 H55 M5 33.7 V36.3 M55 33.7 V36.3",
        fill="none", stroke="#222222", stroke_width=0.12)
    for x in [15, 25, 35, 45]:
        add(reg, "path", d=f"M{x} 34.3 V35.7", fill="none", stroke="#555555", stroke_width=0.08)
    font.text(reg, "50 mm / PRINT AT 100%", 5, 38, 29, 1.15, "#333333")
    font.text(reg, "White artwork; transparent background", 5, 41, 46, 1.05, "#555555")
    # Hidden dark background makes inspection convenient without becoming ink.
    preview = layer(root, "NONPRINTING_DARK_PREVIEW", "NONPRINTING dark preview — keep hidden when exporting", True, True)
    add(preview, "rect", x=0, y=0, width=100, height=30, fill="#565e62")
    # Place the hidden preview behind all other objects.
    root.remove(preview)
    root.insert(3, preview)
    return root


def placement_sheet(font):
    root = doc(160, 46, "BR OBA R01 — documented Side L placement, model scale 1:1")
    guides = layer(root, "NONPRINTING_PLACEMENT_GUIDE", "NONPRINTING placement guide — schematic body and rail datum", True)
    rail_y, xoff = 40.0, 80.0
    z = lambda v: rail_y-v
    # Guide colours are approximate and are not paint specifications.
    add(guides, "path", d="M2 40 H158", fill="none", stroke="#8b9699", stroke_width=0.12)
    for axle in [-PARAM["Wheelbase"]/2, PARAM["Wheelbase"]/2]:
        radius = PARAM["WheelDiameter"] / 2
        add(guides, "circle", cx=xoff+axle, cy=z(radius), r=radius,
            fill="#697174", stroke="#697174", stroke_width=0.1)
    add(guides, "rect", x=xoff-PARAM["HeadstockLength"]/2, y=z(PARAM["DeckHeight"]),
        width=PARAM["HeadstockLength"], height=2.8, fill="#626b6e")
    for centre in [i * PARAM["DoorPitch"] for i in (-1.5, -0.5, 0.5, 1.5)]:
        left = centre-PARAM["DoorPanelWidth"]/2
        add(guides, "rect", x=xoff+left, y=z(PARAM["DoorBaseZ"]+PARAM["DoorHeight"]),
            width=PARAM["DoorPanelWidth"], height=PARAM["DoorHeight"], fill="#8e9b97",
            stroke="#667773", stroke_width=0.10)
        add(guides, "rect", x=xoff+left, y=z(PARAM["DoorBaseZ"]+PARAM["DoorHeight"]),
            width=PARAM["DoorPanelWidth"], height=0.4*PARAM["DoorHeight"], fill="#ac645b")
        for number in range(1, 5):
            zz=PARAM["DoorBaseZ"]+number*PARAM["DoorHeight"]/5
            add(guides, "path", d=f"M{xoff+left} {z(zz)} H{xoff+left+PARAM['DoorPanelWidth']}",
                fill="none", stroke="#727e7b", stroke_width=0.055)
    for xx in [-PARAM["EndPosition"], -PARAM["DoorPitch"], 0, PARAM["DoorPitch"], PARAM["EndPosition"]]:
        height = PARAM["OverallHeight"] - PARAM["DeckHeight"] if abs(xx)>60 else 11.9
        add(guides, "rect", x=xoff+xx-0.45, y=z(PARAM["DeckHeight"]+height),
            width=0.90, height=height, fill="#8e7770")
    font.text(guides, "SIDE L / VIEWED FROM -Y / DOCUMENTED 3 SEPTEMBER 1988", 16, 1.4, 126, 1.2, "#697579")
    font.text(guides, "Rail datum Z = 0", 3, 41, 20, 0.9, "#697579")
    font.text(guides, "X increases left to right; all distances are model mm", 82, 41, 74, 0.9, "#697579")
    font.text(guides, "Unseen opposite-side markings remain unassigned", 84, 3.5, 63, 0.85, "#697579")
    g = layer(root, "OBSERVED_SIDE_L_WHITE_DECALS", "WHITE ARTWORK — observed Side L only")
    for name, b in BOXES.items():
        decal(g, name, xoff+b["x"], z(b["z_bottom"]+b["height"]), font, "placed_"+name)
    return root


def write_svg(root, path):
    ET.indent(root, space="  ")
    ET.ElementTree(root).write(path, encoding="utf-8", xml_declaration=True)


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--font", help="OpenType font; defaults to installed Nimbus Sans Bold")
    parser.add_argument("--output", type=Path, default=PROJECT/"artwork")
    args=parser.parse_args()
    current_body_parameters()
    filename=args.font
    if not filename:
        filename=subprocess.check_output(["fc-match", "-f", "%{file}", "Nimbus Sans:style=Bold"], text=True).strip()
    if not Path(filename).is_file():
        raise SystemExit("Font not found. Install Nimbus Sans Bold or pass --font /path/font.otf")
    font=PathFont(filename)
    args.output.mkdir(parents=True, exist_ok=True)
    printpath=args.output/"BR_OBA_R01_decals_1to1.svg"
    placepath=args.output/"BR_OBA_R01_SideL_placement_1to1.svg"
    write_svg(print_sheet(font), printpath)
    write_svg(placement_sheet(font), placepath)
    checks={}
    for file in [printpath, placepath]:
        tree=ET.parse(file)
        if list(tree.iter("{"+SVG+"}text")):
            raise RuntimeError("Unconverted SVG text")
        checks[file.name]={"xml_parse":"PASS", "all_text_is_paths":"PASS",
                          "path_count":len(list(tree.iter("{"+SVG+"}path"))),
                          "sha256":hashlib.sha256(file.read_bytes()).hexdigest()}
    metadata={
        "project":"BR OBA R01", "prototype":"110678", "condition_date":"1988-09-03",
        "location":"Taynuilt", "photographer":"Gavin Judd, hosted by Martyn Read / UK Railway Pics",
        "sources":[PHOTO_A, PHOTO_B], "scale_denominator":SCALE,
        "units":"model millimetres; SVG user unit = 1 mm",
        "coordinate_system":{"side":"SideL", "view_direction":"from -Y towards +Y", "rail_z":0,
                             "positive_x":"left to right in supplied placement drawing", "outer_face_y":PARAM["OuterFaceY"]},
        "body_parameters_used":PARAM, "placements":{
            name:{**b,"y":PARAM["OuterFaceY"],"z_top":round(b["z_bottom"]+b["height"],6),
                  "source_confidence":"Observed content and first-door allocation; dimensions/offsets approximate photographic reconstruction",
                  "placement_uncertainty_mm":0.8} for name,b in BOXES.items()},
        "font":{"name":"Nimbus Sans Bold (substitute)","source_file":Path(filename).name,
                "sha256":hashlib.sha256(Path(filename).read_bytes()).hexdigest(),
                "claim":"Approximation, not exact Rail Alphabet; all delivered lettering converted to paths",
                "outlined_export":True},
        "symbol":{"method":"Manual idealised vector trace of the selected photograph", "status":"Approximate photographed transfer geometry; not a certified brand master"},
        "legible_text":["Railfreight","OBA","31.0t","Tare 14 850kg","110678"],
        "appearance_qualification":{
            "white_handbrake_grip_colour":"OBSERVED in the dated full-side photograph",
            "white_grip_lever_assignment":"INFERRED: vegetation and overlapping underframe gear obscure near-side versus far-side assignment",
            "model_choice":"The rendered/native appearance assigns white to the Side L grip only; this is an explicit model choice, not a verified lever-side identification",
            "opposite_lever":"No mirrored white allocation; opposite-side lettering remains unassigned",
            "source":PHOTO_B,
        },
        "omitted":{"unreadable_yellow_label":"No invented fine text or substitute pictogram",
                   "maintenance_markings":"Unreadable in selected dated views",
                   "opposite_side":"No placement assigned", "white_circular_fittings":"Physical features, not supplied as decal artwork; function unresolved"},
        "print_sheet":{"width_mm":100,"height_mm":45,"background":"transparent",
                       "white_artwork_layer":"WHITE_PRINT_ARTWORK", "observed_sets":1,"unassigned_spare_sets":2,
                       "registration_layer":"REGISTRATION_NOT_WAGON_ARTWORK", "calibration_length_mm":50,
                       "print_scale":"100 percent; no fit-to-page", "white_ink_required":True},
        "placement_guide":{"default_visibility":"visible for review", "layer":"NONPRINTING_PLACEMENT_GUIDE",
                           "export_rule":"Exclude guide layer from decal output; use the dedicated print-sheet SVG. SVG layer print flags are not interoperable."},
        "verification":checks,
        "acceptance":{"historical":"Qualified: visible-side text and scheme observed; exact typography/placement inferred",
                      "SVG_structure":"PASS", "physical_printing":"NOT RUN", "transfer_application":"NOT RUN", "durability":"NOT RUN"},
    }
    reviewed_hashes = {
        "BR_OBA_R01_decals_1to1.svg": "a7397cd7b8f0631d53ef3d3a4e31e396dcdcd21c87af2505d8cddb1ff06ebdcd",
        "BR_OBA_R01_SideL_placement_1to1.svg": "8229289b40f9f0d2313a6f61fc8e2b625582cac18fe4f39246b07d33caf82282",
    }
    metadata["rendering_review"] = {
        "status": "PASS" if all(checks[k]["sha256"] == v for k,v in reviewed_hashes.items()) else "NOT RUN",
        "date": "2026-11-27", "tool": "Inkscape CLI",
        "reviewed_svg_sha256": reviewed_hashes,
        "views": ["Print sheet on temporary dark background at 600 dpi", "Placement guide on white background at 300 dpi"],
        "observations": "All letters, emblems and frames visible; placement fits the first door. All text consists of paths.",
        "warnings": "PangoFT2FontMap and GtkRecentManager wrapper warnings were also reproduced on an independent rectangle-only SVG control; exit 0 and valid PNG output. These are runtime initialisation warnings, not missing glyphs.",
        "scope": "Recorded visual review applies only to the exact SVG hashes above; changed outputs require a new visual review.",
    }
    (args.output/"livery_metadata.json").write_text(json.dumps(metadata,indent=2)+"\n")
    guide=f'''BR OBA R01 — LIVERY ARTWORK AND PLACEMENT

Prototype: OBA 110678, Taynuilt, 3 September 1988.
Photographs: Gavin Judd, hosted by Martyn Read / UK Railway Pics.
Near view: {PHOTO_A}
Complete visible side: {PHOTO_B}

FILES
BR_OBA_R01_decals_1to1.svg contains one observed-side set plus two identical,
unassigned spare sets. These spares do not imply that the opposite side carried
the same arrangement. The page is 100 x 45 mm with a transparent background.
BR_OBA_R01_SideL_placement_1to1.svg is a 160 x 46 mm, full-wagon schematic
placement drawing at 1:1 model scale. Its faint wagon and labels are in a
layer designated NONPRINTING. They remain visible for review. SVG has no
universal per-layer print flag: exclude this layer from decal exports and use
the dedicated print sheet for transfers. They are not additional artwork.
livery_metadata.json records chosen positions, sources, confidence and checks.

PRINTING
One SVG unit equals one model millimetre. Print at 100%, with page fitting off.
The registration layer includes a 50 mm line measured between its end ticks.
Measure that line on paper before using transfer material. Registration marks
and grey labels are distinctly labelled and can be hidden for transfer output.
The print artwork is WHITE. Use a process that can print opaque white, or a
specialist transfer service; ordinary CMYK printers do not produce white ink.
The hidden dark preview layer is only a viewing aid. Keep it hidden in any
decal export. There is no background rectangle in the printable artwork.

OBSERVED PLACEMENT
Use Side L, viewed from negative Y. X increases left to right in the drawing.
The first door centre is X={PARAM['DoorCentreX']:.3f} mm and its outer face is Y={PARAM['OuterFaceY']:.4f} mm.
The door is {PARAM['DoorPanelWidth']:.2f} mm wide, {PARAM['DoorHeight']:.2f} mm high and starts at Z={PARAM['DoorBaseZ']:.6f} mm.
Its baseline includes {PARAM['JointClearance']:.2f} mm vertical assembly clearance above the deck.
The red upper two planks occupy approximately Z={PARAM['DoorBaseZ']+0.6*PARAM['DoorHeight']:.4f} to {PARAM['DoorBaseZ']+PARAM['DoorHeight']:.4f} mm.
All positions below are nominal model millimetres, not measured prototype data:
BR frame: X=-61.50, bottom Z=24.50, size 6.40 x 3.40.
Railfreight frame: X=-54.45, bottom Z=24.50, size 14.55 x 3.40.
TOPS panel: X=-60.80, bottom Z=19.00, size 7.80 x 4.05.
Treat their placement uncertainty as approximately +/-0.8 mm. The top boxes
have about 0.5 mm vertical clearance within the red band. Check actual door
straps, plank seams and the chosen model configuration before application.

The TOPS panel reads OBA / 31.0t Tare 14 850kg / 110678, with two horizontal
division lines. Only legible text from the photographs is supplied. The small
yellow pictorial label and unreadable maintenance text are omitted. No opposite
side lettering, end lettering or speculative brake text has been invented.

WHITE HANDBRAKE GRIP
The dated full-side photograph shows a white grip. Vegetation and overlapping
underframe gear prevent a secure near-side versus far-side lever assignment.
The model appearance assigns white to Side L as an INFERRED choice, not a
verified lever-side identification. The colour itself is observed. White is
not mirrored onto the other lever, and opposite-side lettering remains
unassigned. No additional geometry change is justified by the scan alone.

TYPOGRAPHY AND SYMBOL
Nimbus Sans Bold approximates the photographed lettering. It is not an exact
Rail Alphabet reproduction. Every letter is supplied as vector paths, so SVG
viewers and print services do not need this font. The BR symbol is a manual,
idealised vector trace of the photographed emblem, not a certified brand master.
Frame strokes are 0.10/0.11 mm and TOPS dividers 0.075 mm. Reproduction of those
fine lines and the 0.70 mm high small type must be checked on the intended print.

APPLICATION AND ACCEPTANCE
Prepare and gloss the painted door surface, cut and apply each separate frame,
and allow it to settle over the shallow plank joints and straps. Determine the
setting solution and final varnish on a painted coupon before the model.
Physical printing, transfer fit, setting-solution compatibility and durability
are NOT RUN. SVG XML and path-only lettering checks have passed. Digital
rendering is a visual check only and does not establish printable resolution.

SMALL WHITE CIRCULAR FITTINGS
The lower-door circles are physical fittings, distinct from the square stops
which meet the tall bangers. A darker central eye or fastener is visible. Their
precise function has not been established from an OBA primary detail drawing.
Do not call them proven lashing rings or add an unseen internal mechanism solely
from these photographs. They are not part of this transfer sheet.

REGENERATION
Run python3 source/make_livery.py from the project, with Python fontTools and
Nimbus Sans Bold installed. Pass --font /path/font.otf to choose another font;
doing so changes the artwork and should be recorded as a revision. Output SVGs
contain no external fonts, linked images or network dependencies.
'''
    (args.output/"LIVERY_GUIDE.txt").write_text(guide)
    print(json.dumps({"output":str(args.output),"checks":checks},indent=2))


if __name__=="__main__":
    main()
