#!/usr/bin/env python3
"""Repeatable planar OO wagon running screen, adapted from BR BDA R01.

Run: python3 source/running_geometry.py --configuration records/running_inputs.json --output records
Distances are model millimetres. Results are a digital assessment only.
"""
import argparse
import csv
import json
import math
from dataclasses import dataclass
import hashlib
from pathlib import Path


@dataclass(frozen=True)
class Point:
    x: float
    y: float

    def __add__(self, other):
        return Point(self.x + other.x, self.y + other.y)

    def __sub__(self, other):
        return Point(self.x - other.x, self.y - other.y)

    def __mul__(self, scale):
        return Point(self.x * scale, self.y * scale)

    def norm(self):
        return math.hypot(self.x, self.y)

    def unit(self):
        return self * (1 / self.norm())

    def left(self):
        return Point(-self.y, self.x)

    def dot(self, other):
        return self.x * other.x + self.y * other.y

    def angle_to(self, other):
        return math.degrees(math.atan2(self.left().dot(other), self.dot(other)))


@dataclass(frozen=True)
class Track:
    radius: float
    transition: float | None = None

    def pose(self, station):
        if self.transition is None:
            edge = 0.0
            curvature = 1
        elif abs(station) <= self.transition / 2:
            return Point(station, 0.0), Point(1.0, 0.0)
        else:
            edge = math.copysign(self.transition / 2, station)
            curvature = 1 if station < 0 else -1
        theta = (station - edge) / self.radius
        p = Point(edge + self.radius * math.sin(theta),
                  curvature * 2 * self.radius * math.sin(theta / 2) ** 2)
        tangent = Point(math.cos(theta), curvature * math.sin(theta))
        return p, tangent

    def point(self, station):
        return self.pose(station)[0]

    def local_curvature(self, station, half_extent):
        """Return a constant section's curvature, or None over a joint."""
        if self.transition is None:
            return 1 / self.radius
        edge = self.transition / 2
        if station + half_extent <= -edge:
            return 1 / self.radius
        if station - half_extent >= edge:
            return -1 / self.radius
        if abs(station) + half_extent <= edge:
            return 0.0
        return None


@dataclass(frozen=True)
class Wagon:
    name: str
    length: float
    headstocks: float
    span: float
    bogie_wheelbase: float
    width: float
    buffer_spacing: float
    buffer_half_width: float
    buffer_height: float | None
    coupling_pivot_setback: float | None = None
    coupling_yaw_limit: float | None = None
    bogie_yaw_limit: float | None = None

    def support(self, track, station):
        if self.bogie_wheelbase == 0:
            return track.pose(station)
        half_span = self.bogie_wheelbase / 2
        curvature = track.local_curvature(station, half_span + 0.1)
        if curvature is not None:
            point, tangent = track.pose(station)
            shift = curvature * half_span**2 / (1 + math.sqrt(1 - (curvature * half_span)**2))
            return point + tangent.left() * shift, tangent
        h = chord_half_station(track.point, station, half_span)
        a = track.point(station - h)
        b = track.point(station + h)
        return (a + b) * 0.5, (b - a).unit()

    def get_pose(self, track, station):
        half_wheelbase, half_span = self.bogie_wheelbase / 2, self.span / 2
        curvature = track.local_curvature(station, half_span + half_wheelbase + 1.0)
        if curvature is not None:
            point, tangent = track.pose(station)
            radii_squared = half_span**2 + half_wheelbase**2
            shift = curvature * radii_squared / (1 + math.sqrt(1 - curvature**2 * radii_squared))
            alpha = math.degrees(math.asin(
                curvature * half_span / math.sqrt(1 - (curvature * half_wheelbase)**2)))
            return point + tangent.left() * shift, tangent, (-alpha, alpha)
        support = lambda s: self.support(track, s)[0]
        h = chord_half_station(support, station, self.span / 2)
        a, tangent_a = self.support(track, station - h)
        b, tangent_b = self.support(track, station + h)
        axis = (b - a).unit()
        return (a + b) * 0.5, axis, (axis.angle_to(tangent_a), axis.angle_to(tangent_b))


def chord_half_station(point, station, half_span):
    # Arc to chord residual is small on all specified radii. Iterate, then check
    # the actual chord error rather than assuming convergence.
    h = half_span
    for _ in range(10):
        length = (point(station + h) - point(station - h)).norm()
        if abs(length - 2 * half_span) < 1e-9:
            return h
        h *= 2 * half_span / length
    raise ValueError(f'Chord solve failed for station {station:g}, half span {half_span:g}')


