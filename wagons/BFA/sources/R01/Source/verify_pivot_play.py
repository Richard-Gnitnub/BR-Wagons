"""Probe bearing play at the closest centred wheel-to-truss yaw state."""
import argparse
import json
import math
from pathlib import Path

from verify_native_swing import App, Part, datum, digest, measure, numeric, resolve, rotated


def verify(root, master):
    records = root / 'records'
    centred_report = records / 'native-swing.json'
    sweep = json.loads(centred_report.read_text())
    checksum = digest(master)
    if sweep['native_master_sha256'] != checksum:
        raise ValueError('Centred sweep uses a different native master')
    config_path = records / 'native-swing-config.json'
    config = json.loads(config_path.read_text())
    if sweep['configuration_sha256'] != digest(config_path):
        raise ValueError('Centred sweep uses a different configuration')
    doc = App.openDocument(str(master))
    doc.recompute()
    radial = (numeric(doc, 'Parameters.BogiePivotBore') - numeric(doc, 'Parameters.PivotSpigot')) / 2
    axis = App.Vector(0, 0, 1)
    gauges = []
    try:
        for end_sweep in sweep['sweeps']:
            end = end_sweep['end']
            geometry = config['ends'][end]
            station = datum(doc, geometry['bogie_pivot'])
            centred = min(end_sweep['wheel_truss_sweep'],
                          key=lambda row: row['nearest']['separation_mm'])
            body_shoulder = doc.getObject('Shoulder' + end).Shape
            bogie = resolve(doc, geometry['bogie_objects'])
            transom = next(shape for name, shape in bogie.items() if 'y25_bolster' in name)
            centre_annulus = transom.common(Part.makeCylinder(
                2.0, 5.0, App.Vector(station.x, station.y, 8.0), axis))
            axial = centre_annulus.BoundBox.ZMin - body_shoulder.BoundBox.ZMin
            wheels = rotated({name: shape for name, shape in bogie.items() if 'wheelset' in name},
                             station, centred['angle_deg'])
            trusses = resolve(doc, [name for name in config['fixed_objects'] if 'truss' in name])
            for lowering in (0.0, axial):
                for direction_deg in range(0, 360, 45):
                    direction = math.radians(direction_deg)
                    shift = App.Vector(radial * math.cos(direction), radial * math.sin(direction), -lowering)
                    shifted = {name: shape.copy() for name, shape in wheels.items()}
                    for wheel in shifted.values():
                        wheel.translate(shift)
                    check = measure([(shifted, trusses)], set())
                    gauges.append({'end': end, 'yaw_deg': centred['angle_deg'],
                                   'radial_play_mm': radial, 'direction_deg': direction_deg,
                                   'lowering_mm': lowering, **check})
    finally:
        App.closeDocument(doc.Name)
    if digest(master) != checksum:
        raise ValueError('Native master bytes changed during verification')
    report = {
        'status': 'PASS' if all(check['status'] == 'PASS' for check in gauges) else 'REVIEW',
        'native_master_sha256': checksum,
        'centred_sweep_sha256': digest(centred_report),
        'source_sha256': digest(Path(__file__)),
        'physical_fit': 'NOT RUN',
        'scope': ('Exact wheel-to-truss pairs at each end’s closest centred yaw, eight radial directions, '
                  'body seated and at full axial drop. No continuous tolerance, wheel-profile, or ride assessment.'),
        'minimum_sampled_wheel_truss_distance_mm': min(
            check['nearest']['separation_mm'] for check in gauges),
        'gauges': gauges,
    }
    (records / 'pivot-play-spot-check.json').write_text(json.dumps(report, indent=2) + '\n')
    print(report['status'], len(gauges), report['minimum_sampled_wheel_truss_distance_mm'])


if __name__ == '__main__':
    project = Path(__file__).resolve().parents[1]
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--master', type=Path, default=project / 'native' / 'BR_BFA_R01.FCStd')
    arguments = parser.parse_args()
    verify(project, arguments.master.resolve())
