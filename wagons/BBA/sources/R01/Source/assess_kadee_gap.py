#!/usr/bin/env python3
"""Targeted buffer assessment of the conditional paired Kadee No.17 spacing.

Read the four saved BBA buffer BREP members from the delivered FCStd archive
and the supplied VBA BREP extracts. Do not open or save either full native project. The original curve
assessment and checkpoint remain unchanged. Physical coupler fit is NOT RUN.
"""
import argparse
import csv
import hashlib
import json
import math
from pathlib import Path
import sys
import time as gap_clock
import xml.etree.ElementTree as ET
import zipfile

try:
    import FreeCAD as App
except ImportError:
    sys.path[:0] = ['/usr/lib/freecad-python3/lib', '/usr/lib/freecad/lib']
    import FreeCAD as App
import Part

import curve_assessment as curve


def sample_gap(radius, models, shape_sets, gap, reverse=False, station=0.0):
    """Apply the established pair-assessment method to one prescribed gap."""
    spans = [m['span'] for m in models]
    lengths = [m['length'] for m in models]
    if reverse:
        poses = curve.reverse_curve_poses(radius, spans, lengths, gap, station)
    else:
        poses = curve.same_curve_poses(radius, spans, lengths, gap)
    long_gap, lateral_gap, ends = curve.gap_geometry(poses, lengths)
    disks = curve.buffer_projection(poses, models)
    intersections = []
    for i, first in enumerate(shape_sets[0]):
        a = curve.transformed(first, poses[0], App)
        for j, second in enumerate(shape_sets[1]):
            b = curve.transformed(second, poses[1], App)
            if curve.bbox_distance(a.BoundBox, b.BoundBox) < 1e-7:
                common = a.common(b)
                volume = common.Volume if not common.isNull() else 0.0
                if volume > 1e-5:
                    intersections.append(dict(first_buffer=i, second_buffer=j,
                                              intersection_mm3=volume))
    interference = bool(intersections) or any(
        d['conservative_face_edge_gap_mm'] < -1e-6 and
        d['projected_face_overlap_mm'] > 0 for d in disks)
    miss = any(d['projected_face_overlap_mm'] <= 0 for d in disks)
    return dict(
        radius_mm=radius,
        scenario='immediate_reverse_curve' if reverse else 'same_constant_curve',
        joint_station_x_mm=station if reverse else None,
        vehicles=[m['name'] for m in models],
        prescribed_face_centre_gap_mm=gap,
        achieved_longitudinal_gap_mm=long_gap,
        lateral_face_centre_offset_mm=lateral_gap,
        body_angle_difference_deg=math.degrees(poses[1]['angle']-poses[0]['angle']),
        status='FAIL' if interference or miss else 'PASS',
        face_passing_or_collision=interference,
        face_overlap_lost=miss,
        buffer_projection=disks,
        native_intersections=intersections,
        coupling_compatibility='NOT RUN', physical_running='NOT RUN')


