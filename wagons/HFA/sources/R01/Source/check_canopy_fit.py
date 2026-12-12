"""Check the HFA canopy seat, loading passage and vertical removal in native geometry."""

import argparse
import hashlib
import json
from pathlib import Path

import FreeCAD as App
import Part

CANOPY = "Canopy"
LIFT_POSITIONS_MM = (0, 0.25, 0.5, 1, 2, 5, 10)
OVERLAP_LIMIT_MM3 = 1e-5
SEAT_TOLERANCE_MM = 0.001


def sha256(path):
    with path.open("rb") as content:
        return hashlib.file_digest(content, "sha256").hexdigest()


def overlap(first, second):
    if not first.BoundBox.intersect(second.BoundBox):
        return 0.0
    return first.common(second).Volume


def lift(part, height):
    shifted = part.copy()
    shifted.translate(App.Vector(0, 0, height))
    return shifted


def definitions(group):
    return {link.LinkedObject.Name for link in group.Group}


def check(doc):
    installed = definitions(doc.Installed)
    bare = definitions(doc.Bare)
    if installed - bare != {CANOPY} or bare - installed:
        raise ValueError("The installed and bare assemblies must differ only by the canopy")
    source = doc.getObject(CANOPY).Shape
    bound = source.BoundBox
    stock = {name: doc.getObject(name).Shape for name in sorted(bare)}
    hopper = stock["Hopper_and_Cradle"]
    seated_gap = source.distToShape(hopper)[0]
    if seated_gap > SEAT_TOLERANCE_MM:
        raise ValueError(f"Canopy mounting flange misses the hopper rim by {seated_gap:.8g} mm")

    lift_records = []
    for height in LIFT_POSITIONS_MM:
        moved = lift(source, height)
        volumes = {name: overlap(moved, shape) for name, shape in stock.items()}
        obstacle = max(volumes, key=volumes.__getitem__)
        if volumes[obstacle] > OVERLAP_LIMIT_MM3:
            raise ValueError(f"Canopy overlaps {obstacle} by {volumes[obstacle]:.8g} mm³ at lift {height:g} mm")
        lift_records.append({"lift_mm": height, "maximum_overlap_mm3": volumes[obstacle]})

    prism_width = 12.0
    station_checks = []
    for station in (-25.0, 0.0, 25.0):
        gauge = Part.makeBox(2, prism_width, bound.ZLength + 2,
                             App.Vector(station - 1, -prism_width / 2, bound.ZMin - 1))
        obstruction = overlap(source, gauge)
        if obstruction > OVERLAP_LIMIT_MM3:
            raise ValueError(f"Canopy obstructs the loading passage at X={station:g} mm")
        station_checks.append({"centre_x_mm": station, "solid_inside_gauge_mm3": obstruction})

    lowered = overlap(lift(source, -0.5), hopper)
    if lowered <= OVERLAP_LIMIT_MM3:
        raise ValueError("Negative fixture failed to detect a canopy lowered into the rim")

    return {
        "status": "PASS",
        "canopy": CANOPY,
        "seated_gap_mm": seated_gap,
        "lift_positions": lift_records,
        "loading_passage": {"gauge_footprint_mm": [2, prism_width], "checks": station_checks},
        "negative_control": {"status": "PASS", "lift_mm": -0.5, "hopper_overlap_mm3": lowered},
        "physical_fit_and_retention": "NOT RUN",
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("master", type=Path)
    parser.add_argument("report", type=Path)
    args = parser.parse_args()
    master_hash = sha256(args.master)
    doc = App.openDocument(str(args.master.resolve(strict=True)))
    try:
        doc.recompute()
        invalid = [obj.Name for obj in doc.Objects if {"Invalid", "Error", "Recompute"} & set(obj.State)]
        if invalid:
            raise ValueError(f"Native recompute failed for {invalid}")
        report = check(doc)
    finally:
        App.closeDocument(doc.Name)
    if sha256(args.master) != master_hash:
        raise ValueError("Fit screening changed the retained native master")
    report["master_sha256"] = master_hash
    with args.report.open("x", encoding="utf-8") as target:
        json.dump(report, target, indent=2)
        target.write("\n")


if __name__ == "__main__":
    main()
