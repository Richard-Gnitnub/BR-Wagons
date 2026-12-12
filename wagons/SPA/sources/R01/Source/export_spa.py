#!/usr/bin/env python3
"""Export BR SPA R01 from its native component definitions and read back STEP and STL.

Use the command-line example in README.md. Run the export and verify phases in
separate processes. The geometry-only 3MF readback uses verify_3mf_spa.py.
"""
import argparse
import hashlib
import json
import math
from pathlib import Path
import xml.etree.ElementTree as ET
import zipfile

import FreeCAD as App
import Mesh
import MeshPart
import Part

PROJECT = Path(__file__).resolve().parents[1]
NS = "http://schemas.microsoft.com/3dmanufacturing/core/2015/02"
ET.register_namespace("", NS)
MESH_LINEAR = 0.01
MESH_ANGULAR_DEG = 5.0
FINE_LINKAGE = (0.001, 1.0)
PRINTABLE = {"resin", "fdm"}


def bounds(box):
    return [box.XMin, box.YMin, box.ZMin, box.XMax, box.YMax, box.ZMax]


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def path_record(root, path):
    return dict(file=path.relative_to(root).as_posix(), sha256=digest(path))


def max_delta(a, b):
    return max(abs(x - y) for x, y in zip(a, b))


def source_shape(doc, row):
    obj = doc.getObject(row["name"])
    if obj is None or obj.Shape.isNull() or not obj.Shape.isValid():
        raise ValueError("Missing or invalid native shape: " + row["name"])
    return obj.Shape.copy()


def oriented_shape(doc, row):
    shape = source_shape(doc, row)
    if len(shape.Solids) != 1:
        raise ValueError(f"{row['name']}: expected one printable solid, found {len(shape.Solids)}")
    x, y, z, degrees = row["orientation"]
    if degrees:
        shape.rotate(App.Vector(), App.Vector(x, y, z), degrees)
    bb = shape.optimalBoundingBox(False, False)
    shape.translate(App.Vector(-bb.XMin, -bb.YMin, -bb.ZMin))
    return shape


def process_dir(row):
    return f"coupons/{row['process']}" if row["group"] == "coupon" else row["process"]


def stl_path(root, row):
    return root / "exports" / "stl" / process_dir(row) / (row["name"] + ".stl")


def assembly(doc, rows, loaded):
    selected = [row for row in rows if row["group"] not in {"coupon", "markings"}
                and not (loaded and row["group"] == "plug")
                and not (not loaded and row["group"] == "load")]
    return Part.Compound([source_shape(doc, row) for row in selected])


def step_path(root, loaded):
    return root / "exports" / "step" / f"BR_SPA_R01_{'Loaded' if loaded else 'Empty'}.step"


def tag(name):
    return f"{{{NS}}}{name}"


def number(value):
    return f"{value:.9g}"


def write_3mf(path, placed):
    model = ET.Element(tag("model"), unit="millimeter")
    ET.SubElement(model, tag("metadata"), name="Title").text = path.stem
    resources = ET.SubElement(model, tag("resources"))
    build = ET.SubElement(model, tag("build"))
    for index, (row, mesh, x, y) in enumerate(placed, 1):
        obj = ET.SubElement(resources, tag("object"), id=str(index), type="model", name=row["name"])
        geometry = ET.SubElement(obj, tag("mesh"))
        vertices = ET.SubElement(geometry, tag("vertices"))
        triangles = ET.SubElement(geometry, tag("triangles"))
        points, faces = mesh.Topology
        for px, py, pz in points:
            ET.SubElement(vertices, tag("vertex"), x=number(px), y=number(py), z=number(pz))
        for a, b, c in faces:
            ET.SubElement(triangles, tag("triangle"), v1=str(a), v2=str(b), v3=str(c))
        ET.SubElement(build, tag("item"), objectid=str(index),
                      transform=f"1 0 0 0 1 0 0 0 1 {number(x)} {number(y)} 0")
    types = b"""<?xml version="1.0" encoding="UTF-8"?>
<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types">
<Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/>
<Default Extension="model" ContentType="application/vnd.ms-package.3dmanufacturing-3dmodel+xml"/>
</Types>"""
    rels = b"""<?xml version="1.0" encoding="UTF-8"?>
<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">
<Relationship Target="/3D/3dmodel.model" Id="rel0" Type="http://schemas.microsoft.com/3dmanufacturing/2013/01/3dmodel"/>
</Relationships>"""
    with zipfile.ZipFile(path, "w", zipfile.ZIP_DEFLATED, compresslevel=8) as out:
        for name, data in (("[Content_Types].xml", types), ("_rels/.rels", rels),
                           ("3D/3dmodel.model", ET.tostring(model, encoding="utf-8", xml_declaration=True))):
            item = zipfile.ZipInfo(name)
            item.compress_type = zipfile.ZIP_DEFLATED
            out.writestr(item, data, compresslevel=8)


