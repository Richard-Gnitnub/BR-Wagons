#!/usr/bin/env python3
"""Generate STEP, print-oriented binary STL, 3MF layouts and a CAD render scene."""

import argparse
from collections import defaultdict
import hashlib
import json
import math
from pathlib import Path
import re
import xml.etree.ElementTree as ET
from zipfile import ZIP_DEFLATED, ZipFile, ZipInfo

import FreeCAD as App
import Mesh
import MeshPart
import Part


PROJECT = Path(__file__).resolve().parents[1]
NS = "http://schemas.microsoft.com/3dmanufacturing/core/2015/02"
ET.register_namespace("", NS)
DEFAULT_TESSELLATION = (0.01, 5.0)
FINE_LINKAGE = (0.001, 1.0)
PRINT_MATERIALS = {"resin", "fdm"}
PLATE_ENVELOPE = {"resin": (170.0, 110.0), "fdm": (244.0, 244.0)}


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def bounds(box):
    return [box.XMin, box.YMin, box.ZMin, box.XMax, box.YMax, box.ZMax]


def record(root, path):
    return {"file": path.relative_to(root).as_posix(), "sha256": digest(path)}


def write_json(path, value):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(value, indent=2) + "\n", encoding="utf-8")


def print_material(row):
    return row["material"].lower()


def slug(row):
    return row.get("slug", row["object"])


def validate_manifest(rows):
    allowed_name = re.compile(r"[A-Za-z0-9][A-Za-z0-9_-]*\Z")
    names = set()
    for row in rows:
        name = slug(row)
        if not allowed_name.fullmatch(name) or name in names:
            raise ValueError(f"Invalid or repeated component name: {name}")
        names.add(name)
        quantity = row.get("quantity", 1)
        if type(quantity) is not int or quantity < 1:
            raise ValueError(f"Invalid print quantity for {name}: {quantity}")
        if row.get("assembly") and row.get("load"):
            raise ValueError(f"{name} cannot be both standard and loaded-only geometry")


def source_shape(doc, row):
    obj = doc.getObject(row["object"])
    if obj is None or not hasattr(obj, "Shape") or obj.Shape.isNull() or not obj.Shape.isValid():
        raise ValueError(f"Missing or invalid native shape: {row['object']}")
    shape = obj.Shape.copy()
    if placement := row.get("placement_deg"):
        for axis, angle in zip((App.Vector(1, 0, 0), App.Vector(0, 1, 0), App.Vector(0, 0, 1)), placement):
            if angle:
                shape.rotate(App.Vector(), axis, angle)
    if placement := row.get("placement_mm"):
        shape.translate(App.Vector(*placement))
    return shape


def print_shape(doc, row):
    shape = source_shape(doc, row)
    if len(shape.Solids) != 1 or shape.Volume <= 0:
        raise ValueError(f"{slug(row)}: expected one positive-volume printable solid")
    angles = row.get("orientation_deg", [0, 0, 0])
    for axis, angle in zip((App.Vector(1, 0, 0), App.Vector(0, 1, 0), App.Vector(0, 0, 1)), angles, strict=True):
        if angle:
            shape.rotate(App.Vector(), axis, angle)
    box = shape.optimalBoundingBox(False, False)
    shape.translate(App.Vector(-box.XMin, -box.YMin, -box.ZMin))
    return shape


def stl_path(root, row):
    directory = root / "stl" / print_material(row)
    if row.get("group") == "coupon":
        directory /= "coupons"
    elif row.get("load"):
        directory /= "load"
    return directory / (slug(row) + ".stl")


def step_path(root, loaded):
    state = "Loaded" if loaded else "Empty"
    return root / "step" / f"BR_SKA_R01_{state}.step"


def assembled(doc, rows, loaded):
    parts = [source_shape(doc, row) for row in rows if row.get("step", True)
             and (row.get("assembly") or (loaded and row.get("load")))]
    if not parts:
        raise ValueError("Assembly has no exportable geometry")
    return Part.Compound(parts)


def tag(name):
    return f"{{{NS}}}{name}"


def fmt(value):
    return f"{value:.9g}"


