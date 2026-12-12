#!/usr/bin/env python3
"""Measure the released SPA native dimensions and sweep the coupling assembly."""

from argparse import ArgumentParser
from hashlib import sha256
import json
from pathlib import Path

import FreeCAD as App
import Part


def bounds(s):
    b = s.BoundBox
    return [b.XMin, b.YMin, b.ZMin, b.XMax, b.YMax, b.ZMax]


def numeric(obj, name):
    value = getattr(obj, name)
    return float(getattr(value, "Value", value))


def get(doc, name):
    result = doc.getObject(name)
    if result is None or (hasattr(result, "Shape") and result.Shape.isNull()):
        raise ValueError(f"Missing native geometry {name}")
    return result


def boxes_overlap(one, two):
    return all(one[i + 3] >= two[i] and two[i + 3] >= one[i] for i in range(3))


def sweep(doc, manifest):
    obstacles = []
    for row in manifest:
        name = row["name"]
        if (name.startswith(("PocketCarrier", "CouplerGauge")) or row["group"] in {"coupon", "load"}):
            continue
        shape = get(doc, name).Shape
        obstacles.append((name, shape, bounds(shape)))

    dim = get(doc, "Dims")
    yaw_cell = dim.getCellFromAlias("CouplerYaw")
    neutral_yaw = dim.getContents(yaw_cell)
    results = []
    volume_tolerance = 1e-5
    stationary = {}
    for end in "AB":
        pocket = get(doc, "PocketCarrier" + end)
        gauge = get(doc, "CouplerGauge" + end).Shape
        stationary[end] = (pocket.Shape, gauge, pocket.Placement.Base, gauge.common(pocket.Shape).Volume)
    for yaw in (-15, 15):
        dim.set(yaw_cell, str(yaw))
        doc.recompute()
        for end in "AB":
            rotation = get(doc, "PocketCarrier" + end).Placement.Rotation
            actual = rotation.multVec(App.Vector(1, 0, 0))
            expected = App.Rotation(App.Vector(0, 0, 1), yaw).multVec(App.Vector(1, 0, 0))
            if (actual - expected).Length > 1e-6:
                raise AssertionError(f"{end} coupler pocket did not sweep to {yaw} degrees")
    dim.set(yaw_cell, neutral_yaw)
    doc.recompute()
    for yaw in range(-15, 16):
        for end in "AB":
            base_pocket, base_gauge, pivot, interface = stationary[end]
            pocket, gauge = base_pocket.copy(), base_gauge.copy()
            for shape in (pocket, gauge):
                shape.rotate(pivot, App.Vector(0, 0, 1), yaw)
            collisions = {}
            pocket_box, gauge_box = bounds(pocket), bounds(gauge)
            for name, shape, box in obstacles:
                if boxes_overlap(pocket_box, box):
                    volume = pocket.common(shape).Volume
                    if volume > volume_tolerance:
                        collisions[f"pocket/{name}"] = volume
                if boxes_overlap(gauge_box, box):
                    volume = gauge.common(shape).Volume
                    if volume > volume_tolerance:
                        collisions[f"gauge/{name}"] = volume
            if interface > volume_tolerance:
                collisions["gauge/pocket"] = interface
            results.append({"end": end, "yaw_deg": yaw, "interference_mm3": collisions})
    return results


