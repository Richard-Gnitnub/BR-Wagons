"""Verify the persisted TE004A CAD geometry, joinery and candidate bogie swing."""

import argparse
import hashlib
import itertools
import json
from pathlib import Path

import FreeCAD as App

AXES = ("XMin", "YMin", "ZMin", "XMax", "YMax", "ZMax")
GEOMETRIC_TOLERANCE_MM = 1e-6
VOLUME_TOLERANCE_MM3 = 1e-5


def require(condition, message):
    if not condition:
        raise ValueError(message)


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def bounds(shape):
    return shape.optimalBoundingBox(False, False)


def fitted(doc):
    physical = {}
    peak_bounds_delta = 0.0
    peak_common_complement = 0.0
    for link in doc.Fitted.Group:
        definition = link.LinkedObject
        shape = link.Shape
        canonical = definition.Shape
        require(shape.isValid() and len(shape.Solids) > 0, f"{link.Name}: invalid solid")
        one, two = bounds(shape), bounds(canonical)
        distance = max(abs(getattr(one, axis) - getattr(two, axis)) for axis in AXES)
        common = shape.common(canonical).Volume
        difference = abs(shape.Volume - common) + abs(canonical.Volume - common)
        require(distance < GEOMETRIC_TOLERANCE_MM and difference < VOLUME_TOLERANCE_MM3,
                f"{link.Name}: fitted link geometry displaced from its definition")
        peak_bounds_delta = max(peak_bounds_delta, distance)
        peak_common_complement = max(peak_common_complement, difference)
        if definition.DesignGroup != "display-only":
            physical[definition.Name] = shape
    return physical, {
        "fitted_link_count": len(doc.Fitted.Group),
        "max_fitted_bounds_delta_mm": peak_bounds_delta,
        "max_fitted_common_complement_mm3": peak_common_complement,
    }


def intersections(candidates):
    pair_count = 0
    boolean_count = 0
    peak = 0.0
    for name_a, shape_a, name_b, shape_b in candidates:
        pair_count += 1
        if not shape_a.BoundBox.intersect(shape_b.BoundBox):
            continue
        boolean_count += 1
        common = shape_a.common(shape_b).Volume
        require(common < VOLUME_TOLERANCE_MM3, f"{name_a} intersects {name_b}: {common:.9f} mm³")
        peak = max(peak, common)
    return {"pair_count": pair_count, "boolean_count": boolean_count, "max_common_mm3": peak}


def diagram_probes(dims, shapes):
    b = {name: bounds(shape) for name, shape in shapes.items()}
    axle_mid = {name: (b[name].XMax + b[name].XMin) / 2 for name in b if name.startswith("Wheelset")}
    centre_a = (axle_mid["WheelsetA1"] + axle_mid["WheelsetA2"]) / 2
    centre_b = (axle_mid["WheelsetB1"] + axle_mid["WheelsetB2"]) / 2
    measured = {
        "OverBuffers": b["BufferB1"].XMax - b["BufferA1"].XMin,
        "Headstocks": b["ChassisB"].XMax - b["ChassisA"].XMin,
        "BogiePitch": centre_b - centre_a,
        "BogieWB_A": axle_mid["WheelsetA2"] - axle_mid["WheelsetA1"],
        "BogieWB_B": axle_mid["WheelsetB2"] - axle_mid["WheelsetB1"],
        "TankLength": b["DishedHeadB"].XMax - b["DishedHeadA"].XMin,
        "WagonHeight": b["TopWalkway"].ZMax,
        "BufferProjection_A": b["ChassisA"].XMin - b["BufferA1"].XMin,
        "BufferProjection_B": b["BufferB1"].XMax - b["ChassisB"].XMax,
        "BufferPitch": (b["BufferA2"].YMax + b["BufferA2"].YMin
                        - b["BufferA1"].YMax - b["BufferA1"].YMin) / 2,
        "BufferCz": (b["BufferA1"].ZMax + b["BufferA1"].ZMin) / 2,
        "BufferWidth": b["BufferA1"].YLength,
        "BufferHeight": b["BufferA1"].ZLength,
    }
    report = {}
    for datum, actual in measured.items():
        expected = float(getattr(dims, datum.split("_")[0]))
        deviation = abs(actual - expected)
        require(deviation < GEOMETRIC_TOLERANCE_MM, f"{datum}: geometry {actual} deviates from {expected}")
        report[datum] = {"actual_mm": actual, "nominal_mm": expected, "absolute_delta_mm": deviation}
    width = max(box.YMax for box in b.values()) - min(box.YMin for box in b.values())
    width_limit = float(dims.EnvelopeWidth)
    require(width <= width_limit, "Assembly exceeds the drawing envelope width")
    report["EnvelopeWidth"] = {"actual_mm": width, "limit_mm": width_limit}
    return report


