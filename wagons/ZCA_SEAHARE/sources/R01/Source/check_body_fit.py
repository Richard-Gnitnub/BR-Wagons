"""Check the fixed printed sides and plain cargo floor in the fitted Seahare."""

import argparse
import hashlib
import json
from pathlib import Path

import FreeCAD as App
import Part

SIDE_NAMES = ("FixedSideL", "FixedSideR")
SUPPORT_NAMES = ("DeckSolebarAssembly", "FixedEndA", "FixedEndB")
VOLUME_TOLERANCE_MM3 = 1e-5
HEIGHT_TOLERANCE_MM = 2e-5
FLOOR_GAUGE_MM = (120.0, 28.0, 0.5)
FLOOR_GAUGE_LIFT_MM = 0.02


def sha256(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def interference(shape, other):
    if not shape.BoundBox.intersect(other.BoundBox):
        return 0.0
    return shape.common(other).Volume


def assembly_shapes(doc):
    group = doc.getObject("Fitted")
    if group is None:
        raise ValueError("Missing fitted arrangement")
    return {item.LinkedObject.Name: item.Shape for item in group.Group}


def check_sides(shapes):
    supports = {name: shapes[name] for name in SUPPORT_NAMES}
    checks = {}
    if interference(*(shapes[name] for name in SIDE_NAMES)) > VOLUME_TOLERANCE_MM3:
        raise ValueError("The fixed sides intersect one another")
    for name in SIDE_NAMES:
        side = shapes[name]
        if not side.isValid() or len(side.Solids) != 1:
            raise ValueError(f"{name} must remain one valid connected printable side")
        overlaps = {part: interference(side, shape) for part, shape in supports.items()}
        if max(overlaps.values()) > VOLUME_TOLERANCE_MM3:
            raise ValueError(f"{name} fouls the fitted deck or ends: {overlaps}")
        checks[name] = {
            "overlaps_mm3": overlaps,
            "gaps_mm": {part: side.distToShape(shape)[0] for part, shape in supports.items()},
        }

    lowered = shapes[SIDE_NAMES[0]].copy()
    lowered.translate(App.Vector(0, 0, -1.0))
    fouled = interference(lowered, supports["DeckSolebarAssembly"])
    if fouled <= VOLUME_TOLERANCE_MM3:
        raise ValueError("Negative fixture failed to detect a lowered side")
    return checks, {"lowering_mm": 1.0, "deck_overlap_mm3": fouled, "status": "DETECTED"}


def check_floor(shapes):
    floor_top = shapes["DeckSolebarAssembly"].BoundBox.ZMax
    plug_offsets = {}
    for name in ("DeckPlugA", "DeckPlugB"):
        offset = shapes[name].BoundBox.ZMax - floor_top
        if abs(offset) > HEIGHT_TOLERANCE_MM:
            raise ValueError(f"{name} is {offset:g} mm away from the floor plane")
        plug_offsets[name] = offset

    length, width, height = FLOOR_GAUGE_MM
    gauge = Part.makeBox(
        length, width, height,
        App.Vector(-length / 2, -width / 2, floor_top + FLOOR_GAUGE_LIFT_MM),
    )
    obstructions = {name: volume for name, shape in shapes.items()
                    if (volume := interference(gauge, shape)) > VOLUME_TOLERANCE_MM3}
    if obstructions:
        raise ValueError(f"Cargo floor gauge is obstructed: {obstructions}")
    return {
        "floor_top_mm_from_rail": floor_top,
        "plug_offsets_mm": plug_offsets,
        "gauge_mm": list(FLOOR_GAUGE_MM),
        "gauge_lift_mm": FLOOR_GAUGE_LIFT_MM,
        "gauge_clear": True,
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("master", type=Path)
    parser.add_argument("report", type=Path)
    args = parser.parse_args()
    before = sha256(args.master)
    doc = App.openDocument(str(args.master.resolve(strict=True)))
    try:
        doc.recompute()
        problems = [obj.Name for obj in doc.Objects if {"Invalid", "Error", "Recompute"} & set(obj.State)]
        if problems:
            raise ValueError(f"Native recompute failed for {problems}")
        shapes = assembly_shapes(doc)
        sides, negative = check_sides(shapes)
        floor = check_floor(shapes)
    finally:
        App.closeDocument(doc.Name)
    if sha256(args.master) != before:
        raise ValueError("The verification changed the native source bytes")
    report = {
        "status": "PASS",
        "master_sha256": before,
        "seated_sides": sides,
        "plain_floor": floor,
        "negative_fixture": negative,
        "physical_fit": "NOT RUN",
    }
    with args.report.open("x", encoding="utf-8") as target:
        target.write(json.dumps(report, indent=2, sort_keys=True) + "\n")


if __name__ == "__main__":
    main()
