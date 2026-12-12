#!/usr/bin/env python3
"""Focused native T05 body verification and exact assembly-mesh export.

Run with /usr/bin/python3 after build_oca_t05.py has completed.  The final
FCStd is reopened, read and never saved.  Native edit trials run on a physical
copy in verification_work; the original file's SHA-256 is checked afterwards.
No rocking, bearing-fit or other inherited T04 mechanism tests are repeated.
"""

import argparse
import hashlib
import importlib.util
import itertools
import json
import math
from pathlib import Path
import shutil
import sys
import time
import traceback

for module_path in ('/usr/lib/freecad-python3/lib', '/usr/lib/freecad/Mod'):
    if module_path not in sys.path:
        sys.path.append(module_path)
import FreeCAD as App
import Part
import MeshPart


DIM_TOL = 1e-5
VOLUME_TOL = 1e-6
GEAR_NAMES = {
    'MainFrame', 'FixedCarrier', 'RockingCarrier',
    'FixedLeftBearingHolder', 'FixedRightBearingHolder',
    'RockerLeftBearingHolder', 'RockerRightBearingHolder',
    'SolebarLeft', 'SolebarRight',
}


def log(message):
    print(time.strftime('%Y-%m-%d %H:%M:%S', time.gmtime()) +
          ' UTC ' + message, flush=True)


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def number(value):
    return float(value.Value if hasattr(value, 'Value') else value)


def parameter(doc, alias):
    return number(doc.Parameters.evalExpression('Parameters.' + alias))


def bounds(shape):
    box = shape.BoundBox
    return {axis + bound: float(getattr(box, axis + bound))
            for axis in 'XYZ' for bound in ('Min', 'Max', 'Length')}


def native_errors(doc):
    errors = []
    for obj in doc.Objects:
        states = [str(state) for state in obj.State]
        if any(any(word in state.lower() for word in ('invalid', 'error', 'failed'))
               for state in states):
            item = {'name': obj.Name, 'type': obj.TypeId, 'states': states}
            if hasattr(obj, 'getStatusString'):
                try:
                    item['status'] = obj.getStatusString()
                except Exception:
                    pass
            errors.append(item)
    return errors


def solid_record(doc, name):
    obj = doc.getObject(name)
    if obj is None or not hasattr(obj, 'Shape'):
        return {'name': name, 'pass': False, 'error': 'Missing native shape'}
    shape = obj.Shape
    item = {'name': name, 'type': obj.TypeId, 'null': shape.isNull()}
    if not item['null']:
        item.update(valid=shape.isValid(), shape_type=shape.ShapeType,
                    solids=len(shape.Solids), shells=len(shape.Shells),
                    faces=len(shape.Faces),
                    volume_mm3=float(shape.Volume), bounds_mm=bounds(shape))
        item['one_solid_without_extra_faces'] = (
            item['solids'] == 1 and len(shape.Faces) == len(shape.Solids[0].Faces))
    item['pass'] = (not item['null'] and item['valid'] and
                    item['one_solid_without_extra_faces'] and item['volume_mm3'] > VOLUME_TOL)
    return item


def bbox_positive_overlap(shape_a, shape_b):
    a, b = shape_a.BoundBox, shape_b.BoundBox
    return all(min(getattr(a, axis + 'Max'), getattr(b, axis + 'Max')) -
               max(getattr(a, axis + 'Min'), getattr(b, axis + 'Min')) > 1e-8
               for axis in 'XYZ')


