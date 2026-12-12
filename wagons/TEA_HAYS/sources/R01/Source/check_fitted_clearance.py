"""Check assembled native part placement and interference at neutral bogie yaw."""

import argparse
import hashlib
import json
from itertools import combinations
from pathlib import Path

import FreeCAD as App

BOUNDS_KEYS = ("XMin", "YMin", "ZMin", "XMax", "YMax", "ZMax")
BOUND_TOLERANCE_MM = 1e-5
VOLUME_TOLERANCE_MM3 = 1e-5
KEY_DISPLACEMENT_MM = 0.55
CHASSIS_HALVES = ("ChassisA", "ChassisB")


def sha256(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def interference(left, right):
    if not left.BoundBox.intersect(right.BoundBox):
        return 0.0
    return left.common(right).Volume


def assert_matching_link(link):
    fitted = link.Shape
    prototype = link.LinkedObject.Shape
    drift = max(abs(getattr(fitted.BoundBox, key) - getattr(prototype.BoundBox, key)) for key in BOUNDS_KEYS)
    if drift > BOUND_TOLERANCE_MM or abs(fitted.Volume - prototype.Volume) > VOLUME_TOLERANCE_MM3:
        raise ValueError(f"{link.Name} does not present its native geometry at the nominal placement")
    return fitted


def check_fitted(doc):
    shapes = {}
    for link in doc.Fitted.Group:
        part = link.LinkedObject
        if part.ManufacturingProcess == "display":
            continue
        if part.Name in shapes:
            raise ValueError(f"Duplicate assembly instance {part.Name}")
        shapes[part.Name] = assert_matching_link(link)

    overlaps = {}
    pair_count = 0
    for (left, first), (right, second) in combinations(shapes.items(), 2):
        pair_count += 1
        volume = interference(first, second)
        if volume > VOLUME_TOLERANCE_MM3:
            overlaps[f"{left}/{right}"] = volume
    if overlaps:
        raise ValueError(f"Fitted parts interfere: {overlaps}")

    shifted_key = shapes["ChassisJoiner"].copy()
    shifted_key.translate(App.Vector(0, KEY_DISPLACEMENT_MM, 0))
    fouling = {name: interference(shifted_key, shapes[name]) for name in CHASSIS_HALVES}
    if min(fouling.values()) <= VOLUME_TOLERANCE_MM3:
        raise ValueError(f"A displaced joiner must foul both frame sockets: {fouling}")
    return {
        "fitted_parts_checked": len(shapes),
        "component_pairs_checked": pair_count,
        "fitted_penetration_mm3": overlaps,
        "negative_fixture": {
            "part": "ChassisJoiner",
            "displacement_mm": [0, KEY_DISPLACEMENT_MM, 0],
            "overlap_mm3": fouling,
            "status": "DETECTED",
        },
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("master", type=Path)
    parser.add_argument("report", type=Path)
    args = parser.parse_args()
    master = args.master.resolve(strict=True)
    digest = sha256(master)
    doc = App.openDocument(str(master))
    try:
        doc.recompute()
        problems = [obj.Name for obj in doc.Objects if {"Invalid", "Error", "Recompute"} & set(obj.State)]
        if problems:
            raise ValueError(f"Native recompute failed for {problems}")
        evidence = check_fitted(doc)
    finally:
        App.closeDocument(doc.Name)
    if sha256(master) != digest:
        raise ValueError("Native source changed during verification")
    evidence.update(status="PASS", native_sha256=digest, physical_fit="NOT RUN")
    with args.report.open("x", encoding="utf-8") as output:
        output.write(json.dumps(evidence, indent=2, sort_keys=True) + "\n")


if __name__ == "__main__":
    main()
