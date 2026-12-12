#!/usr/bin/env python3
"""Reopen BR SKA R01 and check the native datums used by its running assessment."""

from argparse import ArgumentParser
from hashlib import sha256
import json
import math
from pathlib import Path

import FreeCAD as App


PROJECT = Path(__file__).resolve().parents[1]
ENDS = ("A", "B")
VOLUME_TOLERANCE_MM3 = 1e-5
DATUM_TOLERANCE_MM = 2e-5


def fingerprint(path):
    return sha256(path.read_bytes()).hexdigest()


def expected(values, scalar):
    return all(math.isclose(value, scalar, abs_tol=DATUM_TOLERANCE_MM, rel_tol=0)
               for value in values)


def get(document, name):
    obj = document.getObject(name)
    if obj is None or (hasattr(obj, "Shape") and obj.Shape.isNull()):
        raise ValueError(f"Missing native object or geometry: {name}")
    return obj


def solid(document, name):
    return get(document, name).Shape


def plan_envelope(obstacles):
    length = {name: max(abs(box.XMin), abs(box.XMax)) for name, _, box in obstacles}
    width = {name: max(abs(box.YMin), abs(box.YMax)) for name, _, box in obstacles}
    length_part = max(length, key=length.get)
    width_part = max(width, key=width.get)
    return {
        "half_length_mm": length[length_part],
        "half_length_governing_part": length_part,
        "half_width_mm": width[width_part],
        "half_width_governing_part": width_part,
    }


def datum_readback(document, obstacles, empty_names):
    buffers = {(end, side): solid(document, "Buffer" + end + side).BoundBox
               for end in ENDS for side in "LR"}
    gauges = [solid(document, "CouplerGauge" + end) for end in ENDS]
    extents = [-min(b.XMin for b in buffers.values()), max(b.XMax for b in buffers.values())]
    gauge_extents = [-gauges[0].BoundBox.XMin, gauges[1].BoundBox.XMax]
    fixed = [entry for entry in obstacles if not entry[0].startswith("Buffer")]
    axles = [solid(document, "Wheelset" + end).BoundBox.Center for end in ENDS]
    pivots = [get(document, "PocketCarrier" + end).Placement.Base for end in ENDS]
    native_yaw = get(document, "Dims").CouplerYaw
    return {
        "support_span_mm": abs(axles[1].x - axles[0].x),
        "axle_centreline_positions_mm": [[axle.x, axle.y] for axle in axles],
        "body_plan_envelope_mm": {
            "empty": plan_envelope([entry for entry in fixed if entry[0] in empty_names]),
            "loaded": plan_envelope(fixed),
        },
        "buffer_face_x_mm": extents,
        "buffer_face_x_by_end_mm": {end: [abs(buffers[end, side].Center.x) + buffers[end, side].XLength / 2
                                            for side in "LR"] for end in ENDS},
        "buffer_spacing_mm": [abs(buffers[end, "L"].Center.y - buffers[end, "R"].Center.y) for end in ENDS],
        "buffer_y_centre_mm": [(buffers[end, "L"].Center.y + buffers[end, "R"].Center.y) / 2 for end in ENDS],
        "buffer_heights_mm": [b.Center.z for b in buffers.values()],
        "buffer_head_diameters_mm": [b.YLength for b in buffers.values()],
        "coupler_pivot_x_mm": [abs(pivot.x) for pivot in pivots],
        "coupler_pivot_y_mm": [pivot.y for pivot in pivots],
        "coupler_gauge_pivot_error_mm": [
            (get(document, "CouplerGauge" + end).Placement.Base - pivot).Length
            for end, pivot in zip(ENDS, pivots, strict=True)
        ],
        "coupler_face_offset_mm": [gauge - buffer for gauge, buffer in zip(gauge_extents, extents, strict=True)],
        "coupler_gauge_solid_counts": [len(gauge.Solids) for gauge in gauges],
        "coupler_gauges_neutral": abs(float(getattr(native_yaw, "Value", native_yaw))) < DATUM_TOLERANCE_MM,
    }


def overlaps(one, two):
    return (one.XMax >= two.XMin and two.XMax >= one.XMin
            and one.YMax >= two.YMin and two.YMax >= one.YMin
            and one.ZMax >= two.ZMin and two.ZMax >= one.ZMin)


def check_adjustment(document, limit, axis):
    sheet = get(document, "Dims")
    yaw_cell = sheet.getCellFromAlias("CouplerYaw")
    original = sheet.getContents(yaw_cell)
    try:
        for yaw in (-limit, limit):
            sheet.set(yaw_cell, str(yaw))
            document.recompute()
            expected_direction = App.Rotation(axis, yaw).multVec(App.Vector(1, 0, 0))
            for stem in ("PocketCarrier", "CouplerGauge"):
                for end in ENDS:
                    current = get(document, stem + end)
                    direction = current.Placement.Rotation.multVec(App.Vector(1, 0, 0))
                    if (direction - expected_direction).Length > 1e-6:
                        return False
    finally:
        sheet.set(yaw_cell, original)
        document.recompute()
    return True