def face_pose(wagon, track, station, target, junction_point, tangent, end):
    # A target is a face centre's longitudinal projection onto the junction
    # tangent. Solving each end independently makes the requested gap exact.
    guess = station + target - end * wagon.length / 2
    for _ in range(12):
        centre, axis, bogies = wagon.get_pose(track, guess)
        face = centre + axis * (end * wagon.length / 2)
        residual = (face - junction_point).dot(tangent) - target
        if abs(residual) < 1e-8:
            return face, axis, bogies
        guess -= residual
    raise ValueError(f'Face solve failed at station {station:g}')


def metrics(a, b, track, station, gap, margin):
    origin, tangent = track.pose(station)
    side = tangent.left()
    fa, ua, yaw_a = face_pose(a, track, station, -gap / 2, origin, tangent, 1)
    fb, ub, yaw_b = face_pose(b, track, station, gap / 2, origin, tangent, -1)
    va = ua.left()
    vb = ub.left()
    projection_a = a.buffer_half_width * abs(va.dot(tangent))
    projection_b = b.buffer_half_width * abs(vb.dot(tangent))
    projection_a_side = a.buffer_half_width * abs(va.dot(side))
    projection_b_side = b.buffer_half_width * abs(vb.dot(side))
    edge_gaps = []
    overlaps = []
    for sign in (-1, 1):
        ba = fa + va * (sign * a.buffer_spacing / 2)
        bb = fb + vb * (sign * b.buffer_spacing / 2)
        offset = bb - ba
        edge_gaps.append(offset.dot(tangent) - projection_a - projection_b)
        overlaps.append(projection_a_side + projection_b_side - abs(offset.dot(side)))
    minimum_gap = min(edge_gaps)
    minimum_overlap = min(overlaps)
    vertical_registration = (a.buffer_half_width + b.buffer_half_width
                             - abs(a.buffer_height - b.buffer_height))
    # A matched buffer pair may share a projected region if neither the
    # longitudinal nor the transverse axis offers the stated margin.
    possible_contact = any(edge_gap < margin and overlap > -margin
                           for edge_gap, overlap in zip(edge_gaps, overlaps))
    articulation = [None, None]
    coupling_span = None
    if a.coupling_pivot_setback is not None and b.coupling_pivot_setback is not None:
        pivot_a = fa - ua * a.coupling_pivot_setback
        pivot_b = fb + ub * b.coupling_pivot_setback
        between = pivot_b - pivot_a
        coupling_span = between.norm()
        centre_axis = between.unit()
        articulation = [abs(ua.angle_to(centre_axis)), abs(ub.angle_to(centre_axis))]
    yaw = [max(map(abs, yaw_a)) if a.bogie_wheelbase else None,
           max(map(abs, yaw_b)) if b.bogie_wheelbase else None]
    geometry_status = ('PASS' if min(minimum_gap, minimum_overlap, vertical_registration) >= margin else 'REVIEW')
    return {
        'lateral_face_centre_offset_mm': abs((fb - fa).dot(side)),
        'minimum_projected_edge_gap_mm': minimum_gap,
        'minimum_projected_lateral_overlap_mm': minimum_overlap,
        'projected_vertical_overlap_mm': vertical_registration,
        'max_bogie_yaw_a_deg': yaw[0],
        'max_bogie_yaw_b_deg': yaw[1],
        'requested_coupler_yaw_a_deg': articulation[0],
        'requested_coupler_yaw_b_deg': articulation[1],
        'requested_pivot_to_pivot_drawbar_span_mm': coupling_span,
        'buffer_a_side_1_edge_gap_mm': edge_gaps[0],
        'buffer_a_side_2_edge_gap_mm': edge_gaps[1],
        'buffer_a_side_1_overlap_mm': overlaps[0],
        'buffer_a_side_2_overlap_mm': overlaps[1],
        'buffer_potential_contact_screen': 'REVIEW' if possible_contact else 'PASS',
        'buffer_overlap_and_gap_screen': geometry_status,
    }


def coupled_metrics(a, b, track, station, reach, margin):
    # Model a rigid straight connection between the two body swing pivots.
    # A commercial head or close-coupling linkage can behave differently.
    gap = reach - a.coupling_pivot_setback - b.coupling_pivot_setback
    for _ in range(14):
        row = metrics(a, b, track, station, gap, margin)
        residual = row['requested_pivot_to_pivot_drawbar_span_mm'] - reach
        if abs(residual) < 1e-7:
            return row, gap
        gap -= residual
    raise ValueError(f'Drawbar solve failed at station {station:g}, reach {reach:g}')


