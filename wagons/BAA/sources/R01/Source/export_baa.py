#!/usr/bin/env python3
"""Export and reopen the saved BAA native model using FreeCAD-compatible Python.

Inputs are native/BR_BAA_R01.FCStd and records/native_manifest.json. Running
this program never saves the document. STL and 3MF are geometry, with no
slicer, printer, supports or material settings embedded.
"""

import argparse
from collections import defaultdict
import hashlib
import json
import math
from pathlib import Path
import re
import xml.etree.ElementTree as ET
from xml.sax.saxutils import quoteattr
from zipfile import ZIP_DEFLATED, ZipFile

import FreeCAD as App
import Mesh
import MeshPart
import Part


ROOT = Path(__file__).resolve().parents[1]
MODEL = "native/BR_BAA_R01.FCStd"
MANIFEST = "records/native_manifest.json"
CORE = "http://schemas.microsoft.com/3dmanufacturing/core/2015/02"
PACKAGE = "http://schemas.openxmlformats.org/package/2006"
MODEL_TYPE = "application/vnd.ms-package.3dmanufacturing-3dmodel+xml"
REL_TYPE = "http://schemas.microsoft.com/3dmanufacturing/2013/01/3dmodel"
MODEL_ENTRY = "3D/3dmodel.model"
ENV = {"FDM": (256, 256, 256), "RESIN": (200, 125, 235)}
MARGINS = {"FDM": (5, 30, 5), "RESIN": (5, 5, 5)}
GAP = 5.0


def sha(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def filename(identifier):
    if not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_.-]*", identifier):
        raise ValueError(f"Invalid component identifier {identifier!r}")
    return identifier


def bound(obj):
    box = obj.optimalBoundingBox(False, False) if hasattr(obj, "optimalBoundingBox") else obj.BoundBox
    return [box.XMin, box.YMin, box.ZMin, box.XMax, box.YMax, box.ZMax]


def size(bounds):
    return [hi - lo for lo, hi in zip(bounds[:3], bounds[3:])]


def delta(first, second):
    return max(abs(a - b) for a, b in zip(first, second))


def source(doc, name):
    obj = doc.getObject(name)
    if obj is None:
        raise ValueError(f"Missing saved native object {name}")
    if obj.Shape.isNull() or not obj.Shape.Solids or obj.Shape.Volume <= 0:
        raise ValueError(f"Saved native object {name} has no positive solid")
    return obj


def read_step(path, original):
    imported = Part.read(str(path))
    original_volume = original.Volume
    tolerance = max(2e-4, abs(original_volume) * 3e-6)
    stats = {
        "solids": len(imported.Solids),
        "expected_solids": len(original.Solids),
        "valid": not imported.isNull() and imported.isValid(),
        "bounds_difference_mm": delta(bound(imported), bound(original)),
        "volume_difference_mm3": abs(imported.Volume - original_volume),
    }
    passed = (
        stats["valid"] and stats["solids"] == stats["expected_solids"]
        and stats["bounds_difference_mm"] <= 2e-4
        and stats["volume_difference_mm3"] <= tolerance
    )
    return {"file": path.name, "sha256": sha(path), "status": "PASS" if passed else "FAIL", **stats}


def choose_process(component):
    if component.get("process"):
        process = component["process"].upper()
        if process not in ENV:
            raise ValueError(f"Unknown printable process {process}")
        return process
    text = (component["id"] + " " + component["material"]).lower()
    return "FDM" if any(word in text for word in ("fdm", "core", "carrier", "swing", "pivot", "coupler")) else "RESIN"


def orientation(component, shape, process):
    """Choose a bed datum. Rotate broad resin detail 25 degrees for support access."""
    name = component["id"].lower()
    if "print_rotations" in component:
        return component["print_rotations"]
    if name == "ladder_core":
        return [[1, 0, 0, 180]]
    if "bearing_carrier" in name:
        return [[1, 0, 0, 90 if "_l_" in name else -90]]
    if name.startswith(("load_end_", "headstock_")):
        return [[0, 1, 0, 90 if name.endswith("_a") else -90], [1, 0, 0, 25]]
    if name.startswith("solebar_"):
        return [[1, 0, 0, 65 if name.endswith("_left") else -65]]
    if "sideframe" in name:
        return [[1, 0, 0, -65 if "_l_" in name else 65]]
    if "coupon" in name or process == "FDM":
        return []
    x, y, z = size(bound(shape))
    if min(x, y, z) == x:
        return [[0, 1, 0, 90], [1, 0, 0, 25]]
    if min(x, y, z) == y:
        return [[1, 0, 0, 65]]
    return [[1, 0, 0, 25]]


