"""Run defect controls on disposable geometry and package copies."""

from collections.abc import Iterator
from contextlib import contextmanager
from pathlib import Path
from tempfile import TemporaryDirectory
from typing import Any
from xml.etree import ElementTree as ET
from zipfile import ZipFile

import FreeCAD as App
import MeshPart
import Part

from engineering.adapters import manufacturing, native
from engineering.adapters.common import Record, require, trusted_record
from engineering.adapters.meshes import read_plate, read_stl


@contextmanager
def _mutated_object(doc: Any, mutation: Record) -> Iterator[None]:
    target = native.component(doc, mutation["object"])
    kind = mutation["kind"]
    if kind == "expression":
        name = mutation["property"]
        previous = dict(target.ExpressionEngine).get(name)
        root_property = name.lstrip(".").split(".", 1)[0]
        saved = getattr(target, root_property)
        target.setExpression(name, mutation["inject"])

        def restore() -> None:
            target.setExpression(name, previous)
            if previous is None:
                setattr(target, root_property, saved)
    elif kind == "translation":
        original = target.Placement
        placement = App.Placement(original)
        placement.Base = placement.Base + App.Vector(*mutation["inject"])
        target.Placement = placement
        def restore() -> None:
            target.Placement = original
    elif kind == "remove-instance":
        group = target.Group
        kept = [obj for obj in group if obj.Name != mutation["inject"]]
        require(len(kept) + 1 == len(group), f"No member to omit: {mutation['inject']}")
        target.Group = kept
        def restore() -> None:
            target.Group = group
    else:
        raise ValueError(f"Unknown mutation kind {kind}")
    try:
        native.recompute(doc)
        yield
    finally:
        restore()
        native.recompute(doc)


def _expect_diagnosis(function: Any, expected: str) -> str:
    try:
        function()
    except ValueError as error:
        message = str(error)
        require(expected in message, f"Expected a defect-specific diagnosis {expected!r}, obtained {message}")
        return message
    raise ValueError(f"Mutation was accepted; expected {expected!r}")


def native_cases(doc: Any, rows: list[Record], view: ET.Element, policy: Record) -> Record:
    detections = {}
    with TemporaryDirectory(prefix="native-negative-") as working:
        restored = Path(working) / "expression.FCStd"
        verifiers = {
            "CAD-FEATURES": lambda: native.features(doc, policy),
            "CAD-VIEWS": lambda: native.placements(doc, rows, view, policy),
            "CAD-DIMENSIONS": lambda: native.dimensions(doc, policy),
            "CAD-INTERFACES": lambda: native.clearances(doc, policy),
            "CAD-PARAMETERS": lambda: native.edits(doc, rows, policy, restored),
        }
        for mutation in policy["native_mutations"]:
            check_id = mutation["check"]
            with _mutated_object(doc, mutation):
                message = _expect_diagnosis(verifiers[check_id], mutation["expected_diagnosis"])
            detections[mutation["id"]] = {
                "check": check_id, "observed_check_status": "FAIL", "diagnosis": message,
            }
        native.features(doc, policy)
        native.dimensions(doc, policy)
        native.placements(doc, rows, view, policy)
    return {"detections": detections, "source_bytes_mutated": False}


def manufacturing_cases(doc: Any, source: Path, policy: Record, meshes: dict[str, Any]) -> Record:
    config = policy["manufacturing_mutations"]
    expected = trusted_record(source, policy["exports"])
    coupon = config["part"]
    route = next(row for row in expected["three_mf"] if coupon in {item["part"] for item in row["parts"]})
    package = manufacturing.mapped_export(source, policy, route["file"])
    part = next(row for row in expected["stl"] if row["part"] == coupon)
    with TemporaryDirectory(prefix="manufacturing-negative-") as directory:
        working = Path(directory)
        amended = working / "missing-instance.3mf"
        with ZipFile(package) as original, ZipFile(amended, "w") as changed:
            model = ET.fromstring(original.read("3D/3dmodel.model"))
            core = "{http://schemas.microsoft.com/3dmanufacturing/core/2015/02}"
            build = model.find(core + "build")
            require(build is not None, "Missing build for the omission fixture")
            if build is None:
                raise ValueError("Missing build for the omission fixture")
            object_id = next(row.attrib["id"] for row in model.findall(f"{core}resources/{core}object")
                             if row.attrib["name"] == coupon)
            item = next(item for item in build if item.attrib["objectid"] == object_id)
            build.remove(item)
            for member in original.infolist():
                changed.writestr(member, ET.tostring(model) if member.filename == "3D/3dmodel.model"
                                 else original.read(member))
        omission = _expect_diagnosis(
            lambda: read_plate(amended, route["parts"], meshes, policy["print_envelope_mm"], 0.0001),
            f"missing ['{coupon}']",
        )

        # Replace a valid bored bearing coupon with its filled, valid box.
        # Binary STL changed in scratch only. Catch by direct comparison to BRep.
        native_shape, _, _ = manufacturing.geometry_transform(native.shape(doc, coupon), part["rotation"])
        fresh_native = MeshPart.meshFromShape(
            Shape=native_shape, LinearDeflection=0.01, AngularDeflection=0.08726646, Relative=False,
        )
        box = native_shape.BoundBox
        filled = Part.makeBox(box.XLength, box.YLength, box.ZLength)
        path = working / "filled-bore.stl"
        MeshPart.meshFromShape(Shape=filled, LinearDeflection=0.01, Relative=False).write(str(path))
        facets = read_stl(path)
        infilled = _expect_diagnosis(
            lambda: manufacturing.compare_tessellation(fresh_native, facets, policy["mesh_vertex_tolerance_mm"]),
            "No fresh native-mesh vertex near exported point",
        )

        loose = Part.makeBox(0.1, 0.1, 0.15, App.Vector(5.5, 0.0, 0.0))
        disjoint = Part.Compound([native_shape, loose])
        path = working / "disconnected-geometry.stl"
        MeshPart.meshFromShape(Shape=disjoint, LinearDeflection=0.01, Relative=False).write(str(path))
        disconnected = _expect_diagnosis(
            lambda: manufacturing.inspected_stl(path, len(read_stl(path))),
            "STL has disconnected printable regions",
        )
    return {
        "detections": {
            "missing-printable-instance-retained-mesh": {"check": "MFG-3MF", "observed_check_status": "FAIL",
                                                         "diagnosis": omission},
            "infilled-bearing-coupon-stl": {"check": "MFG-STL", "observed_check_status": "FAIL",
                                            "diagnosis": infilled},
            "disconnected-printable-regions": {"check": "MFG-STL", "observed_check_status": "FAIL",
                                               "diagnosis": disconnected},
        },
        "checksum_gate_bypassed_for_disposable_inputs": True,
    }
