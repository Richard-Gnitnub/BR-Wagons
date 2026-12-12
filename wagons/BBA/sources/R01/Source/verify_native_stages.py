"""Fresh-process presentation/reopen and assembly-interference checks.

These stages use the same saved master as verify_native_core.py. They do not
modify it. A temporary save tests restoration and ordinary reopening.
"""
import argparse
import hashlib
import json
import math
from pathlib import Path
import sys
import tempfile
import time
import gc
import ctypes
import resource
import subprocess
import os

try:
    import FreeCAD as App
except ImportError:
    sys.path.insert(0, '/usr/lib/freecad/lib')
    import FreeCAD as App
import Part


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def memory_checkpoint(label):
    gc.collect()
    try:
        ctypes.CDLL('libc.so.6').malloc_trim(0)
    except (OSError, AttributeError):
        pass
    print(label, 'peak_rss_kib', resource.getrusage(resource.RUSAGE_SELF).ru_maxrss, flush=True)


def source_signatures(document, manifest):
    result = {}
    for row in manifest:
        shape = document.getObject(row['object_name']).Shape
        box = shape.BoundBox
        solids = shape.Solids
        # App::Link may expose a Compound containing one solid; Compound has
        # no CenterOfMass property in the tested FreeCAD version.
        volume = sum(s.Volume for s in solids)
        centre = App.Vector(0, 0, 0)
        for solid in solids:
            centre += solid.CenterOfMass * (solid.Volume / volume)
        brep = shape.exportBrepToString()
        result[row['id']] = {
            'brep_sha256': hashlib.sha256(brep.encode('utf-8') if isinstance(brep, str) else brep).hexdigest(),
            'volume_mm3': shape.Volume,
            'bounds_mm': [box.XMin, box.YMin, box.ZMin, box.XMax, box.YMax, box.ZMax],
            'centre_of_mass_mm': [centre.x, centre.y, centre.z],
            'topology_counts': [len(shape.Vertexes), len(shape.Edges), len(shape.Faces), len(shape.Shells), len(shape.Solids)]}
    return result


def placement_vector(document, name):
    value = document.getObject(name).LinkPlacement
    return [value.Base.x, value.Base.y, value.Base.z, *value.Rotation.Q]