def printable_mesh(shape, rotations, linear, angle):
    rigid = App.Rotation()
    for x, y, z, degrees in rotations:
        rigid = App.Rotation(App.Vector(x, y, z), degrees).multiply(rigid)
    oriented = shape.copy()
    oriented.rotate(App.Vector(), rigid.Axis, math.degrees(rigid.Angle))
    x, y, z, *_ = bound(oriented)
    placed = App.Vector(-x, -y, -z)
    oriented.translate(placed)
    mesh = MeshPart.meshFromShape(
        Shape=oriented.cleaned(), LinearDeflection=linear,
        AngularDeflection=math.radians(angle), Relative=False,
    )
    return mesh, list(placed)


def signed_mesh_volume(mesh):
    """Sum signed tetrahedra in double precision, independent of triangle order."""
    vectors, faces = mesh.Topology
    origin = vectors[0]
    points = [(v.x - origin.x, v.y - origin.y, v.z - origin.z) for v in vectors]

    def six_times_volume(face):
        u, v, w = (points[i] for i in face)
        return (u[0] * (v[1]*w[2] - v[2]*w[1])
                + u[1] * (v[2]*w[0] - v[0]*w[2])
                + u[2] * (v[0]*w[1] - v[1]*w[0]))

    return math.fsum(six_times_volume(face) for face in faces) / 6


def read_stl(path, expected, expected_solids):
    read = Mesh.Mesh(str(path))
    counts = [read.CountPoints, read.CountFacets, read.countComponents()]
    read_volume = signed_mesh_volume(read)
    source_volume = signed_mesh_volume(expected)
    stats = {
        "vertices": counts[0], "facets": counts[1], "mesh_shells": counts[2],
        "native_solid_count": expected_solids, "watertight": read.isSolid(),
        "non_manifold": read.hasNonManifolds(), "uniform_winding": not read.hasNonUniformOrientedFacets(),
        "bounds_difference_mm": delta(bound(read), bound(expected)),
        "volume_difference_mm3": abs(read_volume - source_volume),
    }
    passed = (
        counts[1] == expected.CountFacets and counts[2] == expected.countComponents()
        and stats["watertight"] and not stats["non_manifold"] and stats["uniform_winding"]
        and stats["bounds_difference_mm"] <= 2e-4
        and stats["volume_difference_mm3"] <= max(2e-5, abs(source_volume) * 2e-6)
    )
    return {"file": path.name, "sha256": sha(path), "status": "PASS" if passed else "FAIL", **stats}


def serialise_3mf(path, items):
    resources = {}
    for item in items:
        resources.setdefault(item["id"], (len(resources) + 1, item["mesh"]))
    content_types = (
        f'<Types xmlns="{PACKAGE}/content-types">'
        '<Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/>'
        f'<Default Extension="model" ContentType="{MODEL_TYPE}"/></Types>'
    )
    relationships = (
        f'<Relationships xmlns="{PACKAGE}/relationships">'
        f'<Relationship Target="/{MODEL_ENTRY}" Id="rel0" Type="{REL_TYPE}"/></Relationships>'
    )
    with ZipFile(path, "w", ZIP_DEFLATED, compresslevel=5) as package:
        package.writestr("[Content_Types].xml", content_types)
        package.writestr("_rels/.rels", relationships)
        with package.open(MODEL_ENTRY, "w", force_zip64=True) as stream:
            def write(text):
                stream.write(text.encode("utf-8"))

            def chunks(lines):
                block = []
                for line in lines:
                    block.append(line)
                    if len(block) == 10000:
                        write("".join(block))
                        block.clear()
                write("".join(block))

            write(f'<model xmlns="{CORE}" unit="millimeter" xml:lang="en-GB"><resources>')
            for name, (resource_id, mesh) in resources.items():
                vertices, triangles = mesh.Topology
                write(f'<object id="{resource_id}" type="model" name={quoteattr(name)}><mesh><vertices>')
                chunks(f'<vertex x="{v.x:.9g}" y="{v.y:.9g}" z="{v.z:.9g}"/>' for v in vertices)
                write("</vertices><triangles>")
                chunks(f'<triangle v1="{a}" v2="{b}" v3="{c}"/>' for a, b, c in triangles)
                write("</triangles></mesh></object>")
            write("</resources><build>")
            for item in items:
                resource_id, _ = resources[item["id"]]
                x, y, z = item["translation"]
                write(f'<item objectid="{resource_id}" transform="1 0 0 0 1 0 0 0 1 {x:.8f} {y:.8f} {z:.8f}"/>')
            write("</build></model>")