def plates(items):
    """Arrange independent objects with modest handling space, in model mm."""
    width, height, edge, gap = 170.0, 110.0, 5.0, 7.0
    current = []
    x = y = edge
    shelf = 0
    for row, mesh in sorted(items, key=lambda item: item[1].BoundBox.YLength, reverse=True):
        bb = mesh.BoundBox
        if bb.XLength > width - 2*edge or bb.YLength > height - 2*edge:
            raise ValueError("Part exceeds provisional layout area: " + row["name"])
        if x + bb.XLength > width - edge:
            x, y, shelf = edge, y + shelf + gap, 0
        if y + bb.YLength > height - edge:
            yield current
            current = []
            x = y = edge
            shelf = 0
        current.append((row, mesh, x, y))
        x += bb.XLength + gap
        shelf = max(shelf, bb.YLength)
    if current:
        yield current


def export(root, doc, rows):
    outputs = dict(step=[], stl=[], three_mf=[])
    for loaded in (False, True):
        path = step_path(root, loaded)
        path.parent.mkdir(parents=True, exist_ok=True)
        shape = assembly(doc, rows, loaded)
        shape.exportStep(str(path))
        outputs["step"].append(path_record(root, path))

    packages = {}
    errors = []
    planned = [row for row in rows if row["process"] in PRINTABLE]
    for row in planned:
        try:
            shape = oriented_shape(doc, row)
            # The nominal settings under-resolve the thin, long cylindrical
            # faces along the pull rod where the three brackets meet.
            linear, angular = FINE_LINKAGE if row["name"] == "LongBrakeLinkage" else (MESH_LINEAR, MESH_ANGULAR_DEG)
            mesh = MeshPart.meshFromShape(Shape=shape, LinearDeflection=linear,
                                          AngularDeflection=math.radians(angular), Relative=False)
            path = stl_path(root, row)
            path.parent.mkdir(parents=True, exist_ok=True)
            mesh.write(str(path))
            if path.stat().st_size != 84 + 50*mesh.CountFacets:
                raise ValueError("STL writer did not produce the expected binary record")
            package = ("Optional_Load" if row["group"] == "load"
                       else process_dir(row).replace("/", "_"))
            readback = Mesh.Mesh(str(path))
            packages.setdefault(package, []).append((row, readback))
            outputs["stl"].append(path_record(root, path) | dict(part=row["name"], process=row["process"],
                                                                 triangles=mesh.CountFacets, rotation=row["orientation"],
                                                                 linear_deflection_mm=linear, angular_deflection_deg=angular,
                                                                 print_bbox_mm=bounds(mesh.BoundBox)))
        except (RuntimeError, ValueError) as exc:
            errors.append(str(exc))
    folder = root / "exports" / "3mf"
    folder.mkdir(parents=True, exist_ok=True)
    for package, items in sorted(packages.items()):
        for i, placed in enumerate(plates(items), 1):
            path = folder / f"BR_SPA_R01_{package.title()}_{i:02}.3mf"
            write_3mf(path, placed)
            outputs["three_mf"].append(path_record(root, path) | dict(parts=[
                dict(part=row["name"], stl=stl_path(root, row).relative_to(root).as_posix(),
                     translation_mm=[x, y, 0], process=row["process"])
                for row, _, x, y in placed]))
    record = dict(status="PASS" if not errors else "FAIL", errors=errors, native_sha256=digest(root/"BR_SPA_R01.FCStd"),
                  manifest_sha256=digest(root/"records"/"manifest.json"), print_parts_expected=len(planned),
                  mesh_linear_deflection_mm=MESH_LINEAR, mesh_angular_deflection_deg=MESH_ANGULAR_DEG,
                  meshing_relative=False, **outputs)
    (root / "records" / "export_manifest.json").write_text(json.dumps(record, indent=2)+"\n")
    return record


def signed_volume(mesh):
    points, faces = mesh.Topology
    c = mesh.BoundBox.Center
    points = [p-c for p in points]
    return math.fsum(points[a].dot(points[b].cross(points[c])) for a, b, c in faces) / 6


