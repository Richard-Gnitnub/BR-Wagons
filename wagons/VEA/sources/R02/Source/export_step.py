"""Reproduce and verify the VEA R02 geometry-only STEP exchange files.

The native model is read only. Surface p-curves are retained to avoid an
OCCT 7.8.1 round-trip failure at two small lower operating-rod crank faces.
The tray's two complete reservoir spheres are reparameterised in an export
copy before refusion, preventing a trimmed spherical cap becoming its complement.
No healing, surface approximation, NURBS conversion or native edits are used.
"""
from pathlib import Path
import argparse
import hashlib
import json
import sys

sys.path.append('/usr/lib/freecad-python3/lib')
import FreeCAD as App
import Part

SETTING_PATH = 'User parameter:BaseApp/Preferences/Mod/Part/General'
SETTING_NAME = 'WriteSurfaceCurveMode'
BOUND_KEYS = ('XMin', 'YMin', 'ZMin', 'XMax', 'YMax', 'ZMax')


def shape_for_step(source):
    """Return an exchange-only shape and any exact reparameterisation record."""
    origin = source.LinkedObject if source.TypeId == 'App::Link' else source
    if origin.Name != 'RG_Air_Brake_Tray':
        return source.Shape.copy(), None
    inputs = []
    rotated = []
    for primitive in origin.Shapes:
        shape = primitive.Shape.copy()
        if primitive.TypeId == 'Part::Sphere':
            angles = [primitive.Angle1.Value, primitive.Angle2.Value, primitive.Angle3.Value]
            assert angles == [-90.0, 90.0, 360.0], (primitive.Name, 'requires a complete sphere')
            # A complete sphere is rotationally invariant. Moving its parameter
            # poles onto the reservoir axis changes UV seams, not its boundary.
            shape.rotate(primitive.Placement.Base, App.Vector(0, 1, 0), 90)
            rotated.append({'name': primitive.Name, 'radius_mm': primitive.Radius.Value,
                            'centre_mm': list(primitive.Placement.Base), 'rotation_axis': [0, 1, 0], 'rotation_degrees': 90})
        inputs.append(shape)
    assert len(rotated) == 2, 'Expected the two complete reservoir-end spheres'
    prepared = inputs[0].multiFuse(inputs[1:]).removeSplitter()
    prepared.Placement = source.Shape.Placement.multiply(prepared.Placement)
    original = shape_metrics(source.Shape)
    replacement = shape_metrics(prepared)
    assert replacement['valid'] and replacement['solids'] == 1
    assert abs(original['volume_mm3']-replacement['volume_mm3']) < 0.001
    assert max(abs(a-b) for a, b in zip(original['bounds_mm'], replacement['bounds_mm'])) < 0.0001
    return prepared, {'source_name': source.Name,
                      'method': 'Rotate complete spherical primitives about their centres, then fuse the unchanged native inputs again; physical boundary preserved.',
                      'rotated_spheres': rotated, 'native': original, 'export_copy': replacement}


def write_step(objects, filename):
    """Export boundary-equivalent copies; restore the stored export preference."""
    filename = Path(filename)
    filename.parent.mkdir(parents=True, exist_ok=True)
    exchange = App.newDocument('VEA_STEP_Exchange')
    preparations = []
    settings = App.ParamGet(SETTING_PATH)
    was_set = any(item[1] == SETTING_NAME for item in (settings.GetContents() or []))
    previous = settings.GetInt(SETTING_NAME, 0)
    try:
        exchange_objects = []
        for source in objects:
            shape, preparation = shape_for_step(source)
            obj = exchange.addObject('Part::Feature', source.Name)
            obj.Label = source.Label
            obj.Shape = shape
            exchange_objects.append(obj)
            if preparation:
                preparations.append(preparation)
        exchange.recompute()
        settings.SetInt(SETTING_NAME, 1)
        # Part may already be imported by the builder/validator. Updating the
        # preference alone does not refresh its existing OCCT static setting.
        Part.setStaticValue('write.surfacecurve.mode', 1)
        Part.export(exchange_objects, str(filename))
    finally:
        Part.setStaticValue('write.surfacecurve.mode', previous)
        if was_set:
            settings.SetInt(SETTING_NAME, previous)
        else:
            settings.RemInt(SETTING_NAME)
        App.closeDocument(exchange.Name)
    return preparations


