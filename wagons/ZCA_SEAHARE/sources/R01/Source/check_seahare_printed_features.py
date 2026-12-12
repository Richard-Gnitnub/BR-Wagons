"""Verify Seahare side reinforcement, cargo space and printable instances."""

import argparse
import json
import math
import sys
import xml.etree.ElementTree as ET
from pathlib import Path
from tempfile import TemporaryDirectory
from zipfile import ZIP_DEFLATED, ZipFile

import FreeCAD as App
import MeshPart
import Part

THREEMF_CORE = "{http://schemas.microsoft.com/3dmanufacturing/core/2015/02}"
THREEMF_MODEL = "3D/3dmodel.model"


def remove_build_item(source, fixture, name):
    """Keep the entire resource mesh and remove its printable instance."""
    with ZipFile(source) as original:
        model = ET.fromstring(original.read(THREEMF_MODEL))
        core = THREEMF_CORE
        resources = model.findall(f"{core}resources/{core}object")
        identifier = next(row.attrib["id"] for row in resources if row.attrib["name"] == name)
        build = model.find(core + "build")
        item = next(row for row in build if row.attrib["objectid"] == identifier)
        build.remove(item)
        with ZipFile(fixture, "w", compression=ZIP_DEFLATED) as changed:
            for row in original.namelist():
                content = ET.tostring(model) if row == THREEMF_MODEL else original.read(row)
                changed.writestr(row, content)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--repo", type=Path, required=True, help="BR-Wagons trusted checker checkout")
    parser.add_argument("--master", type=Path, required=True)
    parser.add_argument("--source", type=Path, required=True, help="Verified manufacturing source root")
    parser.add_argument("--report", type=Path, required=True)
    parser.add_argument("--features", type=Path, default=Path(__file__).with_name("print_features.json"))
    args = parser.parse_args()
    sys.path.insert(0, str(args.repo.resolve()))

    from engineering.adapters import manufacturing, native
    from engineering.adapters.common import maximum_delta, require, sha256, source_path
    from engineering.adapters.meshes import read_plate, read_stl

    source = args.source.resolve()
    master = args.master.resolve()
    master_digest = sha256(master)
    plan = json.loads(args.features.read_text(encoding="utf-8"))
    manifest_path = source / "Verification/export_manifest.json"
    manifest_digest = sha256(manifest_path)
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    require(manifest["native_sha256"] == master_digest, "Manufacturing manifest refers to a different master")
    checked = {row["part"] for row in plan["features"]}
    plates = [plate for plate in manifest["three_mf"] if checked & {row["part"] for row in plate["parts"]}]
    printed = {row["part"] for plate in plates for row in plate["parts"]}
    contract = {
        "stl": [row for row in manifest["stl"] if row["part"] in printed],
        "three_mf": plates,
    }
    checked_paths = {}
    meshes = {}
    for row in [*contract["stl"], *contract["three_mf"], *manifest["step"]]:
        path = source_path(source, row["file"])
        require(sha256(path) == row["sha256"], f"{path.name}: manufacturing file hash differs")
        checked_paths[path] = row["sha256"]
        if path.suffix == ".stl":
            meshes[row["part"]] = read_stl(path)
    require(checked <= printed and printed == set(meshes), "Section print inventory differs")
    policy = {
        "export_paths": {"Manufacture/": "Manufacture/"},
        "print_envelope_mm": [165.0, 105.0, 100.0],
        "features": plan["features"],
    }
    require(len(manifest["step"]) == 1, "Expected the fitted STEP assembly")
    assembly = Part.Shape()
    assembly.read(str(source_path(source, manifest["step"][0]["file"])))
    step_void = [point for point in plan["assembly_void_points_mm"]
                 if any(shape.isInside(App.Vector(*point), 1e-6, True) for shape in assembly.Solids)]
    require(not step_void, f"Fitted STEP has obstructed cargo-space samples: {step_void}")

    doc = App.openDocument(str(master))
    try:
        native.recompute(doc)
        plate_report = manufacturing.verify_plates(source, policy, contract, meshes)
        features = manufacturing.verify_features(doc, source, policy, contract, meshes)
        defect = plan["missing_reinforcement"]
        name = defect["part"]
        side = native.shape(doc, name)
        route = next(row for row in contract["stl"] if row["part"] == name)
        centre = defect["probe_mm"]
        half = defect["cut_half_mm"]
        corner = App.Vector(*(coordinate - extent for coordinate, extent in zip(centre, half, strict=True)))
        cut = Part.makeBox(*(2 * value for value in half), corner)
        amended = side.cut(cut).removeSplitter()
        removed_volume = side.Volume - amended.Volume
        require(amended.isValid() and len(amended.Solids) == 1 and removed_volume > 1e-5,
                "Reinforcement fixture must remain a connected valid solid with material removed")
        before = native.bounds(side.optimalBoundingBox(False, False))
        after = native.bounds(amended.optimalBoundingBox(False, False))
        require(maximum_delta(before, after) <= 1e-5, "Reinforcement fixture changed the side envelope")
        oriented, _, _ = manufacturing.geometry_transform(amended, route["rotation"])

        with TemporaryDirectory(prefix="seahare-print-isolated-defects-") as directory:
            scratch = Path(directory)
            fixture = scratch / "missing-reinforcement-segment.stl"
            MeshPart.meshFromShape(
                Shape=oriented, LinearDeflection=route["linear_deflection_mm"],
                AngularDeflection=math.radians(route["angular_deflection_deg"]), Relative=False,
            ).write(str(fixture))
            fixture_mesh = read_stl(fixture)
            manufacturing.inspected_stl(fixture, len(fixture_mesh))
            try:
                manufacturing.verify_features(doc, source, policy, contract, {**meshes, name: fixture_mesh})
            except ValueError as error:
                reinforcement_diagnosis = str(error)
                require(f"{defect['feature_id']}: STL obstructed void samples [], missing material"
                        in reinforcement_diagnosis and str(centre) in reinforcement_diagnosis,
                        f"Unexpected reinforcement fixture failure: {reinforcement_diagnosis}")
            else:
                raise ValueError("STL accepted without the reinforced material")

            absent = plan["missing_printable_side"]
            plate = next(item for item in plates if absent in {row["part"] for row in item["parts"]})
            altered = scratch / "missing-side-instance.3mf"
            remove_build_item(source_path(source, plate["file"]), altered, absent)
            try:
                read_plate(altered, plate["parts"], meshes, policy["print_envelope_mm"], 0.0001)
            except ValueError as error:
                placement_diagnosis = str(error)
                require(f"printable build items differ, missing ['{absent}'], unexpected []"
                        in placement_diagnosis, f"Unexpected missing-side diagnosis: {placement_diagnosis}")
            else:
                raise ValueError("3MF accepted without the printable fixed side")
    finally:
        App.closeDocument(doc.Name)
    require(sha256(master) == master_digest and sha256(manifest_path) == manifest_digest
            and all(sha256(path) == digest for path, digest in checked_paths.items()),
            "Retained source or exports changed during the manufacturing check")
    report = {
        "status": "PASS",
        "native_sha256": master_digest,
        "export_manifest_sha256": manifest_digest,
        "positive": features,
        "step_cargo_space_void_samples_mm": plan["assembly_void_points_mm"],
        "plate_instances": plate_report["printable_instances"],
        "defect_fixtures": {
            "removed_reinforcement_segment": {
                "check": "MFG-FEATURES", "observed_check_status": "FAIL",
                "diagnosis": reinforcement_diagnosis, "same_optimal_bounds": True,
                "removed_volume_mm3": removed_volume,
            },
            "missing_fixed_side_from_build": {
                "check": "MFG-3MF", "observed_check_status": "FAIL",
                "diagnosis": placement_diagnosis, "fixture_kept_mesh_resource": True,
            },
        },
    }
    with args.report.open("x", encoding="utf-8") as stream:
        stream.write(json.dumps(report, indent=2, sort_keys=True) + "\n")


if __name__ == "__main__":
    main()