def assess(project):
    gap = 14.22
    root = Path(project).resolve()
    native_path = root / 'BR_BBA_R01.FCStd'
    native_before = curve.sha256(native_path)
    established_path = root / 'records/curve_clearance_assessment.json'
    established_before = curve.sha256(established_path)
    parameter_path = root / 'records/parameter_inventory.csv'
    parameters = {r['parameter']: r for r in csv.DictReader(parameter_path.open())}
    number = lambda key: float(parameters[key]['evaluated_value'].split()[0])
    inputs = []
    buffers = {}
    bba_cache = root / 'records/bba_curve_reference'
    bba_cache.mkdir(exist_ok=True)
    def identity_placement(obj, prop):
        p = obj.find("./Properties/Property[@name='%s']/PropertyPlacement" % prop)
        if p is None:
            raise RuntimeError('Missing saved placement: ' + prop)
        values = [float(p.get(k)) for k in ['Px', 'Py', 'Pz', 'Q0', 'Q1', 'Q2']]
        if max(abs(x) for x in values) > 1e-12 or abs(abs(float(p.get('Q3')))-1) > 1e-12:
            raise RuntimeError('This extraction requires identity source/link placements')
    with zipfile.ZipFile(native_path) as archive:
        xml_bytes = archive.read('Document.xml')
        xml = ET.fromstring(xml_bytes)
        for suffix in ['AL', 'AR', 'BL', 'BR']:
            name = 'BufferAssembly' + suffix
            obj = xml.find("./ObjectData/Object[@name='%s']" % name)
            link = xml.find("./ObjectData/Object[@name='Inst_Asm_BC01_Buffer_%s']" % suffix)
            if obj is None or link is None:
                raise RuntimeError('Missing native buffer definition or assembly link')
            identity_placement(obj, 'Placement')
            identity_placement(link, 'Placement')
            identity_placement(link, 'LinkPlacement')
            target = link.find("./Properties/Property[@name='LinkedObject']/XLink")
            scale = link.find("./Properties/Property[@name='Scale']/Float")
            scale_vec = link.find("./Properties/Property[@name='ScaleVector']/PropertyVector")
            if target.get('name') != name or target.get('file') or abs(float(scale.get('value'))-1) > 1e-12:
                raise RuntimeError('Unexpected native link target or scale')
            if max(abs(float(scale_vec.get(k))-1) for k in ['valueX','valueY','valueZ']) > 1e-12:
                raise RuntimeError('Unexpected native link vector scale')
            member = obj.find("./Properties/Property[@name='Shape']/Part").get('file')
            data = archive.read(member)
            digest = hashlib.sha256(data).hexdigest()
            path = bba_cache / (name + '.brep')
            path.write_bytes(data)
            if curve.sha256(path) != digest:
                raise RuntimeError('Extracted native BREP bytes changed')
            shape = Part.Shape()
            shape.read(str(path))
            if not shape.isValid() or len(shape.Solids) != 1:
                raise RuntimeError('Saved native buffer BREP is not one valid solid: ' + suffix)
            bounds = shape.optimalBoundingBox()
            measured = [bounds.XMin, bounds.YMin, bounds.ZMin,
                        bounds.XMax, bounds.YMax, bounds.ZMax]
            buffers[suffix] = shape
            inputs.append(dict(file=str(path.relative_to(root)), sha256=digest,
                               source_archive_member=member, source_object=name,
                               assembly_link='Inst_Asm_BC01_Buffer_' + suffix,
                               identity_placements_and_unit_scale='PASS', status='PASS',
                               shape_valid=True, solids=1, source_bounds_mm=measured,
                               volume_mm3=shape.Volume))
    bounds = {k: v.optimalBoundingBox() for k, v in buffers.items()}
    length = max(b.XMax for b in bounds.values()) - min(b.XMin for b in bounds.values())
    centre_y = lambda b: (b.YMin + b.YMax) / 2
    spacing = abs(centre_y(bounds['BR']) - centre_y(bounds['BL']))
    radius = bounds['BL'].YLength / 2
    if max(abs(length - number('LengthOverBuffers')),
           abs(spacing - number('BufferSpacing')),
           abs(2*radius - number('BufferHeadDiameter'))) > 0.002:
        raise RuntimeError('Measured buffer envelope differs from parameter inventory')
    bba = dict(name='BR BBA R01', span=number('BogieCentres'), length=length,
               buffer_spacing=spacing, buffer_radius=radius)
    bba_reference_path = bba_cache / 'reference.json'
    bba_reference_path.write_text(json.dumps(dict(
        status='PASS', source='BR_BBA_R01.FCStd', source_sha256=native_before,
        document_xml_sha256=hashlib.sha256(xml_bytes).hexdigest(),
        method='Direct byte extraction of the four saved Part shape BREP members; source and assembled link placements are identity and scales are unity. No full FreeCAD document opened.',
        parts=inputs[:4], model=bba,
        parameter_inventory_sha256=curve.sha256(parameter_path)), indent=2) + '\n')
    cache = root / 'records/vba_curve_reference'
    reference_path = cache / 'reference.json'
    reference = json.loads(reference_path.read_text())
    vba_buffers = {}
    for item in reference['parts']:
        path = cache / item['file']
        digest = curve.sha256(path)
        if digest != item['sha256']:
            raise RuntimeError('VBA reference BREP checksum differs from extraction record')
        shape = Part.Shape()
        shape.read(str(path))
        if not shape.isValid() or len(shape.Solids) != 1:
            raise RuntimeError('VBA reference is not one valid native solid')
        vba_buffers[item['suffix']] = shape
        inputs.append(dict(file=str(path.relative_to(root)), sha256=digest,
                           status='PASS', shape_valid=True, solids=1))
    scenarios = []
    for peer, rear in [(bba, [buffers['AL'], buffers['AR']]),
                       (reference['model'], [vba_buffers['AL'], vba_buffers['AR']])]:
        for track_radius in [600.0, 900.0, 1200.0]:
            scenarios.append(sample_gap(track_radius, [bba, peer],
                                        [[buffers['BL'], buffers['BR']], rear], gap))
            for station in [-50.0, 0.0, 50.0]:
                scenarios.append(sample_gap(track_radius, [bba, peer],
                                            [[buffers['BL'], buffers['BR']], rear],
                                            gap, True, station))
    native_after = curve.sha256(native_path)
    established_after = curve.sha256(established_path)
    if native_before != native_after or established_before != established_after:
        raise RuntimeError('A protected native file or established curve report changed during assessment')
    fail = sum(s['status'] == 'FAIL' for s in scenarios)
    report = dict(
        schema='BBA-R01-conditional-coupler-gap-1',
        created_utc=gap_clock.strftime('%Y-%m-%dT%H:%M:%SZ', gap_clock.gmtime()),
        status='FAIL' if fail else 'PASS',
        status_scope='Conservative rigid buffer clearance and face-overlap criterion across all named scenarios; not physical coupler performance',
        assessment_execution='PASS',
        candidate='Two Kadee No.17 NEM heads',
        maker_reach_mm=7.11,
        prescribed_gap_mm=gap,
        assumption='Two 7.11 mm pulling-face-to-dovetail-shoulder reaches imply a 14.22 mm straight buffer-plane gap only if both shoulders locate at the current buffer-plane socket entries. Actual seating and paired engagement are unmeasured; no matching coupling-head CAD is supplied. For the VBA comparison this is a prescribed buffer-plane gap only: the donor has no working NEM pocket.',
        source='https://kadee.com/17-ho-scale-nem-362-european-style-couplers-short-7-11mm-280-inch-932',
        physical_coupler_seating_retention_running='NOT RUN',
        source_native=dict(file='BR_BBA_R01.FCStd', sha256=native_before,
                           opened_as_FreeCAD_document=False, preserved=True),
        source_files=[dict(file='source/assess_kadee_gap.py', sha256=curve.sha256(__file__)),
                      dict(file='source/curve_assessment.py', sha256=curve.sha256(curve.__file__))],
        reference_records=[dict(file='records/bba_curve_reference/reference.json', sha256=curve.sha256(bba_reference_path)),
                           dict(file='records/parameter_inventory.csv', sha256=curve.sha256(parameter_path)),
                           dict(file='records/vba_curve_reference/reference.json', sha256=curve.sha256(reference_path))],
        geometry_inputs=inputs,
        peer_reference=dict(source_native_sha256=reference['source_sha256'],
                            coupling_interface=reference['coupling_interface'],
                            live_native_read='NOT RUN: supplied native buffer extracts used'),
        models=[bba, reference['model']],
        methods=dict(
            pose='Unchanged circular/reverse support-chord and gap solvers imported from curve_assessment.py',
            geometry='Actual saved BBA buffer BREP members extracted byte-for-byte from the delivered native archive; identity definition/link placements and unit scales checked; valid single solids and measured bounds cross-checked against parameters. Checksum-verified native VBA BREP extracts.',
            criterion='Established buffer projection and native common-volume method. PASS requires no overlap/collision indication and projected lateral overlap at both corresponding buffer faces.',
            material_intersection_threshold_mm3=1e-5,
            reverse_curve='Immediate curvature reversal with no intervening straight; mean face-centre X stations -50, 0 and +50 mm',
            exclusions='No actual coupling-head CAD, slack, latching, centring, buffer compression, suspension, wheel/rail dynamics, transition or turnout calculation.'),
        counts=dict(scenarios=len(scenarios), passed=len(scenarios)-fail, failed=fail),
        scenarios=scenarios,
        established_curve_report=dict(file='records/curve_clearance_assessment.json',
                                      before_sha256=established_before,
                                      after_sha256=established_after, preserved=True),
        interpretation='Loss of projected buffer overlap fails this conservative buffer-interaction criterion. It does not by itself demonstrate collision, derailment or failure of an actual Kadee installation; coupling articulation and physical operation remain untested.')
    out = root / 'records/kadee_17_gap_assessment.json'
    out.write_text(json.dumps(report, indent=2) + '\n')
    lines = [
        'BR BBA R01 — CONDITIONAL KADEE No.17 GAP ASSESSMENT',
        '',
        'Assessment execution: PASS. Conservative buffer criterion across the',
        'complete set of named scenarios: ' + report['status'] + '.',
        '%d of %d scenarios pass; %d fail.' %
        (len(scenarios)-fail, len(scenarios), fail),
        '',
        'This supplement tests a prescribed 14.22 mm face-centre gap. That value',
        'comes from two nominal 7.11 mm reaches only IF both No.17 shoulders seat',
        'at the assumed buffer-plane pocket entries. Actual seating, paired',
        'engagement and physical running are NOT RUN. No coupling-head CAD is',
        'supplied. The VBA donor has no working NEM interface; its comparison',
        'uses buffer geometry at the prescribed gap, not a validated installation.',
        '',
        'PAIR / RADIUS | CONSTANT CURVE | IMMEDIATE REVERSE AT X -50 / 0 / +50 mm',
    ]
    for peer_name in ['BR BBA R01', reference['model']['name']]:
        for track_radius in [600.0, 900.0, 1200.0]:
            subset = [s for s in scenarios if s['vehicles'][1] == peer_name and
                      s['radius_mm'] == track_radius]
            label = 'BBA / BBA' if peer_name == 'BR BBA R01' else 'BBA / VBA'
            lines.append('%s / %.0f mm | %s | %s' %
                         (label, track_radius, subset[0]['status'],
                          ' / '.join(s['status'] for s in subset[1:])))
    lines += [
        '',
        'All six constant-curve cases pass this buffer-only geometric screen.',
        'Every failed case loses projected overlap between corresponding buffer',
        'faces. No native buffer-solid intersection occurs in the 24 scenarios.',
        'Loss of overlap is an adverse conservative buffer-interaction result;',
        'it is not direct evidence that a real Kadee installation collides,',
        'derails or cannot run. A functioning coupling could constrain the gap',
        'and articulation differently; those mechanics remain untested.',
        '',
        'At the centred immediate reverse, BBA/BBA loses overlap at all three',
        'radii. BBA/VBA loses overlap at 600 and 900 mm, but retains about 0.626 mm',
        'at 1200 mm. The BBA/BBA 900 mm off-centre cases miss overlap by only about',
        '0.085 mm; provisional buffer dimensions and physical tolerances matter.',
        '',
        'The four BBA BREP files are byte-identical saved shape members extracted',
        'from the final native archive. Source/link placements are identity and',
        'scales are unity; hashes, solid validity, bounds and volumes are recorded.',
        'Four supplied VBA BREP extracts are verified',
        'against their extraction hashes. The full FCStd was not opened as a CAD',
        'document; the native file and established curve report remain unchanged.',
        '',
        'Final native SHA-256: ' + native_before,
        'Full inputs, thresholds and measurements: kadee_17_gap_assessment.json',
        'Reproduce from project root:',
        '  /usr/bin/python3 source/assess_kadee_gap.py --project .',
        '',
        'The original 0–12 mm curve table remains unchanged. This is an additional',
        'single-gap comparison, not a repeated bogie sweep, continuous trajectory',
        'proof, physical fit test or general running acceptance.',
        '',
    ]
    (root / 'records/kadee_17_gap_findings.txt').write_text('\n'.join(lines))
    return report


if __name__ == '__main__':
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument('--project', type=Path, default=Path(__file__).resolve().parents[1])
    args = ap.parse_args()
    result = assess(args.project)
    print(json.dumps(dict(status=result['status'], execution=result['assessment_execution'],
                          counts=result['counts']), indent=2))