def circle_metrics(wagon, radius):
    axle_half = wagon.bogie_wheelbase / 2
    pivot_radius = math.sqrt(radius**2 - axle_half**2)
    half_span = wagon.span / 2
    h = math.sqrt(pivot_radius**2 - half_span**2)
    body_at = lambda longitudinal, transverse: math.hypot(longitudinal, h + transverse) - radius
    return {
        'radius_mm': radius,
        'axle_chord_offset_mm': radius - pivot_radius,
        'bogie_yaw_deg': math.degrees(math.asin(half_span / pivot_radius)),
        'body_midpoint_inside_throw_mm': radius - h,
        'headstock_centre_outside_throw_mm': body_at(wagon.headstocks / 2, 0.0),
        'buffer_plane_centre_outside_throw_mm': body_at(wagon.length / 2, 0.0),
        'conservative_body_corner_outside_envelope_mm': body_at(wagon.headstocks / 2, wagon.width / 2),
    }


def distance_from_track(track, point, initial_station):
    station = initial_station
    for _ in range(20):
        reference, axis = track.pose(station)
        delta = point - reference
        forward = delta.dot(axis)
        if abs(forward) < 1e-8:
            return delta.dot(axis.left())
        station += forward
    raise ValueError(f'Normal projection did not converge at {initial_station:g}')


def single_vehicle_rows(wagon, track, stations):
    body_x = wagon.headstocks / 2
    body_y = wagon.width / 2
    intervals = max(2, 2 * math.ceil(body_x / 2))
    points = [(body_x * (2 * i / intervals - 1), y)
              for i in range(intervals + 1) for y in (-body_y, body_y)]
    for station in stations:
        centre, axis, yaws = wagon.get_pose(track, station)
        side = axis.left()
        body_envelope = max(abs(distance_from_track(
            track, centre + axis * x + side * y, station + x)) for x, y in points)
        headstock = max(abs(distance_from_track(
            track, centre + axis * (end * body_x), station + end * body_x))
                        for end in (-1, 1))
        buffer = max(abs(distance_from_track(
            track, centre + axis * (end * wagon.length / 2),
            station + end * wagon.length / 2)) for end in (-1, 1))
        yield {
            'station_mm': station,
            'bogie_a_yaw_deg': yaws[0],
            'bogie_b_yaw_deg': yaws[1],
            'midpoint_offset_mm': distance_from_track(track, centre, station),
            'headstock_centre_max_offset_mm': headstock,
            'buffer_plane_centre_max_offset_mm': buffer,
            'body_rectangle_max_sampled_offset_mm': body_envelope,
        }


def check_solver(wagon, radius):
    exact = circle_metrics(wagon, radius)
    circle = Track(radius)
    row = next(single_vehicle_rows(wagon, circle, [0]))
    assert math.isclose(row['midpoint_offset_mm'], exact['body_midpoint_inside_throw_mm'], abs_tol=1e-8)
    assert math.isclose(abs(row['bogie_a_yaw_deg']), exact['bogie_yaw_deg'], abs_tol=1e-8)
    assert math.isclose(row['bogie_a_yaw_deg'], -row['bogie_b_yaw_deg'], abs_tol=1e-8)
    assert math.isclose(row['body_rectangle_max_sampled_offset_mm'],
                        max(exact['conservative_body_corner_outside_envelope_mm'],
                            exact['body_midpoint_inside_throw_mm'] + wagon.width / 2), abs_tol=1e-8)
    flank = Track(radius, 0.0)
    left_centre, _, left_yaw = wagon.get_pose(flank, -150.0)
    right_centre, _, right_yaw = wagon.get_pose(flank, 150.0)
    assert math.isclose(left_centre.x, -right_centre.x, abs_tol=1e-8)
    assert math.isclose(left_centre.y, -right_centre.y, abs_tol=1e-8)
    assert math.isclose(left_yaw[0], -right_yaw[0], abs_tol=1e-8)
    straight = Track(radius, 500.0)
    row = metrics(wagon, wagon, straight, 0, 4, 0.25)
    assert math.isclose(row['minimum_projected_edge_gap_mm'], 4, abs_tol=1e-9)
    assert math.isclose(row['minimum_projected_lateral_overlap_mm'], 2 * wagon.buffer_half_width, abs_tol=1e-9)
    assert math.isclose(row['requested_pivot_to_pivot_drawbar_span_mm'],
                        4 + 2 * wagon.coupling_pivot_setback, abs_tol=1e-9)
    contact = metrics(wagon, wagon, straight, 0, 0, 0.25)
    assert contact['buffer_potential_contact_screen'] == 'REVIEW'
    assert row['buffer_potential_contact_screen'] == 'PASS'
    gap, reach = 12.0, 12.0 + 2 * wagon.coupling_pivot_setback
    result, actual_gap = coupled_metrics(wagon, wagon, straight, 0, reach, 0.25)
    assert math.isclose(result['requested_pivot_to_pivot_drawbar_span_mm'], reach, abs_tol=1e-9)
    assert math.isclose(actual_gap, gap, abs_tol=1e-9)