def intersection_audit(doc, body_names, printed_names, reference_names):
    """Every new-body pair and each new-body/other-final pair, once only."""
    body = set(body_names)
    final = list(dict.fromkeys(printed_names + reference_names))
    pairs = [(a, b) for a, b in itertools.combinations(final, 2)
             if a in body or b in body]
    result = {'scope': 'At least one member is a new body/floor final part.',
              'positive_volume_tolerance_mm3': VOLUME_TOL,
              'candidate_pairs': len(pairs), 'bounding_box_rejections': 0,
              'boolean_pairs': 0, 'positive_intersections': [],
              'zero_volume_or_numerical_contacts': [], 'errors': []}
    for name_a, name_b in pairs:
        a, b = doc.getObject(name_a), doc.getObject(name_b)
        if a is None or b is None or not hasattr(a, 'Shape') or not hasattr(b, 'Shape'):
            result['errors'].append({'parts': [name_a, name_b],
                                     'error': 'Missing final shape'})
            continue
        if not bbox_positive_overlap(a.Shape, b.Shape):
            result['bounding_box_rejections'] += 1
            continue
        result['boolean_pairs'] += 1
        try:
            common = a.Shape.common(b.Shape)
            volume = float(common.Volume) if not common.isNull() else 0.0
            item = {'parts': [name_a, name_b], 'volume_mm3': volume,
                    'bought_hardware_involved': name_a in reference_names or
                                                name_b in reference_names}
            if volume > VOLUME_TOL:
                item['intersection_bounds_mm'] = bounds(common)
                result['positive_intersections'].append(item)
                log('POSITIVE INTERSECTION %s / %s: %.9g mm3' %
                    (name_a, name_b, volume))
            else:
                result['zero_volume_or_numerical_contacts'].append(item)
        except Exception as exc:
            result['errors'].append({'parts': [name_a, name_b], 'error': str(exc)})
    result['pass'] = not result['positive_intersections'] and not result['errors']
    return result


def deck_hardware_audit(doc):
    """Only the six screw/head interfaces changed by the recessed T05 deck."""
    names = ['FixedBoltReferenceL', 'FixedBoltReferenceR'] + [
        'SideframeBoltReference' + end + side for end in ('A', 'B') for side in ('L', 'R')]
    expected_top = parameter(doc, 'StructuralDeckTop')
    frame = doc.getObject('MainFrame')
    checks = []
    for name in names:
        bolt = doc.getObject(name)
        if bolt is None:
            checks.append({'name': name, 'pass': False, 'error': 'Missing bolt reference'})
            continue
        common = frame.Shape.common(bolt.Shape)
        overlap = float(common.Volume) if not common.isNull() else 0.0
        actual_top = float(bolt.Shape.BoundBox.ZMax)
        checks.append({'name': name, 'mainframe_overlap_mm3': overlap,
                       'actual_bolt_top_mm': actual_top,
                       'expected_structural_deck_top_mm': expected_top,
                       'height_error_mm': actual_top - expected_top,
                       'pass': overlap <= VOLUME_TOL and
                               abs(actual_top - expected_top) <= DIM_TOL})
    return {'scope': 'Only changed T05 recessed-deck countersinks and six flush bolt heads.',
            'checks': checks, 'pass': all(item['pass'] for item in checks)}


def inside_face_probe(obj, x, z, reach):
    """Intersect a line with the actual solid; choose its inward-facing end."""
    line = Part.makeLine(App.Vector(x, -reach, z), App.Vector(x, reach, z))
    hit = obj.Shape.common(line)
    ys = [float(vertex.Point.y) for vertex in hit.Vertexes]
    if not ys:
        ys = [float(vertex.Point.y) for vertex in obj.Shape.section(line).Vertexes]
    side = 1 if obj.Shape.BoundBox.Center.y > 0 else -1
    candidates = [y for y in ys if y * side > 0]
    if not candidates:
        raise RuntimeError('No transverse solid intersection at body mid-height')
    return min(candidates, key=abs)


