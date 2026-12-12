#!/usr/bin/env python3
"""Read every geometry-only layout independently and compare it with binary STL."""

import argparse
from collections import Counter
import hashlib
import json
import math
from pathlib import Path
import struct
import xml.etree.ElementTree as ET
from zipfile import ZipFile


PROJECT = Path(__file__).resolve().parents[1]
NS = "{http://schemas.microsoft.com/3dmanufacturing/core/2015/02}"
MEMBERS = {"[Content_Types].xml", "_rels/.rels", "3D/3dmodel.model"}
IDENTITY = [1, 0, 0, 0, 1, 0, 0, 0, 1]


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def cyclic(a, b, c):
    return min((a, b, c), (b, c, a), (c, a, b))


def stl_triangles(path):
    payload = path.read_bytes()
    count, = struct.unpack_from("<I", payload, 80)
    if count == 0 or len(payload) != 84 + count * 50:
        raise ValueError(f"Malformed binary STL {path.name}")
    return Counter(cyclic(facet[3:6], facet[6:9], facet[9:12])
                   for facet in struct.iter_unpack("<12fH", payload[84:]))


def as_float32(value):
    return struct.unpack("<f", struct.pack("<f", float(value)))[0]


def vertex(node):
    return tuple(as_float32(node.attrib[axis]) for axis in ("x", "y", "z"))


def faces_are_manifold(faces, count):
    if not faces or not all(len(set(face)) == 3 and min(face) >= 0 and max(face) < count for face in faces):
        return False
    directions = Counter(edge for a, b, c in faces for edge in ((a, b), (b, c), (c, a)))
    return all(value == 1 and directions[b, a] == 1 for (a, b), value in directions.items())


def check_mesh(obj, item, planned, root, envelope, source):
    matrix = [float(value) for value in item.attrib.get("transform", "").split()]
    expected_matrix = IDENTITY + planned["translation_mm"]
    valid_matrix = len(matrix) == 12 and all(abs(a - b) <= 0.0001 for a, b in zip(matrix, expected_matrix))
    if not valid_matrix:
        return {"name": planned["name"], "status": "FAIL", "reason": "Missing or incorrect build transform"}
    geometry = obj.find(NS + "mesh")
    if geometry is None or len(obj) != 1:
        return {"name": planned["name"], "status": "FAIL", "reason": "Expected a single mesh resource"}
    vertices = [vertex(node) for node in geometry.findall(NS + "vertices/" + NS + "vertex")]
    faces = [tuple(int(node.attrib[key]) for key in ("v1", "v2", "v3"))
             for node in geometry.findall(NS + "triangles/" + NS + "triangle")]
    valid_faces = bool(vertices) and faces_are_manifold(faces, len(vertices))
    if not valid_faces:
        return {"name": planned["name"], "status": "FAIL", "reason": "Non-manifold or misoriented mesh topology"}
    min_xyz = [min(point[i] for point in vertices) + matrix[i + 9] for i in range(3)]
    max_xyz = [max(point[i] for point in vertices) + matrix[i + 9] for i in range(3)]
    shape = Counter(cyclic(*(vertices[i] for i in face)) for face in faces)
    file = root / planned["stl"]
    checks = {"model_resource": obj.attrib.get("type") == "model", "manifold_and_oriented": valid_faces,
              "translation": valid_matrix, "stl_hash": digest(file) == source[planned["part"]]["sha256"],
              "exact_float32_oriented_triangles": shape == stl_triangles(file),
              "finite_bounds": all(math.isfinite(value) for value in min_xyz + max_xyz),
              "inside_layout": all(value >= -0.0001 for value in min_xyz) and max_xyz[0] <= envelope[0] + 0.001
              and max_xyz[1] <= envelope[1] + 0.001}
    return {"name": planned["name"], "status": "PASS" if all(checks.values()) else "FAIL",
            "checks": checks, "triangles": len(faces), "bounds_mm": min_xyz + max_xyz}


def verify_layout(root, planned, source):
    path = root / planned["file"]
    with ZipFile(path) as archive:
        confined = len(archive.namelist()) == len(MEMBERS) and set(archive.namelist()) == MEMBERS and archive.testzip() is None
        model = ET.fromstring(archive.read("3D/3dmodel.model"))
        relationships = ET.fromstring(archive.read("_rels/.rels"))
        content_types = ET.fromstring(archive.read("[Content_Types].xml"))
    resources = model.findall(NS + "resources/*")
    items = model.findall(NS + "build/*")
    expected = {entry["name"]: entry for entry in planned["parts"]}
    by_id = {obj.attrib["id"]: obj for obj in resources if obj.tag == NS + "object"}
    used = set()
    parts = []
    for item in items:
        obj = by_id.get(item.attrib.get("objectid"))
        name = obj.attrib.get("name") if obj is not None else None
        if item.tag != NS + "item" or name not in expected or name in used:
            parts.append({"name": name, "status": "FAIL", "reason": "Unexpected or repeated build instance"})
            continue
        used.add(name)
        parts.append(check_mesh(obj, item, expected[name], root, planned["layout_envelope_mm"], source))
    footprints = [entry["bounds_mm"] for entry in parts if "bounds_mm" in entry]
    overlap = any(min(a[3], b[3]) > max(a[0], b[0]) and min(a[4], b[4]) > max(a[1], b[1])
                  for i, a in enumerate(footprints) for b in footprints[i + 1:])
    checks = {"file_hash": digest(path) == planned["sha256"], "package_contents": confined,
              "geometry_only": len(resources) == len(by_id) == len(items) == len(expected),
              "units_mm": model.tag == NS + "model" and model.attrib.get("unit") == "millimeter",
              "relationship": len(relationships) == 1 and relationships[0].attrib.get("Target") == "/3D/3dmodel.model",
              "content_types": {node.attrib.get("Extension") for node in content_types} == {"rels", "model"},
              "items_complete": used == set(expected), "no_layout_overlap": not overlap,
              "all_meshes_match": all(part["status"] == "PASS" for part in parts)}
    return {"file": planned["file"], "sha256": digest(path),
            "status": "PASS" if all(checks.values()) else "FAIL", "checks": checks, "parts": parts}


def verify(root):
    export_index = root / "verification" / "export_manifest.json"
    index = json.loads(export_index.read_text())
    source = {row["part"]: row for row in index["stl"]}
    manifests = index["three_mf"]
    target = Counter({row["part"]: row["quantity"] for row in index["stl"]})
    actual = Counter(row["part"] for manifest in manifests for row in manifest["parts"])
    complete = bool(manifests) and target == actual and len(source) == index["print_parts_expected"]
    files = [verify_layout(root, manifest, source) for manifest in manifests]
    good = complete and index["status"] == "PASS" and all(row["status"] == "PASS" for row in files)
    return {"status": "PASS" if good else "FAIL", "native_sha256": index["native_sha256"],
            "export_manifest_sha256": digest(export_index), "inventory_complete": complete,
            "print_layout_instances": sum(actual.values()), "files": files, "physical_trials": "NOT RUN"}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, default=PROJECT)
    root = parser.parse_args().root.resolve()
    result = verify(root)
    (root / "verification" / "3mf_readback.json").write_text(json.dumps(result, indent=2) + "\n")
    failures = [row for row in result["files"] if row["status"] == "FAIL"]
    print(json.dumps({"status": result["status"], "layouts": len(result["files"]), "failures": failures}, indent=2))
    return int(result["status"] != "PASS")


if __name__ == "__main__":
    raise SystemExit(main())
