#!/usr/bin/env python3
"""Generate optional BDA 950423 identity-only OO transfers and a scale proof."""
from __future__ import annotations

import argparse
import csv
from pathlib import Path
from xml.sax.saxutils import escape

import cairo


FONT = "Nimbus Sans Narrow"
SOURCE = "https://www.ltsv.com/downloads/w_profile_025.pdf"
CAP_MM = .85
LINE_MM = 1.02
TITLE = "BDA 950423 • OO identity candidate"
WIDTH_MM = 37
HEIGHT_MM = 16


def number(value) -> str:
    return f"{value:.5f}".rstrip("0").rstrip(".")


def glyph_outline(text: str) -> tuple[str, float]:
    surface = cairo.RecordingSurface(cairo.CONTENT_COLOR_ALPHA, None)
    context = cairo.Context(surface)
    context.select_font_face(FONT, cairo.FONT_SLANT_NORMAL, cairo.FONT_WEIGHT_BOLD)
    context.set_font_size(100)
    context.move_to(0, 0)
    context.text_path(text)
    x0, y0, x1, y1 = context.path_extents()
    factor = CAP_MM / (y1 - y0)
    commands = {cairo.PATH_MOVE_TO: "M", cairo.PATH_LINE_TO: "L",
                cairo.PATH_CURVE_TO: "C", cairo.PATH_CLOSE_PATH: "Z"}
    pieces = []
    for command, points in context.copy_path():
        coordinates = [number((point - (x0, y0)[i % 2]) * factor)
                       for i, point in enumerate(points)]
        pieces.append(commands[command] + " ".join(coordinates))
    return " ".join(pieces), (x1 - x0) * factor


def render(path: Path, proof: bool) -> float:
    outlines = [glyph_outline("BDA"), glyph_outline("950423")]
    width = max(width for _, width in outlines)
    lines = [
        f"<title>{escape(TITLE)}</title>",
        "<desc>Optional white vector lettering. Class and number follow the LTSV photo caption. "
        "The on-wagon font, line arrangement and exact position are provisional.</desc>",
    ]
    if proof:
        lines += [
            '<rect width="37" height="16" fill="#57322f"/>',
            '<text x="2.5" y="3.4" font-size="1.6" font-family="sans-serif" fill="white">BDA 950423 • 1:76.2</text>',
            '<text x="2.5" y="5.1" font-size="1.05" font-family="sans-serif" fill="white">Optional identity lettering</text>',
            '<path d="M2.5 13.1v-1.35m0 .675h10m0 .675v-1.35" fill="none" stroke="white" stroke-width=".12"/>',
            '<text x="13.5" y="12.8" font-size="1.05" font-family="sans-serif" fill="white">10 mm at actual size</text>',
        ]
    for index, left in enumerate((2.5, 10.5, 18.5, 26.5), 1):
        lines.append(f'<g fill="#ffffff" aria-label="BDA 950423 transfer {index}">')
        for i, (outline, gly_width) in enumerate(outlines):
            x = left + (width - gly_width) / 2
            y = 7.55 + LINE_MM * i
            lines.append(f'<path d="{outline}" transform="translate({number(x)} {number(y)})"/>')
        lines.append("</g>")
    artwork = f'<svg xmlns="http://www.w3.org/2000/svg" width="{WIDTH_MM}mm" height="{HEIGHT_MM}mm" viewBox="0 0 {WIDTH_MM} {HEIGHT_MM}">\n'
    artwork += "\n".join(lines) + "\n</svg>\n"
    path.write_text(artwork, encoding="utf-8")
    return width


def build(directory: Path, x_minus: float, x_plus: float, y: float, z: float) -> None:
    directory.mkdir(parents=True, exist_ok=True)
    width = render(directory / "BR_BDA_R01_White_Identity_Transfers.svg", proof=False)
    render(directory / "BR_BDA_R01_Identity_Scale_Proof.svg", proof=True)
    with (directory / "BR_BDA_R01_Identity_Placement.csv").open("w", encoding="utf-8", newline="") as f:
        writer = csv.writer(f)
        writer.writerow(["face", "lettering", "x_centre_mm", "y_face_mm", "z_number_baseline_mm",
                         "z_class_baseline_mm", "cap_height_mm", "evidence", "source"])
        writer.writerow(["-Y", "BDA / 950423", f"{x_minus:.2f}", f"{-y:.2f}", f"{z:.2f}",
                         f"{z + LINE_MM:.2f}", f"{CAP_MM:.2f}", "Candidate registration and layout", SOURCE])
        writer.writerow(["+Y", "BDA / 950423", f"{x_plus:.2f}", f"{y:.2f}", f"{z:.2f}",
                         f"{z + LINE_MM:.2f}", f"{CAP_MM:.2f}", "Inferred and mirrored placement", SOURCE])
    (directory / "BR_BDA_R01_Identity_Notes.txt").write_text(
        "BR BDA R01 — Identity lettering\n\n"
        "Print the scale proof at 100% and measure the 10 mm rule. The separate transfer "
        "SVG contains four sets of solid white paths on a transparent background. "
        "Use a printer or transfer service that prints white. Test on matching painted stock.\n\n"
        "The LTSV caption gives BDA 950423. The dated photograph has insufficient detail "
        "to confirm the exact panel text, registration, typeface or paint code. Treat "
        "the two-line arrangement and the positions in the CSV as modelling candidates. "
        "Leave small unreadable legends off. The finished block measures "
        f"approximately {width:.2f} mm wide and {CAP_MM + LINE_MM:.2f} mm high.\n\n"
        f"The vector paths use {FONT} Bold. Source {SOURCE}\n",
        encoding="utf-8",
    )


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("directory", type=Path)
    parser.add_argument("--x-minus", type=float, required=True)
    parser.add_argument("--x-plus", type=float, required=True)
    parser.add_argument("--y", type=float, required=True)
    parser.add_argument("--z", type=float, required=True)
    args = parser.parse_args()
    build(args.directory, args.x_minus, args.x_plus, args.y, args.z)


if __name__ == "__main__":
    main()
