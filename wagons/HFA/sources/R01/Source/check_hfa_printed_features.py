"""Verify open canopy and fit-coupon sections in the native model, STL and 3MF."""

import argparse
import json
import math
import sys
from pathlib import Path
from tempfile import TemporaryDirectory

import FreeCAD as App
import MeshPart
import Part

SECTIONS = {"Canopy": 0.0, "Canopy_End_Fit_Coupon": 45.0}


def section_policy():
    return {
        "export_paths": {"Manufacture/": "Manufacture/"},
        "print_envelope_mm": [165.0, 105.0, 100.0],
        "features": [
            {
                "id": identifier + "-opening-and-shell", "part": name,
                "void_points_mm": [[x, 0.0, 45.5], [x, 18.0, 45.5], [x, -18.0, 45.5]],
                "material_points_mm": [[x, 13.55, 45.5], [x, -13.55, 45.5], [x, 16.7, 42.9], [x, -16.7, 42.9]],
            }
            for (name, x), identifier in zip(SECTIONS.items(), ("canopy", "canopy-end-coupon"), strict=True)
        ],
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--repo", type=Path, required=True, help="BR-Wagons trusted checker checkout")
    parser.add_argument("--master", type=Path, required=True)
    parser.add_argument("--source", type=Path, required=True, help="Verified manufacturing source root")
    parser.add_argument("--report", type=Path, required=True)
    args = parser.parse_args()
    sys.path.insert(0, str(args.repo.resolve()))

    from engineering.adapters import manufacturing, native
    from engineering.adapters.common import maximum_delta, require, sha256, source_path
    from engineering.adapters.meshes import read_stl

    source = args.source.resolve()
    master = args.master.resolve()
    master_digest = sha256(master)
    manifest = json.loads((source / "Verification/export_manifest.json").read_text(encoding="utf-8"))
    require(manifest["native_sha256"] == master_digest, "Manufacturing manifest refers to a different master")
    contract = {
        "stl": [row for row in manifest["stl"] if row["part"] in SECTIONS],
        "three_mf": [plate for plate in manifest["three_mf"] if set(SECTIONS) &
                     {row["part"] for row in plate["parts"]}],
    }
    meshes = {}
    for row in contract["stl"]:
        path = source_path(source, row["file"])
        require(sha256(path) == row["sha256"], f"{row['part']}: printable mesh hash differs")
        meshes[row["part"]] = read_stl(path)
    for plate in contract["three_mf"]:
        path = source_path(source, plate["file"])
        require(sha256(path) == plate["sha256"], f"{path.name}: plate hash differs")
    require(set(meshes) == set(SECTIONS), "Section print inventory differs")

    doc = App.openDocument(str(master))
    try:
        native.recompute(doc)
        policy = section_policy()
        plate_result = manufacturing.verify_plates(source, policy, contract, meshes)
        features = manufacturing.verify_features(doc, source, policy, contract, meshes)

        canopy = doc.getObject("Canopy").Shape
        route = next(row for row in contract["stl"] if row["part"] == "Canopy")
        # Fuse a short bar across the throat while preserving the outside envelope.
        bar = Part.makeBox(2.0, 27.5, 0.4, App.Vector(-1.0, -13.75, 45.3))
        blocked = canopy.fuse(bar).removeSplitter()
        require(blocked.isValid() and len(blocked.Solids) == 1 and blocked.Volume > canopy.Volume,
                "Obstruction fixture must remain a single valid solid")
        nominal_box = native.bounds(canopy.optimalBoundingBox(False, False))
        blocked_box = native.bounds(blocked.optimalBoundingBox(False, False))
        require(maximum_delta(nominal_box, blocked_box) <= 1e-5,
                "Obstruction fixture changed the canopy envelope")
        bed_fixture, _, _ = manufacturing.geometry_transform(blocked, route["rotation"])
        with TemporaryDirectory(prefix="hfa-obstructed-loading-throat-") as work:
            fixture_path = Path(work) / "blocked-opening.stl"
            MeshPart.meshFromShape(
                Shape=bed_fixture, LinearDeflection=route["linear_deflection_mm"],
                AngularDeflection=math.radians(route["angular_deflection_deg"]), Relative=False,
            ).write(str(fixture_path))
            fixture_mesh = read_stl(fixture_path)
            manufacturing.inspected_stl(fixture_path, len(fixture_mesh))
            try:
                manufacturing.verify_features(doc, source, policy, contract, {**meshes, "Canopy": fixture_mesh})
            except ValueError as error:
                diagnosis = str(error)
                require("canopy-opening-and-shell: STL obstructed void samples [[0.0, 0.0, 45.5]]"
                        in diagnosis, f"Unexpected obstruction fixture failure: {diagnosis}")
            else:
                raise ValueError("STL check accepted the obstructed canopy loading throat")
    finally:
        App.closeDocument(doc.Name)
    require(sha256(master) == master_digest, "Native master changed during readback")
    report = {
        "status": "PASS",
        "native_sha256": master_digest,
        "positive": features,
        "plate_instances": plate_result["printable_instances"],
        "blocked_loading_aperture": {
            "check": "MFG-FEATURES",
            "observed_check_status": "FAIL",
            "diagnosis": diagnosis,
            "fixture_scope": "Isolated watertight STL with material added inside the original envelope",
        },
    }
    with args.report.open("x", encoding="utf-8") as stream:
        stream.write(json.dumps(report, indent=2, sort_keys=True) + "\n")


if __name__ == "__main__":
    main()
