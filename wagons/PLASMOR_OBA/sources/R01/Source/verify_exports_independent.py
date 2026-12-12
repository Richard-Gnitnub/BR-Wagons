#!/usr/bin/env python3
"""Independent actual STL/STEP readback against saved BR OBA native definitions.

Run with the Python interpreter matched to stock FreeCAD. This verifier does
not import the authoring or export scripts, repair meshes, or save the native
document. The separate verify_3mf_independent.py uses lib3mf to read layouts.
"""
from pathlib import Path
import argparse, hashlib, itertools, json, math, os, re, sys, time, traceback
os.environ.setdefault('QT_QPA_PLATFORM', 'offscreen')
sys.path.insert(0, '/usr/lib/freecad-python3/lib')
sys.path.append('/usr/share/freecad/Mod')
import FreeCAD as App
import Part, Mesh
import numpy as np
from scipy.sparse import coo_matrix
from scipy.sparse.csgraph import connected_components

ROOT = Path(__file__).resolve().parents[1]

def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()

def save(path, report):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    def convert(value):
        if isinstance(value, np.generic): return value.item()
        if isinstance(value, np.ndarray): return value.tolist()
        raise TypeError('Unsupported report value: ' + type(value).__name__)
    path.write_text(json.dumps(report, indent=2, default=convert) + '\n')

def bounds(shape):
    b = shape.optimalBoundingBox(False)
    return [b.XMin, b.YMin, b.ZMin, b.XMax, b.YMax, b.ZMax]

def delta(a, b):
    return max(abs(x-y) for x, y in zip(a, b))

def shape_difference(a, b):
    return max(0.0, a.cut(b).Volume) + max(0.0, b.cut(a).Volume)

def mesh_audit(path, expected, sample_count=64):
    mesh = Mesh.Mesh(str(path))
    vp, fp = mesh.Topology
    v = np.asarray([tuple(p) for p in vp], dtype=np.float64)
    f = np.asarray(fp, dtype=np.int32)
    if not len(v) or not len(f):
        raise ValueError('Empty STL: ' + str(path))
    edges = np.concatenate([f[:, [0, 1]], f[:, [1, 2]], f[:, [2, 0]]])
    graph = coo_matrix((np.ones(len(edges), dtype=np.int8), (edges[:, 0], edges[:, 1])), shape=(len(v), len(v))).tocsr()
    components = int(connected_components(graph, directed=False, return_labels=False))
    unused = int(len(v)-np.unique(f).size)
    area2 = np.linalg.norm(np.cross(v[f[:, 1]]-v[f[:, 0]], v[f[:, 2]]-v[f[:, 0]]), axis=1)
    degenerates = int(np.count_nonzero(area2 < 1e-12))
    duplicates = int(len(f)-len(np.unique(np.sort(f, axis=1), axis=0)))
    origin = (v.min(axis=0)+v.max(axis=0))/2
    w = v-origin
    products = np.einsum('ij,ij->i', w[f[:, 0]], np.cross(w[f[:, 1]], w[f[:, 2]]))
    volume = math.fsum(float(x) for x in products)/6
    box = list(v.min(axis=0))+list(v.max(axis=0))
    native_volume = expected.Volume
    # Each selected facet centroid is checked against the final native shell.
    # This is a sample, not a certificate of global tessellation deviation.
    indices = np.unique(np.linspace(0, len(f)-1, min(sample_count, len(f)), dtype=int))
    shell = expected.Shells[0]
    distances = []
    for index in indices:
        p = v[f[index]].mean(axis=0)
        distances.append(float(Part.Vertex(App.Vector(*map(float, p))).distToShape(shell)[0]))
    maximum = max(distances) if distances else None
    checks = {
        'solid': bool(mesh.isSolid()),
        'one_connected_component': components == 1 and mesh.countComponents() == 1,
        'no_nonmanifold_edges': not mesh.hasNonManifolds(),
        'consistent_winding': not mesh.hasNonUniformOrientedFacets(),
        'no_corrupted_facets': not mesh.hasCorruptedFacets(),
        'no_degenerate_facets': degenerates == 0,
        'no_duplicate_triangles': duplicates == 0,
        'no_unused_vertices': unused == 0,
        'positive_signed_volume': volume > 0,
        'native_bounds_agree_within_0_02_mm': delta(box, bounds(expected)) <= 0.02,
        'native_volume_agrees_within_half_percent': abs(volume-native_volume)/native_volume <= 0.005,
        'sampled_facet_centroid_surface_distance_within_0_02_mm': maximum is not None and maximum <= 0.02,
    }
    return {
        'file': str(path), 'sha256': sha(path), 'status': 'PASS' if all(checks.values()) else 'FAIL',
        'checks': checks, 'vertices': len(v), 'triangles': len(f), 'components': components,
        'duplicate_triangles': duplicates, 'degenerate_triangles': degenerates,
        'unused_vertices': unused, 'bbox_mm': box, 'native_bbox_mm': bounds(expected),
        'maximum_bounds_difference_mm': delta(box, bounds(expected)), 'signed_volume_mm3': volume,
        'native_volume_mm3': native_volume, 'relative_volume_error': abs(volume-native_volume)/native_volume,
        'surface_samples': len(indices), 'maximum_sampled_facet_centroid_distance_mm': maximum,
        'surface_sample_scope': 'Deterministically spaced triangle indices; no repair or global error guarantee.',
        'stl_units': 'STL has no unit field. Actual numeric coordinates agree with millimetre native geometry.',
        'global_triangle_self_intersection_search': 'NOT RUN; topology, winding, native validity and sampled surface agreement checked.',
    }

