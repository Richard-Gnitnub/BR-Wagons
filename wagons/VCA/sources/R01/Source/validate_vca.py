"""Independent saved-document checks for VCA R01.

Run with stock FreeCAD's Python modules, for example::

    QT_QPA_PLATFORM=offscreen /usr/bin/python3 source/validate_vca.py

Adapted from the VDA R01 verification method, with independent VCA dimensions,
measurements and same-document restoration of every tested control.
No builder or project geometry module is imported. The master is opened read-only
in practice: save/reopen trials go to --work, and its SHA-256 is checked at exit.
The checks concern CAD geometry only. Printing, slicing, bearing fit, cure and
running trials remain NOT RUN. Wheel/flange envelopes are explicitly assumed.
"""
import argparse
import collections
import hashlib
import itertools
import json
import math
import os
from pathlib import Path
import sys
import time
import traceback

os.environ.setdefault('QT_QPA_PLATFORM', 'offscreen')
sys.path.insert(0, '/usr/lib/freecad-python3/lib')
import FreeCAD as App
import Part

V = App.Vector
ROOT = Path(__file__).resolve().parents[1]
TOL = 1e-5
COLLISION_VOLUME_TOL = 1e-5


def sha256(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def bb(shape):
    # Analytic bounds do not depend on saved presentation tessellation caches.
    b = shape.optimalBoundingBox(False, False)
    return [b.XMin, b.YMin, b.ZMin, b.XMax, b.YMax, b.ZMax]


def number(sheet, alias):
    q = getattr(sheet, alias)
    return float(q.Value if hasattr(q, 'Value') else q)


def state_errors(doc):
    return [{'object': o.Name, 'state': list(o.State), 'status': o.getStatusString()}
            for o in doc.Objects if {'Invalid', 'Error'}.intersection(o.State)]


def shape_record(obj):
    s = obj.Shape
    return dict(object_name=obj.Name, type_id=obj.TypeId, null=s.isNull(),
                valid=False if s.isNull() else s.isValid(), solids=len(s.Solids),
                volume_mm3=0.0 if s.isNull() else s.Volume,
                bbox_mm=None if s.isNull() else bb(s))


def physical_rows(manifest):
    return [r for r in manifest['parts'] if not r.get('coupon')]


def manifest_geometry_hash(manifest):
    payload = {'rows': manifest['rows'], 'components': [
        {k: r[k] for k in ('id', 'object_name', 'volume_mm3', 'bbox')}
        for r in manifest['parts']+manifest.get('references', [])]}
    return hashlib.sha256(json.dumps(payload, sort_keys=True).encode()).hexdigest()


def snapshot(doc, rows):
    return {r['id']: shape_record(doc.getObject(r['object_name'])) for r in rows}


def stable(a, b, tol=TOL, bbox_tol=None):
    bbox_tol = tol if bbox_tol is None else bbox_tol
    failures = []
    for ident in a:
        x, y = a[ident], b.get(ident)
        if not y:
            failures.append({'id': ident, 'reason': 'missing'})
            continue
        dv = y['volume_mm3'] - x['volume_mm3']
        db = max(abs(p-q) for p, q in zip(x['bbox_mm'], y['bbox_mm']))
        if abs(dv) > max(tol, abs(x['volume_mm3'])*1e-9) or db > bbox_tol:
            failures.append({'id': ident, 'volume_delta_mm3': dv, 'max_bbox_delta_mm': db})
    return failures


def overlap_boxes(a, b, tolerance=1e-7):
    return all(min(a[i+3], b[i+3])-max(a[i], b[i]) > tolerance for i in range(3))


def box_distance(a, b):
    return math.sqrt(sum(max(a[i]-b[i+3], b[i]-a[i+3], 0.0)**2 for i in range(3)))


def line_intervals(shape, start, finish, axis):
    common = shape.common(Part.makeLine(V(*start), V(*finish)))
    intervals = []
    for edge in common.Edges:
        coords = [getattr(v.Point, axis) for v in edge.Vertexes]
        if coords:
            intervals.append([min(coords), max(coords)])
    intervals.sort()
    merged = []
    for low, high in intervals:
        if merged and low <= merged[-1][1] + 1e-7:
            merged[-1][1] = max(merged[-1][1], high)
        else:
            merged.append([low, high])
    return merged


def gap_containing(intervals, coordinate):
    for a, b in zip(intervals, intervals[1:]):
        if a[1]-TOL <= coordinate <= b[0]+TOL:
            return dict(start=a[1], finish=b[0], width=b[0]-a[1], centre=(a[1]+b[0])/2)
    raise RuntimeError('Expected open interval was absent: %s at %s' % (intervals, coordinate))


def cylinder_surfaces(shape, axis, radius=None):
    result = []
    for face in shape.Faces:
        surf = face.Surface
        if not isinstance(surf, Part.Cylinder):
            continue
        a = surf.Axis
        if abs(abs(getattr(a, axis))-1.0) > 1e-6:
            continue
        if radius is not None and abs(surf.Radius-radius) > TOL:
            continue
        c = surf.Center
        row = dict(radius=surf.Radius, centre=[c.x, c.y, c.z], area=face.Area)
        if not any(abs(x['radius']-row['radius']) < TOL and
                   max(abs(p-q) for p, q in zip(x['centre'], row['centre'])) < TOL
                   for x in result):
            result.append(row)
    return result


def link_audit(doc, rows):
    result, failures = [], []
    explosion = number(doc.getObject('Parameters'), 'Explode')
    for r in rows:
        source = doc.getObject(r['object_name'])
        links = [o for o in doc.Objects if o.TypeId == 'App::Link' and o.LinkedObject == source]
        expected_names = {'Assembled_'+r['id'], 'Exploded_'+r['id']}
        record = dict(id=r['id'], source=source.Name, links=[])
        if len(links) != 2 or {o.Name for o in links} != expected_names:
            failures.append({'id': r['id'], 'reason': 'Expected exactly the assembled and exploded links',
                             'actual_links': [o.Name for o in links]})
        for link in links:
            offset = link.LinkPlacement.Base
            intended_offset = ([0.0, 0.0, 0.0] if link.Name.startswith('Assembled_')
                               else [float(v)*explosion for v in r.get('explode', [0, 0, 0])])
            placement_delta = max(abs(a-b) for a, b in zip(
                [offset.x, offset.y, offset.z], intended_offset))
            delta = [offset.x, offset.y, offset.z]*2
            source_bb = bb(source.Shape)
            expected = [a+b for a, b in zip(source_bb, delta)]
            actual = bb(link.Shape)
            volume_delta = link.Shape.Volume-source.Shape.Volume
            bbox_delta = max(abs(a-b) for a, b in zip(expected, actual))
            good = (abs(volume_delta) <= max(TOL, source.Shape.Volume*1e-9)
                    and bbox_delta <= TOL and placement_delta <= TOL)
            record['links'].append(dict(name=link.Name, volume_delta_mm3=volume_delta,
                                         max_bbox_delta_mm=bbox_delta, offset_mm=delta[:3],
                                         intended_offset_mm=intended_offset,
                                         placement_delta_mm=placement_delta, follows_source=good))
            if not good:
                failures.append({'id': r['id'], 'link': link.Name, 'reason': 'Linked shape differs from source plus placement',
                                 'volume_delta_mm3': volume_delta, 'max_bbox_delta_mm': bbox_delta})
        result.append(record)
    return result, failures


class Validator:
    def __init__(self, args):
        self.args = args
        self.master = args.master.resolve()
        self.manifest_path = args.manifest.resolve()
        self.manifest = json.loads(self.manifest_path.read_text())
        self.rows = physical_rows(self.manifest)
        self.all_rows = self.manifest['parts'] + self.manifest.get('references', [])
        self.link_rows = [r for r in self.all_rows if not r.get('coupon')]
        self.report = dict(schema='VCA-independent-verification-1', phase=args.phase,
                           started_utc=time.strftime('%Y-%m-%dT%H:%M:%SZ', time.gmtime()),
                           master=str(self.master), master_sha256=sha256(self.master),
                           manifest_sha256=sha256(self.manifest_path),
                           manifest_geometry_sha256=manifest_geometry_hash(self.manifest),
                           validator_sha256=sha256(__file__), runtime=App.Version(), occ=Part.OCC_VERSION,
                           method='Stock FreeCAD and Part only; no builder imports; saved solids measured directly.',
                           checks=[], details={}, gui_inspection={'status': 'NOT RUN', 'scope': 'This script is headless; actual GUI inspection has a separate record.'}, physical_trials={'status': 'NOT RUN', 'scope': [
                               'Slicer layer/support inspection', 'Physical resin and FDM prints',
                               'Cure and dimensional compensation', 'Actual bearing and wheel measurements',
                               'Bearing press fit and axle endplay', 'Rolling, curve and coupling trials']})
        self.work = args.work.resolve()
        self.work.mkdir(parents=True, exist_ok=True)

    def save_report(self):
        self.report['status'] = 'FAIL' if any(c['status'] == 'FAIL' for c in self.report['checks']) else 'PASS'
        self.args.report.parent.mkdir(parents=True, exist_ok=True)
        self.args.report.write_text(json.dumps(self.report, indent=2))

    def check(self, name, passed, **details):
        row = dict(name=name, status='PASS' if passed else 'FAIL', **details)
        self.report['checks'].append(row)
        print(row['status'], name, flush=True)
        self.save_report()
        return passed

    def close(self, doc):
        if doc and doc.Name in App.listDocuments():
            App.closeDocument(doc.Name)

    def open(self, path=None):
        path = path or self.master
        print('OPEN', path, flush=True)
        return App.openDocument(str(path))

    def audit_shapes(self, doc, context):
        records = snapshot(doc, self.all_rows)
        failures = [dict(id=k, **v) for k, v in records.items()
                    if v['null'] or not v['valid'] or v['solids'] != 1]
        self.check(context+' single valid solids', not failures, component_count=len(records), failures=failures)
        errors = state_errors(doc)
        self.check(context+' feature states', not errors, errors=errors)
        links, failures = link_audit(doc, self.link_rows)
        self.check(context+' assembled and exploded links', not failures,
                   linked_component_count=len(links), failures=failures)
        self.report['details'][context+'_links'] = links
        return records

    def base(self):
        d = self.open()
        before = self.audit_shapes(d, 'Saved master')
        self.compare_manifest(before)

        sketches = [o for o in d.Objects if o.TypeId == 'Sketcher::SketchObject']
        unconstrained = [o.Name for o in sketches if not o.FullyConstrained]
        self.check('Native sketches fully constrained', not unconstrained, count=len(sketches),
                   unconstrained=unconstrained)
        custom = [dict(name=o.Name, type_id=o.TypeId) for o in d.Objects
                  if 'Python' in o.TypeId or getattr(o, 'Proxy', None) is not None]
        frozen = [r['id'] for r in self.all_rows
                  if d.getObject(r['object_name']).TypeId in ('Part::Feature', 'PartDesign::Feature')]
        external = []
        for o in d.Objects:
            if o.TypeId == 'App::Link' and o.LinkedObject is not None and o.LinkedObject.Document != d:
                external.append(o.Name)
        self.check('Self-contained native construction', not custom and not frozen and not external,
                   custom_proxies=custom, bare_frozen_print_objects=frozen, external_links=external,
                   object_type_counts=dict(collections.Counter(o.TypeId for o in d.Objects)))
        context = 'Ordinary recompute' if self.args.skip_force_recompute else 'Forced recompute'
        print(context.upper().replace(' ', '_'), len(d.Objects), flush=True)
        started = time.time()
        if not self.args.skip_force_recompute:
            for o in d.Objects:
                o.enforceRecompute()
        d.recompute()
        after = self.audit_shapes(d, context)
        differences = stable(before, after)
        self.check(context+' preserves saved geometry', not differences,
                   elapsed_seconds=time.time()-started, differences=differences,
                   force_all_features=not self.args.skip_force_recompute)
        trial = self.work/'native_recompute_reopen.FCStd'
        d.saveAs(str(trial))
        self.close(d)
        d = self.open(trial)
        d.recompute()
        reopened = self.audit_shapes(d, 'Saved copy reopened')
        differences = stable(after, reopened)
        self.check('Save close reopen preserves geometry', not differences, differences=differences,
                   trial_file=str(trial))
        self.report['details']['baseline_components'] = reopened
        self.geometry(d)
        self.close(d)

    def compare_manifest(self, actual):
        manifest_geometry = {r['id']: dict(volume_mm3=r['volume_mm3'], bbox_mm=r['bbox'])
                             for r in self.all_rows}
        manifest_differences = stable(manifest_geometry, actual, bbox_tol=0.001)
        bounds_deltas = {k: max(abs(a-b) for a, b in zip(manifest_geometry[k]['bbox_mm'], v['bbox_mm']))
                         for k, v in actual.items()}
        self.check('Final master geometry matches export manifest using analytic bounds', not manifest_differences,
                   component_count=len(actual), differences=manifest_differences,
                   maximum_manifest_bound_delta_mm=max(bounds_deltas.values()),
                   per_component_bound_delta_mm=bounds_deltas, bounds_tolerance_mm=0.001,
                   volume_tolerance_mm3=TOL,
                   method='Actual solids use optimalBoundingBox(False,False). Manifest boxes may retain prior triangulation; allow 1 micrometre only for this local comparison, not for dimensions or collisions.')

    def geometry(self, d):
        p = d.getObject('Parameters')
        body, roof = d.getObject('VCA_BodyShell').Shape, d.getObject('VCA_RemovableRoof').Shape
        floor = d.getObject('FloorAndPipeSeats').Shape
        datums = []
        def datum(name, measured, expected, method, tolerance=TOL):
            datums.append(dict(name=name, measured_mm=measured, expected_mm=expected,
                               delta_mm=measured-expected, tolerance_mm=tolerance, method=method,
                               status='PASS' if abs(measured-expected) <= tolerance else 'FAIL'))
        hs = [d.getObject('Headstock'+tag).Shape for tag in 'AB']
        headstock_planes = []
        for sh in hs:
            headstock_planes.append([face.CenterOfMass.x for face in sh.Faces
                                     if isinstance(face.Surface, Part.Plane) and face.Area > 1.0
                                     and abs(face.normalAt(0, 0).x) > 0.999999])
        datum('Over headstock structural planes', max(headstock_planes[1])-min(headstock_planes[0]), 10211/76.2,
              'Opposed final-solid structural planar faces over 1 mm²; small fixing caps excluded from the datum')
        buffers = [d.getObject(r['object_name']).Shape for r in self.rows if r['id'].startswith('Hydraulic_Buffer_')]
        datum('Over buffers', max(bb(s)[3] for s in buffers)-min(bb(s)[0] for s in buffers), 11251/76.2,
              'Extreme convex faces of all four final buffer solids')
        bearing_axes = []
        for r in self.rows:
            if r['id'].startswith('Bearing_Block_'):
                faces = cylinder_surfaces(d.getObject(r['object_name']).Shape, 'y', 2.15/2)
                if not faces:
                    raise RuntimeError('Bearing cup cylindrical surface not found in '+r['id'])
                bearing_axes.append(faces[0]['centre'])
        xs = sorted(set(round(c[0], 8) for c in bearing_axes))
        datum('Wheelbase', xs[-1]-xs[0], 6325/76.2, 'Centres of final bearing-cup cylindrical faces')
        datum('Floor height', bb(floor)[5], 1194/76.2, 'Highest plane of final structural floor')
        datum('Roof crown above rail', bb(roof)[5], 3746/76.2, 'Highest surface of final roof solid')
        datum('Overall roof width', bb(roof)[4]-bb(roof)[1], 2692/76.2, 'Lateral extrema of final roof solid')
        buffer_centres = []
        for sh in buffers:
            faces = cylinder_surfaces(sh, 'x', 457/76.2/2)
            if not faces:
                raise RuntimeError('Buffer head cylindrical surface not found')
            buffer_centres.append(faces[0]['centre'])
        datum('Buffer centre height', sum(c[2] for c in buffer_centres)/4, 1054/76.2,
              'Axes of four final buffer-head cylinders')
        datum('Buffer centre spacing', max(c[1] for c in buffer_centres)-min(c[1] for c in buffer_centres), 1714/76.2,
              'Transverse axes of final buffer-head cylinders')
        datum('Buffer head diameter', 2*cylinder_surfaces(buffers[0], 'x', 457/76.2/2)[0]['radius'], 457/76.2,
              'Final head cylindrical face, not the parameter cell')
        metrics = self.edit_metrics(d)
        datum('Closed-door outer division span', metrics['door_span_mm'],
              4876/76.2+2*number(p, 'DoorOverlap'),
              'Final-solid outer groove centres include the recorded estimated overlap at both outer edges')
        datum('Doorway width represented by the closed leaves',
              metrics['door_span_mm']-2*number(p, 'DoorOverlap'), 4876/76.2,
              'Measured closed-door division span minus the explicit estimated overlaps; the cosmetic doors do not open')
        datum('Doorway height represented by the meeting seam',
              metrics['door_seam_height_mm']+0.32, 1994/76.2,
              'Final-solid central seam opening plus its deliberate 0.16 mm top and bottom end margins; not a physical open aperture')
        nominal_wheels = [o for o in d.Objects if o.Name.startswith('BoughtWheel')]
        wheel_radii = [cylinder_surfaces(o.Shape, 'y')[0]['radius'] for o in nominal_wheels]
        datum('Nominal model wheel envelope', 2*sum(wheel_radii)/len(wheel_radii), 12.5,
              'Saved bought-envelope cylindrical surfaces; documented 952/76.2 = 12.493438 mm, rounded by +0.006562 mm for the candidate wheel. Actual wheelset remains unmeasured')
        self.report['details']['principal_datums'] = datums
        self.check('Principal dimensions from actual geometry', all(r['status'] == 'PASS' for r in datums),
                   dimensions=datums)
        dist = metrics['roof_body_clearance_mm']
        self.check('Roof to body minimum clearance', abs(dist-number(p, 'JointClearance')) <= TOL,
                   actual_mm=dist, expected_mm=number(p, 'JointClearance'),
                   method='OpenCascade exact minimum distance between final solids')
        bcentres = {(round(c['centre'][0], 6), round(c['centre'][1], 6))
                    for c in cylinder_surfaces(body, 'z', 0.9)}
        fcentres = {(round(c['centre'][0], 6), round(c['centre'][1], 6))
                    for c in cylinder_surfaces(floor, 'z', 0.9)}
        expected = {(a*54.0, b*12.6) for a in (-1, 1) for b in (-1, 1)}
        self.check('Four body-floor screw holes share axes', expected.issubset(bcentres) and expected.issubset(fcentres),
                   body_centres_mm=sorted(bcentres), floor_centres_mm=sorted(fcentres),
                   expected_centres_mm=sorted(expected), nominal_diameter_mm=1.8,
                   physical_hardware_fit='NOT RUN')
        self.critical_spot_checks(d, metrics)
        self.report['details']['internal_dimensions_scope'] = {
            'documented_inside_length_mm': 9766/76.2,
            'documented_inside_width_mm': 2520/76.2,
            'status': 'NOT APPLICABLE',
            'reason': 'The delivered shell is an external appearance model with manufacturing wall thickness and captive-nut feet. These prototype cargo-space dimensions are recorded as evidence, not claimed as reproduced internal clearances.'}

    def critical_spot_checks(self, d, metrics=None):
        p = d.getObject('Parameters')
        body, roof = d.getObject('VCA_BodyShell').Shape, d.getObject('VCA_RemovableRoof').Shape
        metrics = metrics if metrics is not None else self.edit_metrics(d)
        roof_section = line_intervals(roof, (0, 0, 45), (0, 0, 51), 'z')
        roof_wall = max(b-a for a, b in roof_section)
        pocket = gap_containing(line_intervals(body, (54, 9.6, number(p, 'FloorHeight')+2),
                                              (54, 15.6, number(p, 'FloorHeight')+2), 'y'), 12.6)
        peg = cylinder_surfaces(d.getObject('HydraulicBufferAL').Shape, 'x', 0.55)[0]['radius']
        socket = cylinder_surfaces(d.getObject('HeadstockA').Shape, 'x', 0.70)[0]['radius']
        rotor = d.getObject('DiscBrakeAssemblyA').Shape
        hole_radius = cylinder_surfaces(rotor, 'y', 1.70)[0]['radius']
        flange_seat_radius = cylinder_surfaces(d.getObject('BearingBlockAL').Shape, 'y', 1.60)[0]['radius']
        rotor_inner_planes = []
        for face in rotor.Faces:
            if isinstance(face.Surface, Part.Plane):
                normal = face.normalAt(0, 0)
                if abs(normal.y) > 0.999999 and face.Area > 20 and 9 < face.CenterOfMass.y < 11:
                    rotor_inner_planes.append(face.CenterOfMass.y)
        rotor_plane = min(rotor_inner_planes)
        values = [
            ('Plain fixed-panel shell wall', metrics['wall_section_mm'], number(p, 'WallThickness'),
             'Final body intersection at X50.333, Z floor+10.123; clear of seams, ribs and fixing heads'),
            ('Remaining substrate behind sliding well', metrics['well_substrate_mm'],
             number(p, 'WallThickness')+number(p, 'DoorProjection')-number(p, 'LatchWellDepth'),
             'Final body line across first left-side well back near its upper edge, clear of operating fittings'),
            ('Radial roof wall at crown', roof_wall, 0.8, 'Final roof intersection at X0,Y0'),
            ('Roof minimum mating clearance', metrics['roof_body_clearance_mm'], 0.15, 'Exact final-solid minimum distance'),
            ('Buffer peg/socket radial clearance', socket-peg, 0.15, 'Final cylindrical socket and peg radii'),
            ('Captive nut per-flat allowance', (pocket['width']-3.2)/2, 0.15,
             'Final hex pocket flat-to-flat opening versus nominal 3.2 mm bought nut'),
            ('Static rotor to assumed rotating wheel gap', rotor_plane-9.75,
             number(p, 'DiscCentreY')-number(p, 'DiscThickness')/2-9.75,
             'Final rotor inner planar face versus assumed bought wheel outer plane Y9.75'),
            ('Rotor bore to nominal bearing-flange radial allowance', hole_radius-flange_seat_radius, 0.10,
             'Final rotor bore radius versus model bearing-flange seat radius; actual bought flange unmeasured'),
        ]
        records = [dict(feature=name, measured_mm=value, expected_mm=expected, tolerance_mm=TOL, method=method,
                        status='PASS' if abs(value-expected) <= TOL else 'FAIL')
                   for name, value, expected, method in values]
        self.report['details']['critical_spot_checks'] = records
        self.check('Critical sections and interface spot checks', all(r['status'] == 'PASS' for r in records),
                   checks=records, scope='Selected critical positions only; not a global wall-thickness or manufacturing capability audit.',
                   physical_fit='NOT RUN')

    def collisions(self):
        d = self.open()
        objects = [(r['id'], d.getObject(r['object_name']).Shape) for r in self.rows]
        boxes = {ident: bb(s) for ident, s in objects}
        failures, checked = [], 0
        pairs = list(itertools.combinations(objects, 2))
        for ((aid, a), (bid, b)) in pairs:
            if not overlap_boxes(boxes[aid], boxes[bid]):
                continue
            checked += 1
            print('COMMON', aid, bid, flush=True)
            volume = a.common(b).Volume
            if volume > COLLISION_VOLUME_TOL:
                failures.append(dict(a=aid, b=bid, overlap_mm3=volume))
        self.check('Physical component pairs do not overlap', not failures, total_pairs=len(pairs),
                   exact_boolean_pairs=checked, bbox_rejected_pairs=len(pairs)-checked,
                   tolerance_mm3=COLLISION_VOLUME_TOL, failures=failures,
                   scope='Physical printable components only. Coupons and bought reference symbols excluded; face contacts allowed.')
        self.wheel_envelopes(d, objects, boxes)
        self.fastener_envelopes(d, objects, boxes)
        self.close(d)

    def fastener_envelopes(self, d, objects, boxes):
        floor = d.getObject('FloorAndPipeSeats').Shape
        counterbores = {}
        for face in floor.Faces:
            s = face.Surface
            if (isinstance(s, Part.Cylinder) and abs(abs(s.Axis.z)-1) < TOL and
                    abs(s.Radius-1.7) < TOL):
                key = (round(s.Center.x, 6), round(s.Center.y, 6))
                counterbores[key] = max(counterbores.get(key, -1e10), face.BoundBox.ZMax)
        floor_top = bb(floor)[5]
        bearing_hole_radius = number(d.getObject('Parameters'), 'BearingMountClearance')/2
        holes = {(round(r['centre'][0], 6), round(r['centre'][1], 6))
                 for r in cylinder_surfaces(floor, 'z', bearing_hole_radius)}
        bearing_holes = holes-set(counterbores)
        envelopes = []
        for i, ((x, y), ztop) in enumerate(sorted(counterbores.items())):
            envelopes.append(('Body cap '+str(i+1), x, y, ztop-1.6,
                              Part.makeCylinder(1.5, 1.6, V(x, y, ztop-1.6))))
        for i, (x, y) in enumerate(sorted(bearing_holes)):
            envelopes.append(('Bearing cap '+str(i+1), x, y, floor_top,
                              Part.makeCylinder(1.5, 1.6, V(x, y, floor_top))))
        records = []
        for name, x, y, z, envelope in envelopes:
            hits = []
            eb = bb(envelope)
            suspension_distance = None
            for ident, shape in sorted(objects, key=lambda item: box_distance(eb, boxes[item[0]])):
                if overlap_boxes(eb, boxes[ident]):
                    overlap = envelope.common(shape).Volume
                    if overlap > COLLISION_VOLUME_TOL:
                        hits.append(dict(component=ident, overlap_mm3=overlap))
                if name.startswith('Body') and ident.startswith('Suspension_') and box_distance(eb, boxes[ident]) < 3:
                    distance = envelope.distToShape(shape)[0]
                    suspension_distance = distance if suspension_distance is None else min(suspension_distance, distance)
            records.append(dict(envelope=name, centre_xy_mm=[x, y], base_z_mm=z,
                                head_diameter_mm=3, head_height_mm=1.6,
                                intersections=hits, nearest_suspension_mm=suspension_distance))
        self.check('Eight nominal bought cap heads clear physical components',
                   len(counterbores) == 4 and len(bearing_holes) == 4 and all(not r['intersections'] for r in records),
                   body_head_count=len(counterbores), bearing_head_count=len(bearing_holes), results=records,
                   method='Cylindrical bought-head envelopes located from final floor bore axes and counterbore roof planes; continuous solid intersection test.',
                   limitation='Nominal Ø3×1.6 mm cap heads. Actual hardware tolerances, screw lengths, physical tool access and assembly trials NOT RUN.')
        access = []
        crown = number(d.getObject('Parameters'), 'RoofCrown')
        for name, x, y, z, envelope in envelopes:
            above = name.startswith('Bearing')
            start = z+1.6 if above else z-12.0
            height = crown+5-start if above else 12.0
            tool = Part.makeCylinder(1.0, height, V(x, y, start))
            tb = bb(tool)
            hits = []
            for ident, shape in objects:
                if above and ident == '02_VCA_Roof':
                    continue
                if not overlap_boxes(tb, boxes[ident]):
                    continue
                volume = tool.common(shape).Volume
                if volume > COLLISION_VOLUME_TOL:
                    hits.append(dict(component=ident, overlap_mm3=volume))
            access.append(dict(fastener=name, approach='above after roof removal' if above else 'below',
                               shaft_diameter_mm=2.0, travel_mm=height, intersections=hits))
        self.check('Nominal straight screwdriver access to eight fixings',
                   len(access) == 8 and all(not r['intersections'] for r in access), results=access,
                   method='Continuous cylindrical Ø2 mm tool-shaft envelope along each screw axis, tested against final printable solids. Roof excluded for carrier screws.',
                   limitation='Actual driver shaft, bit and screw recess have not been measured. Hand clearance, working screw lengths and physical assembly remain NOT RUN.')

    def wheel_envelopes(self, d, objects, boxes):
        p = d.getObject('Parameters')
        wheel_diameter = number(p, 'WheelDiameter')
        axle_length = number(p, 'AxleLength')
        axle_diameter = number(p, 'AxleDiameter')
        axes = []
        for r in self.rows:
            if r['id'].startswith('Bearing_Block_'):
                axes.extend(cylinder_surfaces(d.getObject(r['object_name']).Shape, 'y', 2.15/2))
        positions = sorted(set((round(r['centre'][0], 8), round(r['centre'][2], 8)) for r in axes))
        envs = []
        for i, (x, z) in enumerate(positions):
            envs.append(('Axle_'+str(i), 'shaft', Part.makeCylinder(axle_diameter/2, axle_length,
                         V(x, -axle_length/2, z), V(0, 1, 0))))
            for side in (-1, 1):
                y = 7.25 if side > 0 else -9.75
                fy = 7.25 if side > 0 else -7.85
                envs.append(('Wheel_%s_%s' % (i, side), 'wheel', Part.makeCylinder(wheel_diameter/2, 2.5, V(x, y, z), V(0, 1, 0))))
                envs.append(('Flange_%s_%s' % (i, side), 'flange', Part.makeCylinder(wheel_diameter/2+0.6, 0.6, V(x, fy, z), V(0, 1, 0))))
        results, failures = [], []
        for name, kind, envelope in envs:
            eb = bb(envelope)
            nearest, near_part = float('inf'), None
            hits = []
            for ident, shape in sorted(objects, key=lambda item: box_distance(eb, boxes[item[0]])):
                if overlap_boxes(eb, boxes[ident]):
                    vol = envelope.common(shape).Volume
                    if vol > COLLISION_VOLUME_TOL:
                        hits.append(dict(part=ident, overlap_mm3=vol))
                if box_distance(eb, boxes[ident]) <= nearest+TOL:
                    distance = envelope.distToShape(shape)[0]
                    if distance < nearest:
                        nearest, near_part = distance, ident
            result = dict(envelope=name, kind=kind, nearest_mm=nearest, nearest_component=near_part, intersections=hits)
            results.append(result)
            if hits:
                failures.append(result)
        self.report['details']['running_envelopes'] = results
        self.check('Assumed wheel axle and flange envelopes are clear', not failures, failures=failures,
                   assumptions=dict(wheel_diameter_mm=wheel_diameter, axle_length_mm=axle_length, shaft_diameter_mm=axle_diameter,
                                    wheel_width_mm=2.5, wheel_back_to_back_mm=14.5, flange_radial_addition_mm=0.6,
                                    flange_thickness_mm=0.6),
                   limitation='12.5 mm wheel diameter and 26 mm axle length are nominal candidates. Flange profile, back-to-back and pinpoint taper have not been measured. This is an assumed envelope check, not a physical running test or a complete wheel standard.')
        insertion = []
        for tag, (x, z) in zip('AB', positions):
            # Equivalent relative motion: keep the brake pack fixed and sweep
            # the complete nominal shaft down into its upward-opening slot.
            # In assembly the brake pack rises from below around that shaft.
            lower = Part.makeCylinder(axle_diameter/2, axle_length, V(x, -axle_length/2, z), V(0, 1, 0))
            upper = Part.makeCylinder(axle_diameter/2, axle_length, V(x, -axle_length/2, z+12), V(0, 1, 0))
            middle = Part.makeBox(axle_diameter, axle_length, 12.0,
                                  V(x-axle_diameter/2, -axle_length/2, z))
            swept = lower.fuse(middle).fuse(upper)
            pack = d.getObject('DiscBrakeAssembly'+tag).Shape
            overlap = swept.common(pack).Volume
            clearance = swept.distToShape(pack)[0]
            insertion.append(dict(brake_pack=tag, shaft_diameter_mm=axle_diameter, travel_mm=12,
                                  overlap_mm3=overlap, minimum_slot_clearance_mm=clearance,
                                  status='PASS' if overlap <= COLLISION_VOLUME_TOL else 'FAIL'))
        self.check('Brake-pack-only nominal axle entry paths are clear',
                   all(r['status'] == 'PASS' for r in insertion), results=insertion,
                   method='Continuous analytic swept cylinder, not sampled positions.',
                   assembly_sequence='Install wheelsets and bearings first; raise slotted brake packs from below; attach floor pads with removable tacks. Detach packs before servicing wheelsets.',
                   limitation='Checks only nominal shaft against brake pack during that relative motion. Actual shaft, bearing, adhesive and physical installation/removal trials NOT RUN.')
        self.wheelset_service_paths(d, objects, boxes, positions)

    def wheelset_service_paths(self, d, objects, boxes, positions):
        """Conservative continuous downward removal after undoing fixings.

        Cylinder-plus-box capsules are exact vertical sweeps of the assumed
        rotating envelopes. Each carrier uses a swept bounding prism, which is
        larger than its real material. A clear conservative envelope proves the
        enclosed geometry clears; a collision would require a more exact check.
        """
        p = d.getObject('Parameters')
        travel = 16.0
        length = number(p, 'AxleLength')
        shaft_r = number(p, 'AxleDiameter')/2
        wheel_r = number(p, 'WheelDiameter')/2

        def cylinder_sweep(x, y, z, radius, width):
            upper = Part.makeCylinder(radius, width, V(x, y, z), V(0, 1, 0))
            lower = Part.makeCylinder(radius, width, V(x, y, z-travel), V(0, 1, 0))
            bridge = Part.makeBox(2*radius, width, travel, V(x-radius, y, z-travel))
            return upper.fuse(bridge).fuse(lower)

        results = []
        for tag, (x, z) in zip('AB', positions):
            moving_ids = {'Bearing_Block_'+tag+'L', 'Bearing_Block_'+tag+'R'}
            detached_ids = {'Disc_Brakes_'+tag}
            sweeps = [('shaft', cylinder_sweep(x, -length/2, z, shaft_r, length))]
            for side in (-1, 1):
                y = 7.25 if side > 0 else -9.75
                fy = 7.25 if side > 0 else -7.85
                sweeps.append(('wheel '+str(side), cylinder_sweep(x, y, z, wheel_r, 2.5)))
                sweeps.append(('flange '+str(side), cylinder_sweep(x, fy, z, wheel_r+0.6, 0.6)))
            for ident in sorted(moving_ids):
                b = boxes[ident]
                sweeps.append((ident+' conservative prism', Part.makeBox(
                    b[3]-b[0], b[4]-b[1], b[5]-b[2]+travel, V(b[0], b[1], b[2]-travel))))
            hits = []
            tested = 0
            for sweep_name, sweep in sweeps:
                sb = bb(sweep)
                for ident, shape in objects:
                    if ident in moving_ids or ident in detached_ids or not overlap_boxes(sb, boxes[ident]):
                        continue
                    tested += 1
                    volume = sweep.common(shape).Volume
                    if volume > COLLISION_VOLUME_TOL:
                        hits.append(dict(swept_component=sweep_name, obstacle=ident, overlap_mm3=volume))
            results.append(dict(axle=tag, downward_travel_mm=travel, moving_parts=sorted(moving_ids),
                                detach_first=sorted(detached_ids), exact_boolean_pairs=tested,
                                intersections=hits, status='PASS' if not hits else 'FAIL'))
        self.check('Continuous nominal wheelset and carrier removal paths',
                   all(r['status'] == 'PASS' for r in results), results=results,
                   method='Continuous analytic sweeps of assumed wheels, flanges and shaft plus larger-than-part carrier bounding prisms. No sampling of intermediate positions.',
                   sequence='Lift roof for screw access; detach the cosmetic disc unit; undo both bearing-carrier screws; lower the complete wheelset with both carriers. Reverse the path to install.',
                   limitation='Bought bearings, pinpoint shape, screw lengths, wires, glue and physical hand/tool manipulation remain unmeasured or NOT RUN. Coupling and hose reference symbols are not working hardware.')

    def edit_metrics(self, d, requested=None):
        """Measure requested final-solid sections without unrelated repeats.

        A global body/roof distance calculation is expensive because it includes
        every fine fixing face. It is measured for the baseline and for the
        joint-clearance trial, not repeatedly for an unrelated handbrake edit.
        Every restoration still compares all component volumes and bounds and
        checks all assembled/exploded links.
        """
        p = d.getObject('Parameters')
        body, roof = d.getObject('VCA_BodyShell').Shape, d.getObject('VCA_RemovableRoof').Shape
        all_keys = {
            'wall_section_mm', 'well_substrate_mm', 'sliding_well_width_mm',
            'sliding_well_centre_x_mm', 'door_span_mm', 'door_seam_height_mm',
            'roof_eave_z_mm', 'roof_crown_z_mm', 'floor_width_mm',
            'roof_body_clearance_mm', 'handbrake_left_xmax_mm',
            'handbrake_right_bbox_mm', 'handbrake_right_volume_mm3'}
        wanted = all_keys if requested is None else set(requested)
        unknown = wanted-all_keys
        if unknown:
            raise ValueError('Unknown final-solid metric: '+str(sorted(unknown)))
        result = {}
        half = number(p, 'BodyWidth')/2
        floor = number(p, 'FloorHeight')
        projection = number(p, 'DoorProjection')
        door_span = number(p, 'DoorSpan')
        if 'wall_section_mm' in wanted:
            wall = line_intervals(body, (50.333, half-3, floor+10.123),
                                  (50.333, half+1, floor+10.123), 'y')
            result['wall_section_mm'] = max(b-a for a, b in wall)
        well_keys = {'well_substrate_mm', 'sliding_well_width_mm', 'sliding_well_centre_x_mm'}
        if wanted & well_keys:
            wc = -door_span/2+door_span/2*number(p, 'LatchWellOuterFraction')
            wz = floor+number(p, 'LatchWellBottom')+number(p, 'LatchWellHeight')-0.1
            if 'well_substrate_mm' in wanted:
                back = line_intervals(body, (wc, -half-1, wz), (wc, -half+3, wz), 'y')
                result['well_substrate_mm'] = max(b-a for a, b in back)
            if wanted & {'sliding_well_width_mm', 'sliding_well_centre_x_mm'}:
                wy = -half-projection+number(p, 'LatchWellDepth')/2
                well = gap_containing(line_intervals(body, (wc-3, wy, wz), (wc+3, wy, wz), 'x'), wc)
                if 'sliding_well_width_mm' in wanted:
                    result['sliding_well_width_mm'] = well['width']
                if 'sliding_well_centre_x_mm' in wanted:
                    result['sliding_well_centre_x_mm'] = well['centre']
        if wanted & {'door_span_mm', 'door_seam_height_mm'}:
            seam_y = -half-projection+number(p, 'DoorJointDepth')/2
            if 'door_span_mm' in wanted:
                boundaries = []
                for x in [-door_span/2, door_span/2]:
                    segs = line_intervals(body, (x-0.175, seam_y, floor+11.13),
                                          (x+0.175, seam_y, floor+11.13), 'x')
                    boundaries.append(gap_containing(segs, x)['centre'])
                result['door_span_mm'] = boundaries[1]-boundaries[0]
            if 'door_seam_height_mm' in wanted:
                seam = gap_containing(line_intervals(body, (0, seam_y, floor-1),
                                                     (0, seam_y, floor+number(p, 'DoorHeight')+1), 'z'),
                                      floor+number(p, 'DoorHeight')/2)
                result['door_seam_height_mm'] = seam['width']
        if 'roof_eave_z_mm' in wanted:
            y = number(p, 'RoofWidth')/2-number(p, 'RoofHemThickness')/2
            eave = line_intervals(roof, (0, y, 35), (0, y, 52), 'z')
            result['roof_eave_z_mm'] = min(a for a, b in eave)
        if 'roof_crown_z_mm' in wanted:
            result['roof_crown_z_mm'] = bb(roof)[5]
        if 'floor_width_mm' in wanted:
            floor_bb = bb(d.getObject('FloorAndPipeSeats').Shape)
            result['floor_width_mm'] = floor_bb[4]-floor_bb[1]
        if 'roof_body_clearance_mm' in wanted:
            result['roof_body_clearance_mm'] = body.distToShape(roof)[0]
        if 'handbrake_left_xmax_mm' in wanted:
            result['handbrake_left_xmax_mm'] = bb(d.getObject('HandbrakeDetailL').Shape)[3]
        if 'handbrake_right_bbox_mm' in wanted:
            result['handbrake_right_bbox_mm'] = bb(d.getObject('HandbrakeDetailR').Shape)
        if 'handbrake_right_volume_mm3' in wanted:
            result['handbrake_right_volume_mm3'] = d.getObject('HandbrakeDetailR').Shape.Volume
        return result

    def edits(self):
        trials = [
            # Values are increments from the saved baseline. Expected effects
            # come from independent measurement locations, not changed cells.
            ('WallThickness', 0.10, {'wall_section_mm': 0.10, 'well_substrate_mm': 0.10}, ['01_VCA_Body']),
            ('CentralOpening', 0.80, {'door_span_mm': 0.80, 'sliding_well_centre_x_mm': -0.344}, ['01_VCA_Body']),
            ('LatchWellWidth', 0.20, {'sliding_well_width_mm': 0.20}, ['01_VCA_Body']),
            ('RoofRise', 0.10, {'roof_eave_z_mm': -0.10, 'roof_crown_z_mm': 0.0}, ['02_VCA_Roof']),
            ('JointClearance', 0.05, {'roof_body_clearance_mm': 0.05, 'floor_width_mm': -0.10}, ['Structural_Floor', '02_VCA_Roof']),
            ('HandbrakeLengthL', 1.0, {'handbrake_left_xmax_mm': 1.0, 'handbrake_right_volume_mm3': 0.0}, ['Handbrake_L']),
            ('Explode', 0.25, {}, []),
        ]
        if self.args.trial:
            trials = [t for t in trials if t[0] == self.args.trial]
            if not trials:
                raise ValueError('Unknown trial '+self.args.trial)
        records = []
        # All edits take place in a working copy. Restore each parameter in the
        # very document that was edited; opening the pristine master does not
        # count as restoration evidence.
        d = self.open()
        working = self.work/'parameter_trial_copy.FCStd'
        d.saveAs(str(working))
        master_baseline = snapshot(d, self.all_rows)
        for trial_index, (alias, increment, expected_deltas, affected) in enumerate(trials):
            before = snapshot(d, self.all_rows)
            if trial_index == 0:
                self.compare_manifest(before)
            needed_metrics = set(expected_deltas)
            if alias == 'HandbrakeLengthL':
                needed_metrics.add('handbrake_right_bbox_mm')
            old_metrics = self.edit_metrics(d, needed_metrics)
            p = d.getObject('Parameters')
            cell = p.getCellFromAlias(alias)
            old = p.getContents(cell)
            old_value = number(p, alias)
            value = old_value+increment
            print('EDIT_START', alias, old_value, '->', value, flush=True)
            if alias == 'CentralOpening':
                expected_deltas = dict(expected_deltas)
                expected_deltas['sliding_well_centre_x_mm'] = increment/2*(number(p, 'LatchWellOuterFraction')-1)
            p.set(cell, str(value)+('' if alias == 'Explode' else ' mm'))
            started = time.time()
            d.recompute()
            after = self.audit_shapes(d, 'Edit '+alias)
            new_metrics = self.edit_metrics(d, needed_metrics)
            checks = []
            for key, expected in expected_deltas.items():
                delta = new_metrics[key]-old_metrics[key]
                checks.append(dict(measurement=key, before=old_metrics[key], after=new_metrics[key],
                                   delta=delta, expected_delta=expected, tolerance=TOL,
                                   passed=abs(delta-expected) <= TOL))
            changes = {key: after[key]['volume_mm3']-before[key]['volume_mm3'] for key in affected}
            changed = all(abs(v) > TOL for v in changes.values())
            independent_right = True
            if alias == 'HandbrakeLengthL':
                independent_right = max(abs(a-b) for a, b in zip(new_metrics['handbrake_right_bbox_mm'],
                                                                 old_metrics['handbrake_right_bbox_mm'])) <= TOL
            result = dict(parameter=alias, old_cell=old, new_value_mm=value, elapsed_seconds=time.time()-started,
                          measured_changes=checks, affected_volume_deltas_mm3=changes,
                          opposite_handbrake_unchanged=independent_right)
            records.append(result)
            if alias == 'Explode':
                result['new_value_dimensionless'] = result.pop('new_value_mm')
                differences = stable(before, after)
                result['physical_geometry_differences'] = differences
                changed = not differences
                # audit_shapes has already compared both links with source
                # solids and the manifest offsets times the edited multiplier.
            self.check('Meaningful geometry response to '+alias,
                       all(c['passed'] for c in checks) and changed and independent_right, **result)
            if alias == 'HandbrakeLengthL':
                path = self.work/'edited_handbrake_reopen.FCStd'
                d.saveAs(str(path))
                self.close(d)
                d = self.open(path)
                d.recompute()
                diff = stable(after, snapshot(d, self.all_rows))
                self.check('Edited document survives save close reopen', not diff, differences=diff)
            restored_sheet = d.getObject('Parameters')
            restored_sheet.set(restored_sheet.getCellFromAlias(alias), old)
            d.recompute()
            restored_shapes = self.audit_shapes(d, 'Restored '+alias)
            differences = stable(before, restored_shapes)
            restored_metrics = self.edit_metrics(d, needed_metrics)
            metric_differences = {key: restored_metrics[key]-old_metrics[key]
                                  for key in old_metrics if isinstance(old_metrics[key], (int, float))
                                  and abs(restored_metrics[key]-old_metrics[key]) > TOL}
            self.check('Same edited document restores baseline after '+alias,
                       not differences and not metric_differences, restored_cell=old,
                       differences=differences, metric_differences=metric_differences)
            self.report['details']['parameter_edits'] = records
            self.save_report()
        restored_path = self.work/'restored_baseline_reopen.FCStd'
        d.saveAs(str(restored_path))
        self.close(d)
        d = self.open(restored_path)
        d.recompute()
        restored = self.audit_shapes(d, 'Restored final copy reopened')
        differences = stable(master_baseline, restored)
        self.check('All restored parameters survive save close reopen', not differences,
                   differences=differences, trial_file=str(restored_path))
        self.close(d)

    def finish(self):
        current = sha256(self.master)
        self.check('Delivered master remains byte-for-byte unchanged', current == self.report['master_sha256'],
                   initial_sha256=self.report['master_sha256'], final_sha256=current)
        final_manifest = json.loads(self.manifest_path.read_text())
        final_manifest_hash = sha256(self.manifest_path)
        final_geometry_hash = manifest_geometry_hash(final_manifest)
        self.check('Export manifest geometry remains unchanged during verification',
                   final_geometry_hash == self.report['manifest_geometry_sha256'],
                   initial_manifest_sha256=self.report['manifest_sha256'], final_manifest_sha256=final_manifest_hash,
                   metadata_only_change=final_manifest_hash != self.report['manifest_sha256'] and
                                        final_geometry_hash == self.report['manifest_geometry_sha256'])
        self.report['finished_utc'] = time.strftime('%Y-%m-%dT%H:%M:%SZ', time.gmtime())
        self.save_report()


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument('--master', type=Path, default=ROOT/'VCA_R01.FCStd')
    ap.add_argument('--manifest', type=Path, default=ROOT/'records/build_manifest.json')
    ap.add_argument('--report', type=Path, default=ROOT/'records/independent_verification.json')
    ap.add_argument('--work', type=Path, default=ROOT.parent/'vca_native_verification_work')
    ap.add_argument('--phase', choices=['all', 'baseline', 'base', 'collisions', 'edits'], default='all')
    ap.add_argument('--trial', help='Run one named edit only')
    ap.add_argument('--skip-force-recompute', action='store_true',
                    help='Use ordinary recompute for the baseline after a separately recorded local correction; all native edit/restoration trials still recompute normally')
    args = ap.parse_args()
    if not args.master.is_file() or not args.manifest.is_file():
        raise SystemExit('Final master and build manifest must exist before validation.')
    v = Validator(args)
    try:
        if args.phase in ('all', 'baseline', 'base'):
            v.base()
        if args.phase in ('all', 'baseline', 'collisions'):
            v.collisions()
        if args.phase in ('all', 'edits'):
            if args.phase == 'all' and any(c['status'] == 'FAIL' for c in v.report['checks']):
                v.report['details']['parameter_edits_status'] = {
                    'status': 'NOT RUN',
                    'reason': 'Stopped before edits because a baseline or fit gate failed; correct that issue before editing the delivered master.'}
                print('EDIT_TRIALS_NOT_RUN: baseline/fit gate failed', flush=True)
            else:
                v.edits()
    except Exception as exc:
        v.check('Validator completed requested phase', False, exception=repr(exc), traceback=traceback.format_exc())
        print(traceback.format_exc(), flush=True)
    finally:
        v.finish()
    return 0 if v.report['status'] == 'PASS' else 1


if __name__ == '__main__':
    rc = main()
    sys.stdout.flush()
    sys.stderr.flush()
    # Some headless FreeCAD installations crash in extension-module shutdown.
    # All reports and trial files are explicitly flushed before this exit.
    os._exit(rc)
