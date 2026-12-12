#!/usr/bin/env python3
"""Measure final saved BFA solid motion without editing the FreeCAD file.

Adapted from the independent BR BDA R01 saved-solid verification.
"""
import argparse
import hashlib
import itertools
import json
import math
from functools import cache
from collections import defaultdict
from pathlib import Path

import FreeCAD as App
import Part


V = App.Vector
VOLUME_LIMIT = 1e-6
BOUNDING_TOLERANCE = 1e-8


def digest(path):
    with path.open('rb') as stream:
        return hashlib.file_digest(stream, 'sha256').hexdigest()


def bounds_distance(a, b):
    distances = []
    for axis in ('X', 'Y', 'Z'):
        amin, amax = getattr(a, axis + 'Min'), getattr(a, axis + 'Max')
        bmin, bmax = getattr(b, axis + 'Min'), getattr(b, axis + 'Max')
        distances.append(max(amin - bmax, bmin - amax, 0.0))
    return math.hypot(*distances)


def numeric(doc, value):
    if isinstance(value, (float, int)):
        return value
    name, prop = value.split('.', 1)
    obj = doc.getObject(name)
    result = getattr(obj, prop)
    return result.Value if hasattr(result, 'Value') else float(result)


def datum(doc, values):
    return V(*(numeric(doc, value) for value in values))


@cache
def validated_shape(doc, name):
    obj = doc.getObject(name)
    if obj is None:
        raise ValueError(f'Named FreeCAD object {name} is missing')
    shape = obj.Shape
    if shape.isNull() or not shape.Solids or not shape.isValid():
        raise ValueError(f'Named FreeCAD object {name} has no valid solid shape')
    return shape.copy()


def resolve(doc, names):
    return {name: validated_shape(doc, name) for name in names}


def rotated(shapes, centre, angle):
    result = {}
    for name, shape in shapes.items():
        copy = shape.copy()
        copy.rotate(centre, V(0, 0, 1), angle)
        result[name] = copy
    return result


def measure(inputs, exclusions, seating_contacts=()):
    candidates = []
    for left, right in inputs:
        bounds_a = {name: shape.BoundBox for name, shape in left.items()}
        bounds_b = {name: shape.BoundBox for name, shape in right.items()}
        for (name_a, a), (name_b, b) in itertools.product(left.items(), right.items()):
            pair = frozenset((name_a, name_b))
            if pair in exclusions:
                continue
            candidates.append((bounds_distance(bounds_a[name_a], bounds_b[name_b]), name_a, a, name_b, b, pair))
    candidates.sort(key=lambda row: row[0])
    clashes = []
    nearest = None
    exact_boolean_count = 0
    for lower, name_a, a, name_b, b, pair in candidates:
        if lower <= BOUNDING_TOLERANCE:
            volume = a.common(b).Volume
            exact_boolean_count += 1
            if volume > VOLUME_LIMIT:
                clashes.append({'pair': [name_a, name_b], 'common_volume_mm3': volume})
        if pair not in seating_contacts and (nearest is None or lower <= nearest['separation_mm'] + BOUNDING_TOLERANCE):
            distance = a.distToShape(b)[0]
            if nearest is None or distance < nearest['separation_mm']:
                nearest = {'pair': [name_a, name_b], 'separation_mm': distance}
        if nearest is not None and lower > nearest['separation_mm'] + BOUNDING_TOLERANCE:
            break
    return {'status': 'FAIL' if clashes else 'PASS', 'nearest': nearest, 'clashes': clashes,
            'solid_pairs': len(candidates), 'exact_boolean_count': exact_boolean_count}