def presentation_trial(root):
    master = root / 'BR_BBA_R01.FCStd'
    before_hash = sha(master)
    manifest = json.loads((root / 'records/component_manifest.json').read_text())
    d = App.openDocument(str(master))
    d.UndoMode = 0
    memory_checkpoint('Native opened')
    d.recompute()
    memory_checkpoint('Baseline ordinarily recomputed')
    p = d.Parameters
    source_volumes = {r['id']: d.getObject(r['object_name']).Shape.Volume for r in manifest}
    memory_checkpoint('Source baseline volumes recorded')
    # A small fresh geometry/interface challenge closes the complete edit ->
    # restore -> save -> reopen sequence in this process. It also measures the
    # actual source and both linked arrangements during the geometry edit.
    geometric_original = {k: p.getContents(p.getCellFromAlias(k))
                          for k in ('BufferProjection', 'CouplingFit')}
    buffer_row = next(r for r in manifest if r['id'] == 'BC01_Buffer_BL')
    measured_objects = [('source buffer', buffer_row['object_name'], 'XMax', .5)]
    measured_objects += [(i['role'] + ' buffer link', i['name'], 'XMax', .5)
                         for i in buffer_row['instances'] if i['role'] in ('assembled', 'exploded')]
    measured_objects.append(('coupling cavity', 'NEMSocketCavityB', 'YLength', .1))
    baseline_metrics = {(name, metric): getattr(d.getObject(name).Shape.optimalBoundingBox(), metric)
                        for _, name, metric, _ in measured_objects}
    geometric_trial = {'BufferProjection': str(float(p.BufferProjection.Value) + .5) + ' mm',
                       'CouplingFit': str(float(p.CouplingFit.Value) + .05) + ' mm'}
    for key, value in geometric_trial.items():
        p.set(p.getCellFromAlias(key), value)
    d.recompute()
    memory_checkpoint('Linked geometry/interface trial recomputed')
    geometric_measurements = []
    for role, name, metric, expected in measured_objects:
        actual = getattr(d.getObject(name).Shape.optimalBoundingBox(), metric)
        baseline = baseline_metrics[name, metric]
        geometric_measurements.append({'role': role, 'object': name, 'metric': metric,
                                       'baseline': baseline, 'changed': actual,
                                       'delta': actual - baseline, 'expected_delta': expected,
                                       'status': 'PASS' if abs(actual - baseline - expected) < .0001 else 'FAIL'})
    invalid_trial = [r['id'] for r in manifest if r['id'].startswith(('BC01_', 'CP01_'))
                     and (not d.getObject(r['object_name']).Shape.isValid()
                          or len(d.getObject(r['object_name']).Shape.Solids) != 1)]
    for key, value in geometric_original.items():
        p.set(p.getCellFromAlias(key), value)
    d.recompute()
    memory_checkpoint('Linked geometry/interface baseline recomputed')
    for row in geometric_measurements:
        value = getattr(d.getObject(row['object']).Shape.optimalBoundingBox(), row['metric'])
        row['restored_value'] = value
        row['restore_status'] = 'PASS' if abs(value - row['baseline']) < .0001 else 'FAIL'
    geometric_result = {'status': 'PASS' if not invalid_trial and all(
        row['status'] == row['restore_status'] == 'PASS' for row in geometric_measurements) else 'FAIL',
        'trial': geometric_trial, 'baseline': geometric_original,
        'measurements': geometric_measurements, 'invalid_changed_definitions': invalid_trial,
        'purpose': 'Measure a geometric control in its source and both linked presentations, plus an interface control; restore before the same-document save/close/reopen.'}
    print('Linked geometry/interface trial restored', flush=True)
    source_before_presentation = source_signatures(d, manifest)
    memory_checkpoint('Before-presentation source BReps recorded')
    trial = {'BogieYawB': '7 deg', 'CouplingYawB': '15 deg',
             'ExplodeDistance': '24 mm', 'DeckExplode': '32 mm'}
    original = {k: p.getContents(p.getCellFromAlias(k)) for k in trial}
    presentation_specs = [
        ('FBT6_L_Sideframe', 'assembled', 'B', 'angle', 7),
        ('CP01_NEM_Swing_Arm_B', 'assembled', None, 'angle', 15),
        ('Deck_Comb_01', 'exploded', None, 'z', 32),
        ('UF02_Solebar_LA', 'exploded', None, 'y', -10 * 24 / 18),
    ]
    placement_baselines = {}
    for pid, role, bend, axis, expected in presentation_specs:
        inst = next(i for r in manifest if r['id'] == pid for i in r['instances']
                    if i['role'] == role and i.get('bogie_end') == bend)
        placement_baselines[inst['name']] = placement_vector(d, inst['name'])
    for k, v in trial.items():
        p.set(p.getCellFromAlias(k), v)
    d.recompute()
    memory_checkpoint('Presentation trial recomputed')
    moved = []
    for pid, role, bend, axis, expected in presentation_specs:
        inst = next(i for r in manifest if r['id'] == pid for i in r['instances']
                    if i['role'] == role and i.get('bogie_end') == bend)
        item = d.getObject(inst['name'])
        actual = item.LinkPlacement.Rotation.Angle * 180 / math.pi if axis == 'angle' else getattr(item.LinkPlacement.Base, axis)
        moved.append({'part': pid, 'role': role, 'metric': axis, 'expected': expected,
                      'measured': actual, 'status': 'PASS' if abs(actual - expected) < .0001 else 'FAIL'})
    # Presentation is assessed against the source geometry immediately before
    # that presentation edit, after the separate geometry trial was restored.
    changed = [r['id'] for r in manifest
               if abs(d.getObject(r['object_name']).Shape.Volume
                      - source_before_presentation[r['id']]['volume_mm3']) > 1e-5]
    source_during_presentation = source_signatures(d, manifest)
    memory_checkpoint('During-presentation source BReps recorded')
    changed_breps = [name for name, baseline in source_before_presentation.items()
                     if source_during_presentation[name]['brep_sha256'] != baseline['brep_sha256']]
    presentation_result = {'status': 'PASS' if not changed and not changed_breps and all(x['status'] == 'PASS' for x in moved) else 'FAIL',
                           'trial': trial, 'measurements': moved, 'changed_source_volumes': changed,
                           'changed_source_breps': changed_breps,
                           'source_signatures_before': source_before_presentation,
                           'source_signatures_during': source_during_presentation,
                           'volume_comparison_baseline': 'source_signatures_before: after geometric restoration, immediately before presentation changes',
                           'source_invariance_method': 'Identical serialized native BRep SHA-256 before and during presentation-only parameter changes, with volume, bounding box, centre of mass and topology counts recorded.'}
    work = root / 'records/native_validation_work'
    work.mkdir(exist_ok=True)
    trial_file = work / 'presentation_trial.FCStd'
    canonical_trial_inputs = {key: p.getContents(p.getCellFromAlias(key))
                              for key in presentation_result['trial']}
    d.saveAs(str(trial_file))
    App.closeDocument(d.Name)
    memory_checkpoint('Measured trial saved and closed')
    return {'source_sha256': before_hash, 'source_sha256_after': sha(master),
            'linked_geometric_trial': geometric_result,
            'presentation_trial': presentation_result,
            'original_presentation_inputs': original,
            'saved_trial_parameter_contents': canonical_trial_inputs,
            'original_geometric_inputs': geometric_original,
            'source_volumes_before': source_volumes,
            'placement_baselines': placement_baselines,
            'saved_trial_file': str(trial_file.relative_to(root)),
            'saved_trial_sha256': sha(trial_file),
            'saved_trial_scope': 'Actual edited native copy, reopened in the restoration worker. The temporary file is removed after complete verification; the supplied workflow recreates it.',
            'status': 'PASS' if geometric_result['status'] == presentation_result['status'] == 'PASS' and before_hash == sha(master) else 'FAIL'}


