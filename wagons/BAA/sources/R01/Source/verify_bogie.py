"""Independently regenerate and exercise the FBT6 part definitions in FreeCAD."""
import argparse
import hashlib
import itertools
import json
from pathlib import Path

import FreeCAD as App
import Part
import Sketcher
from baa_bogie import build_bogie, build_bogie_coupons, build_spoked_handwheel
from native import Builder, sheet


BASELINE = {"WheelDia": 12.5, "AxleHeight": "=WheelDia/2", "BogieWheelbase": 2000 / 76.2,
            "BogiePivotZ": 13.9, "TrackGauge": 16.5, "BackToBack": 14.4,
            "BearingY": 11.45, "SideframeWidth": 31.0, "BogieBrakeGap": 0.65}
VERIFICATION_THRESHOLD = 1e-6


def dimensions(obj):
    box = obj.Shape.BoundBox
    return [box.XMin, box.YMin, box.ZMin, box.XMax, box.YMax, box.ZMax]


def part_readback(components):
    observations = {}
    for name, (obj, material) in components.items():
        shape = obj.Shape
        sol = len(shape.Solids)
        validity = not shape.isNull() and shape.isValid() and sol == 1
        observations[name] = {"material": material, "native_type": obj.TypeId,
                              "status": "PASS" if validity else "FAIL", "solid_count": sol,
                              "volume_mm3": shape.Volume, "bounds_mm": dimensions(obj)}
    return observations


def static_interference(components):
    exact_checks = 0
    interference_rows = []
    for (name, (a, _)), (other_name, (b, _)) in itertools.combinations(components.items(), 2):
        one = a.Shape
        two = b.Shape
        if not one.BoundBox.intersect(two.BoundBox):
            continue
        exact_checks += 1
        volume = one.common(two).Volume
        if volume > VERIFICATION_THRESHOLD:
            interference_rows.append({"components": [name, other_name], "common_mm3": volume})
    return {"status": "FAIL" if interference_rows else "PASS",
            "part_pairs": len(components) * (len(components) - 1) // 2,
            "exact_booleans_for_overlapping_bounds": exact_checks,
            "positive_volume_intersections": interference_rows,
            "volume_threshold_mm3": VERIFICATION_THRESHOLD}


def change_parameters(doc, params, components):
    expected_increments = {"FBT6_Outer_Dapol_Wheelset": (3, 0.30),
                           "FBT6_Bolster": (5, 0.15),
                           "FBT6_R_Outer_Disc_And_Caliper": (1, 0.10)}
    values = {"BogieWheelbase": BASELINE["BogieWheelbase"] + 0.60,
              "BogiePivotZ": BASELINE["BogiePivotZ"] + 0.15,
              "BogieBrakeGap": BASELINE["BogieBrakeGap"] + 0.10}
    baseline = {name: dimensions(components[name][0]) for name in expected_increments}
    for alias, value in values.items():
        params.set(params.getCellFromAlias(alias), f"{value} mm")
    doc.recompute()
    changed = {name: dimensions(components[name][0]) for name in expected_increments}
    for alias in values:
        params.set(params.getCellFromAlias(alias), f"{BASELINE[alias]} mm")
    doc.recompute()
    restored = {name: dimensions(components[name][0]) for name in expected_increments}
    results = []
    for name, (index, expected) in expected_increments.items():
        delta = changed[name][index] - baseline[name][index]
        returned = max(abs(a - b) for a, b in zip(baseline[name], restored[name]))
        status = "PASS" if abs(delta - expected) < 1e-6 and returned < 1e-6 else "FAIL"
        results.append({"component": name, "status": status, "bound_probe_index": index,
                        "expected_delta_mm": expected, "observed_delta_mm": delta,
                        "maximum_residual_after_native_recompute_mm": returned})
    return results


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--report", type=Path, required=True)
    opts = parser.parse_args()
    doc = App.newDocument("SeparateBogieVerification")
    group = doc.addObject("App::DocumentObjectGroup", "BogieConstruction")
    parameters = sheet(doc, "Parameters", [(name, value, "", "") for name, value in BASELINE.items()])
    builder = Builder(doc, group, parameters)
    components = build_bogie(builder)
    coupons = build_bogie_coupons(builder)
    spoked = build_spoked_handwheel(builder, -1)
    alternate = {name: value for name, value in components.items() if name != "FBT6_L_Handwheel"}
    alternate[spoked.Name] = (spoked, "Resin")
    doc.recompute()
    checks = part_readback(components | coupons | {spoked.Name: (spoked, "Resin")})
    sketches = [obj for obj in doc.Objects if obj.TypeId == "Sketcher::SketchObject"]
    free_sketches = [obj.Name for obj in sketches if not obj.FullyConstrained]
    interference = static_interference(components)
    alternate_interference = static_interference(alternate)
    edits = change_parameters(doc, parameters, components)
    results = [part["status"] for part in checks.values()] + ["FAIL" if free_sketches else "PASS",
              interference["status"], alternate_interference["status"]] + [edit["status"] for edit in edits]
    source = Path(__file__).with_name("baa_bogie.py")
    report = {"status": "PASS" if all(x == "PASS" for x in results) else "FAIL",
              "scope": "Independent native rebuild of one complete bogie and local wire coupon. Built in its local running orientation. This does not verify the full wagon or physical fit.",
              "freecad_version": list(App.Version()), "source_sha256": hashlib.sha256(source.read_bytes()).hexdigest(),
              "baseline_aliases": BASELINE, "definition_readback": checks,
              "sketches_count": len(sketches), "underconstrained_sketches": free_sketches,
              "static_interference": interference, "three_spoke_variant_interference": alternate_interference,
              "parameter_change_and_restore": edits,
              "physical_hardware_fit": "NOT RUN"}
    opts.report.write_text(json.dumps(report, indent=2) + "\n")
    App.closeDocument(doc.Name)
    return 0 if report["status"] == "PASS" else 1


if __name__ == "__main__":
    raise SystemExit(main())