def yaw_sweep(doc, end, config, fixed):
    bogies = resolve(doc, config['bogie_objects'])
    couplers = resolve(doc, config['coupler_objects'])
    bogie_pivot = datum(doc, config['bogie_pivot'])
    coupler_pivot = datum(doc, config['coupler_pivot'])
    exclusion_reasons = config.get('intended_contact_pairs', [])
    exclusions = {frozenset(row['pair']) for row in exclusion_reasons}
    seats = {frozenset(row['pair']) for row in config.get('designed_seating_pairs', [])}
    bogie_results = []
    arms_results = []
    combined_results = []
    wheel_truss_results = []
    bogie_states = {}
    for angle in config['bogie_angles']:
        shapes = rotated(bogies, bogie_pivot, angle)
        if angle in config['combined_bogie_angles']:
            bogie_states[angle] = shapes
        # Include the static coupling at every sampled bogie position.
        result = measure([(shapes, fixed), (shapes, couplers)], exclusions, seats)
        bogie_results.append({'angle_deg': angle} | result)
        wheel_truss_results.append({
            'angle_deg': angle,
            **measure([({name: shape for name, shape in shapes.items() if 'wheelset' in name},
                        {name: shape for name, shape in fixed.items() if 'truss' in name})], set()),
        })
    for angle in config['coupler_angles']:
        shapes = rotated(couplers, coupler_pivot, angle)
        result = measure([(shapes, fixed), (shapes, bogies)], exclusions, seats)
        arms_results.append({'angle_deg': angle} | result)
        if angle in config['combined_coupler_angles']:
            for bogie_angle in config['combined_bogie_angles']:
                result = measure([(bogie_states[bogie_angle], shapes)], exclusions, seats)
                combined_results.append({'coupler_deg': angle, 'bogie_deg': bogie_angle} | result)
    return {'end': end, 'bogie_pivot_mm': list(bogie_pivot), 'coupler_pivot_mm': list(coupler_pivot),
            'excluded_intended_contact_pairs': exclusion_reasons, 'designed_seating_pairs': config.get('designed_seating_pairs', []), 'bogie_sweep': bogie_results,
            'coupling_arm_sweep': arms_results, 'combined_bogie_arm_sweep': combined_results,
            'wheel_truss_sweep': wheel_truss_results}


def service_approaches(doc, config, fixed):
    """Gauge downward tool approaches to nominal hardware positions."""
    checks = []
    yas = max(config['required_circular_bogie_yaws_deg'].values())
    for end, trial in config['ends'].items():
        pivot = datum(doc, trial['bogie_pivot'])
        shoulder = doc.getObject('Shoulder' + end).Shape.optimalBoundingBox()
        sites = (
            ('M1.6 bogie retaining screw', 0., shoulder.ZMin - .30 - .80, 3.00),
            ('M1.6 carrier screw, left', 9.30, 7.86 - .30 - .80, 2.50),
            ('M1.6 carrier screw, right', -9.30, 7.86 - .30 - .80, 2.50),
        )
        moving = resolve(doc, trial['bogie_objects'])
        coupler = resolve(doc, trial['coupler_objects'])
        for angle in (-yas, 0.0, yas):
            obstacle = fixed | coupler | rotated(moving, pivot, angle)
            heading = math.radians(angle)
            for label, offset, elevation, diameter in sites:
                x = pivot.x - offset * math.sin(heading)
                y = pivot.y + offset * math.cos(heading)
                approach = Part.makeCylinder(diameter / 2, elevation + 1.0, V(x, y, -1.0))
                checks.append({
                    'end': end, 'bogie_yaw_deg': angle, 'tool_target': label,
                    'nominal_head_underside_mm': [x, y, elevation], 'shaft_diameter_mm': diameter,
                    **measure([({'Approach cylinder': approach}, obstacle)], set()),
                })
    return checks


def loaded_envelope(doc, manifest, config):
    """Use the yaw-invariant vertical bounds to clear the removable load."""
    load_rows = [row for row in manifest['arrangements']['loaded'] if row['group'] == 'load']
    if not load_rows:
        raise ValueError('The loaded arrangement has no removable load occurrences')
    bounds = [validated_shape(doc, row['name']).optimalBoundingBox() for row in load_rows]
    names = [name for end in config['ends'].values()
             for name in end['bogie_objects'] + end['coupler_objects']]
    moving_zmax = max(validated_shape(doc, name).optimalBoundingBox().ZMax for name in names)
    load_zmin = min(box.ZMin for box in bounds)
    load_half_width = max(max(abs(box.YMin), abs(box.YMax)) for box in bounds)
    load_half_length = max(max(abs(box.XMin), abs(box.XMax)) for box in bounds)
    body = config['model_readback_for_planar_solver']
    plan_within = load_half_width <= body['width'] / 2 and load_half_length <= body['headstocks'] / 2
    status = 'PASS' if load_zmin > moving_zmax and plan_within else 'REVIEW'
    return {
        'status': status,
        'load_occurrences': len(bounds),
        'minimum_load_to_moving_vertical_bound_mm': load_zmin - moving_zmax,
        'load_height_above_rail_mm': max(box.ZMax for box in bounds),
        'load_within_headstock_length_and_body_width_rectangle': plan_within,
    }


