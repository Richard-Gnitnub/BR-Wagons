#!/usr/bin/env python3
"""Measure motion and fit against final saved FreeCAD shapes without editing them."""
import argparse
import hashlib
import itertools
import json
import math
from functools import cache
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
    bogie_states = {}
    for angle in config['bogie_angles']:
        shapes = rotated(bogies, bogie_pivot, angle)
        bogie_states[angle] = shapes
        # Include the static coupling at every sampled bogie position.
        result = measure([(shapes, fixed), (shapes, couplers)], exclusions, seats)
        bogie_results.append({'angle_deg': angle} | result)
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
            'coupling_arm_sweep': arms_results, 'combined_bogie_arm_sweep': combined_results}


def targeted_checks(doc, config):
    fit_results = []
    tool_results = []
    for check in config.get('gap_checks', []):
        a, b = resolve(doc, check['pair']).values()
        distance = a.distToShape(b)[0]
        volume = a.common(b).Volume if bounds_distance(a.BoundBox, b.BoundBox) <= BOUNDING_TOLERANCE else 0.0
        result = ('PASS' if distance >= check['minimum_mm'] - BOUNDING_TOLERANCE
                  and volume <= VOLUME_LIMIT else 'FAIL')
        fit_results.append(check | {'status': result, 'clearance_mm': distance, 'common_volume_mm3': volume})
    for check in config.get('service_tools', []):
        a, b = datum(doc, check['start']), datum(doc, check['end'])
        line = b - a
        envelope = Part.makeCylinder(check['diameter_mm'] / 2, line.Length, a, line)
        result = measure([({check['name']: envelope}, resolve(doc, check['surrounding_objects']))], set())
        tool_results.append(check | result)
    return fit_results, tool_results


