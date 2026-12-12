#!/usr/bin/env python3
"""Export and reopen the exact saved BFA FreeCAD model and verify the exchange files.

Inputs are native/BR_BFA_R01.FCStd and records/native-manifest.json. Running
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
import struct
import xml.etree.ElementTree as ET
from xml.sax.saxutils import quoteattr
from zipfile import ZIP_DEFLATED, ZipFile

import FreeCAD as App
import Mesh
import MeshPart
import Part

PALETTE = {
    "maroon": (0.37, 0.175, 0.153), "truss": (0.135, 0.139, 0.135),
    "timber": (0.46, 0.398, 0.312), "bolster": (0.38, 0.233, 0.194),
    "steel": (0.28, 0.32, 0.34), "wheel": (0.255, 0.25, 0.235),
    "running": (0.57, 0.58, 0.56), "cast": (0.19, 0.18, 0.16),
    "iron": (0.195, 0.190, 0.166), "red": (0.57, 0.245, 0.160),
    "warning": (0.66, 0.53, 0.31), "white": (0.78, 0.73, 0.61),
    "brass": (0.59, 0.45, 0.22), "rubber": (0.125, 0.124, 0.118),
    "packing": (0.515, 0.378, 0.228), "metal_load": (0.29, 0.34, 0.38),
    "straps": (0.17, 0.18, 0.19),
    "bfa_frame": (0.29, 0.21, 0.18),
    "bfa_bolster": (0.29, 0.21, 0.18),
    "bfa_stake": (0.29, 0.21, 0.18),
    "bar_steel": (0.32, 0.37, 0.42),
    "bolster_timber": (0.51, 0.39, 0.27),
}


ROOT = Path(__file__).resolve().parents[1]
MODEL = "native/BR_BFA_R01.FCStd"
MANIFEST = "records/native-manifest.json"
CORE = "http://schemas.microsoft.com/3dmanufacturing/core/2015/02"
PACKAGE = "http://schemas.openxmlformats.org/package/2006"
MODEL_TYPE = "application/vnd.ms-package.3dmanufacturing-3dmodel+xml"
REL_TYPE = "http://schemas.microsoft.com/3dmanufacturing/2013/01/3dmodel"
MODEL_ENTRY = "3D/3dmodel.model"
ENV = {"FDM": (256, 256, 256), "RESIN": (200, 125, 235)}
MARGINS = {"FDM": (5, 30, 5), "RESIN": (5, 5, 5)}
GAP = 5.0
LINEAR_MM = 0.01
ANGLE_DEG = 5.0
SPRING_ANGLE_DEG = 9.0
VIEW_ROLES = ("assembled", "loaded", "exploded", "underside", "side", "bogie")
SURFACE = {"timber": "wood", "bolster": "wood", "packing": "wood", "rubber": "rubber",
           "brass": "brass", "warning": "marking", "white": "marking", "running": "wheel",
           "wheel": "wheel", "steel": "steel", "metal_load": "steel",
           "bar_steel": "steel", "bolster_timber": "wood", "straps": "steel"}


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
    shape = obj.Shape
    if shape.isNull() or not shape.Solids:
        raise ValueError(f"Saved native object {name} has no solid")
    return obj


def compare_solid_locations(original, imported):
    """Pair every saved solid with a STEP solid at its actual assembly coordinates."""
    expected = [(bound(solid), solid.Volume) for solid in original.Solids]
    remaining = [(bound(solid), solid.Volume) for solid in imported.Solids]
    matched = 0
    largest_bounds_error = 0.0
    largest_volume_error = 0.0
    for expected_box, expected_volume in expected:
        for index, (reopened_box, reopened_volume) in enumerate(remaining):
            box_error = delta(expected_box, reopened_box)
            if box_error > 2e-4:
                continue
            volume_error = abs(expected_volume - reopened_volume)
            if volume_error > max(2e-4, abs(expected_volume) * 3e-5):
                continue
            remaining.pop(index)
            matched += 1
            largest_bounds_error = max(largest_bounds_error, box_error)
            largest_volume_error = max(largest_volume_error, volume_error)
            break
    return {
        "passed": matched == len(expected) and not remaining,
        "matched_solids": matched,
        "largest_matched_bounds_error_mm": largest_bounds_error,
        "largest_matched_volume_error_mm3": largest_volume_error,
    }


def read_step(path, original, assembly=False):
    imported = Part.read(str(path))
    original_volume = original.Volume
    original_bounds = bound(original)
    imported_bounds = bound(imported)
    imported_volume = imported.Volume
    # Integration on STEP round-trip changes by a few ten-thousandths of a
    # cubic millimetre on the trimmed mirrored Y25 toroidal spring faces.
    # Keep a 0.003% volume limit alongside independent 0.0002 mm bounds.
    tolerance = max(2e-4, abs(original_volume) * 3e-5)
    stats = {
        "solids": len(imported.Solids),
        "expected_solids": len(original.Solids),
        "valid": not imported.isNull() and imported.isValid(),
        "native_bounds_mm": original_bounds,
        "readback_bounds_mm": imported_bounds,
        "bounds_difference_mm": delta(imported_bounds, original_bounds),
        "native_volume_mm3": original_volume,
        "readback_volume_mm3": imported_volume,
        "volume_difference_mm3": abs(imported_volume - original_volume),
        "volume_tolerance_mm3": tolerance,
    }
    passed = (
        stats["valid"] and min(original_volume, imported_volume) > 0
        and stats["solids"] == stats["expected_solids"]
        and stats["bounds_difference_mm"] <= 2e-4
        and stats["volume_difference_mm3"] <= tolerance
    )
    if assembly:
        stats["solid_placement"] = compare_solid_locations(original, imported)
        passed = passed and stats["solid_placement"]["passed"]
    return {"file": path.name, "sha256": sha(path), "status": "PASS" if passed else "FAIL", **stats}


def orientation(component, shape):
    """Rotate fine resin details for support access and keep coupons flat."""
    name = component["id"]
    if "print_rotations" in component:
        return component["print_rotations"]
    if name in {"underframe", "coupler_mast"}:
        return [[1, 0, 0, 180]]
    if name == "y25_carrier_l":
        return [[1, 0, 0, -90]]
    if name == "y25_carrier_r":
        return [[1, 0, 0, 90]]
    if component["process"] == "FDM" or component.get("pattern") == "coupon":
        return []
    if name == "headstock":
        return [[0, 1, 0, 90], [1, 0, 0, 25]]
    if name == "billets" and size(bound(shape))[0] > ENV["RESIN"][0] - 2 * MARGINS["RESIN"][0]:
        # Bed-plane yaw leaves room for the long pack inside the candidate envelope.
        return [[1, 0, 0, 25], [0, 0, 1, 26]]
    if name.startswith(("solebar_half", "outer_truss_half", "inner_truss_half", "y25_sideframe")):
        return [[1, 0, 0, 65]]
    x, y, z = size(bound(shape))
    if x == min(x, y, z):
        return [[0, 1, 0, 90], [1, 0, 0, 25]]
    if y == min(x, y, z):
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
    return mesh, list(placed), oriented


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


def read_stl(path, expected, reference):
    read = Mesh.Mesh(str(path))
    counts = [read.CountPoints, read.CountFacets, read.countComponents()]
    read_volume = signed_mesh_volume(read)
    source_volume = signed_mesh_volume(expected)
    stats = {
        "vertices": counts[0], "facets": counts[1], "mesh_shells": counts[2],
        "native_solid_count": len(reference.Solids), "watertight": read.isSolid(),
        "non_manifold": read.hasNonManifolds(), "uniform_winding": not read.hasNonUniformOrientedFacets(),
        "bounds_difference_mm": delta(bound(read), bound(expected)),
        "volume_difference_mm3": abs(read_volume - source_volume),
        "brep_bounds_difference_mm": delta(bound(read), bound(reference)),
        "brep_volume_difference_mm3": abs(read_volume - reference.Volume),
    }
    passed = (
        counts[0] == expected.CountPoints and counts[1] == expected.CountFacets
        and counts[2] == expected.countComponents() == len(reference.Solids)
        and stats["watertight"] and not stats["non_manifold"] and stats["uniform_winding"]
        and stats["bounds_difference_mm"] <= 2e-4
        and read_volume > 0 and stats["volume_difference_mm3"] <= max(2e-5, abs(source_volume) * 2e-6)
        and stats["brep_bounds_difference_mm"] <= 0.021
        and stats["brep_volume_difference_mm3"] <= max(2e-4, reference.Volume * .015)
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
        good_zip = package.testzip() is None and set(package.namelist()) == {
            "[Content_Types].xml", "_rels/.rels", MODEL_ENTRY,
        }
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
    matching = (model.attrib.get("unit") == "millimeter" and good_package and good_zip
                and [child.tag for child in model] == [f"{{{CORE}}}resources", f"{{{CORE}}}build"])
    for part in model.findall("m:resources/m:object", ns):
        identifier = part.attrib["name"]
        matching &= set(part.attrib) == {"id", "type", "name"} and part.attrib["type"] == "model"
        matching &= [child.tag for child in part] == [f"{{{CORE}}}mesh"]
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
    temp = App.newDocument("BFAExchangeOccurrences")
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
        return read_step(path, original, assembly=True)
    finally:
        App.closeDocument(temp.Name)


def angular_deflection(identifier):
    # The multiple toroidal spring turns dominate tessellation size. At the
    # same 0.01 mm linear deflection, 9° preserves extents and volume closely.
    return SPRING_ANGLE_DEG if identifier.startswith("y25_suspension") else ANGLE_DEG


def tessellate(shape, angle):
    return MeshPart.meshFromShape(
        Shape=shape.cleaned(),
        LinearDeflection=LINEAR_MM,
        AngularDeflection=math.radians(angle),
        Relative=False,
    )


def write_binary_stl(path, mesh):
    mesh.write(str(path))
    with path.open("rb") as stream:
        stream.seek(80)
        count, = struct.unpack("<I", stream.read(4))
    if count != mesh.CountFacets or path.stat().st_size != 84 + 50 * count:
        raise ValueError(f"Invalid binary STL written: {path}")


def render_scenes(root, directory, doc, manifest, definitions, native_hash):
    """Build render resources from saved definitions, with original occurrence transforms."""
    directory.mkdir(parents=True, exist_ok=True)
    active_ids = {row["id"] for view in VIEW_ROLES for row in manifest["arrangements"][view]}
    resources = {}
    for identifier, (row, obj) in definitions.items():
        if identifier not in active_ids:
            continue
        path = directory / (filename(identifier) + ".stl")
        shape = obj.Shape
        mesh = tessellate(shape, angular_deflection(identifier))
        write_binary_stl(path, mesh)
        readback = Mesh.Mesh(str(path))
        bounds_error = delta(bound(readback), bound(shape))
        if bounds_error > .021 or readback.CountFacets != mesh.CountFacets:
            raise ValueError(f"Render mesh readback differs from original {identifier}: {bounds_error:g} mm")
        colour = row["colour"]
        resources[identifier] = {
            "file": path.name,
            "color": list(row.get("rgb") or PALETTE[colour]),
            "material": row.get("material", SURFACE.get(colour, "paint")),
            "sha256": sha(path),
        }
    scenes = {}
    placement_errors = []
    verified_links = {}
    same_shape_count = 0
    for view in VIEW_ROLES:
        scenes[view] = []
        for entry in manifest["arrangements"][view]:
            identifier = entry["id"]
            if entry["name"] in verified_links:
                instance = verified_links[entry["name"]]
                if instance["id"] != identifier:
                    raise ValueError(f"Inconsistent scene component for {entry['name']}")
                scenes[view].append(instance)
                continue
            link = source(doc, entry["name"])
            original = definitions[identifier][1]
            if link.LinkedObject != original and link.LinkedObject.Name != original.Name:
                raise ValueError(f"{link.Name} points to a different component from {identifier}")
            placement = link.LinkPlacement
            authored = original.Shape
            expected = placement.multiply(authored.Placement)
            occurrence = link.Shape
            same_brep = (authored.isPartner(occurrence) and authored.Orientation == occurrence.Orientation
                         and delta(expected.toMatrix().A, occurrence.Placement.toMatrix().A) <= 2e-9)
            if same_brep:
                bounds_error = volume_error = 0
                same_shape_count += 1
            else:
                mapped = authored.copy()
                mapped.Placement = expected
                bounds_error = delta(bound(mapped), bound(occurrence))
                volume_error = abs(mapped.Volume - occurrence.Volume)
            placement_errors.append(bounds_error)
            if bounds_error > 2e-5 or (not same_brep and volume_error > max(2e-4, occurrence.Volume * 3e-5)):
                raise ValueError(f"{link.Name} placement does not reproduce its saved BRep: "
                                 f"{bounds_error:.6g} mm and {volume_error:.6g} mm³")
            instance = resources[identifier] | {
                "id": identifier,
                "name": f"{link.Label} ({link.Name})",
                "matrix": list(placement.toMatrix().A),
            }
            verified_links[entry["name"]] = instance
            scenes[view].append(instance)
        if not scenes[view]:
            raise ValueError(f"No saved occurrences for {view}")
    scenes["side_right"] = scenes["assembled"]
    scenes["end_a"] = scenes["assembled"]
    scenes["end_b"] = scenes["assembled"]
    scenes["top"] = scenes["assembled"]
    scenes["underframe"] = scenes["assembled"]
    conversion_terms = ("bolster", "stake", "stanchion", "socket", "end_fitting", "restraint", "winch")
    scenes["bolster_detail"] = [
        row for row in scenes["assembled"]
        if not row["id"].startswith(("y25_", "nem_"))
        and any(term in row["id"] for term in conversion_terms)
    ]
    if not scenes["bolster_detail"]:
        raise ValueError("No saved bolster or stake geometry in the empty assembly")
    scenes["_meta"] = {
        "native_sha256": native_hash,
        "native_manifest_sha256": sha(root / MANIFEST),
        "tolerances": {
            "linear_deflection_mm": LINEAR_MM,
            "angular_deflection_degrees": ANGLE_DEG,
            "spring_angular_deflection_degrees": SPRING_ANGLE_DEG,
            "relative": False,
            "link_bounds_tolerance_mm": 2e-5,
        },
        "render_placement_scope": "Saved component authoring coordinates and row-major LinkPlacement matrices.",
        "largest_link_bounds_error_mm": max(placement_errors),
    }
    path = directory / "scenes.json"
    temporary = path.with_suffix(".new")
    temporary.write_text(json.dumps(scenes, indent=2) + "\n")
    temporary.replace(path)
    result = {
        "status": "PASS",
        "model_mesh_count": len(resources),
        "scene_items": {name: len(items) for name, items in scenes.items() if name != "_meta"},
        "scenes_json_sha256": sha(path),
        "largest_link_bounds_error_mm": max(placement_errors),
        "verified_distinct_links": len(verified_links),
        "exact_occ_shape_matches": same_shape_count,
    }
    print(f"Render geometry ready: {path}", flush=True)
    return result


def print_component(component, shape, exports, plates):
    identifier = component["id"]
    process = component["process"]
    rotations = orientation(component, shape)
    angle = angular_deflection(identifier)
    mesh, translation, oriented = printable_mesh(shape, rotations, LINEAR_MM, angle)
    stl = exports / "stl" / (identifier + ".stl")
    write_binary_stl(stl, mesh)
    stl_record = read_stl(stl, mesh, oriented)
    geometry = {"id": identifier, "mesh": mesh, "size": size(bound(mesh)), "translation": [0, 0, 0]}
    part_path = exports / "3mf" / "parts" / (identifier + ".3mf")
    serialise_3mf(part_path, [geometry])
    part_3mf = read_layout(part_path, [geometry], process)
    if component["quantity"] < 1:
        raise ValueError(f"No printable occurrences for {identifier}")
    plates[process].extend([geometry] * component["quantity"])
    return {
        "rotation_axis_angle_steps": rotations,
        "translation_mm": translation,
        "meshing": {"linear_deflection_mm": LINEAR_MM, "angular_deflection_degrees": angle, "relative": False},
        "stl": stl_record,
        "geometry_3mf": part_3mf,
    }


def run(root, render_directory, render_only=False):
    master = root / MODEL
    manifest_path = root / MANIFEST
    manifest = json.loads(manifest_path.read_text())
    native_hash = sha(master)
    manifest_hash = sha(manifest_path)
    doc = App.openDocument(str(master))
    exports = root / "exports"
    for folder in ("step", "stl", "3mf/parts"):
        (exports / folder).mkdir(parents=True, exist_ok=True)
    rows = []
    plates = defaultdict(list)
    try:
        definitions = {}
        for row in manifest["components"]:
            identifier = filename(row["id"])
            if identifier in definitions:
                raise ValueError(f"Duplicate component identifier: {identifier}")
            obj = source(doc, row["name"])
            if not obj.Shape.isValid() or obj.Shape.Volume <= 0:
                raise ValueError(f"Invalid saved component BRep: {obj.Name}")
            definitions[identifier] = (row, obj)
        render = render_scenes(root, render_directory, doc, manifest, definitions, native_hash)
        if render_only:
            return (render["status"] == "PASS" and sha(master) == native_hash
                    and sha(manifest_path) == manifest_hash)

        for identifier, (component, obj) in definitions.items():
            shape = obj.Shape.copy()
            step = exports / "step" / (identifier + ".step")
            shape.exportStep(str(step))
            process = component["process"]
            row = {
                "id": identifier,
                "native_object": obj.Name,
                "quantity": component["quantity"],
                "process": process,
                "step": read_step(step, shape),
            }
            if process in ENV:
                row.update(print_component(component, shape, exports, plates))
            else:
                row["print_scope"] = "Assembly and individual STEP reference."
            checked = [item["status"] for item in row.values() if isinstance(item, dict) and "status" in item]
            print(f"{identifier}: {', '.join(checked)}", flush=True)
            rows.append(row)
        layout_records = []
        for process, items in sorted(plates.items()):
            for number, layout in enumerate(place_layouts(items, process), 1):
                path = exports / "3mf" / f"{process.lower()}_geometry_plate_{number:02d}.3mf"
                temporary = path.with_suffix(".new")
                serialise_3mf(temporary, layout)
                temporary.replace(path)
                layout = read_layout(path, layout, process)
                layout_records.append(layout)
                print(f"{path.name}: {layout['status']}", flush=True)
        assemblies = {}
        for role, name in (("assembled", "Assembled"), ("loaded", "Loaded")):
            arrangement = manifest["arrangements"][role]
            links = [source(doc, row["name"]) for row in arrangement]
            assembly = export_step_assembly(exports / f"BR_BFA_R01_{name}.step", links)
            assembly["native_occurrences"] = len(links)
            assemblies[role + "_STEP"] = assembly
            print(f"{name} STEP: {assembly['status']}", flush=True)
    finally:
        App.closeDocument(doc.Name)

    checks = [*assemblies.values(), *layout_records, render]
    for row in rows:
        checks.extend(row[key] for key in ("step", "stl", "geometry_3mf") if key in row)
    hashes_unchanged = sha(master) == native_hash and sha(manifest_path) == manifest_hash
    passed = hashes_unchanged and all(check["status"] == "PASS" for check in checks)
    report = {
        "passed": passed,
        "status": "PASS" if passed else "FAIL",
        "native_sha256": native_hash,
        "native_manifest_sha256": manifest_hash,
        "source_inputs_unchanged": hashes_unchanged,
        "export_script_sha256": sha(Path(__file__).resolve()),
        "FreeCAD": App.Version(),
        "unit": "millimetre",
        "components": rows,
        **assemblies,
        "geometry_3MF_plates": layout_records,
        "render_geometry": render,
        "counts": {
            "STEP": len(assemblies) + len(rows),
            "STL": sum("stl" in row for row in rows),
            "3MF": len(layout_records) + sum("geometry_3mf" in row for row in rows),
        },
        "slicer_readback": "NOT RUN by export script",
        "physical_print_fit": "NOT RUN",
        "step_scope": "FreeCAD reads back solid count, validity, bounds and volume. Assembly validation also pairs each individual saved solid with one at the same bounds and volume in the reopened STEP.",
        "mesh_comparison_scope": "Reopened binary STL checked for watertight, connected and uniformly wound shells, "
                                 "topology counts, dimensions and signed volume. Native BRep extents and volume also "
                                 "compared. Local surface-to-mesh distance sampling NOT RUN.",
        "3mf_scope": "Independently parsed geometry-only resources, units, winding/index equality, "
                     "placements and non-overlapping bounding rectangles. No printer, material, supports or slicing settings. "
                     "Candidate plate envelopes do not qualify supported geometry or actual resin machine fit.",
    }
    (root / "records" / "export-verification.json").write_text(json.dumps(report, indent=2) + "\n")
    print(f"Exchange file readback {report['status']}: {report['counts']}", flush=True)
    return passed


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, default=ROOT)
    parser.add_argument("--render-dir", type=Path)
    parser.add_argument("--render-only", action="store_true", help="Build CAD render resources only")
    options = parser.parse_args()
    release = options.root.resolve()
    directory = (options.render_dir or Path("/tmp/br-bfa-r01-render-input")).resolve()
    raise SystemExit(0 if run(release, directory, options.render_only) else 1)