def track_stations(straight_mm, half_window, step):
    if straight_mm is None:
        return [0.0]
    edge = straight_mm / 2
    # Include both tangent joints exactly and provide integral arc samples nearby.
    intervals = half_window // step
    regular = {float(index * step) for index in range(-intervals, intervals + 1)}
    return sorted(regular | {-half_window, half_window, -edge, edge})


def make_pair_summary(rows):
    def metric(key, operation):
        row = operation(rows, key=lambda item: item[key])
        return {'value': row[key], 'junction_station_mm': row['junction_station_mm']}

    return {
        'sample_count': len(rows),
        'minimum_buffer_edge_gap_mm': metric('minimum_projected_edge_gap_mm', min),
        'minimum_projected_lateral_overlap_mm': metric('minimum_projected_lateral_overlap_mm', min),
        'projected_vertical_overlap_mm': rows[0]['projected_vertical_overlap_mm'],
        'maximum_lateral_buffer_offset_mm': metric('lateral_face_centre_offset_mm', max),
        'maximum_a_bogie_yaw_deg': metric('max_bogie_yaw_a_deg', max),
        'maximum_b_bogie_yaw_deg': metric('max_bogie_yaw_b_deg', max),
        'maximum_a_coupler_yaw_deg': metric('requested_coupler_yaw_a_deg', max),
        'maximum_b_coupler_yaw_deg': metric('requested_coupler_yaw_b_deg', max),
        'minimum_resulting_buffer_plane_gap_mm': metric('resulting_gap_mm', min),
        'buffer_axial_margin': 'PASS' if all(row['buffer_axial_margin'] == 'PASS' for row in rows) else 'REVIEW',
        'buffer_potential_contact_screen': 'PASS' if all(row['buffer_potential_contact_screen'] == 'PASS' for row in rows) else 'REVIEW',
        'conservative_buffer_overlap_and_gap_screen': (
            'PASS' if all(row['buffer_overlap_and_gap_screen'] == 'PASS' for row in rows) else 'REVIEW'),
        'coupler_articulation_screen': 'PASS' if all(row['coupler_articulation_screen'] == 'PASS' for row in rows) else 'REVIEW',
        'bogie_articulation_screen': 'PASS' if all(row['bogie_articulation_screen'] == 'PASS' for row in rows) else 'REVIEW',
    }