def main():
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("master", type=Path)
    parser.add_argument("manifest", type=Path)
    parser.add_argument("inputs", type=Path)
    parser.add_argument("report", type=Path)
    args = parser.parse_args()

    native_sha = sha256(args.master.read_bytes()).hexdigest()
    doc = App.openDocument(str(args.master.resolve()))
    doc.recompute()
    dims = get(doc, "Dims")
    config = json.loads(args.inputs.read_text())
    manifest = json.loads(args.manifest.read_text())
    spa = config["vehicles"]["SPA"]
    fixed = [
        bounds(get(doc, row["name"]).Shape) for row in manifest
        if row["group"] not in {"coupon", "load", "coupler", "hardware"}
        and not row["name"].startswith("Buffer")
    ]
    max_half_length = max(max(abs(b[0]), abs(b[3])) for b in fixed)
    max_half_width = max(max(abs(b[1]), abs(b[4])) for b in fixed)
    buffers = {name: bounds(get(doc, name).Shape) for name in ("BufferAL", "BufferAR", "BufferBL", "BufferBR")}
    gauges = {name: bounds(get(doc, name).Shape) for name in ("CouplerGaugeA", "CouplerGaugeB")}
    headstocks = {name: bounds(get(doc, name).Shape) for name in ("HeadstockWebA", "HeadstockWebB")}
    axles = {name: bounds(get(doc, name).Shape) for name in ("WheelsetA", "WheelsetB")}
    projections = max(b[3] for b in buffers.values()), -min(b[0] for b in buffers.values())
    centre_spacing = []
    buffer_centres_z = []
    for suffix in "AB":
        left, right = (buffers["Buffer" + suffix + side] for side in "LR")
        centre_spacing.append((right[1] + right[4] - left[1] - left[4]) / 2)
        buffer_centres_z += [(b[2] + b[5]) / 2 for b in (left, right)]
    wb = sum(axles["WheelsetB"][i] - axles["WheelsetA"][i] for i in (0, 3)) / 2
    actual = {
        "support_span_mm": wb,
        "body_envelope_minimum_half_length_mm": max_half_length,
        "body_envelope_minimum_half_width_mm": max_half_width,
        "nominal_headstock_half_length_mm": numeric(dims, "BodyLength") / 2,
        "headstock_web_face_a_x_mm": headstocks["HeadstockWebA"][0],
        "headstock_web_face_outer_b_x_mm": headstocks["HeadstockWebB"][3],
        "buffer_face_x_mm": projections,
        "buffer_spacing_mm": centre_spacing,
        "buffer_heights_mm": buffer_centres_z,
        "buffer_head_maximum_diameter_mm": max(b[4] - b[1] for b in buffers.values()),
        "coupler_pivot_x_mm": [abs(numeric(get(doc, "PocketCarrier" + end).Placement.Base, "x")) for end in "AB"],
        "coupler_face_offset_mm": [
            -gauges["CouplerGaugeA"][0] - projections[1], gauges["CouplerGaugeB"][3] - projections[0]
        ],
    }
    tolerance = 2e-5

    def close_all(values, expected):
        return all(abs(x - expected) < tolerance for x in values)

    checks = {
        "axle_centres": close_all([actual["support_span_mm"]], spa["support_span_mm"]),
        "body_length_envelope": max_half_length <= spa["body_half_length_mm"] + tolerance,
        "body_width_envelope": max_half_width <= spa["body_half_width_mm"] + tolerance,
        "buffer_face_positions": close_all(actual["buffer_face_x_mm"], spa["buffer_face_x_mm"]),
        "buffer_face_spacing": close_all(actual["buffer_spacing_mm"], 2 * spa["buffer_half_spacing_mm"]),
        "buffer_centre_height": close_all(actual["buffer_heights_mm"], spa["buffer_height_mm"]),
        "buffer_head_maximum_diameter": close_all([actual["buffer_head_maximum_diameter_mm"]], 2 * spa["buffer_radius_mm"]),
        "coupler_pivot": close_all(actual["coupler_pivot_x_mm"], spa["coupler_pivot_x_mm"]),
        "coupler_reach": close_all(actual["coupler_face_offset_mm"], spa["coupler_face_offset_mm"]),
        "coupler_released_at_neutral": abs(numeric(dims, "CouplerYaw")) < tolerance,
        "coupler_gauges_single_solids": all(len(get(doc, "CouplerGauge" + end).Shape.Solids) == 1 for end in "AB"),
    }
    swing = sweep(doc, manifest)
    checks["coupler_sweep_-15_to_+15_deg"] = not any(x["interference_mm3"] for x in swing)
    App.closeDocument(doc.Name)
    assert sha256(args.master.read_bytes()).hexdigest() == native_sha
    output = {
        "master_sha256": native_sha,
        "input_sha256": sha256(args.inputs.read_bytes()).hexdigest(),
        "checks": {k: "PASS" if v else "FAIL" for k, v in checks.items()},
        "actual_native_datums": actual,
        "coupler_sample_count": len(swing),
        "coupler_sweep": swing,
        "physical_trials": "NOT RUN",
    }
    args.report.write_text(json.dumps(output, indent=2) + "\n")
    print(json.dumps({k: v for k, v in output.items() if k != "coupler_sweep"}, indent=2), flush=True)
    if not all(checks.values()):
        raise SystemExit(1)


if __name__ == "__main__":
    main()
