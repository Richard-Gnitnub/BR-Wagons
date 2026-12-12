"""Reimport delivered VDA STEP, STL and geometry-only 3MF files independently.

Uses stock FreeCAD Part/Mesh readers, not the project builders or layout writer.
These checks establish geometry exchange and mesh integrity, not slicer jobs,
support adequacy, material capability or physical printability trials.
"""
import argparse
import hashlib
import itertools
import json
import math
import os
from pathlib import Path
import sys
import time
import traceback

os.environ.setdefault('QT_QPA_PLATFORM', 'offscreen')
sys.path.insert(0, '/usr/lib/freecad-python3/lib')
import FreeCAD as App
import Part
import Mesh

ROOT = Path(__file__).resolve().parents[1]


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def bounds(box):
    return [box.XMin, box.YMin, box.ZMin, box.XMax, box.YMax, box.ZMax]


def expected_print_bbox(row):
    b = row['bbox']
    corners = [App.Vector(x, y, z) for x, y, z in itertools.product((b[0], b[3]), (b[1], b[4]), (b[2], b[5]))]
    rot = row.get('print_rotation_axis_angle')
    if rot:
        transform = App.Rotation(App.Vector(*rot[:3]), rot[3])
        corners = [transform.multVec(p) for p in corners]
    shift = App.Vector(*row['print_translation'])
    corners = [p+shift for p in corners]
    return [min(getattr(p, c) for p in corners) for c in 'xyz'] + [max(getattr(p, c) for p in corners) for c in 'xyz']


