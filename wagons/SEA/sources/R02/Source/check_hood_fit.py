"""Screen fitted and vertically removed SEA hood assemblies and individual coils."""

import argparse
import hashlib
import json
from itertools import combinations
from pathlib import Path

import FreeCAD as App

COVER_STATES = {"Closed": "closed", "Retracted": "retracted"}
HOOD_LIFT_MM = (0, 0.25, 0.5, 1, 2, 5, 10, 20)
COIL_LIFT_MM = (0, 1, 5, 15, 25)
VOLUME_LIMIT_MM3 = 1e-4


def sha256(path):
    with path.open("rb") as content:
        return hashlib.file_digest(content, "sha256").hexdigest()


def intersection_size(first, second):
    a, b = first.BoundBox, second.BoundBox
    extents = (
        (a.XMin, a.XMax, b.XMin, b.XMax),
        (a.YMin, a.YMax, b.YMin, b.YMax),
        (a.ZMin, a.ZMax, b.ZMin, b.ZMax),
    )
    if any(min(a_max, b_max) - max(a_min, b_min) <= 1e-6 for a_min, a_max, b_min, b_max in extents):
        return 0.0
    return first.common(second).Volume


def collisions(moving, static, vertical_mm):
    found = []
    for name, original in moving.items():
        shifted = original.copy()
        shifted.translate(App.Vector(0, 0, vertical_mm))
        for obstacle, shape in static.items():
            depth = intersection_size(shifted, shape)
            if depth > VOLUME_LIMIT_MM3:
                found.append({"part": name, "obstacle": obstacle, "overlap_mm3": depth})
    return found


def require_clear(moving, static, vertical_mm, label):
    found = collisions(moving, static, vertical_mm)
    if found:
        first = max(found, key=lambda item: item["overlap_mm3"])
        raise ValueError(
            f"{label} at {vertical_mm:g} mm: {first['part']} overlaps {first['obstacle']}"
            f" by {first['overlap_mm3']:.8g} mm³"
        )


def check(doc, rows):
    parts = {row["name"]: row["group"] for row in rows if row["group"] not in {"coupon", "markings"}}
    shapes = {name: doc.getObject(name).Shape for name in parts}
    covers = {
        mode: {name for name, group in parts.items() if group == variant} | {"EndPanelA"}
        for mode, variant in COVER_STATES.items()
    }
    variant_names = covers["Closed"] | covers["Retracted"]
    base = {name: shape for name, shape in shapes.items() if name not in variant_names}
    altered = {name for name, group in parts.items() if group in {*COVER_STATES.values(), "conversion", "load"}}
    assemblies = {}
    for mode, movable in covers.items():
        selected = base | {name: shapes[name] for name in movable}
        assembly = doc.getObject(mode)
        visible_cover = {item.LinkedObject.Name for item in assembly.Group} & variant_names
        if visible_cover != movable:
            raise ValueError(f"{mode} includes the wrong hood, hoop or end-panel inventory")
        tested = 0
        maximum = 0.0
        for first, second in combinations(selected, 2):
            if first not in altered and second not in altered:
                continue
            tested += 1
            volume = intersection_size(selected[first], selected[second])
            if volume > VOLUME_LIMIT_MM3:
                raise ValueError(f"{mode}: {first} overlaps {second} by {volume:.8g} mm³")
            maximum = max(maximum, volume)
        moving = {name: shapes[name] for name in movable}
        for lift in HOOD_LIFT_MM:
            require_clear(moving, base, lift, f"{mode} complete hood")
        assemblies[mode] = {
            "candidate_pairs_checked": tested,
            "maximum_volume_overlap_mm3": maximum,
            "moving_parts": sorted(movable),
            "clear_hood_lift_positions_mm": list(HOOD_LIFT_MM),
        }

    if {item.LinkedObject.Name for item in doc.Open_Deck.Group} & variant_names:
        raise ValueError("The open-deck view contains hood assembly geometry")

    coil_names = sorted(name for name, group in parts.items() if group == "load")
    if len(coil_names) != 6:
        raise ValueError("Expected six removable rod coils")
    for name in coil_names:
        stationary = {other: shape for other, shape in base.items() if other != name}
        moving = {name: shapes[name]}
        for lift in COIL_LIFT_MM:
            require_clear(moving, stationary, lift, f"{name} with hood removed")

    dropped = collisions({"HoodClosed": shapes["HoodClosed"]}, base, -0.25)
    if not {"RunnerL", "RunnerR"} <= {item["obstacle"] for item in dropped}:
        raise ValueError("Negative control failed to detect a hood shifted into both runner bases")

    return {
        "status": "PASS",
        "assemblies": assemblies,
        "coil_removal": {
            "parts": coil_names,
            "clear_lift_positions_mm": list(COIL_LIFT_MM),
            "scope": "Each coil lifted separately with the hood removed and the other five coils seated.",
        },
        "negative_control": {"status": "PASS", "offset_mm": -0.25, "detected": dropped},
        "functional_sliding_and_physical_fit": "NOT RUN",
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
        raise ValueError("Fit screening changed the retained native master")
    report.update({"master_sha256": master_hash, "census_sha256": sha256(args.census)})
    with args.report.open("x", encoding="utf-8") as target:
        json.dump(report, target, indent=2)
        target.write("\n")


if __name__ == "__main__":
    main()