def dimension_audit(doc, manifest):
    checks = []

    def exact(name, observed, expected, note=''):
        checks.append({'name': name, 'observed_mm': observed,
                       'expected_mm': expected, 'error_mm': observed - expected,
                       'pass': abs(observed - expected) <= DIM_TOL, 'note': note})

    expected = {
        'TestDeckWidth': 2570.0 / 76.2,
        'BodyOverallWidth': 2570.0 / 76.2,
        'BodyTop': 2203.0 / 76.2,
        'FloorTop': 1298.0 / 76.2,
        'BodyInsideWidth': 2435.0 / 76.2,
        'BodyStanchionInsideWidth': 2339.0 / 76.2,
        'BodyInsideLength': 10438.0 / 76.2,
        'BodyDoorApertureOuter': 3595.0 / 76.2,
        'BodyDoorApertureMiddle': 2718.0 / 76.2,
    }
    for alias, value in expected.items():
        try:
            exact('Parameter ' + alias, parameter(doc, alias), value)
        except Exception as exc:
            checks.append({'name': 'Parameter ' + alias, 'pass': False,
                           'error': str(exc)})
    body_objects = [doc.getObject(name) for name in manifest['body_parts']]
    extent = {
        axis + end: (min if end == 'Min' else max)(
            getattr(obj.Shape.BoundBox, axis + end) for obj in body_objects)
        for axis in 'XYZ' for end in ('Min', 'Max')}
    half_width = expected['TestDeckWidth'] / 2
    checks.append({'name': 'Actual overall body width envelope',
                   'observed_y_bounds_mm': [extent['YMin'], extent['YMax']],
                   'permitted_y_bounds_mm': [-half_width, half_width],
                   'pass': extent['YMin'] >= -half_width - DIM_TOL and
                           extent['YMax'] <= half_width + DIM_TOL,
                   'note': '2570 mm is the full prototype width, not a half-width.'})
    exact('Actual highest body point', extent['ZMax'], expected['BodyTop'])
    floor = doc.getObject(manifest['floor_part'])
    exact('Actual floor upper face', floor.Shape.BoundBox.ZMax, expected['FloorTop'])
    exact('Actual floor underside', floor.Shape.BoundBox.ZMin,
          parameter(doc, 'FloorTop') - parameter(doc, 'FloorInsertThickness'))
    exact('Actual floor X length', floor.Shape.BoundBox.XLength,
          parameter(doc, 'BodyInsideLength') - 2 * parameter(doc, 'FloorEdgeClearance'))
    exact('Actual floor full width', floor.Shape.BoundBox.YLength,
          parameter(doc, 'BodyInsideWidth') - 2 * parameter(doc, 'FloorEdgeClearance'))
    sample_z = (parameter(doc, 'FloorTop') + parameter(doc, 'BodyTop')) / 2
    for key, inside_alias in (('door_parts', 'BodyInsideWidth'),
                              ('stanchion_parts', 'BodyStanchionInsideWidth')):
        for name in manifest[key]:
            obj = doc.getObject(name)
            x = obj.Shape.BoundBox.Center.x
            try:
                y = inside_face_probe(obj, x, sample_z, expected['TestDeckWidth'])
                exact('Actual inside face ' + name, 2 * abs(y),
                      expected[inside_alias],
                      'Twice the inward solid-intersection distance from centreline; '
                      'sample X=%.8f, Z=%.8f mm.' % (x, sample_z))
            except Exception as exc:
                checks.append({'name': 'Actual inside face ' + name,
                               'pass': False, 'error': str(exc)})
    bay_note = {'interpretation': 'Drawing aperture aliases are checked separately '
                'from the closed-door geometry. The physical narrow posts sit '
                'within broader bays; closed seams are not exact clear loading apertures.',
                'physical_post_width_mm': parameter(doc, 'BodyStanchionWidth'),
                'stanchion_bay_width_mm': parameter(doc, 'BodyStanchionBayWidth'),
                'stanchion_centre_x_mm': parameter(doc, 'BodyStanchionCentreX'),
                'derived_middle_gap_between_post_edges_mm':
                    2 * parameter(doc, 'BodyStanchionCentreX') -
                    parameter(doc, 'BodyStanchionWidth')}
    return {'tolerance_mm': DIM_TOL, 'checks': checks,
            'body_bounds_mm': extent, 'aperture_interpretation': bay_note,
            'pass': all(item['pass'] for item in checks)}


