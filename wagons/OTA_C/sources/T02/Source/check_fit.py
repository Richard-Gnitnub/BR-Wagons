"""Check the new OTA's fitted parts and sampled longitudinal rocker movement."""

import argparse
import hashlib
import json
from itertools import combinations
from pathlib import Path

import FreeCAD as App

OVERLAP_LIMIT = 1e-5
ROCKER_ANGLES = (-2, -1.5, -1, -0.5, 0, 0.5, 1, 1.5, 2)


def overlap(first, second):
    if first.BoundBox.intersect(second.BoundBox):
        return first.common(second).Volume
    return 0.0


def check_pairs(pairs):
    conflicts, measured = [], 0
    for first, shape, second, other in pairs:
        measured += 1
        volume = overlap(shape, other)
        if volume > OVERLAP_LIMIT:
            conflicts.append({"left": first, "right": second, "overlap_mm3": volume,
                              "bounds": str(shape.common(other).BoundBox)})
    return {"pair_count": measured, "conflicts": conflicts}


def rocker_screen(doc, items):
    pivot = App.Vector(float(doc.Parameters.Wheelbase) / 2, 0,
                       float(doc.UnderframeParameters.RockerAxisZ))
    moving = {name: items[name] for name in ("RockingCarrier", "WheelsetReferenceB")}
    fixed = {name: shape for name, shape in items.items() if name not in moving}
    results = {}
    for degrees in ROCKER_ANGLES:
        posed = {}
        for name, shape in moving.items():
            rotated = shape.copy()
            rotated.rotate(pivot, App.Vector(1, 0, 0), degrees)
            posed[name] = rotated
        results[str(degrees)] = check_pairs(
            (name, shape, other_name, other)
            for name, shape in posed.items() for other_name, other in fixed.items()
        )
    return results


def dimensions(doc, items):
    bbox = {name: item.optimalBoundingBox(False, False) for name, item in items.items()}
    head_left = doc.HeadstockBeamA.Shape.optimalBoundingBox(False, False)
    head_right = doc.HeadstockBeamB.Shape.optimalBoundingBox(False, False)
    actual = {
        "over_buffers": max(value.XMax for key, value in bbox.items() if key.startswith("HydraulicBuffer"))
        - min(value.XMin for key, value in bbox.items() if key.startswith("HydraulicBuffer")),
        "over_headstocks": head_right.XMax - head_left.XMin,
        "wheelbase": bbox["WheelsetReferenceB"].Center.x - bbox["WheelsetReferenceA"].Center.x,
        "floor_above_rail": bbox["TimberFloorInsertBody"].ZMax,
        "end_height": bbox["OTAEndA"].ZMax,
        "over_stake_sockets": bbox["OTASideFurnitureRight"].YMax - bbox["OTASideFurnitureLeft"].YMin,
    }
    full_size = {key: value for key, value in zip(actual, (11490, 10450, 6320, 1288, 3658, 2621), strict=True)}
    results = {}
    for name, value in actual.items():
        expected = full_size[name] / 76.2
        results[name] = {"measured_mm": value, "expected_mm": expected,
                         "pass": abs(value - expected) <= 0.02}
    return results


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("master", type=Path)
    parser.add_argument("report", type=Path)
    args = parser.parse_args()
    signature = hashlib.sha256(args.master.read_bytes()).hexdigest()
    doc = App.openDocument(str(args.master.resolve(strict=True)))
    try:
        doc.recompute()
        expected_view = {"FittedView", *(link.Name for link in doc.FittedView.Group)}
        shown = {obj.Name for obj in doc.Objects if "Visibility" in obj.PropertiesList and obj.Visibility}
        opening = {"status": "PASS" if shown == expected_view else "FAIL",
                   "visible_fitted_instances": len(shown - {"FittedView"}),
                   "unexpected": sorted(shown - expected_view), "missing": sorted(expected_view - shown)}
        items = {link.LinkedObject.Name: link.Shape for link in doc.FittedView.Group}
        nominal = check_pairs((a, first, b, second) for (a, first), (b, second) in combinations(items.items(), 2))
        sweep = rocker_screen(doc, items)
        datums = dimensions(doc, items)
        shifted = items["OTAStakeLeft05"].copy()
        shifted.translate(App.Vector(0, -0.25, 0))
        fixture = overlap(shifted, items["OTASideFurnitureLeft"])
        detected = fixture > 0.01
    finally:
        App.closeDocument(doc.Name)
    if hashlib.sha256(args.master.read_bytes()).hexdigest() != signature:
        raise ValueError("Fit check modified the saved model")
    passed = (opening["status"] == "PASS" and not nominal["conflicts"] and all(not item["conflicts"] for item in sweep.values())
              and all(item["pass"] for item in datums.values()) and detected)
    report = {
        "status": "PASS" if passed else "FAIL", "master_sha256": signature, "nominal": nominal,
        "rocker": sweep, "diagram_dimensions": datums, "physical_trials": "NOT RUN",
        "opening_visibility": opening,
        "fixture": {"displaced_stake_mm": 0.25, "overlap_mm3": fixture, "detected": detected},
    }
    args.report.write_text(json.dumps(report, indent=2) + "\n")
    print(f"{report['status']}: {nominal['pair_count']} fitted pairs")
    return 0 if passed else 1


if __name__ == "__main__":
    raise SystemExit(main())