def mesh_record(path):
    m = Mesh.Mesh(str(path))
    # Mesh.Volume uses an accumulation that can drift after translating a dense
    # mesh far from its origin. Recompute the signed tetrahedral sum in double
    # precision around the mesh's own centre, preserving the imported winding.
    points, faces = m.Topology
    c = m.BoundBox.Center
    p = [(v[0]-c.x, v[1]-c.y, v[2]-c.z) for v in points]
    def six_volume(face):
        a, b, c = (p[i] for i in face)
        return (a[0]*(b[1]*c[2]-b[2]*c[1]) +
                a[1]*(b[2]*c[0]-b[0]*c[2]) +
                a[2]*(b[0]*c[1]-b[1]*c[0]))
    volume = math.fsum(six_volume(face) for face in faces)/6
    return m, dict(file=str(path.relative_to(ROOT)), sha256=digest(path), triangles=m.CountFacets,
                   solid=m.isSolid(), components=m.countComponents(), non_manifold=m.hasNonManifolds(),
                   inconsistent_orientation=m.hasNonUniformOrientedFacets(), corrupted_facets=m.hasCorruptedFacets(),
                   volume_mm3=volume, native_mesh_volume_mm3=m.Volume,
                   volume_method='Centred signed tetrahedral sum with Python double precision and math.fsum',
                   bbox_mm=bounds(m.BoundBox))


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument('--report', type=Path, default=ROOT/'evidence/independent_exports.json')
    ap.add_argument('--label', default='Final delivered exports')
    ap.add_argument('--skip-3mf', action='store_true')
    args = ap.parse_args()
    manifest_path = ROOT/'evidence/build_manifest.json'
    manifest = json.loads(manifest_path.read_text())
    report = dict(schema='VDA-export-verification-1', label=args.label,
                  started_utc=time.strftime('%Y-%m-%dT%H:%M:%SZ', time.gmtime()),
                  manifest_sha256=digest(manifest_path), master_sha256=digest(ROOT/'VDA_R01.FCStd'),
                  validator_sha256=digest(Path(__file__)), reader='Stock FreeCAD Part and Mesh',
                  runtime=App.Version(), occ=Part.OCC_VERSION, stls=[], step={}, three_mf=[], errors=[],
                  scope='Actual files reopened. Source-solid geometry, closed meshes, orientation, component count, volume and bounds checked. Supports, layer inspection and physical trials NOT RUN.')
    def save():
        report['status'] = 'FAIL' if report['errors'] else 'PASS'
        args.report.write_text(json.dumps(report, indent=2))
    try:
        for row in manifest['parts']:
            path = ROOT/row['stl']
            print('STL', row['id'], flush=True)
            mesh, record = mesh_record(path)
            expected_box = expected_print_bbox(row)
            tolerance = row['meshing']['linear_mm']+2e-5
            record.update(id=row['id'], native_volume_mm3=row['volume_mm3'],
                          volume_error_mm3=record['volume_mm3']-row['volume_mm3'],
                          relative_volume_error=abs(record['volume_mm3']-row['volume_mm3'])/row['volume_mm3'],
                          expected_bbox_mm=expected_box,
                          max_bbox_error_mm=max(abs(a-b) for a, b in zip(record['bbox_mm'], expected_box)),
                          bbox_tolerance_mm=tolerance,
                          mesh_settings=row['meshing'])
            record['status'] = 'PASS' if (record['solid'] and record['components'] == 1 and
                not record['non_manifold'] and not record['inconsistent_orientation'] and
                not record['corrupted_facets'] and record['triangles'] == row['triangles'] and
                record['relative_volume_error'] <= 0.005 and record['max_bbox_error_mm'] <= tolerance and
                abs(record['bbox_mm'][2]) <= tolerance) else 'FAIL'
            if record['status'] == 'FAIL':
                report['errors'].append({'file': str(path.relative_to(ROOT)), 'reason': 'STL integrity, bounds, facet count or native-volume comparison failed'})
            report['stls'].append(record)
            del mesh
            save()
        path = ROOT/'exports/VDA_R01_Assembly.step'
        print('STEP', path, flush=True)
        shape = Part.read(str(path))
        physical = [r for r in manifest['parts'] if not r.get('coupon')]
        expected_volumes = sorted(r['volume_mm3'] for r in physical)
        actual_volumes = sorted(s.Volume for s in shape.Solids)
        deltas = [a-b for a, b in zip(actual_volumes, expected_volumes)]
        expected_box = [min(r['bbox'][i] for r in physical) for i in range(3)] + [max(r['bbox'][i] for r in physical) for i in range(3, 6)]
        actual_box = bounds(shape.optimalBoundingBox())
        step_good = (len(actual_volumes) == len(expected_volumes) and shape.isValid() and
                     all(s.isValid() for s in shape.Solids) and
                     all(abs(d) <= max(1e-3, abs(v)*1e-5) for d, v in zip(deltas, expected_volumes)) and
                     max(abs(a-b) for a, b in zip(actual_box, expected_box)) <= 1e-5)
        report['step'] = dict(file=str(path.relative_to(ROOT)), sha256=digest(path),
                             status='PASS' if step_good else 'FAIL', valid=shape.isValid(),
                             solids=len(actual_volumes), expected_solids=len(expected_volumes),
                             total_volume_mm3=shape.Volume, expected_volume_mm3=sum(expected_volumes),
                             sorted_solid_volume_deltas_mm3=deltas, bbox_mm=actual_box, expected_bbox_mm=expected_box,
                             per_solid_volume_tolerance={'absolute_mm3': 0.001, 'relative': 0.00001,
                                 'reason': 'Independent STEP readback can change OpenCascade numerical mass integration on curved trimmed faces; use the larger allowance. Bounds and validity are checked separately.'},
                             scope='Geometry-only assembly; editable native feature history is supplied separately in FCStd.')
        if not step_good:
            report['errors'].append({'file': str(path.relative_to(ROOT)), 'reason': 'STEP solid validity, count, native-volume or bounds comparison failed'})
        save()
        if not args.skip_3mf:
            groups = [
                ('VDA_R01_Resin_Shells.3mf', [r for r in manifest['parts'] if r['id'].startswith(('01_', '02_'))], [200, 125]),
                ('VDA_R01_Resin_Details.3mf', [r for r in manifest['parts'] if r['process'].lower() == 'resin' and not r['id'].startswith(('01_', '02_'))], [200, 125]),
                ('VDA_R01_FDM_Trial_Layout.3mf', [r for r in manifest['parts'] if r['process'].lower() == 'fdm'], [256, 256]),
            ]
            stl_volumes = {r['id']: r['volume_mm3'] for r in report['stls']}
            for filename, rows, bed in groups:
                path = ROOT/'exports/3mf'/filename
                print('3MF', filename, flush=True)
                mesh, record = mesh_record(path)
                expected_volume = sum(stl_volumes[r['id']] for r in rows)
                expected_facets = sum(r['triangles'] for r in rows)
                record.update(expected_components=len(rows), expected_triangles=expected_facets,
                              expected_stl_volume_mm3=expected_volume, volume_delta_mm3=record['volume_mm3']-expected_volume,
                              bed_mm=bed, scope='Geometry-only review layout; no supports, slicing or machine profile.')
                b = record['bbox_mm']
                record['status'] = 'PASS' if (record['solid'] and not record['non_manifold'] and
                    not record['inconsistent_orientation'] and not record['corrupted_facets'] and
                    record['components'] == len(rows) and record['triangles'] == expected_facets and
                    abs(record['volume_delta_mm3']) <= max(0.02, abs(expected_volume)*5e-5) and
                    min(b[:3]) >= -1e-4 and b[3] <= bed[0]+1e-4 and b[4] <= bed[1]+1e-4) else 'FAIL'
                if record['status'] == 'FAIL':
                    report['errors'].append({'file': str(path.relative_to(ROOT)), 'reason': '3MF native reader integrity, part count, volume or plate-bounds comparison failed'})
                report['three_mf'].append(record)
                del mesh
                save()
    except Exception as exc:
        report['errors'].append({'exception': repr(exc), 'traceback': traceback.format_exc()})
        print(traceback.format_exc(), flush=True)
    report['finished_utc'] = time.strftime('%Y-%m-%dT%H:%M:%SZ', time.gmtime())
    report['manifest_unchanged_during_check'] = digest(manifest_path) == report['manifest_sha256']
    if not report['manifest_unchanged_during_check']:
        report['errors'].append({'reason': 'Manifest changed during validation; repeat against the final exports.'})
    save()
    print(report['status'], args.report, flush=True)
    return 0 if report['status'] == 'PASS' else 1


if __name__ == '__main__':
    code = main()
    sys.stdout.flush()
    sys.stderr.flush()
    os._exit(code)
