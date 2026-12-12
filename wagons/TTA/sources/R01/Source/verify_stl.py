#!/usr/bin/env python3
"""Audit final component STL files against independently measured native solids."""
import argparse
import hashlib
import json
from pathlib import Path
import re
import struct
import sys

import numpy as np


def simple(s):
    return re.sub(r"[^a-z0-9]", "", s.lower())


def triangles(path):
    with path.open("rb") as f:
        head = f.read(84)
        if len(head) < 84:
            raise ValueError("STL shorter than a binary header")
        n = struct.unpack("<I", head[80:84])[0]
        if path.stat().st_size == 84 + n * 50:
            dt = np.dtype([("normal", "<f4", (3,)), ("v", "<f4", (3, 3)), ("attribute", "<u2")])
            a = np.fromfile(f, dtype=dt, count=n)
            return a["v"].astype(np.float64)
    values = []
    for line in path.read_text().splitlines():
        words = line.split()
        if words and words[0].lower() == "vertex":
            values.append([float(x) for x in words[1:4]])
    return np.asarray(values).reshape(-1, 3, 3)


def audit(path):
    tri = triangles(path)
    raw = tri.reshape(-1, 3)
    vertex, inv = np.unique(raw, axis=0, return_inverse=True)
    face = inv.reshape(-1, 3)
    edge = np.concatenate((face[:, [0, 1]], face[:, [1, 2]], face[:, [2, 0]]))
    directed = edge.copy()
    edge.sort(axis=1)
    _, edge_inverse, incidence = np.unique(edge, axis=0, return_inverse=True, return_counts=True)
    direction = np.where(directed[:, 0] < directed[:, 1], 1, -1)
    signed_incidence = np.bincount(edge_inverse, weights=direction)
    cross = np.cross(tri[:, 1] - tri[:, 0], tri[:, 2] - tri[:, 0])
    area = np.linalg.norm(cross, axis=1) * 0.5
    # Translate near the origin before the divergence-theorem volume sum.
    shifted = tri - raw.mean(axis=0)
    vol = float(np.einsum("ij,ij->i", shifted[:, 0], np.cross(shifted[:, 1], shifted[:, 2])).sum() / 6)
    b = np.r_[raw.min(axis=0), raw.max(axis=0)].tolist()
    result = {"file": str(path), "file_sha256": hashlib.sha256(path.read_bytes()).hexdigest(),
              "triangles": len(tri), "vertices": len(vertex), "bounds": b,
              "extents": np.ptp(raw, axis=0).tolist(), "signed_volume_mm3": vol,
              "boundary_edges": int(np.sum(incidence == 1)),
              "nonmanifold_edges": int(np.sum(incidence > 2)),
              "inconsistent_winding_edges": int(np.sum(signed_incidence != 0)),
              "degenerate_triangles": int(np.sum(area < 1e-10))}
    result["topology_pass"] = (result["boundary_edges"] == result["nonmanifold_edges"] ==
                                result["inconsistent_winding_edges"] == result["degenerate_triangles"] == 0 and vol > 0)
    return result


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("root")
    ap.add_argument("manifest")
    ap.add_argument("native_audit")
    ap.add_argument("--output", required=True)
    args = ap.parse_args()
    root = Path(args.root).resolve()
    raw = json.loads(Path(args.manifest).read_text())
    rows = raw if isinstance(raw, list) else raw.get("components", raw.get("parts", []))
    if isinstance(rows, dict):
        rows = list(rows.values())
    native = {r["source_name"]: r for r in json.loads(Path(args.native_audit).read_text())["components"]}
    files = list(root.rglob("*.stl")) + list(root.rglob("*.STL"))
    results = []
    exclusions = []
    used = set()
    for row in rows:
        name = row["source_name"]
        explicit = next((row[k] for k in ("stl_file", "stl_path", "stl") if isinstance(row.get(k), str)), None)
        if not explicit and (row.get("export_stl") is False or any(w in str(row.get("role", "")).lower() for w in ("reference", "purchased", "metal wheel"))):
            exclusions.append({"source_name": name, "role": row.get("role"), "reason": "Manifest identifies a non-printable reference or purchased component"})
            continue
        candidates = ([root / explicit] if explicit and not Path(explicit).is_absolute() else [Path(explicit)]) if explicit else [p for p in files if simple(p.stem) == simple(name)]
        if len(candidates) != 1 or not candidates[0].is_file():
            results.append({"source_name": name, "pass": False, "error": "Exactly one component STL could not be resolved", "candidates": [str(x) for x in candidates]})
            continue
        path = candidates[0]
        used.add(path.resolve())
        try:
            rec = {"source_name": name, **audit(path)}
            expected = native[name]["volume"]
            rec["native_volume_mm3"] = expected
            rec["volume_error_mm3"] = rec["signed_volume_mm3"] - expected
            rec["volume_error_percent"] = 100 * rec["volume_error_mm3"] / expected
            rec["volume_tolerance_mm3"] = max(0.001, 0.003 * expected)
            rec["volume_pass"] = abs(rec["volume_error_mm3"]) <= rec["volume_tolerance_mm3"]
            bb = native[name]["bounds"]
            rec["native_extents"] = [bb[i + 3] - bb[i] for i in range(3)]
            rec["sorted_extent_error_mm"] = [a - b for a, b in zip(sorted(rec["extents"]), sorted(rec["native_extents"]))]
            rec["pass"] = rec["topology_pass"] and rec["volume_pass"]
            results.append(rec)
        except Exception as e:
            results.append({"source_name": name, "file": str(path), "pass": False, "error": repr(e)})
    result = {"pass": bool(results) and all(r["pass"] for r in results), "components": results,
              "excluded_components": exclusions, "unmapped_stl_files": [str(p) for p in files if p.resolve() not in used],
              "limitations": ["No resin slicing, support-generation or physical print is performed by this audit.",
                              "Exact-coordinate STL edge welding is used; disconnected nested closed shells can legitimately describe a hollow solid.",
                              "Volume tolerance is max(0.001 mm³, 0.3% of the native solid volume). Bounding dimensions are recorded; arbitrary print orientation can change them."]}
    Path(args.output).write_text(json.dumps(result, indent=2))
    print(json.dumps({"pass": result["pass"], "components": len(results), "failed": [r for r in results if not r["pass"]],
                      "excluded_components": exclusions, "unmapped_stl_files": result["unmapped_stl_files"]}, indent=2))
    return 0 if result["pass"] else 1


if __name__ == "__main__":
    sys.exit(main())