def angles_for(maximum, step, extra=()):
    count = math.floor(maximum / step)
    return sorted({-maximum, maximum}
                  | {n * step for n in range(-count, count + 1)}
                  | {sign * n for sign in (-1, 1) for n in extra if n <= maximum})


def planned_config(doc, manifest, arm_limit, bogie_limit, coarse):
    rows = manifest['arrangements']['assembled']
    objects = defaultdict(list)
    rows_by_group = defaultdict(list)
    for row in rows:
        name, group = row['name'], row['group']
        if doc.getObject(name) is None:
            raise ValueError(f'Assembled occurrence {name} missing')
        if getattr(doc.getObject(name), 'Shape', None) is None:
            # Cosmetic text/marking features have no solid envelope.
            if group != 'fixed':
                raise ValueError(f'Moving occurrence {name} has no Shape')
            continue
        shape = doc.getObject(name).Shape
        if shape.isNull() or not shape.Solids:
            if group != 'fixed':
                raise ValueError(f'Moving occurrence {name} has no solid shape')
            continue
        objects[group].append(name)
        rows_by_group[group].append(row)

    for key in ('fixed', 'bogie_A', 'bogie_B', 'coupler_A', 'coupler_B'):
        if not objects[key]:
            raise ValueError(f'Missing required assembled group {key}')
    unexpected = objects.keys() - {'fixed', 'bogie_A', 'bogie_B', 'coupler_A', 'coupler_B'}
    if unexpected:
        raise ValueError(f'Unclassified assembly groups: {sorted(unexpected)}')

    def parameter(name):
        return numeric(doc, 'Parameters.' + name)

    for alias in ('BogieYawA', 'BogieYawB', 'CouplerYawA', 'CouplerYawB'):
        if abs(parameter(alias)) > 1e-10:
            raise ValueError(f'The assembled baseline must have zero {alias}')

    bogie_span = parameter('BogieCentres')
    wheelbase = parameter('BogieWheelbase')
    seating_z = parameter('BogieSupportHeight')
    headstock = parameter('HeadstockLength')
    mount_x = headstock / 2 + parameter('CouplerPivotOffset')
    pocket_top = parameter('CouplerSocketTop')
    track_radii = [505.0, 572.0, 600.0, 900.0, 1200.0]
    computed = [
        math.degrees(math.asin((bogie_span / 2) / math.sqrt(r**2 - (wheelbase / 2)**2)))
        for r in track_radii
    ]
    bogie_angles = angles_for(bogie_limit, 4.0 if coarse else 0.5, computed)
    arm_angles = angles_for(arm_limit, 5.0 if coarse else 2.5)
    combined_bogie = sorted({-bogie_limit, -computed[0], 0.0, computed[0], bogie_limit})
    combined_arm = angles_for(arm_limit, 10.0 if coarse else 5.0)
    for angle in combined_arm:
        if angle not in arm_angles:
            raise ValueError(f'Combined arm angle {angle:g} missing from arm sweep')

    buffer_bounds = [
        doc.getObject(row['name']).Shape.optimalBoundingBox()
        for row in rows_by_group['fixed'] if row['id'] == 'buffer'
    ]
    if len(buffer_bounds) != 4:
        raise ValueError(f'The mounted geometry must have four buffer occurrences, found {len(buffer_bounds)}')
    observed_buffer_length = max(bound.XMax for bound in buffer_bounds) - min(bound.XMin for bound in buffer_bounds)
    nominal_buffer_length = headstock + 2 * parameter('BufferProjection')
    if not math.isclose(observed_buffer_length, nominal_buffer_length, abs_tol=1e-5):
        raise ValueError(f'Saved buffer length {observed_buffer_length:g} differs from nominal {nominal_buffer_length:g}')
    buffer_height = parameter('BufferHeight')
    buffer_pitch = parameter('BufferPitch')
    buffer_face = parameter('FaceWidth')
    for stock in buffer_bounds:
        if not all(math.isclose(actual, expected, abs_tol=1e-5) for actual, expected in (
            ((stock.ZMin + stock.ZMax) / 2, buffer_height),
            (abs(stock.Center.y), buffer_pitch / 2),
            (stock.ZLength, buffer_face),
            (stock.YLength, buffer_face),
        )):
            raise ValueError(f'Saved mounted buffer extent does not match the nominal round face: {stock}')
    fixed_width_bounds = [
        doc.getObject(row['name']).Shape.optimalBoundingBox()
        for row in rows_by_group['fixed'] if row['id'] != 'buffer'
    ]
    half_width = max(max(abs(box.YMin), abs(box.YMax)) for box in fixed_width_bounds)
    headstock_width = parameter('BodyWidth')
    design_pocket_mouth = headstock / 2 + parameter('CouplerMouthOffset')
    end_mouths = {
        'A': min(doc.getObject(name).Shape.optimalBoundingBox().XMin for name in objects['coupler_A']),
        'B': max(doc.getObject(name).Shape.optimalBoundingBox().XMax for name in objects['coupler_B']),
    }
    if any(not math.isclose(abs(x), design_pocket_mouth, abs_tol=1e-5) for x in end_mouths.values()):
        raise ValueError(f'Saved arm tip reaches {end_mouths} differ from nominal mouth {design_pocket_mouth:g}')
    model_readback = {
        'name': 'BR BFA R01',
        'length': observed_buffer_length,
        'headstocks': headstock,
        'span': bogie_span,
        'bogie_wheelbase': wheelbase,
        'width': 2 * half_width,
        'buffer_spacing': parameter('BufferPitch'),
        'buffer_half_width': parameter('FaceWidth') / 2,
        'buffer_height': parameter('BufferHeight'),
        'coupling_pivot_setback': nominal_buffer_length / 2 - mount_x,
        'coupling_yaw_limit': arm_limit,
        'bogie_yaw_limit': bogie_limit,
    }
    ends = {}
    for end, sign in [('A', -1), ('B', 1)]:
        known_supports = [
            row['name'] for row in rows_by_group['fixed']
            if 'underframe' in row['id'].lower() or 'pivot' in row['id'].lower()
        ]
        bogie_seats = [
            row['name'] for row in rows_by_group['bogie_' + end]
            if any(token in row['id'].lower() for token in ['core', 'bolster'])
        ]
        seating_pairs = [
            {'pair': [support, seat],
             'reason': 'Designed body support/bogie seating interface. Exact positive-volume check remains active.'}
            for support, seat in itertools.product(known_supports, bogie_seats)
        ]
        ends[end] = {
            'bogie_objects': objects['bogie_' + end],
            'coupler_objects': objects['coupler_' + end],
            'bogie_pivot': [sign * bogie_span / 2, 0.0, seating_z],
            'coupler_pivot': [sign * mount_x, 0.0, pocket_top],
            'bogie_angles': bogie_angles,
            'coupler_angles': arm_angles,
            'combined_bogie_angles': combined_bogie,
            'combined_coupler_angles': combined_arm,
            'designed_seating_pairs': seating_pairs,
        }
    return {
        'fixed_objects': objects['fixed'],
        'required_circular_bogie_yaws_deg': dict(zip(track_radii, computed)),
        'model_readback_for_planar_solver': model_readback,
        'nominal_headstock_width_mm': headstock_width,
        'socket_entry_abs_x_mm': design_pocket_mouth,
        'coupler_pivot_abs_x_mm': mount_x,
        'ends': ends,
    }