def solid_void_probes(dims, shapes):
    cz, radius, wall = map(float, (dims.TankCz, dims.TankR, dims.ShellWall))
    sleeve_r = float(dims.SleeveOuterR)
    end = float(dims.TankLength) / 2
    half = float(dims.BogiePitch) / 2
    headstock = float(dims.Headstocks) / 2
    buffer_y = float(dims.BufferPitch) / 2
    buffer_z = float(dims.BufferCz)
    pivot_z, frame_bottom, wheel_z = map(float, (dims.PivotZ, dims.FrameBottom, dims.WheelCz))
    observations = []

    def observe(name, note, point, expected):
        result = shapes[name].isInside(App.Vector(*point), 1e-7, False)
        require(result == expected, f"{name}: {note}: got material={result} at {point}")
        observations.append({"part": name, "feature": note, "position_mm": list(point), "material": result})

    for side, sign in (("A", -1), ("B", 1)):
        shell = f"TankShell{side}"
        observe(shell, "tank cavity", (sign * 38, 0, cz), False)
        observe(shell, "tank wall", (sign * 38, 0, cz + radius - wall / 2), True)
        head = f"DishedHead{side}"
        observe(head, "dished crown wall", (sign * (end - 0.42), 0, cz), True)
        observe(head, "dished crown behind wall", (sign * (end - 2.4), 0, cz), False)
        bogie = f"Bogie{side}"
        observe(bogie, "open pivot bore", (sign * half, 0, pivot_z - 1), False)
        observe(bogie, "land next to pivot bore", (sign * (half - 1.9), 0, pivot_z - 1), True)
        for wheel in (1, 2):
            box = bounds(shapes[f"Wheelset{side}{wheel}"])
            axle_x = box.Center.x
            for flank in (-1, 1):
                observe(bogie, "open blind axle seat", (axle_x, flank * 12.8, wheel_z), False)
                observe(bogie, "closed outboard face of axle seat", (axle_x, flank * 13.55, wheel_z), True)
        chassis = f"Chassis{side}"
        for flank in (-1, 1):
            observe(chassis, "buffer socket", (sign * (headstock - 0.59), flank * buffer_y, buffer_z), False)
            observe(chassis, "headstock land outside socket", (sign * (headstock - 0.59), flank * 13.8, buffer_z), True)
        observe(chassis, "chassis join pocket", (sign * 3, 0, frame_bottom + 0.5), False)
        observe(chassis, "land next to chassis join pocket", (sign * 3, 3.5, frame_bottom + 0.5), True)
    observe("TankJoinSleeve", "open joining sleeve", (2, 0, cz), False)
    observe("TankJoinSleeve", "joining sleeve wall", (2, sleeve_r - 0.5, cz), True)
    observe("TankJoinSleeve", "index key below sleeve wall", (2, 0, cz - sleeve_r - 0.24), True)
    return observations


def negative_probes(dims, shapes):
    misindexed = shapes["TankJoinSleeve"].copy()
    misindexed.rotate(App.Vector(0, 0, float(dims.TankCz)), App.Vector(1, 0, 0), 90)
    shifted = shapes["PivotPinA"].copy()
    shifted.translate(App.Vector(0, 0, 0.40))
    values = {"tank_sleeve_key_rotated_90_deg": misindexed.common(shapes["TankShellA"]).Volume,
              "retaining_pin_raised_0_40_mm": shifted.common(shapes["BogieA"]).Volume}
    for name, volume in values.items():
        require(volume > 0.01, f"{name}: planted fit fault was not detected")
    return {"planted_overlap_mm3": values, "threshold_mm3": 0.01}


def sweep_probe(dims, shapes):
    angles = range(-15, 16)
    report = {}
    for side, sign in (("A", -1), ("B", 1)):
        pivot = App.Vector(sign * float(dims.BogiePitch) / 2, 0, 0)
        moving = (f"Bogie{side}", f"Wheelset{side}1", f"Wheelset{side}2")
        fixed = (f"Chassis{side}", f"TankShell{side}", f"DishedHead{side}", f"PivotPin{side}", "EndAccess",
                 f"Buffer{side}1", f"Buffer{side}2")

        def sweep_pairs():
            for angle in angles:
                for part in moving:
                    changed = shapes[part].copy()
                    changed.rotate(pivot, App.Vector(0, 0, 1), angle)
                    for surrounding in fixed:
                        yield f"{part} at {angle}°", changed, surrounding, shapes[surrounding]

        report[side] = {"axis_xy_mm": [pivot.x, pivot.y], "poses_degrees": list(angles),
                        "moving_parts": list(moving), "fixed_parts": list(fixed), **intersections(sweep_pairs())}
    return report


