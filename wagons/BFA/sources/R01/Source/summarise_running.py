#!/usr/bin/env python3
"""Write the running assessment from the exact-master verification records."""
import csv
import json
from pathlib import Path


def nearest(rows):
    return min(row['nearest']['separation_mm'] for row in rows)


def write_findings(root):
    records = root / 'records'
    report = json.loads((records / 'native-swing.json').read_text())
    planar = json.loads((records / 'running_geometry.json').read_text())
    checksum = report['native_master_sha256']
    if planar['native_master']['sha256'] != checksum:
        raise ValueError('Running records refer to different saved masters')
    view_record = records / 'presentation-equivalence.json'
    presentation = json.loads(view_record.read_text()) if view_record.is_file() else {}
    exact_geometry_match = (presentation.get('status') == 'PASS'
                            and presentation.get('verified_geometry_native_sha256') == checksum)
    release_note = (
        f'The released master `{presentation["released_native_sha256"]}` preserves every '
        'non-GUI member byte-for-byte. See `records/presentation-equivalence.json`.'
        if exact_geometry_match else ''
    )
    routes = sorted({row['radius_mm'] for row in planar['paired_scenarios']})
    nominal = [row for row in planar['paired_scenarios']
               if row['head_reach_trial'] == 'Nominal No.17 arrangement']
    order = ('BFA / BFA', 'BFA / BDA', 'BFA / BAA', 'BFA / BBA')

    text = [
        '# BR BFA R01 running assessment',
        '',
        f'Swept FreeCAD geometry SHA-256 `{checksum}`. {release_note}',
        '',
        f'Saved-solid sweep **{report["status"]}**. Physical printing, fitting, operation and wheel–rail contact **NOT RUN**.',
        '',
        '## Solid sweep',
        '',
        'Angles rotate copies of reopened assembly solids about the native pivot datums. The check compares '
        'exact common volume after rejecting distant bounding boxes. It keeps seating interfaces in the '
        'interference check and omits those contacts from the reported free separation.',
        '',
        '| End | Bogie states | Arm states | Combined states | Closest bogie to fixed body or arm (mm) | Closest wheel to truss (mm) |',
        '| --- | ---: | ---: | ---: | ---: | ---: |',
    ]
    for sweep in report['sweeps']:
        bogie = sweep['bogie_sweep']
        arm = sweep['coupling_arm_sweep']
        combined = sweep['combined_bogie_arm_sweep']
        wheel = sweep['wheel_truss_sweep']
        text.append(f'| {sweep["end"]} | {len(bogie)} | {len(arm)} | {len(combined)} | '
                    f'{nearest(bogie):.3f} | {nearest(wheel):.3f} |')

    wheel_rows = [row for end in report['sweeps'] for row in end['wheel_truss_sweep']]
    wheel_row = min(wheel_rows, key=lambda row: row['nearest']['separation_mm'])
    a, b = wheel_row['nearest']['pair']
    gauge = report['tool_approach_checks']
    edits = report['live_yaw_control_checks']
    tool_min = nearest(gauge)
    text.extend([
        '',
        f'The smallest wheel-to-truss separation is {nearest(wheel_rows):.3f} mm at '
        f'{wheel_row["angle_deg"]:.3f}° between `{a}` and `{b}`. Actual wheel profile and finish '
        'can consume the available separation.',
        '',
        f'{sum(check["status"] == "PASS" for check in gauge)}/{len(gauge)} nominal screw access gauges '
        f'clear the assembly. The smallest separation is {tool_min:.3f} mm. The gauges approach the '
        'bogie retaining screw and both carrier screws from below at zero yaw and both 505 mm yaw limits. '
        'Lift the wagon off the track and check access with the purchased screws, washers and actual driver.',
        '',
        f'{sum(check["status"] == "PASS" for check in edits)}/{len(edits)} native spreadsheet '
        'yaw edits match independent solid rotation. Enter signed yaw as a spreadsheet expression, for example `=-3 deg`.',
        '',
    ])
    play = json.loads((records / 'pivot-play-spot-check.json').read_text())
    if play['native_master_sha256'] != checksum:
        raise ValueError('Pivot play and running records refer to different saved masters')
    text.extend([
        f'The wheel-to-truss pivot-play spot check reports **{play["status"]}** across '
        f'{len(play["gauges"])} translations at the limiting yaw. Minimum separation is '
        f'{play["minimum_sampled_wheel_truss_distance_mm"]:.3f} mm under the nominal '
        'radial and axial clearance. Wheel profile, paint and vertical fit still need checking on the bench.',
        '',
    ])
    loaded = report['loaded_plan_and_swing_envelope']
    if loaded and loaded['status'] == 'PASS':
        text.extend([
            'The removable load stays within the body rectangle in plan. Its bounding box is '
            f'{loaded["minimum_load_to_moving_vertical_bound_mm"]:.3f} mm above the moving parts. '
            'Yaw about the vertical axis preserves this separation. The top of the removable load is '
            f'{loaded["load_height_above_rail_mm"]:.3f} mm above rail.',
            '',
        ])
    text.extend([
        '## Curve envelopes',
        '',
        '| Radius (mm) | Bogie yaw (°) | Body centre inward (mm) | Headstock centre outward (mm) | Buffer plane outward (mm) | Maximum side from track centre (mm) |',
        '| ---: | ---: | ---: | ---: | ---: | ---: |',
    ])
    for circle in planar['circle_metrics']:
        radius = circle['radius_mm']
        run = next(row for row in planar['single_vehicle_envelopes']
                   if row['radius_mm'] == radius and row['track'] == 'Constant radius')
        text.append(f'| {radius} | {circle["bogie_yaw_deg"]:.3f} | '
                    f'{circle["body_midpoint_inside_throw_mm"]:.3f} | '
                    f'{circle["headstock_centre_outside_throw_mm"]:.3f} | '
                    f'{circle["buffer_plane_centre_outside_throw_mm"]:.3f} | '
                    f'{run["max_sampled_body_rectangle_offset_mm"]:.3f} |')
    context = planar['prototype_curve_context']
    text.extend([
        '',
        'The side estimate uses a rectangle with the widest fixed detail and the headstock length. '
        'Assess adjacent vehicles, buildings and platforms against the full running envelope.',
        '',
        f'BR states minimum prototype curves of {context["minimum_singly_full_scale_m"]} m singly '
        f'and {context["minimum_close_coupled_full_scale_m"]} m close-coupled, equivalent to '
        f'{context["scaled_singly_mm"]:.2f} and {context["scaled_close_coupled_mm"]:.2f} mm at 1:76.2. '
        'These values describe the full-size BR screw-coupled vehicle. The model uses an independent '
        f'swing coupling and has its own 505 mm assessment. [BF002A Issue 2, page 35]({context["url"]})',
        '',
        '## Mixed pair results',
        '',
        f'The solver sampled {planar["counts"]["paired_placements"]:,} paired placements across '
        f'{planar["counts"]["paired_scenarios"]} cases. It includes both orders of each mixed pair, '
        f'constant curves at {", ".join(str(r) for r in routes)} mm, and reverse curves at each '
        'radius with 0, 50 and 168 mm of straight track between arcs.',
        '',
        'The nominal trial uses a rigid connector between the two coupling pivots. The solver also '
        'varies total reach by −1.5 and +1.5 mm and models prescribed 4 and 6 mm face gaps in a separate '
        'sensitivity calculation. Kadee specifies 7.11 mm for its No. 17 coupling. Effective '
        'reach depends on installed seating and coupling-head motion. [Kadee No. 17](https://kadee.com/17-ho-scale-nem-362-european-style-couplers-short-7-11mm-280-inch-932)',
        '',
        '| 505 mm route | Pair | Minimum axial edge gap (mm) | Minimum lateral registration (mm) | Maximum arm yaw, BFA / mate (°) | Arm range | Bogie range |',
        '| --- | --- | ---: | ---: | ---: | --- | --- |',
    ])
    for straight, label in ((None, 'Constant'), (0, 'Immediate reversal')):
        for pair in order:
            row = next(r for r in nominal if r['pair'] == pair and r['radius_mm'] == 505
                       and r['between_curves_straight_mm'] == straight)
            text.append(f'| {label} | {pair} | {row["minimum_buffer_edge_gap_mm"]["value"]:.3f} | '
                        f'{row["minimum_projected_lateral_overlap_mm"]["value"]:.3f} | '
                        f'{row["maximum_a_coupler_yaw_deg"]["value"]:.2f} / '
                        f'{row["maximum_b_coupler_yaw_deg"]["value"]:.2f} | '
                        f'{row["coupler_articulation_screen"]} | {row["bogie_articulation_screen"]} |')
    minimum_gap = min(row['minimum_buffer_edge_gap_mm']['value'] for row in planar['paired_scenarios'])
    reverse = [row for row in nominal if row['radius_mm'] == 505 and row['between_curves_straight_mm'] == 0]
    levels = [row['projected_vertical_overlap_mm'] for row in nominal]
    short_gap_reviews = [
        row for row in planar['prescribed_face_gap_diagnostics']
        if row['radius_mm'] == 505 and row['buffer_potential_contact_screen'] == 'REVIEW'
    ]
    text.extend([
        '',
        'Each radius includes 28 nominal cases across four route shapes and seven ordered pairs.',
        '',
        '| Radius (mm) | Minimum nominal axial gap (mm) | Lateral or axial registration reviews | Arm-range reviews | Bogie-range reviews |',
        '| ---: | ---: | ---: | ---: | ---: |',
    ])
    for radius in routes:
        cases = [r for r in nominal if r['radius_mm'] == radius]
        gap = min(r['minimum_buffer_edge_gap_mm']['value'] for r in cases)
        registration = sum(r['conservative_buffer_overlap_and_gap_screen'] == 'REVIEW' for r in cases)
        arm = sum(r['coupler_articulation_screen'] == 'REVIEW' for r in cases)
        bogie = sum(r['bogie_articulation_screen'] == 'REVIEW' for r in cases)
        text.append(f'| {radius} | {gap:.3f} | {registration} | {arm} | {bogie} |')
    text.extend([
        '',
        f'Minimum projected axial gap over the complete nominal and reach-offset matrix is {minimum_gap:.3f} mm. '
        f'Minimum projected vertical registration is {min(levels):.3f} mm on level track. '
        f'{sum(row["minimum_projected_lateral_overlap_mm"]["value"] < 0 for row in reverse)} of '
        f'{len(reverse)} ordered pairings lose lateral buffer registration on the immediate 505 mm reversal.',
        '',
        f'The 505 mm 4 and 6 mm gap sensitivity checks flag {len(short_gap_reviews)} potential contact cases. '
        'See the prescribed-face-gap records for the routes and wagon orders.',
        '',
        'The BBA donor has verified ±7° bogie and ±15° coupling-arm ranges. The 505 mm steady BFA–BBA '
        'pair exceeds its bogie envelope. The 505 mm immediate reversal also exceeds its coupling-arm '
        'envelope. Treat these mixed workings as unverified pending physical trials or a running-interface change.',
        '',
        'Buffer separation and projected registration describe different conditions. Negative lateral '
        'registration means the projected faces pass to either side of one another. Positive axial '
        'gaps in these scenarios leave scope for coupler compression, vertical motion, or derailment to '
        'change the actual result. The planar model omits these effects and uses finite samples.',
        '',
        'Hornby specifies 505 mm for third radius and 572 mm for fourth radius. The remaining radii '
        'are plain-track planning cases. [Hornby R609](https://uk.hornby.com/products/double-curve-3rd-radius-r609) · '
        '[Hornby R8262](https://uk.hornby.com/products/double-curve-4th-radius-r8262)',
        '',
        '## Physical trial record',
        '',
        'Use `records/physical-running-trials.csv` to record profiles, coupling stock, direction, '
        'push and pull, empty and loaded operation, and fouling or uncoupling. Start with the '
        'wheel-to-truss and bogie-pivot coupon checks. Verify the actual unloaded and loaded buffer '
        'height on straight level track. Hand-propel each pair at low speed before any powered trial.',
        '',
        '## Reproduce the checks',
        '',
        'Run these commands from the project directory using the saved master you want to assess.',
        '',
        '```sh',
        'bash source/run_freecad.sh source/verify_native_swing.py \\',
        '  --master native/BR_BFA_R01.FCStd --manifest records/native-manifest.json \\',
        '  --config records/native-swing-config.json --report records/native-swing.json',
        'bash source/run_freecad.sh source/verify_pivot_play.py',
        'python3 source/running_geometry.py --native-master native/BR_BFA_R01.FCStd \\',
        '  --native-sweep records/native-swing.json --output records',
        'python3 source/summarise_running.py',
        '```',
        '',
    ])
    (root / 'docs' / 'Digital_Running_Assessment.md').write_text('\n'.join(text), encoding='utf-8')
    with (records / 'physical-running-trials.csv').open('w', newline='', encoding='utf-8') as stream:
        columns = [
            'pair', 'radius_mm', 'route', 'separating_straight_mm', 'empty_push', 'empty_pull',
            'loaded_push', 'loaded_pull', 'wheelsets', 'couplers', 'direction_and_orientation',
            'actual_buffer_height_and_gap_mm', 'observations',
        ]
        writer = csv.DictWriter(stream, fieldnames=columns)
        writer.writeheader()
        for row in nominal:
            writer.writerow({
                'pair': row['pair'], 'radius_mm': row['radius_mm'], 'route': row['track'],
                'separating_straight_mm': row['between_curves_straight_mm'],
                **{key: 'NOT RUN' for key in ('empty_push', 'empty_pull', 'loaded_push', 'loaded_pull')},
            })


if __name__ == '__main__':
    write_findings(Path(__file__).resolve().parents[1])
