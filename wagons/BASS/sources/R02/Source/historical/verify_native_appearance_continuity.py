#!/usr/bin/env python3
"""Bounded native continuity check after a saved appearance-only update.

Reads both native files without saving either. A pre-appearance copy whose
SHA-256 matches the independent native report is required. The earlier long
parameter trials are not repeated: geometry, controls and links are compared.
"""
import argparse
import hashlib
import json
import shutil
import sys
import time
import xml.etree.ElementTree as ET
import zipfile
from pathlib import Path

sys.path.extend(['/usr/lib/freecad/lib', '/usr/lib/freecad/Mod'])
import FreeCAD as A
import Part

ap = argparse.ArgumentParser()
ap.add_argument('--root', type=Path, default=Path(__file__).resolve().parent)
ap.add_argument('--prior-master', type=Path)
ap.add_argument('--work-copy', type=Path)
ap.add_argument('--native-report', type=Path,help='Verified final native baseline report; default is the full independent trial report.')
args = ap.parse_args()
root = args.root.resolve()
manifest = json.loads((root/'build_manifest.json').read_text())
independent_path = args.native_report.resolve() if args.native_report else root/'verification_native_independent.json'
independent = json.loads(independent_path.read_text())
master = root/manifest['native_file']
expected_sha = independent['master_sha256_after']
sha = lambda p: hashlib.sha256(p.read_bytes()).hexdigest()
independent_sha = sha(independent_path)
if args.prior_master:
    prior = args.prior_master.resolve()
else:
    matches = [p for p in root.glob('*.FCBak') if sha(p) == expected_sha]
    if len(matches) != 1:
        raise RuntimeError('Expected exactly one pre-appearance backup matching '+expected_sha+
                           '; found '+str(len(matches))+'. Supply --prior-master if archived elsewhere.')
    prior = matches[0]
if sha(prior) != expected_sha:
    raise RuntimeError('The pre-appearance master does not match the independent validation hash.')
prior_copy = (args.work_copy or root/'_appearance_prior.FCStd').resolve()
if prior_copy in [master.resolve(), prior.resolve()]:
    raise ValueError('Use a separate scratch path for the prior-master copy.')
prior_copy.parent.mkdir(parents=True, exist_ok=True)
shutil.copy2(prior, prior_copy)
master_sha = sha(master)
work_path = Path(independent['work_copy']) if independent.get('work_copy') else None
work_sha = sha(work_path) if work_path and work_path.is_file() else None
started = time.time()
record = {
    'model': manifest['model'],
    'scope': 'Appearance and descriptive-metadata continuity bridge against the final corrected geometry; no long parameter edit trial repeated.',
    'original_native_validation': {'path': str(independent_path), 'sha256': independent_sha,
                                    'status': independent['overall_status'],
                                    'verified_master_sha256': expected_sha},
    'pre_appearance_master': {'path': str(prior), 'sha256': sha(prior),
                              'working_copy': str(prior_copy)},
    'post_appearance_master': {'path': str(master), 'sha256_before_read': master_sha},
    'restored_parameter_trial_copy': {'path': str(work_path), 'sha256': work_sha,
                                      'role': 'Additional geometry comparison; the exact hashed pre-appearance master is the primary continuity baseline.'},
    'runtime': {'freecad': A.Version(), 'occt': Part.OCC_VERSION},
    'checks': [],
    'method': 'Read/recompute both masters without saving; compare all manufactured/reference BRep serialisations, parameters and aliases, object types and expressions, sketches, and link targets/placements. Confirm input hashes remain unchanged.',
}
out = root/'verification_native_appearance_continuity.json'


def checkpoint():
    record['elapsed_seconds'] = round(time.time()-started, 3)
    out.write_text(json.dumps(record, indent=2))


def check(name, passed, **data):
    record['checks'].append({'check': name, 'status': 'PASS' if passed else 'FAIL', **data})
    print('PASS' if passed else 'FAIL', name, flush=True)
    checkpoint()


def bounds(s):
    b = s.BoundBox
    return [getattr(b, k) for k in ['XMin', 'XMax', 'YMin', 'YMax', 'ZMin', 'ZMax']]