def export_scene(doc, manifest, output, source_sha256):
    contract_path = output / 'presentation_common.py'
    spec = importlib.util.spec_from_file_location('t05_presentation_contract', contract_path)
    presentation = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(presentation)
    presentation.manifest = manifest
    mesh_dir = output / 'render_meshes'
    mesh_dir.mkdir(exist_ok=True)
    scene = []
    for name in manifest['printed_parts'] + manifest['reference_parts']:
        obj = doc.getObject(name)
        path = mesh_dir / (name + '.stl')
        # Installed Part API: copy(copyGeom=True, copyMesh=False) omits cached
        # triangulation. This remeshes exact geometry without changing the CAD.
        mesh_shape = obj.Shape.copy(True, False)
        mesh = MeshPart.meshFromShape(Shape=mesh_shape, LinearDeflection=0.012,
                                      AngularDeflection=0.20, Relative=False)
        mesh.write(str(path))
        is_reference = name in manifest['reference_parts']
        material = presentation.material_key(name, is_reference)
        offset = list(presentation.exploded_offset(name))
        scene.append({'name': name, 'label': obj.Label, 'path': str(path),
                      'reference': is_reference, 'coupon': False,
                      'material': material, 'material_key': material,
                      'colour_rgb': list(presentation.PALETTE[material]), 'exploded_offset_mm': offset,
                      'volume_mm3': float(obj.Shape.Volume), 'triangles': mesh.CountFacets,
                      'bounds_mm': bounds(obj.Shape)})
    (output / 'render_scene.json').write_text(json.dumps(scene, indent=2))
    metadata = {'source_sha256': source_sha256,
                'source': str(output / (manifest['document'] + '.FCStd')),
                'coordinate_system': 'Native assembled coordinates in millimetres; '
                                     'X along wagon, Y across, Z above rail.',
                'geometry': 'Exact reopened final native shapes; no added visual geometry.',
                'mesh_linear_deflection_mm': 0.012,
                'mesh_angular_deflection_radians': 0.20,
                'mesh_cache': 'Native Shape.copy(copyGeom=True, copyMesh=False) before tessellation.',
                'printed_count': len(manifest['printed_parts']),
                'reference_count': len(manifest['reference_parts']),
                'palette': presentation.PALETTE,
                'presentation_contract': str(contract_path),
                'presentation_contract_sha256': digest(contract_path),
                'exploded_offsets': 'Use each render_scene item exploded_offset_mm verbatim.'}
    (output / 'render_scene_metadata.json').write_text(json.dumps(metadata, indent=2))
    return {'files': len(scene), 'printed': metadata['printed_count'],
            'reference': metadata['reference_count'],
            'scene': str(output / 'render_scene.json'), 'pass': True}