def presentation_restore(root):
    master = root / 'BR_BBA_R01.FCStd'
    before_hash = sha(master)
    previous_path = root / 'records/native_presentation_trial_checks.json'
    previous = json.loads(previous_path.read_text())
    trial_file = root / previous['saved_trial_file']
    reassessment = None
    if previous['executed_checker_sha256'] != sha(Path(__file__)):
        # A measured phase may have been assessed using an earlier checker.
        # Authenticate its exact archived code and the separately published
        # correction; never relabel that execution as the current source.
        from reassess_native_presentation import verify_published
        reassessment = verify_published(root, previous_path)
    if (previous['status'] != 'PASS' or previous['source_sha256'] != before_hash
        or previous['source_sha256_after'] != before_hash
        or previous['component_manifest_sha256'] != sha(root / 'records/component_manifest.json')
        or previous['saved_trial_sha256'] != sha(trial_file)):
        raise ValueError('Edited native trial or its measured checkpoint differs.')
    manifest = json.loads((root / 'records/component_manifest.json').read_text())
    source_volumes = {key: value['volume_mm3'] for key, value in
                      previous['presentation_trial']['source_signatures_before'].items()}
    geometric_result = previous['linked_geometric_trial']
    presentation_result = previous['presentation_trial']
    geometric_original = previous['original_geometric_inputs']
    original = previous['original_presentation_inputs']
    placement_baselines = previous['placement_baselines']
    measured_objects = [(row['role'], row['object'], row['metric'], row['expected_delta'])
                        for row in geometric_result['measurements']]
    baseline_metrics = {(row['object'], row['metric']): row['baseline']
                        for row in geometric_result['measurements']}
    d = App.openDocument(str(trial_file))
    d.UndoMode = 0
    d.recompute()
    p = d.Parameters
    if any(p.getContents(p.getCellFromAlias(key)) != value
           for key, value in previous['saved_trial_parameter_contents'].items()):
        raise ValueError('Saved trial did not preserve its edited presentation inputs.')
    memory_checkpoint('Edited trial reopened ordinarily')
    for k, v in original.items():
        p.set(p.getCellFromAlias(k), v)
    d.recompute()
    memory_checkpoint('Presentation baseline recomputed')
    print('Presentation parameters restored', flush=True)
    all_original = dict(geometric_original, **original)
    restored = all(p.getContents(p.getCellFromAlias(k)) == v for k, v in all_original.items())
    restored_source_changes = [r['id'] for r in manifest
                              if abs(d.getObject(r['object_name']).Shape.Volume - source_volumes[r['id']]) > 1e-5]
    placement_restoration = []
    for name, baseline in placement_baselines.items():
        actual = placement_vector(d, name)
        placement_restoration.append({'name': name, 'baseline_xyz_quaternion': baseline,
                                      'restored_xyz_quaternion': actual,
                                      'restore_status': 'PASS' if all(abs(a-b) < 1e-8 for a,b in zip(actual, baseline)) else 'FAIL'})
    object_count = len(d.Objects)
    with tempfile.TemporaryDirectory(prefix='bba_presentation_restore_') as temp:
        saved = Path(temp) / 'baseline_restored.FCStd'
        d.saveAs(str(saved))
        App.closeDocument(d.Name)
        d = App.openDocument(str(saved))
        d.recompute()
        errors = [o.Name for o in d.Objects if 'Invalid' in o.State or 'Error' in o.State]
        reopened = all(d.Parameters.getContents(d.Parameters.getCellFromAlias(k)) == v for k, v in all_original.items())
        volumes = [r['id'] for r in manifest
                   if abs(d.getObject(r['object_name']).Shape.Volume - source_volumes[r['id']]) > 1e-5]
        for row in placement_restoration:
            actual = placement_vector(d, row['name'])
            row['reopened_xyz_quaternion'] = actual
            row['reopen_status'] = 'PASS' if all(abs(a-b) < 1e-8 for a,b in zip(actual, row['baseline_xyz_quaternion'])) else 'FAIL'
        geometric_reopen = []
        for role, name, metric, expected in measured_objects:
            actual = getattr(d.getObject(name).Shape.optimalBoundingBox(), metric)
            baseline = baseline_metrics[name, metric]
            geometric_reopen.append({'object': name, 'metric': metric, 'baseline': baseline,
                                     'reopened': actual, 'status': 'PASS' if abs(actual-baseline) < .0001 else 'FAIL'})
        good = (restored and reopened and not errors and not restored_source_changes and not volumes
                and len(d.Objects) == object_count
                and all(row['restore_status'] == row['reopen_status'] == 'PASS' for row in placement_restoration)
                and all(row['status'] == 'PASS' for row in geometric_reopen))
        reopen_result = {'status': 'PASS' if good else 'FAIL',
                         'restored_parameter_contents': all_original,
                         'restored_before_save': restored, 'restored_after_reopen': reopened,
                         'restored_source_volume_changes': restored_source_changes,
                         'reopened_source_volume_changes': volumes, 'feature_errors': errors,
                         'volume_comparison_baseline': 'Recorded source_signatures_before presentation; the separate geometry-restoration diagnostic is referenced by the trial reassessment.',
                         'placement_restoration': placement_restoration,
                         'geometric_measurements_after_reopen': geometric_reopen,
                         'object_count': len(d.Objects), 'saved_test_file_sha256': sha(saved),
                         'scope': 'Temporary restored copy saved, closed, reopened and ordinarily recomputed; delivery master untouched.'}
        App.closeDocument(d.Name)
    return {'source_sha256': before_hash, 'source_sha256_after': sha(master),
            'trial_checkpoint_file': str(previous_path.relative_to(root)),
            'trial_checkpoint_sha256': sha(previous_path),
            'trial_native_sha256': previous['saved_trial_sha256'],
            'trial_native_sha256_after': sha(trial_file),
            'trial_executed_checker_sha256': previous['executed_checker_sha256'],
            'trial_reassessment': reassessment,
            'linked_geometric_trial': geometric_result,
            'presentation_trial': presentation_result,
            'save_close_reopen_after_restore': reopen_result,
            'status': 'PASS' if geometric_result['status'] == presentation_result['status'] == reopen_result['status'] == 'PASS' and before_hash == sha(master) and previous['saved_trial_sha256'] == sha(trial_file) else 'FAIL'}