def parameter_cells(path):
    with zipfile.ZipFile(path) as archive:
        xml = ET.fromstring(archive.read('Document.xml'))
    result = {}
    for obj in xml.findall('./ObjectData/Object'):
        cells = obj.find('./Properties/Property[@type="Spreadsheet::PropertySheet"]/Cells')
        if cells is not None:
            result[obj.get('name')] = {c.get('address'): {'content': c.get('content', ''),
                                                           'alias': c.get('alias')}
                                      for c in cells.findall('Cell')}
    return result


def native_definitions(doc):
    return {o.Name: {'type': o.TypeId,
                    'expressions': sorted([(str(p), str(e)) for p, e in o.ExpressionEngine])
                    if hasattr(o, 'ExpressionEngine') else []}
            for o in doc.Objects}


def links(doc):
    result = {}
    for o in doc.Objects:
        if o.TypeId == 'App::Link':
            result[o.Name] = {'target': o.LinkedObject.Name,
                             'link_transform': bool(o.LinkTransform),
                             'placement_xyz_mm': list(o.LinkPlacement.Base),
                             'placement_rotation_quaternion': list(o.LinkPlacement.Rotation.Q)}
    return result


def geometry_comparison(first, second, names):
    result = {}
    for name in names:
        before, after = first.getObject(name).Shape, second.getObject(name).Shape
        before_brep, after_brep = before.exportBrepToString(), after.exportBrepToString()
        identical = before_brep == after_brep
        difference = 0.0 if identical else before.cut(after).Volume+after.cut(before).Volume
        result[name] = {
            'serialisation_identical': identical,
            'before_brep_sha256': hashlib.sha256(before_brep.encode()).hexdigest(),
            'after_brep_sha256': hashlib.sha256(after_brep.encode()).hexdigest(),
            'symmetric_difference_mm3': difference,
            'volume_delta_mm3': after.Volume-before.Volume,
            'maximum_bound_change_mm': max(abs(a-b) for a, b in zip(bounds(before), bounds(after))),
            'current_valid': after.isValid(), 'current_solids': len(after.Solids),
        }
    return result


check('Pre-appearance baseline matches completed independent validation',
      independent['overall_status'] == 'PASS' and sha(prior_copy) == expected_sha,
      expected_sha256=expected_sha, actual_sha256=sha(prior_copy))
cells_before, cells_after = parameter_cells(prior_copy), parameter_cells(master)
changed_cells = []
for sheet in sorted(set(cells_before)|set(cells_after)):
    a, b = cells_before.get(sheet, {}), cells_after.get(sheet, {})
    for cell in sorted(set(a)|set(b)):
        if a.get(cell) != b.get(cell):
            changed_cells.append({'sheet': sheet, 'cell': cell, 'before': a.get(cell), 'after': b.get(cell)})
check('Parameter sheet contents and aliases unchanged', not changed_cells,
      cell_counts={n: len(c) for n, c in cells_after.items()},
      changed_cells=changed_cells, current_contents=cells_after)

before = A.openDocument(str(prior_copy))
before.recompute()
after = A.openDocument(str(master))
after.recompute()
names = manifest['printed_parts']+manifest['reference_parts']
comparison = geometry_comparison(before, after, names)
check('All 34 manufactured and 25 reference BReps unchanged',
      len(manifest['printed_parts']) == 34 and len(manifest['reference_parts']) == 25
      and all(v['serialisation_identical'] for v in comparison.values()),
      manufactured_count=len(manifest['printed_parts']), reference_count=len(manifest['reference_parts']),
      identical_serialisation_count=sum(v['serialisation_identical'] for v in comparison.values()),
      parts=comparison)
definitions_before, definitions_after = native_definitions(before), native_definitions(after)
changed_definitions = [n for n in sorted(set(definitions_before)|set(definitions_after))
                       if definitions_before.get(n) != definitions_after.get(n)]
check('Native object types and expression dependencies unchanged', not changed_definitions,
      object_count=len(definitions_after), changed_objects=changed_definitions)