def edit_probes(doc):
    dims = doc.Dims
    shell = doc.TankShellA
    bogie = doc.BogieA
    before = {"shell_volume_mm3": shell.Shape.Volume,
              "bogie_volume_mm3": bogie.Shape.Volume,
              "bogie_pivot_x_mm": doc.BogiePivotBoreA.Placement.Base.x}
    changes = {"ShellWall": "1.30", "PivotClear": "0.27", "BogiePitch": "=10000 / Scale"}
    cells = {alias: dims.getCellFromAlias(alias) for alias in changes}
    saved = {alias: dims.getContents(cell) for alias, cell in cells.items()}
    try:
        for alias, cell in cells.items():
            dims.set(cell, changes[alias])
        doc.recompute()
        after = {"shell_volume_mm3": shell.Shape.Volume,
                 "bogie_volume_mm3": bogie.Shape.Volume,
                 "bogie_pivot_x_mm": doc.BogiePivotBoreA.Placement.Base.x}
        require(after["shell_volume_mm3"] > before["shell_volume_mm3"] + 10,
                "ShellWall edit did not thicken the actual shell")
        require(after["bogie_volume_mm3"] < before["bogie_volume_mm3"] - 0.5,
                "PivotClear edit did not enlarge the actual bore")
        require(abs(after["bogie_pivot_x_mm"] + 10000 / 76.2 / 2) < GEOMETRIC_TOLERANCE_MM,
                "BogiePitch edit did not move the actual bore")
        require(shell.Shape.isValid() and bogie.Shape.isValid(), "Edited shapes fail OCC validity")
    finally:
        for alias, cell in cells.items():
            dims.set(cell, saved[alias])
        doc.recompute()
    restored = {"shell_volume_mm3": shell.Shape.Volume,
                "bogie_volume_mm3": bogie.Shape.Volume,
                "bogie_pivot_x_mm": doc.BogiePivotBoreA.Placement.Base.x}
    require(all(abs(restored[name] - value) < GEOMETRIC_TOLERANCE_MM for name, value in before.items()),
            "Restored parameters did not restore the nominal geometry")
    return {"edits": changes, "before": before, "after": after, "restored": restored}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("master", type=Path)
    parser.add_argument("report", type=Path)
    args = parser.parse_args()
    signature = digest(args.master)
    doc = App.openDocument(str(args.master.resolve()))
    try:
        doc.recompute()
        bad = [obj.Name for obj in doc.Objects if {"Invalid", "Error", "Recompute"} & set(obj.State)]
        require(not bad, f"Native recompute failed for: {', '.join(bad)}")
        shapes, position = fitted(doc)
        nominal = intersections((na, sa, nb, sb) for (na, sa), (nb, sb) in itertools.combinations(shapes.items(), 2))
        report = {
            "status": "PASS",
            "model_id": "TEA_HAYS",
            "master_sha256": signature,
            "runtime": list(App.Version()),
            "native_fitted": position,
            "diagram_datums": diagram_probes(doc.Dims, shapes),
            "nominal_fit": {"physical_and_bought_parts": list(shapes), **nominal},
            "solid_void_probes": solid_void_probes(doc.Dims, shapes),
            "planted_defects": negative_probes(doc.Dims, shapes),
            "bogie_yaw": sweep_probe(doc.Dims, shapes),
            "parametric_edits_in_memory": edit_probes(doc),
            "tolerances": {"coordinate_mm": GEOMETRIC_TOLERANCE_MM, "interference_mm3": VOLUME_TOLERANCE_MM3},
            "scope": "Rigid CAD checks. Axles and wheel envelopes are nominal. Manufacturing and operational trials are outstanding.",
        }
    finally:
        App.closeDocument(doc.Name)
    require(digest(args.master) == signature, "Native fit checks modified the saved master")
    with args.report.open("x", encoding="utf-8") as stream:
        json.dump(report, stream, indent=2)
        stream.write("\n")


if __name__ == "__main__":
    main()