def intersections(root):
    master = root / 'BR_BBA_R01.FCStd'
    before_hash = sha(master)
    manifest = json.loads((root / 'records/component_manifest.json').read_text())
    d = App.openDocument(str(master))
    d.recompute()
    shapes = []
    for r in manifest:
        if r['coupon'] or r['id'].startswith('REF_Deck_Mesh'):
            continue
        for inst in r['instances']:
            if inst['role'] == 'assembled':
                shape = d.getObject(inst['name']).Shape
                shapes.append((r, inst, shape, shape.optimalBoundingBox()))
    overlaps = []
    pair_count = candidate_count = 0
    for i, (a, ia, sa, ba) in enumerate(shapes):
        for b, ib, sb, bb in shapes[i+1:]:
            pair_count += 1
            if not (min(ba.XMax, bb.XMax) - max(ba.XMin, bb.XMin) > 1e-5 and
                    min(ba.YMax, bb.YMax) - max(ba.YMin, bb.YMin) > 1e-5 and
                    min(ba.ZMax, bb.ZMax) - max(ba.ZMin, bb.ZMin) > 1e-5):
                continue
            if a['group'] == 'Bogies' and b['group'] == 'Bogies' and ia['bogie_end'] == ib['bogie_end']:
                continue
            candidate_count += 1
            try:
                volume = sa.common(sb).Volume
            except Exception as error:
                overlaps.append({'a': ia['name'], 'b': ib['name'], 'status': 'FAIL', 'error': str(error)})
                continue
            if volume > 1e-4:
                ids = {a['id'].split('_')[0], b['id'].split('_')[0]}
                intended = ids in ({'HW02', 'UF01'}, {'BK05', 'BK06'}, {'BK01', 'BK04'}, {'BK05', 'BK03'})
                overlaps.append({'a': ia['name'], 'b': ib['name'], 'volume_mm3': volume,
                                 'status': 'PASS' if intended else 'FAIL',
                                 'meaning': 'Declared fitted thread or wire insertion' if intended else 'Unresolved solid interference'})
        if i % 15 == 0:
            print('Intersection broadphase', i, len(shapes), flush=True)
    result = {'status': 'FAIL' if any(x['status'] == 'FAIL' for x in overlaps) else 'PASS',
              'all_pairs_considered': pair_count, 'boolean_candidates': candidate_count,
              'nonzero_intersections': overlaps,
              'mesh_scope': 'Metal mesh excluded from pair Booleans; direct Z-stack check provided. Repeated within-bogie pairs are in the separate351-pair report.'}
    mesh = d.getObject(next(r['object_name'] for r in manifest if r['id'] == 'REF_Deck_Mesh_01')).Shape.optimalBoundingBox()
    stack = {'mesh_lower_z_mm': mesh.ZMin, 'core_top_mm': d.Parameters.CoreTop.Value,
             'vertical_clearance_mm': mesh.ZMin - d.Parameters.CoreTop.Value,
             'status': 'PASS' if mesh.ZMin >= d.Parameters.CoreTop.Value - 1e-6 else 'FAIL',
             'upper_rib_foot_contact': 'Intended contact; no paint allowance proven'}
    App.closeDocument(d.Name)
    return {'source_sha256': before_hash, 'source_sha256_after': sha(master),
            'intersections': result, 'mesh_clearance': stack,
            'status': 'PASS' if result['status'] == stack['status'] == 'PASS' and before_hash == sha(master) else 'FAIL'}


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--root', type=Path, required=True)
    parser.add_argument('--stage', choices=['presentation', 'presentation-trial', 'presentation-restore', 'intersections'], required=True)
    args = parser.parse_args()
    root = args.root.resolve()
    if args.stage == 'presentation':
        # This coordinator never opens a native document. Each editing/restoring
        # worker exits before its successor reads the measured native copy.
        env = dict(os.environ, MALLOC_ARENA_MAX='2', PYTHONDONTWRITEBYTECODE='1', QT_QPA_PLATFORM='offscreen')
        for phase in ['presentation-trial', 'presentation-restore']:
            subprocess.run([sys.executable, str(Path(__file__)), '--root', str(root), '--stage', phase], check=True, env=env)
        raise SystemExit(0)
    started = time.time()
    worker = {'presentation-trial': presentation_trial, 'presentation-restore': presentation_restore, 'intersections': intersections}[args.stage]
    data = worker(root)
    data['elapsed_seconds'] = time.time() - started
    data['component_manifest_sha256'] = sha(root / 'records/component_manifest.json')
    data['executed_checker_sha256'] = sha(Path(__file__))
    data['FreeCAD_version'] = App.Version()
    data['physical_tests'] = 'NOT RUN'
    filename = {'presentation-trial': 'native_presentation_trial_checks.json', 'presentation-restore': 'native_presentation_checks.json', 'intersections': 'native_intersections_checks.json'}[args.stage]
    output = root / 'records' / filename
    output.write_text(json.dumps(data, indent=2) + '\n')
    print(args.stage, data['status'], data['elapsed_seconds'], flush=True)
    if data['status'] != 'PASS':
        raise SystemExit(2)