def native_edit_trials(source, root, manifest, update):
    work = root / 'verification_work'
    work.mkdir(exist_ok=True)
    copy_path = work / 'OCA_T05_Native_Edit_Test.FCStd'
    shutil.copy2(source, copy_path)
    doc = App.openDocument(str(copy_path))
    doc.recompute()
    trials = []
    printed_names = manifest['printed_parts']
    try:
        for alias, increment in (('FloorPlankPitch', 0.3), ('DoorWallThickness', 0.05)):
            cell = 'B' + str(manifest['parameter_rows'][alias])
            old_input = doc.Parameters.getContents(cell)
            original_value = parameter(doc, alias)
            before = {name: float(doc.getObject(name).Shape.Volume) for name in printed_names}
            old_count = int(doc.getObject('FloorPlankGrooves').Occurrences)
            trial = {'input': alias, 'original_input': old_input,
                     'trial_input': '%.10g mm' % (original_value + increment),
                     'document_copy': str(copy_path), 'restored': False,
                     'phase': 'editing'}
            trials.append(trial)
            update(trials)
            log('Native trial ' + alias + ': ' + trial['trial_input'])
            started = time.monotonic()
            doc.Parameters.set(cell, trial['trial_input'])
            doc.recompute()
            trial['recompute_seconds'] = time.monotonic() - started
            trial['feature_errors'] = native_errors(doc)
            trial['parts'] = [solid_record(doc, name) for name in printed_names]
            changed = [name for name in printed_names
                       if abs(float(doc.getObject(name).Shape.Volume) - before[name]) > 1e-5]
            trial['volume_changed_parts'] = changed
            trial['dimensions'] = dimension_audit(doc, manifest)
            if alias == 'FloorPlankPitch':
                new_count = int(doc.getObject('FloorPlankGrooves').Occurrences)
                trial['pattern_occurrences_before'] = old_count
                trial['pattern_occurrences_after'] = new_count
                trial['pattern_occurrences_expected'] = int(round(parameter(doc, 'FloorGrooveCount')))
                trial['change_observed'] = (
                    manifest['floor_part'] in changed and new_count != old_count and
                    new_count == trial['pattern_occurrences_expected'])
            else:
                trial['change_observed'] = all(name in changed for name in manifest['door_parts'])
            trial['phase'] = 'restoring'
            update(trials)
            log('Restoring native trial ' + alias)
            doc.Parameters.set(cell, old_input)
            started = time.monotonic()
            doc.recompute()
            trial['restore_seconds'] = time.monotonic() - started
            trial['restored_parts_valid'] = all(solid_record(doc, name)['pass']
                                               for name in printed_names)
            trial['restored_feature_errors'] = native_errors(doc)
            trial['maximum_restored_volume_difference_mm3'] = max(
                abs(float(doc.getObject(name).Shape.Volume) - before[name]) for name in printed_names)
            trial['restored'] = abs(parameter(doc, alias) - original_value) <= DIM_TOL
            trial['pass'] = (not trial['feature_errors'] and
                             all(item['pass'] for item in trial['parts']) and
                             trial['dimensions']['pass'] and trial['change_observed'] and
                             trial['restored'] and trial['restored_parts_valid'] and
                             not trial['restored_feature_errors'] and
                             trial['maximum_restored_volume_difference_mm3'] <= 1e-5)
            trial['phase'] = 'complete'
            update(trials)
            log('Native trial complete ' + alias + ': PASS=' + str(trial['pass']))
        # Only the scratch copy is saved, after both original values are restored.
        doc.save()
    finally:
        App.closeDocument(doc.Name)
    return trials


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--root', type=Path, default=Path(__file__).resolve().parent)
    parser.add_argument('--skip-native-edits', action='store_true',
                        help='Quick structural check and render export; marks edit gate incomplete.')
    parser.add_argument('--no-meshes', action='store_true')
    args = parser.parse_args()
    root = args.root.resolve()
    manifest_path = root / 'build_manifest.json'
    if not manifest_path.exists():
        parser.error('Build manifest does not exist; wait for the final build to finish.')
    manifest = json.loads(manifest_path.read_text())
    source = root / (manifest['document'] + '.FCStd')
    if not source.exists():
        parser.error('Final FCStd does not exist: ' + str(source))
    report = {'scope': 'T05 body, floor and their interfaces with final T04 gear; '
                       'no repeated bearing or rocking mechanism test.',
              'source': str(source), 'source_sha256_before': digest(source),
              'native_edit_trials': [], 'complete': False, 'phase': 'opening'}
    output = root / 'verification_t05.json'

    def write():
        temporary = output.with_suffix('.tmp')
        temporary.write_text(json.dumps(report, indent=2))
        temporary.replace(output)

    def update_trials(trials):
        report['native_edit_trials'] = trials
        write()

    doc = None
    try:
        write()
        log('Reopening final native T05 document')
        doc = App.openDocument(str(source))
        doc.recompute()
        counts = {key: len(manifest[key]) for key in
                  ('printed_parts', 'body_parts', 'door_parts', 'stanchion_parts',
                   'end_parts', 'reference_parts')}
        expected_counts = {'printed_parts': 22, 'body_parts': 13,
                           'door_parts': 6, 'stanchion_parts': 4, 'end_parts': 2,
                           'reference_parts': 21}
        body_expected = set(manifest['door_parts'] + manifest['stanchion_parts'] +
                            manifest['end_parts'] + [manifest['floor_part']])
        remaining = set(manifest['printed_parts']) - body_expected
        report['part_counts'] = {'actual': counts, 'expected': expected_counts,
                                 'retained_gear': sorted(remaining),
                                 'pass': all(counts[key] == count for key, count in expected_counts.items())
                                 and remaining == GEAR_NAMES
                                 and set(manifest['body_parts']) == body_expected}
        report['printed_solids'] = [solid_record(doc, name) for name in manifest['printed_parts']]
        report['native_feature_errors'] = native_errors(doc)
        report['phase'] = 'dimensions'
        write()
        report['dimensions'] = dimension_audit(doc, manifest)
        report['phase'] = 'intersections'
        write()
        log('Checking all new-body/final-part intersection pairs')
        report['intersections'] = intersection_audit(
            doc, manifest['body_parts'], manifest['printed_parts'], manifest['reference_parts'])
        report['deck_hardware_interfaces'] = deck_hardware_audit(doc)
        report['baseline_pass'] = (report['part_counts']['pass'] and
                                   all(item['pass'] for item in report['printed_solids']) and
                                   not report['native_feature_errors'] and
                                   report['dimensions']['pass'] and report['intersections']['pass'] and
                                   report['deck_hardware_interfaces']['pass'])
        report['phase'] = 'mesh_export'
        write()
        if not args.no_meshes:
            log('Exporting exact reopened native assembly meshes')
            report['mesh_export'] = export_scene(doc, manifest, root, report['source_sha256_before'])
            write()
            log('Exact render_scene.json ready')
        App.closeDocument(doc.Name)
        doc = None
        report['phase'] = 'native_edit_trials'
        write()
        if not args.skip_native_edits and report['baseline_pass']:
            report['native_edit_trials'] = native_edit_trials(source, root, manifest, update_trials)
        elif not report['baseline_pass']:
            report['native_edit_skip_reason'] = (
                'Resolve the recorded baseline geometry/dimension/intersection findings '
                'before native edit trials; avoids repeating expensive regeneration on a known failure.')
        report['source_sha256_after'] = digest(source)
        report['source_unchanged'] = report['source_sha256_before'] == report['source_sha256_after']
        report['PASS'] = (report['part_counts']['pass'] and
                          all(item['pass'] for item in report['printed_solids']) and
                          not report['native_feature_errors'] and report['dimensions']['pass'] and
                          report['intersections']['pass'] and report['deck_hardware_interfaces']['pass'] and
                          report['source_unchanged'] and
                          len(report['native_edit_trials']) == 2 and
                          all(item['pass'] for item in report['native_edit_trials']))
        report['complete'] = True
        report['phase'] = 'complete'
        write()
        lines = [
            'OCA T05 native verification',
            'PASS: ' + str(report['PASS']),
            'Printed final parts: ' + str(counts['printed_parts']),
            'Valid single solids: ' + str(sum(item['pass'] for item in report['printed_solids'])),
            'Native feature errors: ' + str(len(report['native_feature_errors'])),
            'Drawing dimension checks passed: %d / %d' % (
                sum(item['pass'] for item in report['dimensions']['checks']),
                len(report['dimensions']['checks'])),
            'New-body intersection pairs checked: ' + str(report['intersections']['candidate_pairs']),
            'Positive-volume intersections: ' + str(len(report['intersections']['positive_intersections'])),
            'Changed deck/bolt interfaces passed: %d / 6' % sum(
                item['pass'] for item in report['deck_hardware_interfaces']['checks']),
            'Native edit trials passed: %d / 2' % sum(item['pass'] for item in report['native_edit_trials']),
            'Canonical FCStd unchanged: ' + str(report['source_unchanged']),
            'Physical fit, printing and running were not tested.',
            'See verification_t05.json for measurements, tolerances and all findings.',
        ]
        (root / 'verification_t05.txt').write_text('\n'.join(lines) + '\n')
        log('OCA_T05_VERIFICATION_COMPLETE PASS=' + str(report['PASS']))
        return 0 if report['PASS'] else 1
    except Exception as exc:
        report['exception'] = str(exc)
        report['traceback'] = traceback.format_exc()
        report['PASS'] = False
        report['source_sha256_after'] = digest(source)
        report['source_unchanged'] = report['source_sha256_before'] == report['source_sha256_after']
        write()
        log(report['traceback'])
        return 2
    finally:
        if doc is not None:
            App.closeDocument(doc.Name)


if __name__ == '__main__':
    sys.exit(main())
