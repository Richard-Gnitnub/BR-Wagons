"""Screen the three alternative Pike loads and six dropsides in native geometry."""

import argparse
import hashlib
import json
from pathlib import Path

import FreeCAD as App

LOADS = {
    "Ballast": "BallastFormer",
    "Spoil": "SpoilFormer",
    "Sleepers": "SleeperLoad",
}
LOAD_STOPS_MM = (0, 0.25, 0.5, 1, 2, 5, 10, 20)
DOOR_STOPS_MM = LOAD_STOPS_MM[1:]
OVERLAP_LIMIT_MM3 = 1e-5


def sha256(path):
    with path.open("rb") as content:
        return hashlib.file_digest(content, "sha256").hexdigest()


def overlaps(part, offset, obstacles):
    moved = part.copy()
    moved.translate(App.Vector(0, 0, offset))
    box = moved.BoundBox
    collisions = {}
    for name, shape in obstacles.items():
        if box.intersect(shape.BoundBox):
            volume = moved.common(shape).Volume
            if volume > OVERLAP_LIMIT_MM3:
                collisions[name] = volume
    return collisions


def require_clear(part, mode, offset, obstacles):
    collisions = overlaps(part, offset, obstacles)
    if collisions:
        name = max(collisions, key=collisions.__getitem__)
        raise ValueError(f"{mode} overlaps {name} at lift {offset:g} mm by {collisions[name]:.8g} mm³")


def check(doc, rows):
    fixed_shape_rows = [row for row in rows if row["group"] not in {"coupon", "markings"}
                        and row["process"] != "display" and row["name"] not in LOADS.values()]
    fixed = {row["name"]: doc.getObject(row["name"]).Shape for row in fixed_shape_rows}
    load_results = {}
    for mode, load in LOADS.items():
        part = doc.getObject(load).Shape
        loaded = {item.LinkedObject.Name for item in doc.getObject(mode).Group}
        actual_loads = loaded.intersection(LOADS.values())
        if actual_loads != {load}:
            raise ValueError(f"{mode} has the wrong optional load inventory: {sorted(actual_loads)}")
        for lift in LOAD_STOPS_MM:
            require_clear(part, mode, lift, fixed)
        load_results[mode] = {"part": load, "clear_lift_positions_mm": list(LOAD_STOPS_MM)}

    try:
        require_clear(doc.getObject(LOADS["Ballast"]).Shape, "Ballast", -0.20, fixed)
    except ValueError as error:
        if "Ballast overlaps DeckSolebarAssembly" not in str(error):
            raise
        fixture = {"status": "PASS", "offset_mm": -0.20, "diagnosis": str(error)}
    else:
        raise ValueError("Negative fit fixture accepted a ballast tray shifted into the deck")

    door_results = []
    for hand in "LR":
        for bay in range(1, 4):
            name = f"Dropside{hand}{bay}"
            obstacles = {other: shape for other, shape in fixed.items() if other != name}
            for lift in DOOR_STOPS_MM:
                collisions = overlaps(fixed[name], lift, obstacles)
                door_results.append({"door": name, "lift_mm": lift, "overlap_mm3": collisions})
    return {
        "status": "PASS",
        "load_scope": "Each insert was screened independently with the doors closed and all other loads absent.",
        "fixed_solid_definitions": len(fixed),
        "loads": load_results,
        "negative_load_fixture": fixture,
        "door_investigation": {
            "scope": "Vertical translation only. Door operation remains outside the candidate scope.",
            "samples": len(door_results),
            "obstructed_samples": sum(bool(row["overlap_mm3"]) for row in door_results),
            "results": door_results,
        },
        "physical_fit_and_retention": "NOT RUN",
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("master", type=Path)
    parser.add_argument("census", type=Path)
    parser.add_argument("report", type=Path)
    args = parser.parse_args()
    master_hash = sha256(args.master)
    rows = json.loads(args.census.read_text(encoding="utf-8"))
    doc = App.openDocument(str(args.master.resolve(strict=True)))
    try:
        doc.recompute()
        invalid = [obj.Name for obj in doc.Objects if {"Invalid", "Error", "Recompute"} & set(obj.State)]
        if invalid:
            raise ValueError(f"Native recompute failed for {invalid}")
        report = check(doc, rows)
    finally:
        App.closeDocument(doc.Name)
    if sha256(args.master) != master_hash:
        raise ValueError("Load screening changed the retained native master")
    report.update({"master_sha256": master_hash, "census_sha256": sha256(args.census)})
    with args.report.open("x", encoding="utf-8") as target:
        json.dump(report, target, indent=2)
        target.write("\n")


if __name__ == "__main__":
    main()
