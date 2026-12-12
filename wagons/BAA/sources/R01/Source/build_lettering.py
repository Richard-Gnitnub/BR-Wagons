#!/usr/bin/env python3
"""Generate the legible markings from Jamerail HBR11-013 as 1:76.2 SVG paths."""
import argparse
import csv
import json
from pathlib import Path
from xml.sax.saxutils import escape

import cairo

FONT = "Nimbus Sans Narrow"
PHOTO = "https://www.flickr.com/photos/95430950@N07/50806753276/"
DECALS = [
    ("TOPS panel", (("BAA", .86, 0.0), ("900276", .86, 2.21))),
    ("Shunting warning", (("NOT TO BE", .58, 0.0), ("LOOSE SHUNTED", .58, .77))),
]

def fmt(value):
    return f"{value:.5f}".rstrip("0").rstrip(".")

def make_outline(text, height):
    surface = cairo.RecordingSurface(cairo.CONTENT_COLOR_ALPHA, None)
    context = cairo.Context(surface)
    context.select_font_face(FONT, cairo.FONT_SLANT_NORMAL, cairo.FONT_WEIGHT_BOLD)
    context.set_font_size(100)
    context.move_to(0, 0)
    context.text_path(text)
    x0, y0, x1, y1 = context.path_extents()
    factor = height / (y1 - y0)

    def coordinate(index, value):
        return fmt((value - (x0, y0)[index % 2]) * factor)

    commands = {cairo.PATH_MOVE_TO: "M", cairo.PATH_LINE_TO: "L",
                cairo.PATH_CURVE_TO: "C", cairo.PATH_CLOSE_PATH: "Z"}
    outline = " ".join(commands[command] + " ".join(coordinate(i, v) for i, v in enumerate(data))
                       for command, data in context.copy_path())
    return outline, (x1 - x0) * factor

def render(path, preview):
    elements = [
        '<title>BR BAA 900276 readable markings at 1:76.2</title>',
        '<desc>White vector decals for the photographed side. The central TOPS line was illegible and is left open.</desc>',
    ]
    if preview:
        elements += [
            '<rect width="39" height="23" fill="#25292c"/>',
            '<path d="M2 21h10" fill="none" stroke="#cabdb1" stroke-width=".12"/>',
            '<text x="13" y="21.35" fill="white" font-size="1.1" font-family="sans-serif">10 mm proof rule</text>',
        ]
    for (name, rows), y in zip(DECALS, (5.2, 14.4)):
        if preview:
            elements.append(f'<text x="2" y="{fmt(y - 1.4)}" fill="white" font-size="1.2" font-family="sans-serif">{escape(name)} · photographed side</text>')
        elements.append(f'<g fill="#ffffff" aria-label="{escape(name)}">')
        shapes = [(make_outline(text, height), offset) for text, height, offset in rows]
        width = max(w for (_, w), _ in shapes)
        for left in (2, 4 + width, 6 + 2 * width):
            for (outline, outline_w), offset in shapes:
                centre = 0 if name == "TOPS panel" else (width - outline_w) / 2
                x = fmt(left + centre)
                elements.append(f'<path d="{outline}" transform="translate({x} {fmt(y + offset)})"/>')
        elements.append("</g>")
    body = "\n  ".join(elements)
    path.write_text(f'<svg xmlns="http://www.w3.org/2000/svg" width="39mm" height="23mm" viewBox="0 0 39 23">\n  {body}\n</svg>\n',
                    encoding="utf-8")

def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("directory", type=Path)
    parser.add_argument("--tops-x", type=float, default=-3.65)
    parser.add_argument("--tops-z", type=float, default=11.10)
    parser.add_argument("--warning-x", type=float, default=18.80)
    parser.add_argument("--warning-z", type=float, default=11.65)
    parser.add_argument("--qa", type=Path)
    args = parser.parse_args()
    args.directory.mkdir(parents=True, exist_ok=True)
    render(args.directory / "BAA_900276_White_Artwork.svg", preview=False)
    render(args.directory / "BAA_900276_Artwork_Proof.svg", preview=True)
    with (args.directory / "Lettering_Placement.csv").open("w", newline="", encoding="utf-8") as out:
        writer = csv.writer(out)
        writer.writerow(["marking", "readable_text", "glyph_height_mm", "view", "x_mm", "z_mm", "source", "evidence"])
        writer.writerow(["TOPS panel", "BAA / [unreadable] / 900276", ".86", "-Y",
                         args.tops_x, args.tops_z, PHOTO, "Visible wording and row order. Inferred registration point and glyph sizes."])
        writer.writerow(["Shunting warning", "NOT TO BE / LOOSE SHUNTED", ".58", "-Y",
                         args.warning_x,args.warning_z,PHOTO,"Visible wording. Inferred centre and character height."])
    (args.directory / "Placement_Guide.txt").write_text(
        "BR BAA 900276 - OO LETTERING\n\n"
        "Print the proof SVG at 100% and measure the 10 mm rule. The white artwork contains "
        "opaque white vector paths for a white transfer service. Trial the artwork on an "
        "offcut with the intended colour and finish.\n\n"
        "The photographed side corresponds to −Y in CAD. The TOPS panel is centred near "
        f"X {args.tops_x:.2f} / Z {args.tops_z:.2f} mm. Align BAA above 900276 and leave the "
        "unreadable middle line open. The separate shunting label centres near "
        f"X {args.warning_x:.2f} / Z {args.warning_z:.2f} mm. The CSV gives these observed-side "
        "modelling positions. Opposite-side lettering and end marks remain unresolved.\n\n"
        "Outlines use Nimbus Sans Narrow Bold as a condensed layout candidate. "
        "Nominal stroke shape and size remain subject to photo resolution and physical transfer behaviour.\n",
        encoding="utf-8")
    if args.qa:
        args.qa.write_text(json.dumps({
          "path_and_units": "PASS",
          "photo_transcription": [
            {"status": "PASS", "readable": ["BAA", "900276", "NOT TO BE", "LOOSE SHUNTED"], "source": PHOTO},
            {"status": "NOT RUN", "scope": "Unreadable TOPS middle line. Opposite side and end markings."},
          ],
          "transfer_and_paint_trial": "NOT RUN"
        },indent=2)+"\n", encoding="utf-8")

if __name__ == "__main__":
    main()