def step_audit(path, expected):
    actual = Part.Shape()
    actual.read(str(path))
    text = path.read_text(errors='replace')
    unit_ok = bool(re.search(r'SI_UNIT\s*\(\s*\.MILLI\.\s*,\s*\.METRE\.\s*\)', text))
    checks = {'declares_millimetre_length_unit': unit_ok, 'valid_shape': bool(actual.isValid()),
              'solid_quantity_matches': len(actual.Solids) == len(expected)}
    unmatched = list(actual.Solids)
    records = []
    for ident, source in expected:
        if not unmatched:
            records.append({'id': ident, 'status': 'FAIL', 'reason': 'No unmatched actual STEP solid'})
            continue
        candidate = min(unmatched, key=lambda s: delta(bounds(s), bounds(source)) + abs(s.Volume-source.Volume)/max(source.Volume, 1)*0.01)
        unmatched.remove(candidate)
        bv = delta(bounds(candidate), bounds(source))
        vv = abs(candidate.Volume-source.Volume)
        difference = shape_difference(candidate, source)
        okay = (candidate.isValid() and bv <= 1e-4 and vv <= max(1e-4, source.Volume*1e-8)
                and difference <= max(1e-4, source.Volume*1e-8))
        records.append({'id': ident, 'status': 'PASS' if okay else 'FAIL', 'valid': candidate.isValid(),
                        'maximum_bounds_difference_mm': bv, 'absolute_volume_difference_mm3': vv,
                        'symmetric_difference_mm3': difference, 'source_volume_mm3': source.Volume})
    checks['all_placed_solids_match_native_brep'] = all(r['status'] == 'PASS' for r in records)
    return {'file': str(path), 'sha256': sha(path), 'status': 'PASS' if all(checks.values()) else 'FAIL',
            'checks': checks, 'actual_solids': len(actual.Solids), 'expected_solids': len(expected),
            'parts': records, 'method': 'Read actual STEP with stock Part.Shape.read; match placed solids and test bidirectional BRep difference.'}

