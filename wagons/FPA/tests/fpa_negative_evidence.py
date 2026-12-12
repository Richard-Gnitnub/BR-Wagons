"""Exercise the real FPA native fit and printable build-item verifiers on disposable data."""

import argparse
import json
import shutil
import sys
import xml.etree.ElementTree as ET
from pathlib import Path
from tempfile import TemporaryDirectory
from zipfile import ZIP_DEFLATED, ZipFile

import FreeCAD as App

parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument("--repo", type=Path, required=True)
parser.add_argument("--source", type=Path, required=True)
parser.add_argument("--policy", type=Path, required=True)
parser.add_argument("--output", type=Path, required=True)
args = parser.parse_args()
sys.path.insert(0, str(args.repo.resolve()))

from engineering.adapters import manufacturing, native  # noqa: E402
from engineering.adapters.common import close, maximum_delta, require, sha256, trusted_record  # noqa: E402
from engineering.adapters.meshes import read_stl  # noqa: E402


def rejection(function, expected, *parameters):
    try:
        function(*parameters)
    except ValueError as error:
        require(expected in str(error), f"Unexpected rejection: {error}")
        return {"status": "PASS", "detected": str(error)}
    raise AssertionError(f"Negative case was not detected: {expected}")


def verify():
    source = args.source.resolve()
    policy = json.loads(args.policy.read_text(encoding="utf-8"))
    master = source / policy["master"]
    native_sha = sha256(master)
    export_policy = trusted_record(source, policy["exports"])
    sentinel_3mf = source / export_policy["three_mf"][0]["file"]
    untouched_plate_sha = sha256(sentinel_3mf)
    meshes = {route["part"]: read_stl(source / route["file"]) for route in export_policy["stl"]}
    manufacturing.verify_plates(source, policy, export_policy, meshes)

    doc = App.openDocument(str(master))
    try:
        native.recompute(doc)
        native.clearances(doc, policy)
        census = trusted_record(source, policy["census"])
        configurations = policy["link_configurations"]
        native.link_configurations(doc, census, configurations)
        link = doc.getObject("Link_Empty_container_Russell_container_shell_regular_rib_candidate")
        original_placement = link.LinkPlacement
        baseline_shape = link.Shape
        link.LinkPlacement = App.Placement(original_placement.Base, App.Rotation(App.Vector(0, 0, 1), 180))
        native.recompute(doc)
        require(maximum_delta(native.bounds(link.Shape.BoundBox), native.bounds(baseline_shape.BoundBox)) < 1e-6,
                "Symmetric rotation fixture changed bounds")
        close(link.Shape.Volume, baseline_shape.Volume, 1e-6, "Symmetric rotation fixture volume")
        rotated = rejection(native.link_configurations, "unexpected native link transform", doc, census,
                            configurations)
        link.LinkPlacement = original_placement
        native.recompute(doc)
        sheet = doc.getObject(policy["spreadsheet"])
        sheet.set(sheet.getCellFromAlias("LoadClearance"), "-0.15")
        native.recompute(doc)
        interference = rejection(native.clearances, "carrier-to-container:", doc, policy)
    finally:
        App.closeDocument(doc.Name)

    with TemporaryDirectory(prefix="fpa-negative-") as directory:
        staged = Path(directory)
        for route in export_policy["three_mf"]:
            initial = source / route["file"]
            copy = staged / route["file"]
            copy.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(initial, copy)
        variant = staged / sentinel_3mf.relative_to(source)
        with ZipFile(variant) as existing:
            members = {member: existing.read(member) for member in existing.namelist()}
        standard = "{http://schemas.microsoft.com/3dmanufacturing/core/2015/02}"
        model_key = "3D/3dmodel.model"
        model = ET.fromstring(members[model_key])
        build = model.find(standard + "build")
        require(build is not None and len(build), "Missing baseline 3MF build items")
        build.remove(build[0])
        members[model_key] = ET.tostring(model, encoding="utf-8")
        with ZipFile(variant, "w", compression=ZIP_DEFLATED) as output:
            for member, contents in members.items():
                output.writestr(member, contents)
        omitted = rejection(manufacturing.verify_plates, "printable build items differ", staged, policy,
                            export_policy, meshes)

    require(native_sha == sha256(master) and untouched_plate_sha == sha256(sentinel_3mf),
            "A negative case modified retained native or manufacturing evidence")
    report = {"status": "PASS", "native_sha256": native_sha, "source_unchanged": True,
              "checks": {"FPA-NEGATIVE-SYMMETRIC-LINK-ROTATION": rotated, "FPA-NEGATIVE-LOAD-FIT": interference,
                         "FPA-NEGATIVE-MISSING-3MF-ITEM": omitted}}
    args.output.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")


verify()