def assessment(config):
    wagons = {key: Wagon(**vehicle) for key, vehicle in config['vehicles'].items()}
    bfa = wagons['BFA']
    pairs = [('BFA', 'BFA'), ('BFA', 'BDA'), ('BDA', 'BFA'),
             ('BFA', 'BAA'), ('BAA', 'BFA'), ('BFA', 'BBA'), ('BBA', 'BFA')]
    centre_throw = []
    individual = []
    summaries = []
    samples = []
    fixed_gap_diagnostics = []
    margin = config['buffer_margin_mm']
    reaches = config['nominal_effective_reaches_mm']
    for radius in config['radii_mm']:
        check_solver(bfa, radius)
        centre_throw.append(circle_metrics(bfa, radius))
        for straight in (None, *config['reverse_transition_lengths_mm']):
            track = Track(radius, straight)
            stations = track_stations(straight, 180 + int((straight or 0) / 2), config['junction_sample_step_mm'])
            single = list(single_vehicle_rows(bfa, track, stations))
            label = 'Constant radius' if straight is None else 'Reverse curves'
            individual.append({
                'radius_mm': radius,
                'track': label,
                'between_curves_straight_mm': straight,
                'sample_count': len(single),
                'max_body_midpoint_absolute_track_offset_mm': max(abs(row['midpoint_offset_mm']) for row in single),
                'max_headstock_centre_offset_mm': max(row['headstock_centre_max_offset_mm'] for row in single),
                'max_buffer_plane_centre_offset_mm': max(row['buffer_plane_centre_max_offset_mm'] for row in single),
                'max_sampled_body_rectangle_offset_mm': max(
                    row['body_rectangle_max_sampled_offset_mm'] for row in single),
                'max_bogie_yaw_deg': max(max(abs(row['bogie_a_yaw_deg']), abs(row['bogie_b_yaw_deg'])) for row in single),
            })
            for a_key, b_key in pairs:
                a, b = wagons[a_key], wagons[b_key]
                if straight in (None, 0):
                    for gap in config['fixed_gap_diagnostics_mm']:
                        fixed = [metrics(a, b, track, station, gap, margin) for station in stations]
                        fixed_gap_diagnostics.append({
                            'pair': f'{a_key} / {b_key}', 'radius_mm': radius, 'track': label,
                            'between_curves_straight_mm': straight, 'prescribed_face_gap_mm': gap,
                            'sample_count': len(fixed),
                            'minimum_projected_edge_gap_mm': min(r['minimum_projected_edge_gap_mm'] for r in fixed),
                            'minimum_projected_lateral_overlap_mm': min(r['minimum_projected_lateral_overlap_mm'] for r in fixed),
                            'buffer_potential_contact_screen': (
                                'PASS' if all(r['buffer_potential_contact_screen'] == 'PASS' for r in fixed) else 'REVIEW'),
                        })
                for mode, offset in config['drawbar_trial_reach_offsets_mm'].items():
                    reach = reaches[a_key] + reaches[b_key] + offset
                    trial = {
                        'pair': f'{a_key} / {b_key}',
                        'radius_mm': radius,
                        'track': label,
                        'between_curves_straight_mm': straight,
                        'head_reach_trial': mode,
                        'straight_buffer_plane_gap_mm': reach - a.coupling_pivot_setback - b.coupling_pivot_setback,
                        'prescribed_rigid_drawbar_span_mm': reach,
                    }
                    rows = []
                    for station in stations:
                        row, gap = coupled_metrics(a, b, track, station, reach, margin)
                        row.update({
                            **trial,
                            'junction_station_mm': station,
                            'resulting_gap_mm': gap,
                            'buffer_axial_margin': 'PASS' if row['minimum_projected_edge_gap_mm'] >= margin else 'REVIEW',
                            'coupler_articulation_screen': 'PASS' if
                            row['requested_coupler_yaw_a_deg'] <= a.coupling_yaw_limit
                            and row['requested_coupler_yaw_b_deg'] <= b.coupling_yaw_limit else 'REVIEW',
                            'bogie_articulation_screen': 'PASS' if row['max_bogie_yaw_a_deg'] <= a.bogie_yaw_limit
                            and row['max_bogie_yaw_b_deg'] <= b.bogie_yaw_limit else 'REVIEW',
                        })
                        rows.append(row)
                    samples.extend(rows)
                    summaries.append(trial | make_pair_summary(rows))
    return centre_throw, individual, summaries, samples, fixed_gap_diagnostics


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--configuration', type=Path, default=Path(__file__).resolve().parents[1] / 'records' / 'running_inputs.json')
    parser.add_argument('--output', type=Path, required=True)
    parser.add_argument('--native-master', required=True, type=Path,
                        help='Record the checksum of the corresponding saved master')
    parser.add_argument('--native-sweep', required=True, type=Path,
                        help='Verify planar inputs against the exact-master saved-solid sweep')
    args = parser.parse_args()
    args.output.mkdir(parents=True, exist_ok=True)
    config_bytes = args.configuration.read_bytes()
    config = json.loads(config_bytes)
    native_sha = hashlib.sha256(args.native_master.read_bytes()).hexdigest()
    sweep_data = args.native_sweep.read_bytes()
    sweep = json.loads(sweep_data)
    if sweep['native_master_sha256'] != native_sha:
        raise ValueError('The saved-solid sweep and planar assessment must use the same model checksum')
    measured = sweep['model_readback_for_planar_solver']
    inputs = config['vehicles']['BFA']
    for key, value in measured.items():
        if isinstance(value, str):
            same = inputs[key] == value
        else:
            same = math.isclose(inputs[key], value, rel_tol=0.0, abs_tol=1e-5)
        if not same:
            raise ValueError(f'BFA input {key} differs from saved native {value!r}')
    reach = sweep['socket_entry_abs_x_mm'] - sweep['coupler_pivot_abs_x_mm'] + 7.11
    if not math.isclose(config['nominal_effective_reaches_mm']['BFA'], reach, rel_tol=0.0, abs_tol=1e-5):
        raise ValueError(f'BFA No.17 model reach differs from saved geometry; expected {reach:g} mm')
    sweep_hash = hashlib.sha256(sweep_data).hexdigest()
    circle, individual, summaries, samples, fixed = assessment(config)
    prototype_curve = config['prototype_curve_context'].copy()
    for mode in ('singly', 'close_coupled'):
        prototype_curve[f'scaled_{mode}_mm'] = (
            prototype_curve[f'minimum_{mode}_full_scale_m'] * 1000 / prototype_curve['ratio'])
    record = {
        'schema': 'BR-BFA-R01-planar-running-1',
        'execution': 'PASS',
        'physical_trials': 'NOT RUN',
        'method': 'BR BDA R01 two-stage chord solver: both wheelset centres lie on the ideal centreline; '
                  'bogie centres lie at wheelset chord midpoints; body lies on its bogie-centre chord. '
                  'A rigid mean drawbar uses nominal installed No.17 shoulder seating to close each pair; '
                  'buffer edges use conservative forward and lateral projections onto the local track tangent.',
        'limits': [
            'Ideal planar rolling geometry. No flange contact, flex, coupler jaw motion, seating error, '
            'spring effects, pushing dynamics, grades, points, or rail joints are modelled.',
            'Buffer axial margin and lateral overlap are separate. An overlap review means pairs lose '
            'projected face registration, even if they retain substantial forward separation.',
            'The potential-contact screen clears if each matched buffer pair keeps either the axial margin '
            'or lateral separation. Running acceptance requires a physical push-and-pull trial.',
            'Coupler and bogie articulation compare required ideal angles with candidate or donor '
            'travel limits. Native collision verification is a separate report.',
            'The body envelope uses the saved maximum width and samples both sides of a headstock-length rectangle at intervals up to 2 mm. '
            'The result is a planning envelope for this defined model, not a signed-off loading gauge.',
            'Increasing and decreasing station are reciprocal planar traversals. Both mixed wagon orders '
            'are computed; actual coupler or asymmetric end detail requires both physical orientations.',
            'Numerical samples are finite. Constant-radius alignment also has a closed-form cross-check.',
            'The case with 0 mm separating straight uses an immediate, tangent-continuous change of curvature. '
            'The 50 mm and 168 mm intervening straights use the same radius on both sides.',
            'Projected vertical overlap uses level track and the sums of nominal round face radii.',
            'The 4 and 6 mm diagnostic rows prescribe the face gap. They do not constrain the coupler or establish a working setting.',
        ],
        'verification': 'Circular chord, body envelope, symmetry, straight buffer gap and rigid reach '
                        'were independently checked at every radius before the sampled assessment.',
        'source_sha256': hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
        'inputs_sha256': hashlib.sha256(config_bytes).hexdigest(),
        'native_master': ({'name': args.native_master.name,
                           'sha256': native_sha}
                          if args.native_master else None),
        'saved_solid_sweep_sha256': sweep_hash,
        'saved_solid_sweep_status': sweep['status'],
        'prototype_curve_context': prototype_curve,
        'input_sources': config['sources'],
        'donor_native_sha256': config['donor_native_sha256'],
        'donor_running_record_sha256': config['donor_running_record_sha256'],
        'counts': {'single_vehicle_placements': sum(row['sample_count'] for row in individual),
                   'paired_scenarios': len(summaries), 'paired_placements': len(samples)},
        'circle_metrics': circle,
        'single_vehicle_envelopes': individual,
        'paired_scenarios': summaries,
        'prescribed_face_gap_diagnostics': fixed,
    }
    (args.output / 'running_geometry.json').write_text(json.dumps(record, indent=2) + '\n')
    with (args.output / 'running_samples.csv').open('w', newline='') as handle:
        writer = csv.DictWriter(handle, fieldnames=list(samples[0]))
        writer.writeheader()
        writer.writerows(samples)
    print(json.dumps(record['counts']))


if __name__ == '__main__':
    main()