def read_layout(path, items, process):
    """Independently parse all 3MF resources and placements and check the writer output."""
    ns = {"m": CORE}
    definitions = {item["id"]: item["mesh"] for item in items}
    with ZipFile(path) as package:
        good_zip = package.testzip() is None
        types = ET.fromstring(package.read("[Content_Types].xml"))
        relationships = ET.fromstring(package.read("_rels/.rels"))
        relationship = relationships.find(f"{{{PACKAGE}/relationships}}Relationship")
        good_package = (
            any(child.attrib == {"Extension": "model", "ContentType": MODEL_TYPE} for child in types)
            and relationship is not None and relationship.attrib.get("Target") == f"/{MODEL_ENTRY}"
            and relationship.attrib.get("Type") == REL_TYPE
        )
        with package.open(MODEL_ENTRY) as stream:
            model = ET.parse(stream).getroot()
    resources = {}
    max_vertex_error = 0.0
    matching = model.attrib.get("unit") == "millimeter" and good_package and good_zip
    for part in model.findall("m:resources/m:object", ns):
        identifier = part.attrib["name"]
        native_vertices, native_triangles = definitions[identifier].Topology
        vertices = [tuple(float(v.attrib[k]) for k in ("x", "y", "z"))
                    for v in part.findall("m:mesh/m:vertices/m:vertex", ns)]
        faces = [tuple(int(v.attrib[k]) for k in ("v1", "v2", "v3"))
                 for v in part.findall("m:mesh/m:triangles/m:triangle", ns)]
        matching &= len(vertices) == len(native_vertices)
        matching &= len(faces) == len(native_triangles)
        matching &= all(a == tuple(b) for a, b in zip(faces, native_triangles))
        matching &= all(0 <= k < len(vertices) for face in faces for k in face)
        max_vertex_error = max(
            max_vertex_error,
            max(delta(a, (b.x, b.y, b.z)) for a, b in zip(vertices, native_vertices)),
        )
        mins = [min(v[i] for v in vertices) for i in range(3)]
        maxs = [max(v[i] for v in vertices) for i in range(3)]
        resources[part.attrib["id"]] = identifier, mins, maxs, len(faces)
    matching &= len(resources) == len(definitions) and max_vertex_error <= 2e-5
    placements = model.findall("m:build/m:item", ns)
    matching &= len(placements) == len(items)
    checks, boxes = [], []
    envelope = ENV[process]
    for item, target in zip(placements, items):
        source_id, mins, maxs, triangles = resources[item.attrib["objectid"]]
        transform = [float(value) for value in item.attrib["transform"].split()]
        matching &= source_id == target["id"] and transform[:9] == [1,0,0,0,1,0,0,0,1]
        matching &= delta(transform[9:], target["translation"]) <= 2e-5
        lo = [a + b for a, b in zip(mins, transform[9:])]
        hi = [a + b for a, b in zip(maxs, transform[9:])]
        matching &= all(a >= -2e-5 and b <= c + 2e-5 for a, b, c in zip(lo, hi, envelope))
        for old_lo, old_hi in boxes:
            matching &= any(old_hi[k] <= lo[k] + 2e-5 or hi[k] <= old_lo[k] + 2e-5 for k in (0, 1))
        boxes.append((lo, hi))
        checks.append({"id": source_id, "triangle_count": triangles, "bounds_mm": lo + hi})
    return {
        "file": path.name, "status": "PASS" if matching else "FAIL", "sha256": sha(path),
        "process": process, "assumed_envelope_mm": list(envelope),
        "largest_coordinate_error_mm": max_vertex_error, "objects": checks,
        "machine_fit": "NOT RUN", "supports_and_slice": "NOT RUN",
    }


def place_layouts(items, process):
    max_x, max_y, max_z = ENV[process]
    start_x, start_y, border = MARGINS[process]
    x = start_x
    y = start_y
    depth = 0
    plate = []
    plates = []
    raised = 5 if process == "RESIN" else 0
    for item in sorted(items, key=lambda item: (-item["size"][1], -item["size"][0], item["id"])):
        w, h, z = item["size"]
        if w > max_x - border - start_x or h > max_y - border - start_y or z + raised > max_z - border:
            raise ValueError(f"{item['id']} does not fit candidate {process} envelope with current orientation")
        if x + w > max_x - border:
            x = start_x
            y += depth + GAP
            depth = 0
        if y + h > max_y - border:
            plates.append(plate)
            plate = []
            x, y, depth = start_x, start_y, 0
        plate.append({**item, "translation": [x, y, raised]})
        x += w + GAP
        depth = max(depth, h)
    if plate:
        plates.append(plate)
    return plates