def verify_live_yaw(doc, config):
    """Compare representative native linked geometry to the independent rotation."""
    sheet = doc.getObject('Parameters')
    trials = []
    rotations = []
    for end, data in config['ends'].items():
        for family, pattern, use, angle in [
            ('Bogie', 'sideframe_l', 'bogie', max(config['required_circular_bogie_yaws_deg'].values())),
            ('Coupler', 'swing_arm', 'coupler', max(data['coupler_angles'])),
        ]:
            alias = f'{family}Yaw{end}'
            name = next(name for name in data[use + '_objects'] if pattern in name)
            original = doc.getObject(name).Shape.copy()
            pivot = datum(doc, data[use + '_pivot'])
            rotations.append((alias, sheet.getCellFromAlias(alias), name, original, pivot, angle))

    for direction in (-1, 1):
        for _, cell, _, _, _, angle in rotations:
            sheet.set(cell, f'={direction * angle:.12f} deg')
        doc.recompute()
        for alias, _, name, original, pivot, angle in rotations:
            expected = rotated({name: original}, pivot, direction * angle)[name]
            actual = doc.getObject(name).Shape
            expected_bound, actual_bound = expected.optimalBoundingBox(), actual.optimalBoundingBox()
            bound_error = max(abs(getattr(expected_bound, field) - getattr(actual_bound, field))
                              for field in ['XMin', 'YMin', 'ZMin', 'XMax', 'YMax', 'ZMax'])
            centre_error = (expected.Solids[0].CenterOfMass - actual.Solids[0].CenterOfMass).Length
            trials.append({
                'alias': alias, 'angle_deg': direction * angle, 'link': name,
                'bounds_delta_mm': bound_error, 'solid_centre_delta_mm': centre_error,
                'status': 'PASS' if max(bound_error, centre_error) <= 1e-6 else 'FAIL',
            })

    for _, cell, _, _, _, _ in rotations:
        sheet.set(cell, '0 deg')
    doc.recompute()
    return trials