def sweep(document, obstacles, limit):
    axis = App.Vector(0, 0, 1)
    samples = []
    for end in ENDS:
        pocket = get(document, "PocketCarrier" + end)
        gauge = solid(document, "CouplerGauge" + end)
        pivot = pocket.Placement.Base
        baseline = pocket.Shape, gauge
        seating = pocket.Shape.common(gauge).Volume
        for yaw in range(-limit, limit + 1):
            clashes = {}
            if seating > VOLUME_TOLERANCE_MM3:
                clashes["gauge/pocket"] = seating
            tested = 0
            for moving_name, shape in zip(("pocket", "gauge"), baseline, strict=True):
                moved = shape.copy()
                moved.rotate(pivot, axis, yaw)
                moved_box = moved.BoundBox
                for fixed_name, obstacle, box in obstacles:
                    if overlaps(moved_box, box):
                        tested += 1
                        volume = moved.common(obstacle).Volume
                        if volume > VOLUME_TOLERANCE_MM3:
                            clashes[f"{moving_name}/{fixed_name}"] = volume
            samples.append({"end": end, "yaw_deg": yaw, "solid_pairs_checked": tested,
                            "interference_mm3": clashes})
    return samples


def audit(master, manifest, inputs):
    master_sha = fingerprint(master)
    rows = json.loads(manifest.read_text(encoding="utf-8"))["parts"]
    limits = json.loads(inputs.read_text(encoding="utf-8"))["vehicle"]
    doc = App.openDocument(str(master.resolve()))
    try:
        doc.recompute()
        obstacles = []
        for row in rows:
            name = row["object"]
            if (row["assembly"] or row["load"]) and not name.startswith(("PocketCarrier", "CouplerGauge")):
                shape = solid(doc, name)
                obstacles.append((name, shape, shape.BoundBox))
        empty_names = {row["object"] for row in rows if row["assembly"]}
        datums = datum_readback(doc, obstacles, empty_names)
        limit = int(limits["coupler_yaw_limit_deg"])
        adjustment = check_adjustment(doc, limit, App.Vector(0, 0, 1))
        samples = sweep(doc, obstacles, limit)
        runtime = ".".join(App.Version()[:3])
    finally:
        App.closeDocument(doc.Name)
    checks = {
        "master_bytes_unchanged": fingerprint(master) == master_sha,
        "axle_centres": expected([datums["support_span_mm"]], limits["support_span_mm"]),
        "axle_chord_aligned_to_wagon_centreline": expected(
            [sum(point[0] for point in datums["axle_centreline_positions_mm"]),
             *(point[1] for point in datums["axle_centreline_positions_mm"])], 0.0),
        "buffer_face_positions": expected(datums["buffer_face_x_mm"], limits["buffer_face_x_mm"]),
        "buffer_pair_alignment": all(expected(faces, limits["buffer_face_x_mm"])
                                     for faces in datums["buffer_face_x_by_end_mm"].values()),
        "buffer_transverse_spacing": expected(datums["buffer_spacing_mm"], 2 * limits["buffer_half_spacing_mm"]),
        "buffer_pairs_centred": expected(datums["buffer_y_centre_mm"], 0.0),
        "buffer_axis_height": expected(datums["buffer_heights_mm"], limits["buffer_height_mm"]),
        "buffer_head_diameters": expected(datums["buffer_head_diameters_mm"], 2 * limits["buffer_radius_mm"]),
        "coupler_pivot_positions": expected(datums["coupler_pivot_x_mm"], limits["coupler_pivot_x_mm"]),
        "coupler_pivots_centred": expected(datums["coupler_pivot_y_mm"], 0.0),
        "coupler_gauge_pivot_matches_pocket": expected(datums["coupler_gauge_pivot_error_mm"], 0.0),
        "coupler_neutral_reach": expected(datums["coupler_face_offset_mm"], limits["coupler_face_offset_mm"]),
        "coupler_gauge_solid_counts": datums["coupler_gauge_solid_counts"] == [1, 1],
        "coupler_saved_neutral": datums["coupler_gauges_neutral"],
        "coupler_yaw_control_at_endpoints": adjustment,
        "coupler_native_clearance": not any(sample["interference_mm3"] for sample in samples),
    }
    return {
        "status": "PASS" if all(checks.values()) else "FAIL",
        "master_sha256": master_sha,
        "manifest_sha256": fingerprint(manifest),
        "input_sha256": fingerprint(inputs),
        "source_sha256": fingerprint(Path(__file__)),
        "FreeCAD": runtime,
        "native_coupling_yaw_limit_deg": limit,
        "native_interference_threshold_mm3": VOLUME_TOLERANCE_MM3,
        "checks": {key: "PASS" if value else "FAIL" for key, value in checks.items()},
        "actual_native_datums": datums,
        "coupler_sample_count": len(samples),
        "coupler_sweep": samples,
        "method": "Use the saved assembly and optional load as obstacles. Rotate the exact pocket and head gauge solids around the two native pivots in 1° steps. Check positive intersection volume after bounding-box screening.",
        "physical_trials": "NOT RUN",
    }


def main():
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("--master", type=Path, default=PROJECT / "cad/BR_SKA_R01.FCStd")
    parser.add_argument("--manifest", type=Path, default=PROJECT / "source/export_inputs.json")
    parser.add_argument("--inputs", type=Path, default=PROJECT / "source/ska_running_basis.json")
    parser.add_argument("--output", type=Path, default=PROJECT / "verification/native_running_datums.json")
    args = parser.parse_args()
    report = audit(args.master, args.manifest, args.inputs)
    args.output.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({"status": report["status"], "checks": report["checks"]}, indent=2), flush=True)
    if report["status"] != "PASS":
        raise SystemExit(1)


if __name__ == "__main__":
    main()
