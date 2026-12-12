#!/usr/bin/env python3
"""Read-only mesh checks for exactly the STLs listed in the OTA T01 manifest.

Run after a successful build:
    python3 check_stl_t05.py

Requires NumPy. Only mesh_checks_ota_t01.json is written; input STLs are not
repaired or changed. This is a topology and export-dimension check, not a
slicer, physical-print, bearing-fit, running or global self-intersection test.
"""

import argparse
import hashlib
import json
import struct
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path

import numpy as np


AREA_EPSILON_MM2 = 1e-12
BOUND_TOLERANCE_MM = 0.02


def read_stl(path):
    data = path.read_bytes()
    digest = hashlib.sha256(data).hexdigest()
    if len(data) >= 84:
        count = struct.unpack_from('<I', data, 80)[0]
        if len(data) == 84 + count * 50:
            if count == 0:
                raise ValueError('Empty binary STL')
            dtype = np.dtype([('normal', '<f4', (3,)),
                              ('vertices', '<f4', (3, 3)), ('attribute', '<u2')])
            records = np.frombuffer(data, dtype=dtype, count=count, offset=84)
            return records['vertices'].astype(np.float64), 'binary', digest
    vertices = []
    for line in data.decode('ascii').splitlines():
        fields = line.split()
        if fields and fields[0].lower() == 'vertex':
            if len(fields) != 4:
                raise ValueError('Malformed ASCII STL vertex')
            vertices.append([float(value) for value in fields[1:]])
    if not vertices or len(vertices) % 3:
        raise ValueError('Invalid or empty ASCII STL')
    return np.asarray(vertices, dtype=np.float64).reshape(-1, 3, 3), 'ascii', digest