def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--config', required=True, type=Path)
    parser.add_argument('--master', required=True, type=Path)
    parser.add_argument('--manifest', type=Path, help='Derive configuration from current saved assembly')
    parser.add_argument('--arm-limit', type=float, default=35.0)
    parser.add_argument('--bogie-limit', type=float, default=12.0)
    parser.add_argument('--coarse', action='store_true', help='Fewer angles for preliminary diagnosis')
    parser.add_argument('--report', required=True, type=Path)
    args = parser.parse_args()
    master_hash = digest(args.master)
    source_hash = digest(Path(__file__))
    doc = App.openDocument(str(args.master))
    doc.recompute()
    if args.manifest is not None:
        manifest = json.loads(args.manifest.read_text())
        config = planned_config(doc, manifest, args.arm_limit, args.bogie_limit, args.coarse)
        args.config.write_text(json.dumps(config, indent=2) + '\n')
    else:
        manifest = None
        config = json.loads(args.config.read_text())
    yaw_controls = verify_live_yaw(doc, config) if not args.coarse else []
    if yaw_controls:
        print(f'Live yaw controls: {sum(row["status"] == "PASS" for row in yaw_controls)}/{len(yaw_controls)} passed', flush=True)
    fixed = resolve(doc, config['fixed_objects'])
    sweeps = []
    for end, record in config['ends'].items():
        print(f'Sweeping saved solids at end {end}', flush=True)
        sweeps.append(yaw_sweep(doc, end, record, fixed))
    service = service_approaches(doc, config, fixed)
    load = loaded_envelope(doc, manifest, config) if manifest else None
    checks = [
        record for sweep in sweeps
        for key in ('bogie_sweep', 'coupling_arm_sweep', 'combined_bogie_arm_sweep', 'wheel_truss_sweep')
        for record in sweep[key]
    ] + yaw_controls + service + ([load] if load else [])
    assert checks
    validated_shape.cache_clear()
    App.closeDocument(doc.Name)
    assert master_hash == digest(args.master)
    report = {
        'schema': 'BR-BFA-R01-native-running-1', 'execution': 'PASS',
        'status': 'PASS' if all(row['status'] == 'PASS' for row in checks) else 'FAIL',
        'native_master': args.master.name, 'native_master_sha256': master_hash,
        'configuration_sha256': digest(args.config), 'source_sha256': source_hash,
        'manifest_sha256': digest(args.manifest) if args.manifest is not None else None, 'freecad_version': App.Version(),
        'native_common_volume_limit_mm3': VOLUME_LIMIT, 'physical_running': 'NOT RUN',
        'model_readback_for_planar_solver': config.get('model_readback_for_planar_solver'),
        'required_circular_bogie_yaws_deg': config.get('required_circular_bogie_yaws_deg'),
        'nominal_headstock_width_mm': config.get('nominal_headstock_width_mm'),
        'socket_entry_abs_x_mm': config.get('socket_entry_abs_x_mm'),
        'coupler_pivot_abs_x_mm': config.get('coupler_pivot_abs_x_mm'),
        'method': 'Reopened saved solids; copy and rotate about declared native datums; test exact solid common volume after bounding-box screening. Closest separation omits named seating contacts but continues to test them for positive-volume overlap. Angular samples are finite.',
        'sweeps': sweeps, 'live_yaw_control_checks': yaw_controls,
        'tool_approach_checks': service,
        'loaded_plan_and_swing_envelope': load,
        'tool_approach_limits': (
            'Vertical gauge cylinders from 1 mm below railhead to the nominal screw-head underside. '
            'A 0.30 mm washer and 0.80 mm screw head set the reference position. '
            'The gauge does not represent a grip, tool-tip profile, screw threading or the removal path.'
        ),
    }
    args.report.write_text(json.dumps(report, indent=2) + '\n')
    print(report['status'], len(checks), 'checks; report', args.report)
    return 0 if report['status'] == 'PASS' else 2


if __name__ == '__main__':
    raise SystemExit(main())