def shape_metrics(shape):
    box = shape.optimalBoundingBox()
    return {
        'valid': shape.isValid(),
        'solids': len(shape.Solids),
        'faces': len(shape.Faces),
        'volume_mm3': shape.Volume,
        'bounds_mm': [getattr(box, key) for key in BOUND_KEYS],
    }


def export_and_verify_steps(doc, root):
    """Write both actual STEP files and independently reimport their solids."""
    root = Path(root)
    results = []
    specifications = [
        ('VEA_Vanwide_Components_R02.step', list(doc.Physical_Components.Group), 7),
        ('VEA_Vanwide_Assembled_R02.step', list(doc.Assembled_View.Group), 10),
    ]
    for filename, sources, expected_count in specifications:
        assert len(sources) == expected_count, (filename, 'source count')
        native = [(obj.Name, shape_metrics(obj.Shape)) for obj in sources]
        assert all(m['valid'] and m['solids'] == 1 for _, m in native)
        path = root / 'STEP' / filename
        preparations = write_step(sources, path)

        # Reimport from disk; no post-import healing is allowed in this check.
        imported = Part.read(str(path))
        assert imported.isValid(), (filename, 'STEP reimport is invalid')
        solids = imported.Solids
        assert len(solids) == expected_count, (filename, len(solids))
        measured = []
        for (name, source), native_object, solid in zip(native, sources, solids):
            actual = shape_metrics(solid)
            bound_error = max(abs(a-b) for a, b in zip(source['bounds_mm'], actual['bounds_mm']))
            volume_error = abs(actual['volume_mm3']-source['volume_mm3'])
            assert actual['valid'] and actual['solids'] == 1, (filename, name)
            assert bound_error < 0.0001, (filename, name, 'bounds', bound_error)
            assert volume_error < 0.001, (filename, name, 'volume', volume_error)
            item = {
                'source_name': name,
                'native': source,
                'step_reimport': actual,
                'maximum_bounds_difference_mm': bound_error,
                'absolute_volume_difference_mm3': volume_error,
                'relative_volume_difference_ppm': volume_error/source['volume_mm3']*1e6,
            }
            if name.endswith('RG_Air_Brake_Tray'):
                first = native_object.Shape.cut(solid)
                second = solid.cut(native_object.Shape)
                common = native_object.Shape.common(solid)
                assert len(first.Solids) == 0 and len(second.Solids) == 0
                assert abs(first.Volume) < 1e-7 and abs(second.Volume) < 1e-7
                assert common.isValid() and len(common.Solids) == 1
                assert abs(common.Volume-source['volume_mm3']) < 0.001
                item['boundary_equivalence_check'] = {
                    'native_minus_step_volume_mm3': first.Volume,
                    'step_minus_native_volume_mm3': second.Volume,
                    'difference_solid_counts': [len(first.Solids), len(second.Solids)],
                    'common_valid': common.isValid(), 'common_solids': len(common.Solids),
                    'common_volume_mm3': common.Volume,
                }
            measured.append(item)
        data = path.read_bytes()
        pcurves = data.count(b' = PCURVE(')
        assert pcurves > 0, (filename, 'surface p-curves were not written')
        results.append({
            'file': filename, 'status': 'PASS', 'valid': True,
            'solids': len(solids), 'pcurve_records': pcurves,
            'bytes': len(data), 'sha256': hashlib.sha256(data).hexdigest(),
            'maximum_bounds_difference_mm': max(x['maximum_bounds_difference_mm'] for x in measured),
            'maximum_volume_difference_mm3': max(x['absolute_volume_difference_mm3'] for x in measured),
            'export_copy_preparation': preparations,
            'components': measured,
        })
        print('STEP_VERIFIED', filename, 'solids', len(solids), 'pcurves', pcurves, flush=True)

    record = {
        'status': 'PASS', 'FreeCAD_version': App.Version(), 'OCC_version': Part.OCC_VERSION,
        'method': 'Geometry-only copies of native components or placed assembly links; tray sphere parameter poles aligned in an export-only refusion; STEP surface p-curves retained; actual files reimported without healing.',
        'export_setting': {'path': SETTING_PATH, 'name': SETTING_NAME, 'type': 'Integer', 'value': 1, 'active_OCCT_setting': 'Part.setStaticValue("write.surfacecurve.mode", 1)', 'previous_stored_preference_restored': True},
        'default_export_failure': {
            'affected_component': 'BodyShell',
            'symptom': 'Two cylindrical crank faces reimport with self-intersecting wires and unorientable faces when surface p-curves are omitted; all other solids reimport valid.',
            'affected_face_bounds_mm': [[13.84, 15.848031496063, 17.35, 14.24, 16.248031496063, 17.55], [13.84, -16.248031496063, 17.35, 14.24, -15.848031496063, 17.55]],
            'resolution': 'Retain source surface-curve data using General/WriteSurfaceCurveMode=1; no geometric alteration.',
        },
        'spherical_cap_transfer_failure': {
            'affected_component': 'RG_Air_Brake_Tray',
            'native_volume_mm3': 390.2248570441341,
            'default_export_volume_mm3': 352.5918301791348,
            'pcurve_only_export_volume_mm3': 371.4083901867600,
            'symptom': 'A trimmed R1.65 spherical reservoir-end patch becomes its complementary spherical region with reversed orientation. Validity alone does not detect the boundary substitution.',
            'diagnosed_patch': {'sphere_centre_mm': [3.6, -3.0, 10.4], 'radius_mm': 1.65,
                                'native_area_mm2': 2.968775644, 'faulty_step_area_mm2': 31.243168729,
                                'native_orientation': 'Forward', 'faulty_step_orientation': 'Reversed'},
            'resolution': 'In an export copy only, rotate the two COMPLETE reservoir sphere primitives 90 degrees about their own centres around Y, then fuse the unchanged native inputs again. Full sphere boundaries are rotationally invariant. Actual STEP/native symmetric differences must contain no solids.',
        },
        'healing_applied': False, 'surface_conversion_applied': False,
        'analytical_sphere_reparameterisation_applied': True,
        'comparison_limits': {'maximum_bound_error_mm': 0.0001, 'maximum_absolute_volume_error_mm3': 0.001},
        'comparison_scope': 'Validity, solid counts, face counts, bounds and volumes; additionally both native/STEP tray boolean differences contain no solids. This is not a global maximum surface-distance measurement.',
        'files': results,
    }
    (root / 'evidence').mkdir(parents=True, exist_ok=True)
    (root / 'evidence' / 'step_export_verification.json').write_text(json.dumps(record, indent=2))
    return results


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--root', type=Path, default=Path(__file__).resolve().parent.parent)
    args = parser.parse_args()
    root = args.root.resolve()
    native = root / 'CAD' / 'VEA_Vanwide_R02.FCStd'
    before = hashlib.sha256(native.read_bytes()).hexdigest()
    doc = App.openDocument(str(native))
    try:
        export_and_verify_steps(doc, root)
    finally:
        App.closeDocument(doc.Name)
    after = hashlib.sha256(native.read_bytes()).hexdigest()
    assert before == after, 'Native master changed during STEP-only export'
    path = root / 'evidence' / 'step_export_verification.json'
    record = json.loads(path.read_text())
    record.update({'native_master_sha256': after, 'native_master_unchanged': True})
    path.write_text(json.dumps(record, indent=2))
    print('STEP_ONLY_COMPLETE', after, flush=True)


if __name__ == '__main__':
    main()
