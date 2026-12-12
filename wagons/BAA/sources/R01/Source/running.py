#!/usr/bin/env python3
"""Repeatable geometric OO wagon running screen. Values are in millimetres."""
import argparse
import csv
import hashlib
import json
import math
from dataclasses import dataclass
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
        h = chord_half_station(track.point, station, half_span)
        a = track.point(station - h)
        b = track.point(station + h)
        return (a + b) * 0.5, (b - a).unit()

    def get_pose(self, track, station):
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
    geometry_status = ('PASS' if minimum_gap >= margin and minimum_overlap >= margin else 'FAIL')
    return {
        'lateral_face_centre_offset_mm': abs((fb - fa).dot(side)),
        'minimum_projected_edge_gap_mm': minimum_gap,
        'minimum_projected_lateral_overlap_mm': minimum_overlap,
        'max_bogie_yaw_a_deg': yaw[0],
        'max_bogie_yaw_b_deg': yaw[1],
        'requested_coupler_yaw_a_deg': articulation[0],
        'requested_coupler_yaw_b_deg': articulation[1],
        'requested_pivot_to_pivot_drawbar_span_mm': coupling_span,
        'buffer_screen': geometry_status,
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


def extrema(rows, key, operation):
    available = [row for row in rows if row[key] is not None]
    return operation(available, key=lambda row: row[key]) if available else {}


def vehicle_input(record, fallback):
    return Wagon(**(fallback | record))


def kept_figure(row, key, operation):
    result = extrema(row, key, operation)
    return result.get(key)


def check_solver(wagon, radius):
    track = Track(radius)
    centre, _, yaw = wagon.get_pose(track, 0.0)
    exact = circle_metrics(wagon, radius)
    assert math.isclose(centre.y, exact['body_midpoint_inside_throw_mm'], abs_tol=1e-9)
    assert math.isclose(abs(yaw[0]), exact['bogie_yaw_deg'], abs_tol=1e-9)
    assert math.isclose(yaw[0], -yaw[1], abs_tol=1e-9)
    straight_track = Track(radius, 500.0)
    straight = metrics(wagon, wagon, straight_track, 0, 4, 0.25)
    assert math.isclose(straight['minimum_projected_edge_gap_mm'], 4, abs_tol=1e-9)
    assert math.isclose(straight['minimum_projected_lateral_overlap_mm'], 2 * wagon.buffer_half_width, abs_tol=1e-9)
    assert math.isclose(straight['requested_pivot_to_pivot_drawbar_span_mm'], 4 + 2 * wagon.coupling_pivot_setback, abs_tol=1e-9)


def assess(config):
    wagons = [Wagon(**config['baa'])]
    for donor in config['donors']:
        record = {key: donor[key] for key in ('name', 'length', 'span', 'buffer_spacing')}
        record['buffer_half_width'] = donor['buffer_radius']
        wagons.append(vehicle_input(record, donor['supplemental_dimensions']))
    main = wagons[0]
    scenarios = []
    all_samples = []
    candidate = config['candidate_reaches_mm']
    alternate_reach = config.get('alternative_baa_reach_mm')
    for radius in config['radii_mm']:
        check_solver(main, radius)
    margin = config['buffer_margin_mm']
    for radius in config['radii_mm']:
        for transition in (None, *config['reverse_transition_lengths_mm']):
            track = Track(radius, transition)
            track_case = 'constant arc' if transition is None else 'reverse curve'
            stations = [0] if transition is None else list(range(-120 - transition // 2, 121 + transition // 2, 5))
            for other in wagons:
                has_candidate = other.name in candidate
                trials = [('prescribed gap', gap, None) for gap in config['gaps_mm']]
                if has_candidate:
                    trials.append(('baseline reach', None, candidate[main.name] + candidate[other.name]))
                    if alternate_reach is not None:
                        mate = alternate_reach if other == main else candidate[other.name]
                        trials.append(('alternative BAA reach', None, alternate_reach + mate))
                for mode, gap, reach in trials:
                    rows = []
                    for station in stations:
                        if gap is None:
                            row, achieved_gap = coupled_metrics(main, other, track, station, reach, margin)
                        else:
                            row = metrics(main, other, track, station, gap, margin)
                            achieved_gap = gap
                        row.update({
                            'gap_mode': mode,
                            'resulting_gap_mm': achieved_gap,
                            'pair': f'{main.name} / {other.name}', 'radius_mm': radius,
                            'track': track_case, 'transition_straight_mm': transition,
                            'requested_gap_mm': gap, 'junction_station_mm': station,
                        })
                        rows.append(row)
                    edge = extrema(rows, 'minimum_projected_edge_gap_mm', min)
                    overlap = extrema(rows, 'minimum_projected_lateral_overlap_mm', min)
                    ya = kept_figure(rows, 'requested_coupler_yaw_a_deg', max)
                    yb = kept_figure(rows, 'requested_coupler_yaw_b_deg', max)
                    articulation = ('NOT APPLICABLE' if other.coupling_pivot_setback is None else 'NOT RUN')
                    if ya is not None and main.coupling_yaw_limit is not None and other.coupling_yaw_limit is not None:
                        articulation = ('PASS' if ya <= main.coupling_yaw_limit and yb <= other.coupling_yaw_limit
                                        else 'FAIL')
                    bogie_a = kept_figure(rows, 'max_bogie_yaw_a_deg', max)
                    bogie_b = kept_figure(rows, 'max_bogie_yaw_b_deg', max)
                    within = lambda measured, limit: 'NOT RUN' if limit is None or measured is None else ('PASS' if measured <= limit else 'FAIL')
                    scenarios.append({
                        'pair': rows[0]['pair'], 'radius_mm': radius, 'track': track_case,
                        'transition_straight_mm': transition, 'requested_gap_mm': gap,
                        'gap_mode': rows[0]['gap_mode'],
                        'minimum_resulting_gap_mm': kept_figure(rows, 'resulting_gap_mm', min),
                        'maximum_resulting_gap_mm': kept_figure(rows, 'resulting_gap_mm', max),
                        'sample_count': len(rows), 'maximum_lateral_face_centre_offset_mm':
                            kept_figure(rows, 'lateral_face_centre_offset_mm', max),
                        'minimum_projected_edge_gap_mm': edge['minimum_projected_edge_gap_mm'],
                        'edge_gap_worst_station_mm': edge['junction_station_mm'],
                        'minimum_projected_lateral_overlap_mm': overlap['minimum_projected_lateral_overlap_mm'],
                        'overlap_worst_station_mm': overlap['junction_station_mm'],
                        'buffer_screen': ('PASS' if all(row['buffer_screen'] == 'PASS' for row in rows) else 'FAIL'),
                        'maximum_bogie_yaw_a_deg': bogie_a, 'maximum_bogie_yaw_b_deg': bogie_b,
                        'bogie_yaw_envelope_a': within(bogie_a, main.bogie_yaw_limit),
                        'bogie_yaw_envelope_b': ('NOT APPLICABLE' if not other.bogie_wheelbase
                                                 else within(bogie_b, other.bogie_yaw_limit)),
                        'maximum_requested_coupler_yaw_a_deg': ya, 'maximum_requested_coupler_yaw_b_deg': yb,
                        'coupler_yaw_screen': articulation,
                        'minimum_requested_drawbar_span_mm': kept_figure(rows, 'requested_pivot_to_pivot_drawbar_span_mm', min),
                        'maximum_requested_drawbar_span_mm': kept_figure(rows, 'requested_pivot_to_pivot_drawbar_span_mm', max),
                    })
                    all_samples.extend(rows)
    return {
        'schema': 'BR-BAA-R01-geometric-running-1',
        'execution': 'PASS', 'analytic_solver_invariants': 'PASS', 'physical_running': 'NOT RUN', 'physical_coupling': 'NOT RUN',
        'inputs': config,
        'isolated_analytic_geometry': [circle_metrics(main, r) for r in config['radii_mm']],
        'scope': [
            'The calculation uses centreline wheel-contact points and exact axle and pivot chord lengths on the declared planar path.',
            'Same-direction results represent steady running on an arc of the named radius. Hornby R609 geometry is the 505 mm / 45-degree unit. The reverse-curve results use 505 mm arcs at the joint and disregard rail joiners, track tolerances and fixed segment packaging.',
            'Prescribed face-centre gap is measured parallel to the track tangent at the junction station. Candidate rigid connection cases instead solve the gap by setting the pivot separation equal to the sum of the declared reaches. Both methods are geometric scenarios.',
            'Buffer criterion requires sufficient projected axial edge separation and lateral overlap independently at both matching horizontal face outlines. The screen uses rigid faces and does not calculate actual face solid intersection, vertical overlap, sprung travel or buffer locking dynamics.',
            'Coupler yaw uses the line joining two nominal articulation pivots. Reach values are assumed in candidate cases. Installed length, joint kinematics, tensile slack, spring and retention require separate checks. VBA lacks a working NEM socket.',
            'Reverse phases use finite 5 mm samples. The screen does not prove continuous clearance, wheel profile compatibility, derailment resistance, transitions in grade, twist or physical operation.',
        ],
        'scenarios': scenarios,
    }, all_samples


def write_csv(destination, rows):
    with destination.open('w', newline='') as stream:
        writer = csv.DictWriter(stream, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--inputs', required=True, type=Path)
    parser.add_argument('--output', required=True, type=Path)
    args = parser.parse_args()
    raw = args.inputs.read_bytes()
    report, samples = assess(json.loads(raw))
    report['input_sha256'] = hashlib.sha256(raw).hexdigest()
    args.output.mkdir(parents=True, exist_ok=True)
    (args.output / 'running_geometry.json').write_text(json.dumps(report, indent=2) + '\n')
    write_csv(args.output / 'running_scenarios.csv', report['scenarios'])
    write_csv(args.output / 'running_samples.csv', samples)


if __name__ == '__main__':
    main()
