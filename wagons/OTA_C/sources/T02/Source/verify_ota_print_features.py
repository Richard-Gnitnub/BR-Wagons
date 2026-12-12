"""Verify fitted small details through native, STL and placed 3MF geometry."""

import argparse
import json
import math
import sys
import xml.etree.ElementTree as ET
from pathlib import Path
from tempfile import TemporaryDirectory
from zipfile import ZipFile

import FreeCAD as App
import MeshPart
import Part


def rejected(function, expected):
    """Require the changed scratch geometry to fail for the expected reason."""
    try:
        function()
    except ValueError as error:
        if expected in str(error):
            return str(error)
        raise
    raise ValueError(f"Disposable defect was accepted. Expected {expected!r}")


def omit_instance(source, output, name):
    ns = "{http://schemas.microsoft.com/3dmanufacturing/core/2015/02}"
    with ZipFile(source) as original, ZipFile(output, "x") as amended:
        model = ET.fromstring(original.read("3D/3dmodel.model"))
        resource = next(row for row in model.findall(f"{ns}resources/{ns}object") if row.attrib["name"] == name)
        build = model.find(ns + "build")
        if build is None:
            raise ValueError("Missing printable build in the unmodified 3MF")
        item = next(row for row in build if row.attrib["objectid"] == resource.attrib["id"])
        build.remove(item)
        for row in original.infolist():
            amended.writestr(row, ET.tostring(model) if row.filename == "3D/3dmodel.model"
                             else original.read(row))


def fill_guide(doc, feature, dimensions, route, path, manufactured, get_shape, read_stl, require):
    """Block a real narrow guide slot inside its original exterior envelope."""
    shape = get_shape(doc, feature["part"])
    probe = feature["void_points_mm"][0]
    corner = App.Vector(*(coordinate - size / 2 for coordinate, size in zip(probe, dimensions, strict=True)))
    filler = Part.makeBox(*dimensions, corner)
    modified = shape.fuse(filler)
    require(modified.isValid() and len(modified.Solids) == 1 and modified.Volume > shape.Volume + 0.001,
            "The filled guide fixture did not produce one connected changed solid")
    _, rotation, translation = manufactured.geometry_transform(shape, route["rotation"])
    modified.Placement = App.Placement(translation, rotation).multiply(modified.Placement)
    MeshPart.meshFromShape(
        Shape=modified, LinearDeflection=route["linear_deflection_mm"],
        AngularDeflection=math.radians(route["angular_deflection_deg"]), Relative=False,
    ).write(str(path))
    facets = read_stl(path)
    manufactured.inspected_stl(path, len(facets))
    return facets


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--repo", type=Path, required=True, help="BR-Wagons checkout for verifier adapters")
    parser.add_argument("--master", type=Path, required=True)
    parser.add_argument("--source", type=Path, required=True, help="Directory with Manufacture and Verification")
    parser.add_argument("--report", type=Path, required=True)
    parser.add_argument("--features", type=Path, default=Path(__file__).with_name("print_features.json"))
    args = parser.parse_args()

    sys.path.insert(0, str(args.repo.resolve()))
    from engineering.adapters import manufacturing, native
    from engineering.adapters.common import require, sha256
    from engineering.adapters.meshes import read_plate, read_stl

    source = args.source.resolve(strict=True)
    master = args.master.resolve(strict=True)
    contract = json.loads((source / "Verification/export_manifest.json").read_bytes())
    reads = json.loads((source / "Verification/manufacturing-readback.json").read_bytes())
    plan = json.loads(args.features.read_bytes())
    require(sha256(master) == contract["native_sha256"] == reads["native_sha256"],
            "The mesh routes refer to a different native master")
    envelope = reads["plate_envelope_mm"]
    policy = {"export_paths": {"Manufacture/": "Manufacture/"}, "features": plan["features"]}
    stl = {route["part"]: route for route in contract["stl"]}
    hashes = {route["file"]: sha256(source / route["file"]) for route in [*contract["stl"], *contract["three_mf"]]}
    require(all(route["sha256"] == hashes[route["file"]] for route in [*contract["stl"], *contract["three_mf"]]),
            "STL or 3MF export bytes differ from their verified route")
    facets = {name: read_stl(source / row["file"]) for name, row in stl.items()}

    doc = App.openDocument(str(master))
    try:
        native.recompute(doc)
        good = manufacturing.verify_features(doc, source, policy, contract, facets)
        placements = manufacturing.verify_plates(source, {"export_paths": policy["export_paths"],
                                                 "print_envelope_mm": envelope}, contract, facets)
        cases = plan["negative_fixtures"]
        with TemporaryDirectory(prefix="ota-print-defects-") as directory:
            scratch = Path(directory)
            missing_name = cases["omit_part"]
            route = next(row for row in contract["three_mf"] if missing_name in {p["part"] for p in row["parts"]})
            incomplete = scratch / "missing-built-stake.3mf"
            omit_instance(source / route["file"], incomplete, missing_name)
            missing = rejected(lambda: read_plate(incomplete, route["parts"], facets, envelope, 0.0001),
                               f"missing ['{missing_name}']")

            feature = next(row for row in plan["features"] if row["id"] == cases["blocked_guide_feature"])
            name = feature["part"]
            filled = fill_guide(doc, feature, cases["fill_size_mm"], stl[name],
                                scratch / "filled-strap-guide.stl", manufacturing, native.shape, read_stl, require)
            filled_meshes = {**facets, name: filled}
            obstructed = rejected(
                lambda: manufacturing.verify_features(doc, source, policy, contract, filled_meshes),
                f"{feature['id']}: STL obstructed void samples",
            )

        require(all(sha256(source / path) == digest for path, digest in hashes.items())
                and sha256(master) == contract["native_sha256"], "Verification changed source input bytes")
        result = {
            "status": "PASS", "native_sha256": contract["native_sha256"], **good,
            "printable_instances": placements["printable_instances"],
            "negative_fixtures": {"missing-placed-stake": missing, "blocked-strap-guide": obstructed},
            "fresh_slicing": "NOT RUN", "physical_trials": "NOT RUN",
        }
        with args.report.open("x", encoding="utf-8") as stream:
            stream.write(json.dumps(result, indent=2, sort_keys=True) + "\n")
        print(f"PASS. {len(good['features'])} feature groups and two disposable defect fixtures.")
    finally:
        App.closeDocument(doc.Name)


if __name__ == "__main__":
    main()