before_links, after_links = links(before), links(after)
changed_links = [n for n in sorted(set(before_links)|set(after_links))
                 if before_links.get(n) != after_links.get(n)]
check('Linked targets and placements unchanged', not changed_links and len(after_links) == 2*len(names),
      count=len(after_links), changed_links=changed_links, current_links=after_links)
sketches = [o for o in after.Objects if o.TypeId == 'Sketcher::SketchObject']
errors = [{'name': o.Name, 'states': list(o.State), 'status': o.getStatusString()}
          for o in after.Objects if 'Invalid' in o.State or 'Error' in o.State]
check('Current recompute and sketch constraints', not errors and all(o.FullyConstrained for o in sketches),
      native_errors=errors, sketch_count=len(sketches),
      underconstrained=[o.Name for o in sketches if not o.FullyConstrained])

# Additional link to the restored trial copy. Recomputed floating-point/BRep
# serialisation changes are reported honestly; geometric equality is the test.
if work_path and work_path.is_file():
    restored = A.openDocument(str(work_path))
    restored.recompute()
    work_comparison = geometry_comparison(restored, after, names)
    geometrically_equal = all(v['symmetric_difference_mm3'] < 1e-6
                             and abs(v['volume_delta_mm3']) < 1e-6
                             and v['maximum_bound_change_mm'] < 1e-6
                             for v in work_comparison.values())
    check('Current geometry matches restored parameter-trial copy', geometrically_equal,
          identical_serialisation_count=sum(v['serialisation_identical'] for v in work_comparison.values()),
          parts=work_comparison,
          tolerance_mm_and_mm3=1e-6)
    A.closeDocument(restored.Name)
A.closeDocument(before.Name)
A.closeDocument(after.Name)
record['post_appearance_master']['sha256_after_read'] = sha(master)
check('Input native files and independent record unchanged by continuity check',
      sha(master) == master_sha and sha(prior) == expected_sha and sha(prior_copy) == expected_sha
      and sha(independent_path) == independent_sha and (work_sha is None or sha(work_path) == work_sha))
record['overall_status'] = 'PASS' if all(c['status'] == 'PASS' for c in record['checks']) else 'FAIL'
record['pass_count'] = sum(c['status'] == 'PASS' for c in record['checks'])
record['fail_count'] = sum(c['status'] == 'FAIL' for c in record['checks'])
record['carry_forward'] = ('The original 20-check native run was performed on earlier R02 bytes. Native hinge and floor correction records, their bounded continuity records, and the six-check hinge and seven-check floor control tests connect that run to the final corrected geometry. This appearance/metadata pass proves that the final presentation retains that corrected geometry, controls and links; it is not a claim that the original 20 checks were rerun on the final file.'
                          if record['overall_status'] == 'PASS'
                          else 'Do not carry forward previous validation until recorded continuity failures are resolved.')
lineage_specs = [
    ('verification_native_independent.json', 'Original 20-check run on the initial R02 native bytes'),
    ('native_hinge_correction.json', 'Native non-working hinge overlap correction; external shape retained'),
    ('verification_native_correction_continuity.json', 'Bounded continuity after hinge correction'),
    ('evidence/Hinge_Parameter_Check_R02.json', 'Six-check repaired hinge parameter edit and restoration'),
    ('native_floor_correction.json', 'Native floor narrowing and final corrected-geometry baseline'),
    ('evidence/Floor_Access_Check_R02.json', 'Seven-check complete extraction path and dependent floor-width control'),
    ('native_final_metadata_update.json', 'Final ReadMe text changes only')]
record['validation_lineage'] = []
for relative, purpose in lineage_specs:
    path = root/relative
    if path.is_file():
        data = json.loads(path.read_text())
        record['validation_lineage'].append({'path': relative, 'sha256': sha(path),
            'purpose': purpose, 'status': data.get('overall_status', data.get('status')),
            'recorded_check_count': len(data.get('checks', []))})
checkpoint()
print('APPEARANCE_CONTINUITY', record['overall_status'], out, flush=True)
raise SystemExit(0 if record['overall_status'] == 'PASS' else 1)
