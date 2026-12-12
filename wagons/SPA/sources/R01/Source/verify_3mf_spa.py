#!/usr/bin/env python3
"""Independently read every SPA geometry-only package with the lib3mf SDK."""
import argparse
from collections import Counter
import hashlib
import json
import math
from pathlib import Path
import struct
import zipfile

import lib3mf

PROJECT = Path(__file__).resolve().parents[1]
CONTENTS = {"[Content_Types].xml", "_rels/.rels", "3D/3dmodel.model"}


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def cyclic(a, b, c):
    return min((a, b, c), (b, c, a), (c, a, b))


def stl_triangles(path):
    payload = path.read_bytes()
    count, = struct.unpack_from("<I", payload, 80)
    if len(payload) != 84 + count * 50:
        raise ValueError(f"Unexpected binary STL length: {path.name}")
    result = Counter()
    for facet in struct.iter_unpack("<12fH", payload[84:]):
        result[cyclic(facet[3:6], facet[6:9], facet[9:12])] += 1
    return result


def check_part(root, item, expected):
    obj = item.GetObjectResource()
    model = f"{obj.GetName()}"
    translated = item.GetObjectTransform().Fields
    matrix = [float(v) for row in translated for v in row]
    target = [1,0,0,0,1,0,0,0,1,*expected["translation_mm"]]
    mesh = obj.IsMeshObject()
    checks = dict(name=model == expected["part"], mesh=mesh,
                  translation=item.HasObjectTransform() and
                  all(abs(a-b) <= 0.0001 for a,b in zip(matrix, target)))
    if not mesh:
        return dict(part=model, status="FAIL", checks=checks), None
    vertices = [tuple(p.Coordinates) for p in obj.GetVertices()]
    facets = obj.GetTriangleIndices()
    actual = Counter(cyclic(*(vertices[i] for i in f.Indices)) for f in facets)
    checks.update(manifold=obj.IsManifoldAndOriented(), valid=obj.IsValid(), no_slices=not obj.HasSlices(True),
                  oriented_triangles_match_stl=actual == stl_triangles(root / expected["stl"]))
    if vertices:
        bb = [min(p[axis] for p in vertices) + matrix[9+axis] for axis in range(3)]
        bb.extend(max(p[axis] for p in vertices) + matrix[9+axis] for axis in range(3))
        checks["positive_print_space"] = (all(math.isfinite(v) for v in bb) and
                                          min(bb[:3]) >= -0.0001 and bb[3] <= 170.001 and bb[4] <= 110.001)
    else:
        bb = None
        checks["positive_print_space"] = False
    return dict(part=model, status="PASS" if all(checks.values()) else "FAIL",
                triangles=len(facets), bounds_mm=bb, checks=checks), bb


def verify_3mf(root):
    metrics = json.loads((root / "records" / "export_manifest.json").read_text())
    planned = set(r["part"] for r in metrics["stl"])
    wrapper = lib3mf.get_wrapper()
    files, actual_parts = [], []
    for package in metrics["three_mf"]:
        path = root / package["file"]
        with zipfile.ZipFile(path) as archive:
            confined = set(archive.namelist()) == CONTENTS and archive.testzip() is None
        model = wrapper.CreateModel()
        reader = model.QueryReader("3mf")
        reader.SetStrictModeActive(True)
        reader.ReadFromFile(str(path))
        parts = []
        footprints = []
        expected_by_name = {part["part"]:part for part in package["parts"]}
        items = model.GetBuildItems()
        seen = set()
        while items.MoveNext():
            item = items.GetCurrent()
            name = item.GetObjectResource().GetName()
            if name not in expected_by_name or name in seen:
                parts.append(dict(part=name, status="FAIL", reason="Unexpected or duplicate object"))
                continue
            seen.add(name)
            actual_parts.append(name)
            result, footprint = check_part(root, item, expected_by_name[name])
            parts.append(result)
            if footprint:
                footprints.append(footprint)
        overlaps = False
        for n, a in enumerate(footprints):
            for b in footprints[n+1:]:
                overlaps |= (min(a[3],b[3]) > max(a[0],b[0]) and
                             min(a[4],b[4]) > max(a[1],b[1]))
        warnings = [reader.GetWarning(i) for i in range(reader.GetWarningCount())]
        checks = dict(document_hash=digest(path) == package["sha256"], package_contents=confined,
                      units=model.GetUnit() == lib3mf.ModelUnit.MilliMeter, no_reader_warnings=not warnings,
                      items_complete=seen == set(expected_by_name), no_xy_layout_overlap=not overlaps,
                      all_meshes_match=all(result["status"]=="PASS" for result in parts))
        files.append(dict(file=package["file"], sha256=digest(path), status="PASS" if all(checks.values()) else "FAIL",
                          checks=checks, reader_warnings=warnings, parts=parts))
    complete = set(actual_parts) == planned and len(actual_parts) == metrics["print_parts_expected"]
    status = "PASS" if complete and all(row["status"]=="PASS" for row in files) else "FAIL"
    return dict(status=status, files=files, complete=complete,
                reader=f"lib3mf strict {'.'.join(map(str,wrapper.GetLibraryVersion()))}",
                native_sha256=metrics["native_sha256"], physical_trials="NOT RUN")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, default=PROJECT)
    args = parser.parse_args()
    result = verify_3mf(args.root)
    (args.root/"records"/"3mf_readback.json").write_text(json.dumps(result, indent=2)+"\n")
    print(json.dumps(dict(status=result["status"], packages_checked=len(result["files"]),
                          failures=[row for row in result["files"] if row["status"]=="FAIL"]),indent=2))
    return 0 if result["status"]=="PASS" else 1


if __name__=="__main__":
    raise SystemExit(main())
