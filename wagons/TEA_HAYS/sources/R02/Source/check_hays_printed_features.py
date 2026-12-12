"""Check the Hays tank and joining features on actual printed instances."""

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
from build_hays_manufacturing import PLATE_ENVELOPE_MM

THREEMF_CORE = "{http://schemas.microsoft.com/3dmanufacturing/core/2015/02}"
THREEMF_MODEL = "3D/3dmodel.model"


def omit_instance(source, fixture, name):
    """Keep the resource mesh and remove the matching printable instance."""
    namespace = THREEMF_CORE
    with ZipFile(source) as original:
        model = ET.fromstring(original.read(THREEMF_MODEL))
        resources = model.findall(f"{namespace}resources/{namespace}object")
        mesh_id = next(row.attrib["id"] for row in resources if row.attrib["name"] == name)
        build = model.find(namespace + "build")
        build.remove(next(item for item in build if item.attrib["objectid"] == mesh_id))
        with ZipFile(fixture, "w", compression=ZIP_DEFLATED) as changed:
            for file in original.namelist():
                payload = ET.tostring(model) if file == THREEMF_MODEL else original.read(file)
                changed.writestr(file, payload)


def verify_assembly(path, samples, require):
    assembly = Part.Shape()
    assembly.read(str(path))
    require(assembly.isValid() and len(assembly.Solids) > 1, "Invalid fitted STEP assembly")
    for label, points in samples.items():
        inside = label == "material_points_mm"
        for point in points:
            found = any(solid.isInside(App.Vector(*point), 1e-6, False) for solid in assembly.Solids)
            require(found == inside, f"Fitted STEP sample failed: {label} at {point}")


def require_detection(call, expected, require):
    try:
        call()
    except ValueError as error:
        diagnosis = str(error)
        require(all(item in diagnosis for item in expected), f"Unexpected fixture diagnosis: {diagnosis}")
        return diagnosis
    raise ValueError(f"Verification accepted defect: {expected}")


def verify_defects(doc, source, contract, policy, meshes, plan, scratch):
    from engineering.adapters import manufacturing, native
    from engineering.adapters.common import maximum_delta, require, source_path
    from engineering.adapters.meshes import read_plate, read_stl

    defect = plan["obstructed_tank"]
    part_name = defect["part"]
    original = native.shape(doc, part_name)
    affected = Part.makeBox(*defect["box_mm"], App.Vector(*defect["corner_mm"]))
    amended = original.fuse(affected).removeSplitter()
    extra_volume = amended.Volume - original.Volume
    require(amended.isValid() and len(amended.Solids) == 1 and extra_volume > 1e-5,
            "Tank defect fixture lost solid validity or did not obstruct the cavity")
    original_bounds = native.bounds(original.optimalBoundingBox(False, False))
    amended_bounds = native.bounds(amended.optimalBoundingBox(False, False))
    require(maximum_delta(original_bounds, amended_bounds) <= 1e-5, "Fixture changed exterior tank bounds")

    route = next(row for row in contract["stl"] if row["part"] == part_name)
    oriented, _, _ = manufacturing.geometry_transform(amended, route["rotation"])
    damaged_stl = scratch / "obstructed-cavity.stl"
    MeshPart.meshFromShape(
        Shape=oriented, LinearDeflection=route["linear_deflection_mm"],
        AngularDeflection=math.radians(route["angular_deflection_deg"]), Relative=False,
    ).write(str(damaged_stl))
    damaged = read_stl(damaged_stl)
    manufacturing.inspected_stl(damaged_stl, len(damaged))
    witness = [float(coordinate) for coordinate in defect["probe_mm"]]
    stl_diagnosis = require_detection(
        lambda: manufacturing.verify_features(doc, source, policy, contract, {**meshes, part_name: damaged}),
        (f"{defect['feature_id']}: STL obstructed void samples", str(witness)), require,
    )

    missing = plan["missing_printable_part"]
    plate = next(row for row in contract["three_mf"] if any(item["part"] == missing for item in row["parts"]))
    damaged_3mf = scratch / "missing-build-item.3mf"
    omit_instance(source_path(source, plate["file"]), damaged_3mf, missing)
    build_diagnosis = require_detection(
        lambda: read_plate(damaged_3mf, plate["parts"], meshes, PLATE_ENVELOPE_MM, 0.0001),
        (f"printable build items differ, missing ['{missing}'], unexpected []",), require,
    )

    return {
        "obstructed_tank_cavity": {
            "check": "MFG-FEATURES", "observed_check_status": "FAIL", "diagnosis": stl_diagnosis,
            "same_outer_bounds": True, "added_volume_mm3": extra_volume,
        },
        "missing_printable_instance": {
            "check": "MFG-3MF", "observed_check_status": "FAIL", "diagnosis": build_diagnosis,
            "fixture_kept_mesh_resource": True,
        },
    }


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
    from engineering.adapters.common import require, sha256, source_path
    from engineering.adapters.meshes import read_stl

    source = args.source.resolve()
    master = args.master.resolve()
    master_digest = sha256(master)
    plan = json.loads(args.features.read_text(encoding="utf-8"))
    manifest_path = source / "Verification/export_manifest.json"
    manifest_digest = sha256(manifest_path)
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    require(manifest["native_sha256"] == master_digest, "Manufacturing manifest refers to a different master")
    policy = {
        "export_paths": {"Manufacture/": "Manufacture/"},
        "print_envelope_mm": PLATE_ENVELOPE_MM,
        "features": plan["features"],
    }

    checked_paths = {}
    meshes = {}
    for row in [*manifest["stl"], *manifest["three_mf"], *manifest["step"]]:
        path = source_path(source, row["file"])
        require(sha256(path) == row["sha256"], f"{path.name}: manufacturing file hash differs")
        checked_paths[path] = row["sha256"]
        if path.suffix == ".stl":
            meshes[row["part"]] = read_stl(path)
    require(len(manifest["step"]) == 1, "Expected the fitted STEP assembly")
    step = source_path(source, manifest["step"][0]["file"])
    verify_assembly(step, plan["fitted_step_samples"], require)

    doc = App.openDocument(str(master))
    try:
        native.recompute(doc)
        plate_report = manufacturing.verify_plates(source, policy, manifest, meshes)
        features = manufacturing.verify_features(doc, source, policy, manifest, meshes)
        with TemporaryDirectory(prefix="hays-print-isolated-defects-") as directory:
            defects = verify_defects(doc, source, manifest, policy, meshes, plan, Path(directory))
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
        "fitted_step_samples": plan["fitted_step_samples"],
        "plate_instances": plate_report["printable_instances"],
        "defect_fixtures": defects,
        "slicing": "NOT RUN",
        "physical_trials": "NOT RUN",
    }
    with args.report.open("x", encoding="utf-8") as stream:
        stream.write(json.dumps(report, indent=2, sort_keys=True) + "\n")


if __name__ == "__main__":
    main()