def write_3mf(path, placed):
    model = ET.Element(tag("model"), unit="millimeter")
    ET.SubElement(model, tag("metadata"), name="Title").text = path.stem
    resources = ET.SubElement(model, tag("resources"))
    build = ET.SubElement(model, tag("build"))
    for identifier, (name, mesh, x, y) in enumerate(placed, 1):
        item_id = str(identifier)
        obj = ET.SubElement(resources, tag("object"), id=item_id, type="model", name=name)
        geometry = ET.SubElement(obj, tag("mesh"))
        vertices = ET.SubElement(geometry, tag("vertices"))
        triangles = ET.SubElement(geometry, tag("triangles"))
        points, faces = mesh.Topology
        for px, py, pz in points:
            ET.SubElement(vertices, tag("vertex"), x=fmt(px), y=fmt(py), z=fmt(pz))
        for a, b, c in faces:
            ET.SubElement(triangles, tag("triangle"), v1=str(a), v2=str(b), v3=str(c))
        ET.SubElement(build, tag("item"), objectid=item_id, transform=f"1 0 0 0 1 0 0 0 1 {fmt(x)} {fmt(y)} 0")

    types = b'''<?xml version="1.0" encoding="UTF-8"?>
<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types">
<Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/>
<Default Extension="model" ContentType="application/vnd.ms-package.3dmanufacturing-3dmodel+xml"/>
</Types>'''
    rels = b'''<?xml version="1.0" encoding="UTF-8"?>
<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">
<Relationship Target="/3D/3dmodel.model" Id="rel0" Type="http://schemas.microsoft.com/3dmanufacturing/2013/01/3dmodel"/>
</Relationships>'''
    members = {
        "[Content_Types].xml": types,
        "_rels/.rels": rels,
        "3D/3dmodel.model": ET.tostring(model, encoding="utf-8", xml_declaration=True),
    }
    with ZipFile(path, "w") as archive:
        for member, data in members.items():
            info = ZipInfo(member)
            info.compress_type = ZIP_DEFLATED
            archive.writestr(info, data, compresslevel=8)


def plates(items, envelope, material):
    width, height = envelope
    edge, gap = 5.0, 6.0
    # Reserve the X1C front strip where the purge/cutter keepout can reject a layout.
    front = 30.0 if material == "fdm" else edge
    current = []
    x, y = edge, front
    shelf = 0.0
    for row, mesh in sorted(items, key=lambda item: item[1].BoundBox.YLength, reverse=True):
        box = mesh.BoundBox
        name, quantity = slug(row), row.get("quantity", 1)
        if box.XLength > width - 2 * edge or box.YLength > height - front - edge:
            raise ValueError(f"{name} exceeds its {width:g} × {height:g} mm print layout")
        for instance in range(1, quantity + 1):
            if x + box.XLength > width - edge:
                x, y, shelf = edge, y + shelf + gap, 0.0
            if y + box.YLength > height - edge:
                yield current
                current, x, y, shelf = [], edge, front, 0.0
            instance_name = f"{name}_{instance:02}" if quantity > 1 else name
            current.append((row, instance_name, mesh, x, y))
            x += box.XLength + gap
            shelf = max(shelf, box.YLength)
    if current:
        yield current


def mesh_settings(row):
    if "linear_deflection_mm" in row or "angular_deflection_deg" in row:
        return row.get("linear_deflection_mm", 0.01), row.get("angular_deflection_deg", 5.0)
    return FINE_LINKAGE if row["object"] == "LongBrakeLinkage" else DEFAULT_TESSELLATION


def plate_name(row):
    base = print_material(row)
    suffix = row.get("plate") or ("coupons" if row.get("group") == "coupon" else "load" if row.get("load") else "parts")
    if not re.fullmatch(r"[A-Za-z0-9_-]+", suffix):
        raise ValueError(f"Unsafe plate name: {suffix}")
    return f"{base}_{suffix.lower()}"