def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument('--root', type=Path, default=ROOT)
    ap.add_argument('--model', type=Path)
    ap.add_argument('--build-manifest', type=Path)
    ap.add_argument('--export-manifest', type=Path)
    ap.add_argument('--report', type=Path)
    ap.add_argument('--surface-samples', type=int, default=64)
    args = ap.parse_args()
    root = args.root.resolve()
    native = (args.model or root/'BR_Plasmor_OBA_R01.FCStd').resolve()
    build_path = (args.build_manifest or root/'records/build_manifest.json').resolve()
    export_path = (args.export_manifest or root/'records/export_manifest.json').resolve()
    report_path = args.report or root/'records/independent_exports.json'
    before = {str(p): sha(p) for p in (native, build_path, export_path)}
    build = json.loads(build_path.read_text())
    export = json.loads(export_path.read_text())
    expected_parts = {r['id'] for r in build['parts'] if not r.get('reference')}
    expected_refs = {r['id'] for r in build['parts'] if r.get('reference')}
    exported_parts = {r['id'] for r in export['parts']}
    exported_refs = {r['id'] for r in export['references']}
    start = time.time()
    report = {'status': 'NOT RUN', 'method': 'Independent verifier; authoring/export modules not imported.',
              'runtime': App.Version(), 'occ': Part.OCC_VERSION, 'input_hashes': before,
              'source_checks': {
                  'native_hash_matches_export_source': export['source_hashes']['native_fcstd'] == before[str(native)],
                  'build_manifest_hash_matches_export_source': export['source_hashes']['build_manifest'] == before[str(build_path)],
                  'all_printable_ids_present_once': expected_parts == exported_parts and len(exported_parts) == len(export['parts']),
                  'all_reference_ids_present_once': expected_refs == exported_refs and len(exported_refs) == len(export['references'])},
              'meshes': [], 'step': [], 'exceptions': [], 'physical_acceptance': 'NOT RUN',
              'three_mf': 'See separate strict lib3mf report from verify_3mf_independent.py.'}
    doc = App.openDocument(str(native)); doc.recompute()
    byid = {r['id']: r for r in build['parts']}
    for row in export['parts'] + export['references']:
        ident = row['id']
        print('INDEPENDENT EXPORT', ident, flush=True)
        try:
            shape = doc.getObject(byid[ident]['object_name']).Shape.copy()
            assembled = mesh_audit(root/row['assembled_stl'], shape, args.surface_samples)
            assembled.update(id=ident, reference=bool(row.get('reference')), orientation='assembled')
            report['meshes'].append(assembled)
            if not row.get('reference'):
                printshape = shape.copy()
                axis = row['print_rotation_axis_angle']
                printshape.rotate(App.Vector(), App.Vector(*axis[:3]), axis[3])
                printshape.translate(App.Vector(*row['print_translation_mm']))
                printed = mesh_audit(root/row['stl'], printshape, args.surface_samples)
                printed.update(id=ident, reference=False, orientation='manufacturing proposal')
                printed['checks']['lowest_geometry_at_zero'] = abs(printed['bbox_mm'][2]) <= 0.02
                printed['status'] = 'PASS' if all(printed['checks'].values()) else 'FAIL'
                report['meshes'].append(printed)
                record = step_audit(root/row['step'], [(ident, shape)])
                record['id'] = ident
                report['step'].append(record)
        except Exception as exc:
            report['exceptions'].append({'id': ident, 'error': repr(exc), 'traceback': traceback.format_exc()})
        save(report_path, report)
    for row in export['steps']:
        try:
            expected = [(ident, doc.getObject(byid[ident]['object_name']).Shape.copy()) for ident in row['ids']]
            report['step'].append(step_audit(root/row['file'], expected))
        except Exception as exc:
            report['exceptions'].append({'file': row['file'], 'error': repr(exc), 'traceback': traceback.format_exc()})
    App.closeDocument(doc.Name)
    report['inputs_preserved'] = before == {str(p): sha(p) for p in (native, build_path, export_path)}
    report['seconds'] = time.time()-start
    report['status'] = ('PASS' if all(report['source_checks'].values()) and report['inputs_preserved'] and
                        not report['exceptions'] and all(r['status'] == 'PASS' for r in report['meshes']+report['step']) else 'FAIL')
    save(report_path, report)
    print(json.dumps({'status': report['status'], 'meshes': len(report['meshes']), 'steps': len(report['step']), 'seconds': report['seconds']}), flush=True)
    return 0 if report['status'] == 'PASS' else 1

if __name__ == '__main__':
    result = main()
    sys.stdout.flush(); sys.stderr.flush(); os._exit(result)