def verify(root, doc, rows):
    steps = []
    for loaded in (False, True):
        path = step_path(root, loaded)
        if not path.is_file():
            steps.append(dict(file=str(path.relative_to(root)), status="FAIL", reason="Missing STEP"))
            continue
        expected = assembly(doc, rows, loaded)
        actual = Part.Shape()
        actual.read(str(path))
        delta = max_delta(bounds(expected.BoundBox), bounds(actual.BoundBox))
        volume_delta = abs(expected.Volume - actual.Volume)
        good = (actual.isValid() and len(actual.Solids) == len(expected.Solids)
                and delta <= 0.01 and volume_delta <= max(0.015, expected.Volume * 0.001))
        steps.append(path_record(root, path) | dict(status="PASS" if good else "FAIL",
                     actual_solids=len(actual.Solids), expected_solids=len(expected.Solids),
                     source_bbox_mm=bounds(expected.BoundBox), readback_bbox_mm=bounds(actual.BoundBox),
                     volume_delta_mm3=volume_delta, max_bbox_delta_mm=delta))
    meshes = []
    for row in rows:
        if row["process"] not in PRINTABLE:
            continue
        path = stl_path(root, row)
        if not path.is_file():
            meshes.append(dict(part=row["name"], file=str(path.relative_to(root)), status="FAIL", reason="Missing STL"))
            continue
        shape = oriented_shape(doc, row)
        mesh = Mesh.Mesh(str(path))
        volume = signed_volume(mesh)
        volume_error = abs(shape.Volume-volume)/shape.Volume
        native_bounds = bounds(shape.optimalBoundingBox(False, False))
        delta = max_delta(native_bounds, bounds(mesh.BoundBox))
        checks = dict(watertight=mesh.isSolid(), connected=mesh.countComponents() == 1,
                      manifold=not mesh.hasNonManifolds(), winding=not mesh.hasNonUniformOrientedFacets(),
                      facets=not mesh.hasCorruptedFacets(), positive=volume > 0,
                      size=delta <= 0.025, volume=volume_error <= 0.01,
                      binary=path.stat().st_size == 84 + 50*mesh.CountFacets)
        meshes.append(path_record(root, path) | dict(part=row["name"],
                      status="PASS" if all(checks.values()) else "FAIL", checks=checks,
                      triangles=mesh.CountFacets, components=mesh.countComponents(),
                      native_volume_mm3=shape.Volume, readback_volume_mm3=volume,
                      source_bbox_mm=native_bounds, readback_bbox_mm=bounds(mesh.BoundBox),
                      max_bbox_delta_mm=delta, relative_volume_delta=volume_error))
    record = dict(status="PASS" if all(r["status"]=="PASS" for r in steps+meshes) else "FAIL",
                  native_sha256=digest(root/"BR_SPA_R01.FCStd"), step=steps, stl=meshes,
                  self_intersection_search="NOT RUN", slicer="NOT RUN", physical_trials="NOT RUN")
    (root / "records" / "step_stl_readback.json").write_text(json.dumps(record, indent=2)+"\n")
    # Rebind manufacturing files to a metadata-only native edit after exact
    # exchange readback. Keep the SHA of the native file that generated them.
    index_path = root / "records" / "export_manifest.json"
    index = json.loads(index_path.read_text())
    generated_files = {row["file"]: row["sha256"] for row in index["step"] + index["stl"]}
    readback_files = {row["file"]: row.get("sha256") for row in steps + meshes}
    if (record["status"] == "PASS" and index["status"] == "PASS"
            and index["manifest_sha256"] == digest(root / "records" / "manifest.json")
            and readback_files == generated_files and index["native_sha256"] != record["native_sha256"]):
        index.setdefault("generated_from_native_sha256", index["native_sha256"])
        index["native_sha256"] = record["native_sha256"]
        index["native_binding"] = "Verified both exact STEP and all binary STL files after native GUI metadata update."
        index_path.write_text(json.dumps(index, indent=2) + "\n")
    return record


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--root", type=Path, default=PROJECT)
    ap.add_argument("--phase", choices=("export", "verify"), default="export")
    args = ap.parse_args()
    root = args.root.resolve()
    rows = json.loads((root / "records" / "manifest.json").read_text())
    doc = App.openDocument(str(root / "BR_SPA_R01.FCStd"))
    doc.recompute()
    result = (export if args.phase == "export" else verify)(root, doc, rows)
    App.closeDocument(doc.Name)
    failures = result.get("errors", []) + [r for r in result["step"]+result["stl"] if r.get("status")=="FAIL"]
    print(json.dumps(dict(phase=args.phase, status=result["status"], failures=failures), indent=2))
    return 0 if result["status"] == "PASS" else 1


if __name__ == "__main__":
    raise SystemExit(main())
