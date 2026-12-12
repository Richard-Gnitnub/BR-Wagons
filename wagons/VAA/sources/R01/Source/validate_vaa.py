"""Independent saved-document checks for VAA R01.

Run with stock FreeCAD's Python modules, for example::

    QT_QPA_PLATFORM=offscreen /usr/bin/python3 source/validate_vaa.py

Adapted from the VCA R01 verification method, with independent VAA dimensions,
final-component identity lookup and same-document restoration of every tested control.
Ventilator and body probes are VAA-specific; no VCA probe coordinates are reused without review.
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
        self.report = dict(schema='VAA-independent-verification-1', phase=args.phase,
                           requested_phase_completion='RUNNING',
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

    def obj(self, doc, ident):
        rows = [r for r in self.all_rows if r['id'] == ident]
        if len(rows) != 1:
            raise RuntimeError('Part ID absent or ambiguous in manifest: '+ident)
        obj = doc.getObject(rows[0]['object_name'])
        if obj is None or getattr(obj, 'PartID', None) != ident:
            raise RuntimeError('Saved component identity does not match manifest: '+ident)
        return obj

    def save_report(self):
        self.report['status'] = ('FAIL' if any(c['status'] == 'FAIL' for c in self.report['checks'])
                                else 'PASS' if self.report.get('requested_phase_completion') == 'COMPLETED'
                                else 'NOT RUN')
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
        body = self.obj(d, '01_VAA_Body').Shape
        roof = self.obj(d, '02_VAA_Roof').Shape
        floor = self.obj(d, 'Structural_Floor').Shape
        datums = []
        def datum(name, measured, expected, method, tolerance=TOL):
            datums.append(dict(name=name, measured_mm=measured, expected_mm=expected,
                delta_mm=measured-expected, tolerance_mm=tolerance, method=method,
                status='PASS' if abs(measured-expected)<=tolerance else 'FAIL'))
        hs = [self.obj(d, 'Headstock_'+tag).Shape for tag in 'AB']
        planes = [[f.CenterOfMass.x for f in sh.Faces if isinstance(f.Surface, Part.Plane)
                   and f.Area>1 and abs(f.normalAt(0,0).x)>.999999] for sh in hs]
        datum('Over headstock structural planes',max(planes[1])-min(planes[0]),10211/76.2,
              'Opposed final-solid structural planar faces; small fittings excluded')
        buffers = [self.obj(d,r['id']).Shape for r in self.rows if r['id'].startswith('Hydraulic_Buffer_')]
        datum('Over buffer faces',max(bb(sh)[3] for sh in buffers)-min(bb(sh)[0] for sh in buffers),11251/76.2,
              'Actual final buffer extreme convex faces')
        axes=[]
        for r in self.rows:
            if r['id'].startswith('Bearing_Block_'):
                axes += cylinder_surfaces(self.obj(d,r['id']).Shape,'y',number(p,'BearingDiameter')/2)
        xs=sorted(set(round(v['centre'][0],8) for v in axes))
        datum('Wheelbase',xs[-1]-xs[0],6325/76.2,'Centres of final bearing-seat cylinder surfaces')
        datum('Floor height',bb(floor)[5],1194/76.2,'Final FDM floor upper face')
        datum('Roof crown above rail',bb(roof)[5],3746/76.2,'Final roof extremum')
        datum('Maximum roof width',bb(roof)[4]-bb(roof)[1],2692/76.2,'Final roof extrema')
        heads=[cylinder_surfaces(sh,'x',457/76.2/2)[0] for sh in buffers]
        datum('Buffer centre height',sum(v['centre'][2] for v in heads)/4,1054/76.2,'Final buffer-head cylinder axes')
        datum('Buffer lateral centres',max(v['centre'][1] for v in heads)-min(v['centre'][1] for v in heads),1714/76.2,'Final buffer-head cylinder axes')
        datum('Buffer head diameter',heads[0]['radius']*2,457/76.2,'Final cylindrical edge, not parameter cell')
        wheels=[o for o in d.Objects if o.Name.startswith('BoughtWheel')]
        wr=[cylinder_surfaces(o.Shape,'y')[0]['radius'] for o in wheels]
        datum('Nominal wheel tread envelope diameter',2*sum(wr)/len(wr),12.5,
              'Saved envelope surfaces; 952/76.2 =12.493438 mm prototype; +0.006562 mm nominal allowance, actual hardware unmeasured')
        self.check('Principal dimensions from actual geometry',all(v['status']=='PASS' for v in datums),dimensions=datums)
        self.report['details']['principal_datums']=datums
        metrics=self.edit_metrics(d)
        self.check('Roof and body clearance from final solids',abs(metrics['roof_body_clearance_mm']-number(p,'JointClearance'))<=TOL,
            measured_mm=metrics['roof_body_clearance_mm'],expected_mm=number(p,'JointClearance'),method='OpenCascade exact minimum distance; whole final solids')
        centres_body={(round(v['centre'][0],6),round(v['centre'][1],6)) for v in cylinder_surfaces(body,'z',number(p,'BodyMountClearance')/2)}
        centres_floor={(round(v['centre'][0],6),round(v['centre'][1],6)) for v in cylinder_surfaces(floor,'z',number(p,'BodyMountClearance')/2)}
        expected={(a*number(p,'BodyMountX'),b*number(p,'BodyMountY')) for a in [-1,1] for b in [-1,1]}
        self.check('Body-floor mounting axes coincide',expected.issubset(centres_body) and expected.issubset(centres_floor),
            body_centres=sorted(centres_body),floor_centres=sorted(centres_floor),expected=sorted(expected),actual_hardware='NOT RUN')
        # Inspect the seven intermediate rib intersections on the final closed
        # RH leaf, clear of wells and the central seal. This tests implementation
        # of the sourced construction; it does not turn the inside-length datum
        # into a measured physical leaf width.
        half=number(p,'BodyWidth')/2;fh=number(p,'FloorHeight');dh=number(p,'DoorHeight')
        rib_intervals=line_intervals(body,(20.333,-half-.10,fh+.6),(20.333,-half-.10,fh+dh-.6),'z')
        rib_centres=[sum(q)/2 for q in rib_intervals]
        rib_expected=[fh+dh*k/8 for k in range(1,8)]
        rib_deltas=[a-b for a,b in zip(rib_centres,rib_expected)]
        self.check('Seven intermediate door ribs at intended height divisions',len(rib_centres)==7 and all(abs(v)<=TOL for v in rib_deltas),
            final_solid_intervals_mm=rib_intervals,centres_mm=rib_centres,expected_centres_mm=rib_expected,
            scope='One clear final-solid transverse section; opposite side assessed in whole-part/source-link and visual checks, not a photographic fixing count')
        strip=line_intervals(body,(-number(p,'FrameLength'),-half-.27,fh+2),(number(p,'FrameLength'),-half-.27,fh+2),'x')
        span=strip[-1][0]-strip[0][1]
        self.check('Closed door-run divisions match declared estimate',len(strip)==3 and abs(span-number(p,'DoorSpan'))<=TOL,
            measured_span_mm=span,declared_estimate_mm=number(p,'DoorSpan'),final_solid_intervals_mm=strip,
            qualification='DoorSpan is an inferred closed run anchored to inside length9766 mm; 4807 mm is each clear doorway and is not asserted as physical closed-leaf width.')
        self.critical_spot_checks(d,metrics)
        self.vent_interfaces(d)
        self.report['details']['source_limits']={
            'inside_length_prototype_mm':9766,'inside_width_prototype_mm':2520,'doorway_each_prototype_mm':4807,
            'internal_cargo_clearance_status':'NOT APPLICABLE',
            'reason':'Closed appearance model has deliberate manufacturing walls, captive-nut feet and simplified interior; scale internal cargo space is not asserted.',
            'prototype_fidelity':'The diagram fixes principal datums. Ventilator detail, livery positioning, opposite-side equipment and hidden brake routing remain qualified by the source record.'}

    def critical_spot_checks(self,d,metrics=None):
        p=d.Parameters;body=self.obj(d,'01_VAA_Body').Shape;roof=self.obj(d,'02_VAA_Roof').Shape
        metrics=metrics or self.edit_metrics(d)
        roofwall=max(b-a for a,b in line_intervals(roof,(0,0,45),(0,0,51),'z'))
        pocket=gap_containing(line_intervals(body,(54,9.6,number(p,'FloorHeight')+2),
                       (54,15.6,number(p,'FloorHeight')+2),'y'),12.6)
        peg=cylinder_surfaces(self.obj(d,'Hydraulic_Buffer_AL').Shape,'x',.55)[0]['radius']
        socket=cylinder_surfaces(self.obj(d,'Headstock_A').Shape,'x',.55+number(p,'JointClearance'))[0]['radius']
        rotor=self.obj(d,'Disc_Brakes_A').Shape
        bore=cylinder_surfaces(rotor,'y',number(p,'AxleDiameter')/2+number(p,'DiscAxleClearance'))[0]['radius']
        flange=cylinder_surfaces(self.obj(d,'Bearing_Block_AL').Shape,'y',number(p,'BearingFlangeDia')/2)[0]['radius']
        rotor_planes=[f.CenterOfMass.y for f in rotor.Faces if isinstance(f.Surface,Part.Plane)
                      and abs(f.normalAt(0,0).y)>.999999 and f.Area>20 and 9<f.CenterOfMass.y<11]
        rotor_y=min(rotor_planes)
        values=[
          ('Plain body wall',metrics['wall_section_mm'],number(p,'WallThickness'),'Final-solid line X50.333,Zfloor+10.123; clear of feet, ribs and wells'),
          ('Recess backing substrate',metrics['well_substrate_mm'],number(p,'WallThickness')-number(p,'RecessDepth'),'Final body across first left-hand well near upper edge, clear of operating relief'),
          ('Crown radial roof wall',roofwall,number(p,'RoofThickness'),'Final roof centreline Z interval'),
          ('Floor inset from plain exterior wall per side',(number(p,'BodyWidth')-metrics['floor_width_mm'])/2,number(p,'JointClearance'),'Final floor bounds; floor seats below shell, not inside its narrower cavity'),
          ('Buffer peg/socket radial gap',socket-peg,number(p,'JointClearance'),'Final cylindrical peg and seat surfaces'),
          ('Captive-nut per-flat allowance',(pocket['width']-number(p,'BodyMountNutAF'))/2,number(p,'JointClearance'),'Actual hex pocket intersection versus nominal nut AF'),
          ('Stationary rotor / assumed wheel axial gap',rotor_y-9.75,number(p,'DiscCentreY')-number(p,'DiscThickness')/2-9.75,'Final rotor inner face versus nominal outer wheel face'),
          ('Rotor opening / nominal bearing-flange radial gap',bore-flange,number(p,'AxleDiameter')/2+number(p,'DiscAxleClearance')-number(p,'BearingFlangeDia')/2,'Final circular bore and seat radii'),
        ]
        records=[dict(feature=n,measured_mm=v,expected_mm=e,method=m,status='PASS' if abs(v-e)<=TOL else 'FAIL') for n,v,e,m in values]
        self.check('Critical wall and interface spot checks',all(v['status']=='PASS' for v in records),checks=records,
                   scope='Selected regions only; not a global minimum wall analysis or a demonstrated printer/material capability.')
        self.report['details']['critical_spot_checks']=records
        suspension_gaps=[]
        for tag in ('AL','AR','BL','BR'):
            side=tag[-1]
            gap=self.obj(d,'Suspension_'+tag).Shape.distToShape(self.obj(d,'Solebar_'+side).Shape)[0]
            suspension_gaps.append(dict(suspension=tag,solebar=side,minimum_gap_mm=gap,
                                        required_minimum_mm=.15,status='PASS' if gap>=.15-TOL else 'FAIL'))
        self.check('New double-link upper detail clears solebars',all(v['status']=='PASS' for v in suspension_gaps),results=suspension_gaps,
                   scope='Exact minimum distance of corrected final solids; upper pin relief is a manufacturing change to inferred detail.')

    def vent_interfaces(self,d):
        p=d.Parameters;body=self.obj(d,'01_VAA_Body').Shape
        pr=number(p,'VentPegDiameter')/2;sr=pr+number(p,'JointClearance')
        pockets=cylinder_surfaces(body,'x',sr)
        records=[]
        for end,tag in [(-1,'A'),(1,'B')]:
            vent=self.obj(d,'03_Ventilator_'+tag).Shape;vbox=bb(vent)
            pegs=cylinder_surfaces(vent,'x',pr)
            # Surface centres along their own cylinder axis are arbitrary;
            # transverse Y/Z coordinates are the measured mounting axes.
            actual=[(round(q['centre'][1],7),round(q['centre'][2],7)) for q in pegs]
            pocketaxes=[(round(q['centre'][1],7),round(q['centre'][2],7)) for q in pockets
                        if q['centre'][0]*end>0]
            face=end*number(p,'FrameLength')/2
            yoff=number(p,'VentEnd'+tag+'OffsetY');z=number(p,'VentTopZ')-number(p,'VentHeight')*.55
            y=yoff+number(p,'VentWidth')*.27
            substrate=line_intervals(body,(face-2,y,z),(face+2,y,z),'x')
            # At a locator centre, remaining material is the closed back of
            # the blind pocket. Any additional separated intervals are logged.
            backing=max(b-a for a,b in substrate)
            pocket_depth=number(p,'WallThickness')-backing
            peg_intrusion=abs(face-(vbox[0] if end>0 else vbox[3]))
            radial=sr-pr;axial=pocket_depth-peg_intrusion
            lower=number(p,'VentTopZ')-number(p,'VentHeight')
            cavity_probe=V(face+end*1.0,yoff,lower+.15)
            mouth_sweep=Part.makeCylinder(.05,.6,V(face+end*1.0,yoff,lower-.3),V(0,0,1))
            mouth_overlap=mouth_sweep.common(vent).Volume
            valid=(len(pegs)==2 and len(pocketaxes)==2 and sorted(actual)==sorted(pocketaxes)
                   and abs(vbox[4]-vbox[1]-number(p,'VentWidth'))<=TOL
                   and abs(vbox[5]-number(p,'VentTopZ'))<=TOL
                   and abs(vbox[5]-vbox[2]-number(p,'VentHeight'))<=TOL
                   and abs(radial-number(p,'JointClearance'))<=TOL and axial>.05 and backing>.2
                   and not vent.isInside(cavity_probe,TOL,True) and mouth_overlap<=COLLISION_VOLUME_TOL)
            records.append(dict(end=tag,width_mm=vbox[4]-vbox[1],height_mm=vbox[5]-vbox[2],top_z_mm=vbox[5],
                peg_axes_yz_mm=actual,pocket_axes_yz_mm=pocketaxes,peg_radius_mm=pr,pocket_radius_mm=sr,
                radial_clearance_mm=radial,pocket_substrate_mm=backing,pocket_depth_mm=pocket_depth,
                peg_intrusion_mm=peg_intrusion,axial_tip_clearance_mm=axial,mouth_probe_overlap_mm3=mouth_overlap,
                status='PASS' if valid else 'FAIL'))
        self.check('Ventilator locators blind pockets and downward openings',all(r['status']=='PASS' for r in records),ends=records,
                   scope='Actual final hood/body shapes. Blind pocket and mouth sampled at named sections; actual resin fit and historical internal backing remain unproved.')
        self.report['details']['ventilator_interfaces']=records

    def collisions(self):
        d = self.open()
        objects = [(r['id'], self.obj(d, r['id']).Shape) for r in self.rows]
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
        self.bearing_and_reference_envelopes(d, objects, boxes)
        self.body_roof_and_vent_service(d, objects, boxes)
        self.close(d)

    def fastener_envelopes(self, d, objects, boxes):
        floor = self.obj(d, 'Structural_Floor').Shape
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
                if above and ident == '02_VAA_Roof':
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

    def bearing_and_reference_envelopes(self,d,objects,boxes):
        p=d.Parameters;records=[]
        # Maximum nominal cylindrical fit envelope represented by the CAD
        # sockets. No actual bought bearing or cone geometry is implied.
        for r in self.rows:
            if not r['id'].startswith('Bearing_Block_'):continue
            sh=self.obj(d,r['id']).Shape
            seats=cylinder_surfaces(sh,'y',number(p,'BearingDiameter')/2)
            x,y,z=seats[0]['centre'];side=1 if y>0 else -1
            mouth=side*number(p,'BearingMouthSpacing')/2
            barrel=Part.makeCylinder(number(p,'BearingDiameter')/2,number(p,'BearingDepth'),V(x,mouth,z),V(0,side,0))
            flange=Part.makeCylinder(number(p,'BearingFlangeDia')/2,number(p,'BearingFlangeDepth'),V(x,mouth,z),V(0,side,0))
            envelope=barrel.fuse(flange);hits=[];eb=bb(envelope)
            for ident,part in objects:
                if not overlap_boxes(eb,boxes[ident]):continue
                v=envelope.common(part).Volume
                if v>COLLISION_VOLUME_TOL:hits.append(dict(component=ident,overlap_mm3=v))
            records.append(dict(carrier=r['id'],envelope='Maximum nominal external cylindrical barrel/flange provision; not measured hardware',intersections=hits))
        self.check('Nominal bearing external envelopes fit final seats',len(records)==4 and all(not r['intersections'] for r in records),results=records,
                   limitations='Internal cone, axle point engagement, tolerance, press fit and cured fits are NOT RUN. This proves only the stated nominal external CAD envelope.')
        refs=[]
        for r in self.manifest.get('references',[]):
            obj=self.obj(d,r['id']);sh=obj.Shape;sb=bb(sh);hits=[]
            for ident,part in objects:
                if not overlap_boxes(sb,boxes[ident]):continue
                v=sh.common(part).Volume
                if v>COLLISION_VOLUME_TOL:hits.append(dict(component=ident,overlap_mm3=v))
            refs.append(dict(reference=r['id'],intersections=hits))
        self.check('Static coupling and air-route reference envelopes clear printed parts',all(not r['intersections'] for r in refs),results=refs,
                   limitations='Screw-coupling references are schematic fitted envelopes. Operational swing, drawgear travel, actual shank fit and prototype hidden hose routing are NOT RUN or unresolved.')
        air=self.obj(d,'Air_Pipe_REFERENCE').Shape
        disc_air_gaps=[dict(brake_pack=tag,minimum_gap_mm=air.distToShape(self.obj(d,'Disc_Brakes_'+tag).Shape)[0]) for tag in 'AB']
        required=number(p,'AirDiscCrossbeamClearance')
        self.check('Cosmetic brake crossbeams clear inferred air route',all(r['minimum_gap_mm']>=required-TOL for r in disc_air_gaps),
                   results=disc_air_gaps,required_minimum_mm=required,
                   scope='Exact distance of final reference and printed parts; actual hose position, flexibility and prototype routing unresolved.')

    def body_roof_and_vent_service(self,d,objects,boxes):
        def exact_sweep_hits(moving,vector,obstacles):
            # A translated solid sweeps the union of its initial/final solids
            # and the prisms swept by its boundary faces. Test each constituent
            # against obstacles: no sampled intermediate positions are used.
            finish=moving.copy();finish.translate(vector)
            pieces=[('start',moving),('finish',finish)];skipped=[]
            for i,face in enumerate(moving.Faces):
                prism=face.extrude(vector)
                if prism.Volume>1e-9:pieces.append(('face'+str(i),prism))
                else:skipped.append(i)
            hits=[];tested=0
            for name,piece in pieces:
                pb=bb(piece)
                for ident,obstacle in obstacles:
                    if not overlap_boxes(pb,boxes[ident]):continue
                    tested+=1;v=piece.common(obstacle).Volume
                    if v>COLLISION_VOLUME_TOL:hits.append(dict(sweep_piece=name,obstacle=ident,overlap_mm3=v))
            return dict(constituents=len(pieces),zero_volume_tangential_faces=len(skipped),exact_boolean_pairs=tested,intersections=hits)
        # Roof removal is checked against the body and independently attached
        # ventilators; the other physical parts lie below its removal volume.
        roof=self.obj(d,'02_VAA_Roof').Shape
        obstacles=[(k,s) for k,s in objects if k in {'01_VAA_Body','03_Ventilator_A','03_Ventilator_B'}]
        r=exact_sweep_hits(roof,V(0,0,12),obstacles)
        self.check('Continuous upward roof removal path',not r['intersections'],travel_mm=12,**r,
                   scope='Rigid native part motion. Support scars, friction, paint, hands and physical cured fit NOT RUN.')
        vents=[]
        for end,tag in [(-1,'A'),(1,'B')]:
            sh=self.obj(d,'03_Ventilator_'+tag).Shape
            r=exact_sweep_hits(sh,V(end*2,0,0),[(k,s) for k,s in objects if k in {'01_VAA_Body','02_VAA_Roof'}])
            vents.append(dict(end=tag,travel_mm=2,**r))
        self.check('Continuous outward ventilator location/removal paths',all(not r['intersections'] for r in vents),ends=vents,
                   scope='Dry-fit rigid translation of new locating pegs. Adhesive, resin shrinkage and physical assembly NOT RUN.')

    def wheel_envelopes(self, d, objects, boxes):
        p = d.getObject('Parameters')
        wheel_diameter = number(p, 'WheelDiameter')
        axle_length = number(p, 'AxleLength')
        axle_diameter = number(p, 'AxleDiameter')
        axes = []
        for r in self.rows:
            if r['id'].startswith('Bearing_Block_'):
                axes.extend(cylinder_surfaces(self.obj(d, r['id']).Shape, 'y', number(p, 'BearingDiameter')/2))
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
            pack = self.obj(d, 'Disc_Brakes_'+tag).Shape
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

    def edit_metrics(self,d,requested=None):
        p=d.Parameters;body=self.obj(d,'01_VAA_Body').Shape;roof=self.obj(d,'02_VAA_Roof').Shape
        keys={'wall_section_mm','well_substrate_mm','roof_eave_z_mm','roof_crown_z_mm','floor_width_mm',
              'roof_body_clearance_mm','vent_width_a_mm','vent_width_b_mm','vent_peg_span_a_mm',
              'vent_pocket_span_a_mm','bearing_bore_diameter_mm'}
        wanted=keys if requested is None else set(requested)
        if wanted-keys:raise ValueError('Unknown metric '+str(wanted-keys))
        result={};half=number(p,'BodyWidth')/2;floor=number(p,'FloorHeight')
        if 'wall_section_mm' in wanted:
            result['wall_section_mm']=max(b-a for a,b in line_intervals(body,(50.333,half-3,floor+10.123),(50.333,half+1,floor+10.123),'y'))
        if 'well_substrate_mm' in wanted:
            wc=-number(p,'DoorSpan')*.4-(number(p,'RecessWidth')/2-number(p,'LatchShaftInset'))
            wz=floor+number(p,'RecessBottom')+number(p,'RecessHeight')-.1
            result['well_substrate_mm']=max(b-a for a,b in line_intervals(body,(wc,-half-1,wz),(wc,-half+3,wz),'y'))
        if 'roof_eave_z_mm' in wanted:
            y=number(p,'RoofWidth')/2-number(p,'RoofHemThickness')/2
            result['roof_eave_z_mm']=min(a for a,b in line_intervals(roof,(0,y,35),(0,y,52),'z'))
        if 'roof_crown_z_mm' in wanted:result['roof_crown_z_mm']=bb(roof)[5]
        if 'floor_width_mm' in wanted:
            b=bb(self.obj(d,'Structural_Floor').Shape);result['floor_width_mm']=b[4]-b[1]
        if 'roof_body_clearance_mm' in wanted:result['roof_body_clearance_mm']=body.distToShape(roof)[0]
        for tag in 'AB':
            key='vent_width_'+tag.lower()+'_mm'
            if key in wanted:
                b=bb(self.obj(d,'03_Ventilator_'+tag).Shape);result[key]=b[4]-b[1]
        if 'vent_peg_span_a_mm' in wanted:
            c=cylinder_surfaces(self.obj(d,'03_Ventilator_A').Shape,'x',number(p,'VentPegDiameter')/2)
            ys=[q['centre'][1] for q in c];result['vent_peg_span_a_mm']=max(ys)-min(ys)
        if 'vent_pocket_span_a_mm' in wanted:
            c=cylinder_surfaces(body,'x',number(p,'VentPegDiameter')/2+number(p,'JointClearance'))
            ys=[q['centre'][1] for q in c if q['centre'][0]<0];result['vent_pocket_span_a_mm']=max(ys)-min(ys)
        if 'bearing_bore_diameter_mm' in wanted:
            c=cylinder_surfaces(self.obj(d,'Bearing_Block_AL').Shape,'y',number(p,'BearingDiameter')/2)
            result['bearing_bore_diameter_mm']=2*c[0]['radius']
        return result

    def edits(self):
        trials=[
            ('VentWidth',.4,{'vent_width_a_mm':.4,'vent_width_b_mm':.4,'vent_peg_span_a_mm':.216,'vent_pocket_span_a_mm':.216},['03_Ventilator_A','03_Ventilator_B']),
            ('WallThickness',.1,{'wall_section_mm':.1,'well_substrate_mm':.1},['01_VAA_Body']),
            ('JointClearance',.05,{'roof_body_clearance_mm':.05,'floor_width_mm':-.1},['Structural_Floor','02_VAA_Roof']),
            ('BearingDiameter',.1,{'bearing_bore_diameter_mm':.1},['Bearing_Block_AL','Bearing_Block_AR','Bearing_Block_BL','Bearing_Block_BR']),
            ('Explode',.25,{},[]),
        ]
        if self.args.trial:
            trials=[t for t in trials if t[0]==self.args.trial]
            if not trials:raise ValueError('Unknown trial '+self.args.trial)
        records=[];d=self.open();working=self.work/'parameter_trial_copy.FCStd';d.saveAs(str(working))
        baseline=snapshot(d,self.all_rows);self.compare_manifest(baseline)
        for alias,increment,expected,affected in trials:
            before=snapshot(d,self.all_rows);old_metrics=self.edit_metrics(d,set(expected))
            p=d.Parameters;cell=p.getCellFromAlias(alias);old=p.getContents(cell);oldval=number(p,alias);newval=oldval+increment
            print('EDIT_START',alias,oldval,'->',newval,flush=True);started=time.time()
            p.set(cell,str(newval)+('' if alias=='Explode' else ' mm'));d.recompute()
            after=self.audit_shapes(d,'Edit '+alias);new_metrics=self.edit_metrics(d,set(expected));measurements=[]
            for k,delta_expected in expected.items():
                delta=new_metrics[k]-old_metrics[k]
                measurements.append(dict(measurement=k,before=old_metrics[k],after=new_metrics[k],delta=delta,expected_delta=delta_expected,
                                         tolerance_mm=TOL,passed=abs(delta-delta_expected)<=TOL))
            changes={k:after[k]['volume_mm3']-before[k]['volume_mm3'] for k in affected}
            changed=all(abs(v)>TOL for v in changes.values())
            record=dict(parameter=alias,old_cell=old,new_value=newval,new_unit='dimensionless' if alias=='Explode' else 'mm',
                        measured_changes=measurements,affected_volume_deltas_mm3=changes,edit_seconds=time.time()-started)
            if alias=='Explode':
                differences=stable(before,after);record['physical_geometry_differences']=differences;changed=not differences
            self.check('Meaningful geometry response to '+alias,all(r['passed'] for r in measurements) and changed,**record)
            # Restore the very same edited document. A pristine reopen is not
            # accepted as evidence of reverse-edit recomputation.
            p.set(p.getCellFromAlias(alias),old);d.recompute()
            restored=self.audit_shapes(d,'Restored '+alias);diff=stable(before,restored);rm=self.edit_metrics(d,set(expected))
            md={k:rm[k]-old_metrics[k] for k in old_metrics if abs(rm[k]-old_metrics[k])>TOL}
            self.check('Same edited document restores '+alias,not diff and not md,differences=diff,metric_differences=md,restored_cell=old)
            # Persist each restored working document, close, reopen and use
            # ordinary recompute before the next independent trial.
            path=self.work/('restored_'+alias+'.FCStd');d.saveAs(str(path));self.close(d);d=self.open(path);d.recompute()
            reopened=self.audit_shapes(d,'Reopened restored '+alias);rd=stable(baseline,reopened)
            metric_after_reopen=self.edit_metrics(d,set(expected));rmd={k:metric_after_reopen[k]-old_metrics[k] for k in old_metrics if abs(metric_after_reopen[k]-old_metrics[k])>TOL}
            self.check('Restored '+alias+' survives save close reopen',not rd and not rmd,differences=rd,metric_differences=rmd,trial_file=str(path))
            record['total_trial_seconds']=time.time()-started;records.append(record)
            self.report['details']['parameter_edits']=records;self.save_report()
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
    ap.add_argument('--master', type=Path, default=ROOT/'VAA_R01.FCStd')
    ap.add_argument('--manifest', type=Path, default=ROOT/'records/build_manifest.json')
    ap.add_argument('--report', type=Path, default=ROOT/'records/native_verification.json')
    ap.add_argument('--work', type=Path, default=ROOT.parent/'validation_vaa')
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
        v.report['requested_phase_completion'] = 'COMPLETED'
    except KeyboardInterrupt:
        v.report['requested_phase_completion'] = 'INTERRUPTED'
        v.check('Validator completed requested phase', False,
                exception='KeyboardInterrupt: interrupted before requested phase completion; working copies only.')
    except Exception as exc:
        v.report['requested_phase_completion'] = 'ABORTED'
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