def audit_stl(path, expected_extent=None, expected_triangles=None):
    triangles, encoding, digest = read_stl(path)
    if not np.isfinite(triangles).all():
        return {'file': path.name, 'sha256': digest, 'pass': False,
                'error': 'Non-finite vertex coordinates'}
    vertices, inverse = np.unique(triangles.reshape(-1, 3), axis=0,
                                  return_inverse=True)
    faces = inverse.reshape(-1, 3)
    count = len(faces)
    areas = np.linalg.norm(np.cross(triangles[:, 1] - triangles[:, 0],
                                    triangles[:, 2] - triangles[:, 0]), axis=1) / 2
    repeated = ((faces[:, 0] == faces[:, 1]) | (faces[:, 1] == faces[:, 2]) |
                (faces[:, 2] == faces[:, 0]))
    degenerate_count = int((repeated | (areas <= AREA_EPSILON_MM2)).sum())
    duplicates = sum(number - 1 for number in
                     Counter(tuple(sorted(face)) for face in faces).values()
                     if number > 1)
    parents = list(range(count))
    ranks = [0] * count

    def root(index):
        while parents[index] != index:
            parents[index] = parents[parents[index]]
            index = parents[index]
        return index

    def union(first, second):
        first, second = root(first), root(second)
        if first == second:
            return
        if ranks[first] < ranks[second]:
            first, second = second, first
        parents[second] = first
        if ranks[first] == ranks[second]:
            ranks[first] += 1

    edges = {}
    for index, face in enumerate(faces):
        for first, second in ((face[0], face[1]), (face[1], face[2]),
                              (face[2], face[0])):
            first, second = int(first), int(second)
            key = (min(first, second), max(first, second))
            direction = 1 if first < second else -1
            if key in edges:
                entry = edges[key]
                entry[0] += 1
                entry[1] += direction
                union(index, entry[2])
            else:
                edges[key] = [1, direction, index]
    boundary = sum(entry[0] == 1 for entry in edges.values())
    non_manifold = sum(entry[0] > 2 for entry in edges.values())
    inconsistent = sum(entry[0] == 2 and entry[1] != 0 for entry in edges.values())
    component_sizes = sorted(Counter(root(index) for index in range(count)).values(),
                             reverse=True)
    origin = vertices.mean(axis=0)
    local = triangles - origin
    volume = float(np.einsum('ij,ij->i', local[:, 0],
                            np.cross(local[:, 1], local[:, 2])).sum() / 6)
    low, high = vertices.min(axis=0), vertices.max(axis=0)
    extent = high - low
    extent_delta = None
    extent_match = None
    if expected_extent is not None:
        expected = np.asarray(expected_extent, dtype=float)
        if expected.shape != (3,):
            raise ValueError('Manifest bounds_mm must contain three extents')
        extent_delta = (extent - expected).tolist()
        extent_match = bool(np.max(np.abs(extent - expected)) <= BOUND_TOLERANCE_MM)
    triangle_match = expected_triangles is None or int(expected_triangles) == count
    passes = (boundary == 0 and non_manifold == 0 and inconsistent == 0 and
              degenerate_count == 0 and duplicates == 0 and
              len(component_sizes) == 1 and volume > 0 and
              extent_match is not False and triangle_match)
    return {
        'file': path.name, 'sha256': digest, 'encoding': encoding,
        'triangles': count, 'manifest_triangle_count_matches': triangle_match,
        'exact_welded_vertices': len(vertices), 'edges': len(edges),
        'degenerate_triangles': degenerate_count,
        'duplicate_triangles': int(duplicates),
        'boundary_edges': boundary, 'non_manifold_edges': non_manifold,
        'inconsistently_oriented_edges': inconsistent,
        'watertight_edge_topology': boundary == 0 and non_manifold == 0,
        'connected_surface_components': len(component_sizes),
        'component_triangle_counts': component_sizes,
        'net_signed_volume_mm3': volume,
        'outward_orientation': volume > 0,
        'bounds_mm': [low.tolist(), high.tolist()], 'extent_mm': extent.tolist(),
        'manifest_extent_delta_mm': extent_delta,
        'manifest_bounds_match': extent_match,
        'lowest_z_on_build_plane': bool(abs(low[2]) <= 1e-6),
        'pass': bool(passes),
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--root', type=Path, default=Path(__file__).resolve().parent)
    parser.add_argument('--output', type=Path)
    args = parser.parse_args()
    manifest_path = args.root / 'build_manifest.json'
    manifest_data = manifest_path.read_bytes()
    manifest = json.loads(manifest_data)
    entries = manifest.get('stl_exports', [])
    files, seen, manifest_errors = [], set(), []
    if not entries:
        manifest_errors.append('The manifest lists no STL exports.')
    for entry in entries:
        filename = entry.get('file', '')
        if not filename or filename in seen:
            manifest_errors.append('Missing or duplicate manifest filename: ' + filename)
            continue
        seen.add(filename)
        relative = Path(filename)
        path = args.root / ('STL' if len(relative.parts) == 1 else '') / relative
        try:
            result = audit_stl(path, entry.get('bounds_mm'), entry.get('triangles'))
        except (OSError, ValueError, UnicodeError, struct.error) as error:
            result = {'file': filename, 'pass': False,
                      'error': type(error).__name__ + ': ' + str(error)}
        files.append(result)
    unlisted = sorted(path.name for path in (args.root / 'STL').glob('*.stl')
                      if path.name not in {Path(name).name for name in seen})
    report = {
        'created_utc': datetime.now(timezone.utc).isoformat(),
        'manifest': manifest_path.name,
        'manifest_sha256': hashlib.sha256(manifest_data).hexdigest(),
        'method': ('Exact-coordinate vertex welding; triangle area and duplicate checks; '
                   'edge incidence/orientation; edge-connected surface components; '
                   'signed volume; exported extents against the manifest.'),
        'coordinate_weld_tolerance_mm': 0.0,
        'degenerate_area_threshold_mm2': AREA_EPSILON_MM2,
        'manifest_bound_tolerance_mm': BOUND_TOLERANCE_MM,
        'input_geometry_modified': False,
        'global_triangle_self_intersection_tested': False,
        'slicer_tested': False, 'physical_print_tested': False,
        'bearing_fit_tested': False, 'track_running_tested': False,
        'manifest_errors': manifest_errors,
        'unlisted_stl_files': unlisted,
        'files': files,
        'summary': {
            'expected_stl_count': len(entries), 'checked_stl_count': len(files),
            'all_meshes_pass': bool(entries) and not manifest_errors and
                               len(files) == len(entries) and
                               all(result['pass'] for result in files),
            'single_component_rule': ('Each OTA T01 export is expected to have one closed surface '
                                      'component. Multiple shells require review; this light '
                                      'check does not classify enclosed voids.'),
        },
    }
    output = args.output or args.root / 'mesh_checks_ota_t01.json'
    output.write_text(json.dumps(report, indent=2) + '\n')
    print(json.dumps(report['summary'], indent=2))
    for result in files:
        print(result['file'], 'PASS' if result['pass'] else 'FAIL',
              'components', result.get('connected_surface_components'),
              'degenerate', result.get('degenerate_triangles'),
              result.get('error', ''))
    return 0 if report['summary']['all_meshes_pass'] else 1


if __name__ == '__main__':
    raise SystemExit(main())