def export_step_assembly(path, links):
    """Write evaluated occurrences, since the headless STEP exporter can discard link transforms."""
    temp = App.newDocument("BAAExchangeOccurrences")
    occurrences = []
    try:
        for index, link in enumerate(links):
            obj = temp.addObject("Part::Feature", f"Occurrence{index:03d}")
            obj.Label = link.Label
            obj.Shape = link.Shape
            occurrences.append(obj)
        temp.recompute()
        Part.export(occurrences, str(path))
        original = Part.makeCompound([link.Shape for link in links])
        return read_step(path, original)
    finally:
        App.closeDocument(temp.Name)


def run(root):
    master = root / MODEL
    manifest_path = root / MANIFEST
    manifest = json.loads(manifest_path.read_text())
    native_hash = sha(master)
    doc = App.openDocument(str(master))
    exports = root / "exports"
    for folder in ("step", "stl", "3mf"):
        (exports / folder).mkdir(parents=True, exist_ok=True)
    rows = []
    plates = defaultdict(list)
    try:
        ids = [filename(row["id"]) for row in manifest["components"]]
        if len(ids) != len(set(ids)):
            raise ValueError("Duplicate component identifier")
        for component in manifest["components"]:
            identifier = component["id"]
            obj = source(doc, component["object"])
            shape = obj.Shape.copy()
            if not shape.isValid():
                raise ValueError(f"Invalid BRep {obj.Name}")
            step = exports / "step" / (identifier + ".step")
            shape.exportStep(str(step))
            step_record = read_step(step, shape)
            row = {
                "id": identifier, "native_object": obj.Name, "quantity": component["quantity"],
                "native_bounds_mm": bound(shape), "step": step_record,
            }
            if component["export"]:
                process = choose_process(component)
                rotations = orientation(component, shape, process)
                linear = .01
                angle = 5
                mesh, translation = printable_mesh(shape, rotations, linear, angle)
                stl = exports / "stl" / (identifier + ".stl")
                mesh.write(str(stl))
                row.update({
                    "process": process, "rotation_axis_angle_steps": rotations,
                    "translation_mm": translation,
                    "meshing": {"linear_deflection_mm": linear, "angular_deflection_degrees": angle, "relative": False},
                    "stl": read_stl(stl, mesh, len(shape.Solids)),
                })
                if component["quantity"] < 1:
                    raise ValueError(f"No printable occurrences for {identifier}")
                plates[process].extend(
                    {"id": identifier, "mesh": mesh, "size": size(bound(mesh))}
                    for _ in range(component["quantity"])
                )
            rows.append(row)
            print(f"Checked {identifier}", flush=True)
        assemblies = {}
        for role, name in (("assembled", "Assembled"), ("loaded", "Loaded")):
            arrangement = manifest["arrangements"].get(role)
            if arrangement:
                links = [source(doc, row["object"]) for row in arrangement]
                assembly = export_step_assembly(exports / f"BR_BAA_R01_{name}.step", links)
                assembly["native_occurrences"] = len(links)
                assemblies[role + "_STEP"] = assembly
        layout_records = []
        for process, items in sorted(plates.items()):
            for number, layout in enumerate(place_layouts(items, process), 1):
                path = exports / "3mf" / f"{process.lower()}_geometry_plate_{number:02d}.3mf"
                serialise_3mf(path, layout)
                layout_records.append(read_layout(path, layout, process))
    finally:
        App.closeDocument(doc.Name)
    checks = [*assemblies.values(), *layout_records]
    for row in rows:
        checks.append(row["step"])
        if "stl" in row:
            checks.append(row["stl"])
    passed = sha(master) == native_hash and all(x["status"] == "PASS" for x in checks)
    report = {
        "status": "PASS" if passed else "FAIL",
        "native_sha256": native_hash, "native_manifest_sha256": sha(manifest_path),
        "export_script_sha256": sha(Path(__file__).resolve()),
        "FreeCAD": App.Version(), "components": rows, **assemblies, "geometry_3MF": layout_records,
        "unit": "mm", "slicer_readback": "NOT RUN", "physical_print_fit": "NOT RUN",
        "mesh_comparison_scope": "File readback plus watertight oriented shell, extent and double precision signed-volume comparison with source tessellation. Maximum mesh-to-BRep deviation is NOT RUN.",
        "layout_scope": "Candidate geometric placement envelopes. Confirm installed resin machine model and actual process allowances before slicing.",
    }
    (root / "records" / "export_verification.json").write_text(json.dumps(report, indent=2) + "\n")
    print(f"Export readback {report['status']}. {len(rows)} definitions and {len(layout_records)} plates.")
    return passed


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, default=ROOT)
    raise SystemExit(0 if run(parser.parse_args().root.resolve()) else 1)