def planned_config(doc, manifest, arm_limit, coarse):
    rows = manifest['arrangements']['assembled']
    all_items = {row['id']: row['object'] for row in rows}
    mounted = [row['object'] for row in rows]
    fixed = [row['object'] for row in rows if row['end'] is None]
    bogie_span = numeric(doc, 'Parameters.BogieCentres')
    bogie_wheelbase = numeric(doc, 'Parameters.BogieWheelbase')
    bogie_height = numeric(doc, 'Parameters.BogiePivotZ')
    coupler_station = numeric(doc, 'Parameters.CouplerPivot')
    coupler_height = numeric(doc, 'Parameters.CouplerTop')
    for alias in ('BogieYawA', 'BogieYawB', 'CouplerYawA', 'CouplerYawB'):
        if abs(numeric(doc, f'Parameters.{alias}')) > 1e-10:
            raise ValueError(f'The assembled baseline must have zero {alias}')
    radii = [505, 600, 900, 1200]
    yaws = [math.degrees(math.asin((bogie_span / 2) / math.sqrt(r**2 - (bogie_wheelbase / 2)**2)))
            for r in radii]
    if coarse:
        bogie_angles = sorted({-8, -yaws[0], 0, yaws[0], 8})
        arm_angles = sorted({-arm_limit, arm_limit, *(angle for angle in range(-25, 26, 5) if abs(angle) < arm_limit)})
    else:
        bogie_angles = sorted({*[i / 2 for i in range(-16, 17)], *yaws, *(-angle for angle in yaws)})
        arm_angles = sorted({*[i * 2.5 for i in range(-int(arm_limit / 2.5), int(arm_limit / 2.5) + 1)], -arm_limit, arm_limit})
    common_bogie = [-8, -yaws[0], yaws[0], 8]
    common_arm = sorted({-arm_limit, arm_limit, *(angle for angle in (-20, -12.5, 12.5, 20) if abs(angle) < arm_limit)})
    ends = {}
    gaps = []
    tools = []
    for sign, end in ((-1, 'A'), (1, 'B')):
        tag = end.lower()
        local = {row['id']: row['object'] for row in rows if row['end'] == end}
        bogies = [row['object'] for row in rows if row['end'] == end and row['bogie']]
        arm = local[f'swing_arm_{tag}']
        x_bogie = sign * bogie_span / 2
        x_coupler = sign * coupler_station
        ends[end] = {
            'bogie_objects': bogies, 'coupler_objects': [arm],
            'bogie_pivot': [x_bogie, 0, bogie_height], 'coupler_pivot': [x_coupler, 0, coupler_height],
            'bogie_angles': bogie_angles, 'coupler_angles': arm_angles,
            'combined_bogie_angles': common_bogie, 'combined_coupler_angles': common_arm,
            'designed_seating_pairs': [
                {'pair': [local['fbt6_bolster'], all_items['ladder_core']],
                 'reason': 'Central bogie support shoulder sits against ladder seating plane. Positive common volume remains a failure.'},
            ],
        }
        for longitudinal in ('inner', 'outer'):
            for side in ('l', 'r'):
                gaps.append({'pair': [local[f'fbt6_{longitudinal}_dapol_wheelset'],
                                      local[f'fbt6_{side}_{longitudinal}_disc_and_caliper']],
                             'minimum_mm': 0.55, 'item': 'Axle-to-disc-hole minimum. Nominal axial wheel-face gap 0.65 mm.'})
        for target, x in ((f'pivot_screw_{tag}', x_bogie), (f'coupler_screw_{tag}', x_coupler)):
            if target in all_items:
                screw = all_items[target]
                z = doc.getObject(screw).Shape.BoundBox.ZMin
                tools.append({'name': target + '_access', 'start': [x, 0, -2.0], 'end': [x, 0, z],
                              'diameter_mm': 3.0, 'surrounding_objects': [item for item in mounted if item != screw]})
    for row in rows:
        if row['id'] == 'etched_deck_mesh':
            gaps.append({'pair': [row['object'], all_items['ladder_core']], 'minimum_mm': 0.50,
                         'item': 'Clearance beneath bought mesh tile to the ladder core; ledges provide separate intended contact.'})
    return {'fixed_objects': fixed, 'ends': ends, 'gap_checks': gaps, 'service_tools': tools}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--config', required=True, type=Path)
    parser.add_argument('--master', required=True, type=Path)
    parser.add_argument('--manifest', type=Path, help='Derive configuration from current saved assembly')
    parser.add_argument('--arm-limit', type=float, default=30.0)
    parser.add_argument('--coarse', action='store_true', help='Fewer angles for preliminary diagnosis')
    parser.add_argument('--report', required=True, type=Path)
    args = parser.parse_args()
    master_hash = digest(args.master)
    doc = App.openDocument(str(args.master))
    doc.recompute()
    if args.manifest is not None:
        manifest = json.loads(args.manifest.read_text())
        config = planned_config(doc, manifest, args.arm_limit, args.coarse)
        args.config.write_text(json.dumps(config, indent=2) + '\n')
    else:
        config = json.loads(args.config.read_text())
    fixed = resolve(doc, config['fixed_objects'])
    sweeps = [yaw_sweep(doc, end, record, fixed) for end, record in config['ends'].items()]
    gaps, tools = targeted_checks(doc, config)
    checks = [record for sweep in sweeps for key in ('bogie_sweep', 'coupling_arm_sweep', 'combined_bogie_arm_sweep')
              for record in sweep[key]] + gaps + tools
    assert checks
    validated_shape.cache_clear()
    App.closeDocument(doc.Name)
    assert master_hash == digest(args.master)
    report = {
        'schema': 'BR-BAA-R01-native-running-1', 'execution': 'PASS',
        'status': 'PASS' if all(row['status'] == 'PASS' for row in checks) else 'FAIL',
        'native_master': args.master.name, 'native_master_sha256': master_hash,
        'configuration_sha256': digest(args.config), 'source_sha256': digest(Path(__file__)),
        'manifest_sha256': digest(args.manifest) if args.manifest is not None else None, 'freecad_version': App.Version(),
        'native_common_volume_limit_mm3': VOLUME_LIMIT, 'physical_running': 'NOT RUN',
        'method': 'Reopened saved solids; copy and rotate about declared native datums; test exact solid common volume after bounding-box screening. Closest separation omits named seating contacts but continues to test them for positive-volume overlap. Angular samples are finite.',
        'sweeps': sweeps, 'clearance_checks': gaps, 'service_tool_checks': tools,
    }
    args.report.write_text(json.dumps(report, indent=2) + '\n')
    print(report['status'], len(checks), 'checks; report', args.report)


if __name__ == '__main__':
    main()