def export(root, doc, rows, binding):
    steps, stls, three_mf = [], [], []
    for loaded in (False, True):
        path = step_path(root, loaded)
        path.parent.mkdir(parents=True, exist_ok=True)
        assembled(doc, rows, loaded).exportStep(str(path))
        steps.append(record(root, path))

    errors = []
    grouped = defaultdict(list)
    planned = [row for row in rows if print_material(row) in PRINT_MATERIALS]
    for row in planned:
        try:
            shape = print_shape(doc, row)
            linear, angular = mesh_settings(row)
            mesh = MeshPart.meshFromShape(Shape=shape, LinearDeflection=linear,
                                          AngularDeflection=math.radians(angular), Relative=False)
            path = stl_path(root, row)
            path.parent.mkdir(parents=True, exist_ok=True)
            mesh.write(str(path))
            if mesh.CountFacets == 0 or path.stat().st_size != 84 + 50 * mesh.CountFacets:
                raise ValueError(f"{slug(row)}: missing or malformed binary STL")
            # Use the re-read STL geometry for 3MF so both deliverables share exact float32 facets.
            grouped[plate_name(row)].append((row, Mesh.Mesh(str(path))))
            stls.append(record(root, path) | {"part": slug(row), "native_object": row["object"],
                        "material": print_material(row), "quantity": row.get("quantity", 1),
                        "triangles": mesh.CountFacets, "orientation_deg": row.get("orientation_deg", [0, 0, 0]),
                        "linear_deflection_mm": linear, "angular_deflection_deg": angular,
                        "print_bbox_mm": bounds(mesh.BoundBox)})
        except (RuntimeError, ValueError) as exc:
            errors.append(str(exc))

    for group, items in sorted(grouped.items()):
        material = print_material(items[0][0])
        envelope = PLATE_ENVELOPE[material]
        for index, placed in enumerate(plates(items, envelope, material), 1):
            path = root / "3mf" / f"BR_SKA_R01_{group}_{index:02}.3mf"
            path.parent.mkdir(parents=True, exist_ok=True)
            write_3mf(path, [(name, mesh, x, y) for _, name, mesh, x, y in placed])
            three_mf.append(record(root, path) | {"material": material, "layout_envelope_mm": envelope,
                            "parts": [{"part": slug(row), "name": name, "translation_mm": [x, y, 0],
                                       "stl": stl_path(root, row).relative_to(root).as_posix()}
                                      for row, name, _, x, y in placed]})

    report = binding | {"status": "PASS" if planned and not errors else "FAIL", "errors": errors,
                        "print_parts_expected": len(planned), "meshing_relative": False,
                        "step": steps, "stl": stls, "three_mf": three_mf}
    write_json(root / "verification" / "export_manifest.json", report)
    return report


def max_delta(values, actual):
    return max(abs(a - b) for a, b in zip(values, actual, strict=True))


def signed_volume(mesh):
    points, faces = mesh.Topology
    centre = mesh.BoundBox.Center
    points = [point - centre for point in points]
    return math.fsum(points[a].dot(points[b].cross(points[c])) for a, b, c in faces) / 6


def matches_solids(expected, actual):
    """Match individual STEP solids by position and volume, independent of import order."""
    unmatched = [(bounds(solid.BoundBox), solid.Volume) for solid in actual.Solids]
    for source in expected.Solids:
        source_bounds, source_volume = bounds(source.BoundBox), source.Volume
        for index, (shape_bounds, shape_volume) in enumerate(unmatched):
            if (max_delta(source_bounds, shape_bounds) <= 0.01 and
                    abs(source_volume - shape_volume) <= max(0.015, source_volume * 0.001)):
                unmatched.pop(index)
                break
        else:
            return False
    return not unmatched


def verify_step(root, doc, rows, loaded, generated):
    path = step_path(root, loaded)
    expected = assembled(doc, rows, loaded)
    actual = Part.Shape()
    actual.read(str(path))
    source_bounds, actual_bounds = bounds(expected.BoundBox), bounds(actual.BoundBox)
    volume_delta = abs(expected.Volume - actual.Volume)
    delta = max_delta(source_bounds, actual_bounds)
    checks = {"valid": actual.isValid(), "solid_count": len(actual.Solids) == len(expected.Solids),
              "bounds": delta <= 0.01, "volume": volume_delta <= max(0.015, expected.Volume * 0.001),
              "individual_solid_positions_and_volumes": matches_solids(expected, actual),
              "export_hash": digest(path) == generated[path.relative_to(root).as_posix()]}
    return record(root, path) | {"status": "PASS" if all(checks.values()) else "FAIL", "checks": checks,
            "readback_solids": len(actual.Solids), "source_solids": len(expected.Solids),
            "source_bbox_mm": source_bounds, "readback_bbox_mm": actual_bounds,
            "volume_delta_mm3": volume_delta, "max_bbox_delta_mm": delta}


