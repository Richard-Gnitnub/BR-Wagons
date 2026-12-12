"""Compare two fresh Seahare native builds as persisted geometry and link arrangements."""

import argparse
import hashlib
import json
from pathlib import Path

import FreeCAD as App

AXES = ("XMin", "YMin", "ZMin", "XMax", "YMax", "ZMax")
STATES = ("Fitted", "Exploded", "Fit_Coupons")


def require(condition, message):
    if not condition:
        raise ValueError(message)


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def analyse(doc):
    doc.recompute()
    require(not [part.Name for part in doc.Objects if {"Invalid", "Error", "Recompute"} & set(part.State)],
            "Reopened standalone candidate has invalid objects")
    parts = {part.Name: part.Shape for part in doc.Objects if "ManufacturingProcess" in part.PropertiesList}
    groups = {}
    for state in STATES:
        group = doc.getObject(state)
        groups[state] = {
            link.Name: (link.LinkedObject.Name, link.LinkTransform,
                        tuple(link.LinkPlacement.Base), tuple(link.LinkPlacement.Rotation.Q)) for link in group.Group
        }
    return parts, groups


def compare(before, after):
    parts_a, groups_a = analyse(before)
    parts_b, groups_b = analyse(after)
    require(before.Uid == after.Uid and before.Id == after.Id, "Portable model identity changed between builds")
    require(parts_a.keys() == parts_b.keys(), "Classified definitions differ")
    require(groups_a == groups_b, "Persisted link placements differ")
    first = {obj.Name: obj.TypeId for obj in before.Objects}
    second = {obj.Name: obj.TypeId for obj in after.Objects}
    require(first == second, "Native object inventory differs")
    max_bounds = max_volume = max_common_delta = 0.0
    for name, original in parts_a.items():
        fresh = parts_b[name]
        require(original.isValid() and fresh.isValid(), f"{name}: invalid persisted geometry")
        require(len(original.Solids) == len(fresh.Solids), f"{name}: solid count differs")
        bounds = max(abs(getattr(original.BoundBox, axis) - getattr(fresh.BoundBox, axis)) for axis in AXES)
        volume = abs(original.Volume - fresh.Volume)
        common = original.common(fresh).Volume
        delta = abs(original.Volume - common) + abs(fresh.Volume - common)
        require(bounds < 1e-6 and volume < 1e-5 and delta < 1e-5, f"{name}: saved geometry differs")
        max_bounds = max(max_bounds, bounds)
        max_volume = max(max_volume, volume)
        max_common_delta = max(max_common_delta, delta)
    return {
        "native_objects": len(first),
        "classified_definitions": len(parts_a),
        "links_by_presentation": {state: len(links) for state, links in groups_a.items()},
        "max_bounds_delta_mm": max_bounds,
        "max_volume_delta_mm3": max_volume,
        "max_common_volume_complement_mm3": max_common_delta,
        "placement_delta": "all link reference types, rotation quaternions and translations match exactly",
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("canonical", type=Path)
    parser.add_argument("rebuilt", type=Path)
    parser.add_argument("report", type=Path)
    args = parser.parse_args()
    paths = [args.canonical.resolve(), args.rebuilt.resolve()]
    require(paths[0] != paths[1], "Use two independently produced files")
    hashes = [digest(path) for path in paths]
    first = App.openDocument(str(paths[0]))
    try:
        second = App.openDocument(str(paths[1]))
        try:
            measurements = compare(first, second)
        finally:
            App.closeDocument(second.Name)
    finally:
        App.closeDocument(first.Name)
    require([digest(path) for path in paths] == hashes, "The comparison modified a candidate")
    report = {"status": "PASS", "canonical_sha256": hashes[0], "independent_rebuild_sha256": hashes[1],
              "runtime": list(App.Version()), "geometry": measurements}
    with args.report.open("x", encoding="utf-8") as stream:
        json.dump(report, stream, indent=2)
        stream.write("\n")


if __name__ == "__main__":
    main()