def verify_stl(root, doc, row, generated):
    path = stl_path(root, row)
    shape = print_shape(doc, row)
    mesh = Mesh.Mesh(str(path))
    volume = signed_volume(mesh)
    volume_error = abs(shape.Volume - volume) / shape.Volume
    native_bounds, stl_bounds = bounds(shape.optimalBoundingBox(False, False)), bounds(mesh.BoundBox)
    delta = max_delta(native_bounds, stl_bounds)
    components = mesh.countComponents()
    checks = {"watertight": mesh.isSolid(), "connected": components == 1, "manifold": not mesh.hasNonManifolds(),
              "winding": not mesh.hasNonUniformOrientedFacets(), "facets": not mesh.hasCorruptedFacets(),
              "positive_volume": volume > 0, "size": delta <= 0.025, "volume": volume_error <= 0.01,
              "binary": path.stat().st_size == 84 + 50 * mesh.CountFacets,
              "print_floor": abs(stl_bounds[2]) <= 0.025,
              "export_hash": digest(path) == generated[path.relative_to(root).as_posix()]}
    return record(root, path) | {"part": slug(row), "status": "PASS" if all(checks.values()) else "FAIL",
            "checks": checks, "triangles": mesh.CountFacets, "components": components,
            "native_volume_mm3": shape.Volume, "readback_volume_mm3": volume,
            "source_bbox_mm": native_bounds, "readback_bbox_mm": stl_bounds,
            "max_bbox_delta_mm": delta, "relative_volume_delta": volume_error}


def verify(root, doc, rows, binding):
    index = json.loads((root / "verification" / "export_manifest.json").read_text())
    generation_matches = index["status"] == "PASS" and all(index[key] == value for key, value in binding.items())
    generated = {row["file"]: row["sha256"] for row in index["step"] + index["stl"]}
    steps = [verify_step(root, doc, rows, loaded, generated) for loaded in (False, True)]
    stls = [verify_stl(root, doc, row, generated) for row in rows if print_material(row) in PRINT_MATERIALS]
    good = generation_matches and bool(stls) and all(row["status"] == "PASS" for row in steps + stls)
    report = binding | {"status": "PASS" if good else "FAIL", "generation_matches": generation_matches,
                        "step": steps, "stl": stls, "physical_trials": "NOT RUN"}
    write_json(root / "verification" / "step_stl_readback.json", report)
    return report


def scene(path, doc, rows, binding):
    parts = []
    for row in rows:
        if not row.get("scene", True) or not (row.get("assembly") or row.get("load")):
            continue
        shape = source_shape(doc, row)
        points, triangles = shape.tessellate(row.get("scene_deflection_mm", 0.035))
        if not points or not triangles:
            raise ValueError(f"{slug(row)} has no display mesh")
        part = {"name": slug(row), "group": "load" if row.get("load") else row.get("group", "chassis"),
                "colour": row.get("colour", [0.18, 0.16, 0.15]),
                "triangles": triangles,
                "vertices": [[round(point.x, 6), round(point.y, 6), round(point.z, 6)] for point in points]}
        if "explode_mm" in row:
            part["explode"] = row["explode_mm"]
        if "metallic" in row:
            part["metallic"] = row["metallic"]
        parts.append(part)
    if not parts:
        raise ValueError("No assembly parts passed to renderer")
    path.parent.mkdir(parents=True, exist_ok=True)
    payload = binding | {"title": "BR SKA R01", "wagon_number": "460659", "parts": parts}
    path.write_text(json.dumps(payload, separators=(",", ":")) + "\n", encoding="utf-8")
    return {"status": "PASS", "scene_parts": len(parts), "sha256": digest(path)}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, default=PROJECT)
    parser.add_argument("--phase", choices=("export", "verify", "scene"), default="export")
    parser.add_argument("--scene", type=Path, help="Tessellation JSON output for --phase scene")
    args = parser.parse_args()
    root = args.root.resolve()
    manifest_path = root / "source" / "export_inputs.json"
    manifest = json.loads(manifest_path.read_text())
    rows = manifest["parts"]
    validate_manifest(rows)
    master = root / manifest.get("master", "cad/BR_SKA_R01.FCStd")
    binding = {"native_sha256": digest(master), "input_sha256": digest(manifest_path),
               "freecad_version": ".".join(App.Version()[:3])}
    doc = App.openDocument(str(master))
    try:
        doc.recompute()
        if args.phase == "scene":
            if args.scene is None:
                parser.error("--phase scene requires --scene")
            result = scene(args.scene, doc, rows, binding)
        elif args.phase == "export":
            result = export(root, doc, rows, binding)
        else:
            result = verify(root, doc, rows, binding)
    finally:
        App.closeDocument(doc.Name)
    failures = result.get("errors", []) + [row for section in ("stl", "step") for row in result.get(section, [])
                                           if row.get("status") == "FAIL"]
    summary = {"phase": args.phase, "status": result["status"], "failures": failures}
    summary.update({key: len(result[key]) for key in ("step", "stl", "three_mf") if key in result})
    if args.phase == "scene":
        summary.update(result)
    print(json.dumps(summary, indent=2))
    return int(result["status"] != "PASS")


if __name__ == "__main__":
    raise SystemExit(main())
