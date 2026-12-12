#!/usr/bin/env python3
"""Bind the measured BBA curve sweep to a strictly limited final correction.

Moving solids, buffers, articulation centres and sweep parameters must remain
equivalent. Only removal of fixed headstock material and relocation of the two
specified hose references are admitted. Removed material cannot introduce a
collision. Each relocated hose must stay outside conservative continuous-angle
boxes for every moving part and the screwdriver approach. This is a targeted
clearance amendment, not a new sweep or a claim that all fixed solids match.
"""
import argparse
import gc
import hashlib
import json
import math
from pathlib import Path
import tempfile
import time as amendment_clock
import xml.etree.ElementTree as ET
import zipfile

import compare_curve_scope as scope

App, Part = scope.App, scope.Part
REMOVAL_PARTS = {'UF03_Headstock_A', 'UF03_Headstock_B'}
RELOCATED_PARTS = {'BK06_Hung_Air_Hose_A', 'BK06_Hung_Air_Hose_B'}
VOLUME_TOLERANCE = 1e-6


def archive_shapes(master, manifest, folder):
    """Read saved native geometry with no complete FreeCAD document resident.

Part shape BREP members already contain the source object's Placement. Saved
unit-scale App::Links with LinkTransform=true prepend their LinkPlacement.
Reject different semantics or placement containers instead of guessing.
"""
    with zipfile.ZipFile(master) as archive:
        xml = ET.fromstring(archive.read('Document.xml'))
        objects = {o.get('name'): o for o in xml.findall('./ObjectData/Object')}
        types = {o.get('name'): o.get('type') for o in xml.findall('./Objects/Object')}
        if any(t in ('App::Part', 'PartDesign::Body') for t in types.values()):
            raise ValueError('Archive reader does not infer parent placement-container transforms.')
        sheet = objects['Parameters']
        contents = {c.get('alias'): c.get('content') for c in sheet.findall(
            "./Properties/Property[@name='cells']/Cells/Cell") if c.get('alias')}
        keys = ['BogieCentres','WheelDiameter','BogieWheelbase','PivotSeatZ','BogieYawA','BogieYawB',
                'CouplingYawA','CouplingYawB','FrameLength','BufferProjection','BufferSpacing',
                'BufferHeadDiameter','CouplingTop','CouplingFaceOffset']
        scalar = {k: float(App.Units.Quantity(contents[k].lstrip('=').strip()).Value) for k in keys}
        def placement(obj, name):
            item = obj.find("./Properties/Property[@name='%s']/PropertyPlacement" % name)
            if item is None:
                raise ValueError('Missing saved placement: ' + obj.get('name') + '/' + name)
            values = [float(item.get(k)) for k in ['Px','Py','Pz','Q0','Q1','Q2','Q3']]
            return App.Placement(App.Vector(*values[:3]), App.Rotation(*values[3:]))
        def vector(value):
            return [value.Base.x,value.Base.y,value.Base.z,*value.Rotation.Q]
        def read_shape(name, depth=0):
            if depth > 5:
                raise ValueError('Unexpected deeply nested source link: ' + name)
            obj = objects[name]
            part = obj.find("./Properties/Property[@name='Shape']/Part")
            if part is not None:
                member = part.get('file')
                file = folder/('_input_'+str(depth)+'.brep')
                file.write_bytes(archive.read(member))
                shape = Part.Shape(); shape.read(str(file))
                expected = placement(obj,'Placement')
                if any(abs(a-b)>1e-8 for a,b in zip(vector(shape.Placement), vector(expected))):
                    raise ValueError('Saved BREP and object Placement differ: ' + name)
                return shape
            if types[name] != 'App::Link':
                raise ValueError('No supported native Shape or App::Link: ' + name)
            target = obj.find("./Properties/Property[@name='LinkedObject']/XLink")
            transform = obj.find("./Properties/Property[@name='LinkTransform']/Bool")
            scale = obj.find("./Properties/Property[@name='Scale']/Float")
            scale_vector = obj.find("./Properties/Property[@name='ScaleVector']/PropertyVector")
            if (target is None or target.get('file') or transform is None or transform.get('value')!='true'
                    or abs(float(scale.get('value'))-1)>1e-12
                    or max(abs(float(scale_vector.get(k))-1) for k in ['valueX','valueY','valueZ'])>1e-12):
                raise ValueError('Unsupported external, scaled or replacement-transform link: ' + name)
            link = placement(obj,'LinkPlacement')
            if any(abs(a-b)>1e-8 for a,b in zip(vector(link),vector(placement(obj,'Placement')))):
                raise ValueError('Saved LinkPlacement and Placement differ: ' + name)
            shape = read_shape(target.get('name'),depth+1)
            shape.Placement = link.multiply(shape.Placement)
            return shape
        regions = Part.Compound([Part.makeBox(82,64,21,App.Vector(-120,-32,-5.2)),
                                 Part.makeBox(82,64,21,App.Vector(38,-32,-5.2))])
        data = {}
        for rec in json.loads(Path(manifest).read_text()):
            if rec.get('coupon'):
                continue
            for instance in rec['instances']:
                if instance['role'] != 'assembled':
                    continue
                name = instance['name']
                target = objects[name].find("./Properties/Property[@name='LinkedObject']/XLink")
                if target.get('name') != rec['object_name']:
                    raise ValueError('Assembly source identity differs from manifest: ' + name)
                shape = read_shape(name)
                bb = shape.optimalBoundingBox()
                complete = bool(instance.get('bogie_end')) or rec['id'].startswith(('CP01_','BC01_Buffer_'))
                if complete:
                    scoped, mode = shape, 'complete moving solid or buffer'
                elif (bb.XMax < -38 or bb.XMin > 38) and bb.ZMin > 15.8:
                    scoped, mode = Part.Shape(), 'outside swept height'
                elif bb.XMin > -38 and bb.XMax < 38:
                    scoped, mode = Part.Shape(), 'outside end envelopes'
                elif bb.ZMin > 15.8 or bb.ZMax < -5.2 or bb.YMin > 32 or bb.YMax < -32:
                    scoped, mode = Part.Shape(), 'outside end envelopes'
                else:
                    scoped, mode = shape.common(regions), 'native clipping to conservative end envelopes'
                path = folder/(name+'.brep')
                present = not scoped.isNull() and scoped.Volume >= 1e-9
                if present:
                    scoped.exportBrep(str(path))
                whole = shape.exportBrepToString()
                if isinstance(whole,str): whole=whole.encode('utf-8')
                data[name] = dict(part=rec['id'], mode=mode, bbox=scope.bounds(bb), volume_mm3=shape.Volume,
                                  whole_geometry_sha256=hashlib.sha256(whole).hexdigest(),
                                  has_scope_solid=present, scope_volume_mm3=scoped.Volume if present else 0.0,
                                  scope_brep_sha256=scope.digest(path) if present else None, path=str(path))
                del shape,scoped
        del objects,xml
        gc.collect()
        return scalar,data,contents


def coupling_pivots(master):
    """Read saved cylinder-axis placements without opening another document."""
    with zipfile.ZipFile(master) as z:
        xml = ET.fromstring(z.read('Document.xml'))
    result = {}
    for end in ['A', 'B']:
        name = 'CouplingPivotBoss' + end
        item = xml.find("./ObjectData/Object[@name='%s']/Properties/Property[@name='Placement']/PropertyPlacement" % name)
        if item is None:
            raise ValueError('Missing saved coupling-axis placement: ' + name)
        result[end] = [float(item.get('Px')), float(item.get('Py'))]
    return result


def swept_box(box, pivot, limit_degrees):
    """Conservative AABB of a rigid box at every angle in [-limit,+limit].

For each corner and Cartesian coordinate, check the interval endpoints and
all derivative-zero angles inside it. This contains the real shape because
the unrotated optimal bounding box contains the complete native solid.
Bounds use [xmin,xmax,ymin,ymax,zmin,zmax], matching compare_curve_scope.
"""
    low, high = [-math.radians(limit_degrees), math.radians(limit_degrees)]
    xs, ys = [], []
    for x in [box[0], box[1]]:
        for y in [box[2], box[3]]:
            dx, dy = x-pivot[0], y-pivot[1]
            angles = [low, high]
            for critical in [math.atan2(-dy, dx), math.atan2(dx, dy)]:
                for k in range(-2, 3):
                    angle = critical + k*math.pi
                    if low <= angle <= high:
                        angles.append(angle)
            for angle in angles:
                xs.append(pivot[0] + dx*math.cos(angle) - dy*math.sin(angle))
                ys.append(pivot[1] + dx*math.sin(angle) + dy*math.cos(angle))
    return [min(xs), max(xs), min(ys), max(ys), box[4], box[5]]


def box_distance(a, b):
    gaps = [max(a[i]-b[i+1], b[i]-a[i+1], 0.0) for i in [0, 2, 4]]
    return math.sqrt(sum(v*v for v in gaps))


def package_path(path, root):
    try:
        return str(Path(path).resolve().relative_to(root))
    except ValueError:
        return str(Path(path).resolve())


def verify(root):
    start = amendment_clock.time()
    root = Path(root).resolve()
    frozen = root/'verification_inputs/curve_checked'
    old_master, final_master = frozen/'BR_BBA_R01_curve_checked.FCStd', root/'BR_BBA_R01.FCStd'
    old_manifest, final_manifest = frozen/'component_manifest.json', root/'records/component_manifest.json'
    checkpoint_path = frozen/'curve_assessment_checkpoint.json'
    executed_source = frozen/'curve_assessment_executed.py'
    checkpoint = json.loads(checkpoint_path.read_text())
    old_hash, final_hash = scope.digest(old_master), scope.digest(final_master)
    if (checkpoint.get('status') != 'PASS' or checkpoint.get('stage') != 'completed'
            or checkpoint['master_sha256'] != old_hash
            or checkpoint['manifest_sha256'] != scope.digest(old_manifest)
            or checkpoint['source_sha256'] != scope.digest(executed_source)):
        raise ValueError('Measured sweep input/checkpoint/source binding is incomplete or changed.')
    for key, count in [('native_bogie_sweep', 35), ('native_coupling_swing', 10),
                       ('retention_and_service_access', 2)]:
        if len(checkpoint[key]) != count or any(r['status'] != 'PASS' for r in checkpoint[key]):
            raise ValueError('The complete measured checkpoint did not pass: ' + key)
    prior_minimum = min(e['minimum_free_clearance_mm']
                        for s in checkpoint['native_bogie_sweep'] for e in s['ends'].values()
                        if e.get('minimum_free_clearance_mm') is not None)
    old_pivots, new_pivots = coupling_pivots(old_master), coupling_pivots(final_master)
    rows, failures, relocations, removed, outside = [], [], [], [], []
    with tempfile.TemporaryDirectory(prefix='bba_curve_amendment_') as tmp:
        tmp = Path(tmp)
        (tmp/'old').mkdir(); (tmp/'new').mkdir()
        old_params, old, old_contents = archive_shapes(old_master, old_manifest, tmp/'old')
        new_params, new, new_contents = archive_shapes(final_master, final_manifest, tmp/'new')
        metadata = {i['name']: dict(part=r['id'], bogie_end=i.get('bogie_end'),
                                   yaw_tag=r.get('yaw_tag'))
                    for r in json.loads(final_manifest.read_text()) if not r.get('coupon')
                    for i in r['instances'] if i['role'] == 'assembled'}
        envelopes = []
        for name, row in new.items():
            meta = metadata[name]
            if meta['bogie_end']:
                end = meta['bogie_end']
                pivot = [(-1 if end == 'A' else 1)*new_params['BogieCentres']/2, 0.0]
                envelope = swept_box(row['bbox'], pivot, 7.0)
                envelopes.append(dict(instance=name, part=row['part'], kind='bogie +/-7 degrees',
                                      pivot_mm=pivot, swept_box_mm=envelope))
            elif row['part'].startswith('CP01_'):
                end = meta['yaw_tag']
                pivot = new_pivots[end]
                envelope = swept_box(row['bbox'], pivot, 15.0)
                envelopes.append(dict(instance=name, part=row['part'], kind='coupling arm +/-15 degrees',
                                      pivot_mm=pivot, swept_box_mm=envelope))
        for end, sign in [('A', -1), ('B', 1)]:
            access = next(r for r in checkpoint['retention_and_service_access'] if r['end'] == end)
            x = sign*new_params['BogieCentres']/2
            z0, z1 = access['driver_route_z_mm']; radius = access['driver_envelope_diameter_mm']/2
            envelopes.append(dict(instance='DriverApproach'+end, part='service tool', kind='screwdriver approach',
                                  swept_box_mm=[x-radius, x+radius, -radius, radius, z0, z1]))
        for name in sorted(set(old)|set(new)):
            if name not in old or name not in new:
                failures.append(dict(instance=name, reason='An assembled instance was added or removed.'))
                continue
            a, b = old[name], new[name]
            entry = dict(instance=name, part=a['part'], status='PASS', comparison=a['mode'])
            if a['part'] != b['part']:
                entry.update(status='FAIL', reason='Part identity changed.')
            elif a['whole_geometry_sha256'] == b['whole_geometry_sha256']:
                entry['proof'] = 'Complete assembled native BRep bytes identical.'
            elif a['part'] in RELOCATED_PARTS:
                distances = [dict(moving=e['instance'], envelope_kind=e['kind'],
                                  lower_bound_clearance_mm=box_distance(b['bbox'], e['swept_box_mm']))
                             for e in envelopes]
                minimum = min(x['lower_bound_clearance_mm'] for x in distances)
                entry.update(proof='Fresh continuous-angle conservative envelope exclusion for the complete relocated hose.',
                             old_bounds_mm=a['bbox'], final_bounds_mm=b['bbox'],
                             minimum_clearance_lower_bound_mm=minimum, comparisons=distances)
                if minimum <= prior_minimum:
                    entry.update(status='FAIL', reason='Relocated hose is not proven clear by more than the retained measured minimum; renew the affected native sweep.')
                relocations.append(entry)
            elif not a['has_scope_solid'] and not b['has_scope_solid']:
                entry['proof'] = 'Both complete solids remain outside conservative end/swept envelopes.'
                outside.append(name)
            elif a['has_scope_solid'] != b['has_scope_solid']:
                entry.update(status='FAIL', reason='Material entered or left the scoped region without a permitted subset proof.')
            elif a['scope_brep_sha256'] == b['scope_brep_sha256']:
                entry['proof'] = 'Native BRep within the complete conservative swept scope is identical.'
            else:
                aa, bb = Part.Shape(), Part.Shape()
                aa.read(a['path']); bb.read(b['path'])
                common = aa.common(bb)
                shared = 0.0 if common.isNull() else common.Volume
                old_only, new_only = max(0.0, aa.Volume-shared), max(0.0, bb.Volume-shared)
                entry.update(checked_only_volume_mm3=old_only, final_only_volume_mm3=new_only,
                             volume_tolerance_mm3=VOLUME_TOLERANCE)
                if max(old_only, new_only) <= VOLUME_TOLERANCE:
                    entry['proof'] = 'Exact native common-volume material equivalence within the stated tolerance.'
                elif a['part'] in REMOVAL_PARTS and new_only <= VOLUME_TOLERANCE:
                    entry['proof'] = 'Revised fixed headstock is a subset of the measured predecessor; only material was removed within sweep scope.'
                    removed.append(entry)
                else:
                    entry.update(status='FAIL', reason='An unapproved change alters fixed or moving material within sweep scope.')
                del aa, bb, common
            if entry['status'] != 'PASS':
                failures.append(entry)
            rows.append(entry)
        gc.collect()
    changed_parameters = {k: [old_params[k], new_params[k]] for k in old_params
                          if abs(old_params[k]-new_params[k]) > 1e-9}
    changed_cell_contents = {k: [old_contents.get(k),new_contents.get(k)] for k in set(old_contents)|set(new_contents)
                             if old_contents.get(k)!=new_contents.get(k)}
    if changed_cell_contents:
        failures.append(dict(reason='Saved spreadsheet input/formula contents changed.', cells=changed_cell_contents))
    if changed_parameters or old_pivots != new_pivots:
        failures.append(dict(reason='A sweep/articulation control changed.',
                             parameters=changed_parameters, old_coupling_pivots=old_pivots,
                             final_coupling_pivots=new_pivots))
    if any(abs(new_params[k]) > 1e-9 for k in ['BogieYawA','BogieYawB','CouplingYawA','CouplingYawB']):
        failures.append(dict(reason='The conservative boxes require the delivered zero-yaw baseline.'))
    preserved = old_hash == scope.digest(old_master) and final_hash == scope.digest(final_master)
    if not preserved:
        failures.append(dict(reason='A protected native file changed during checking.'))
    by_part = {}
    for row in rows:
        by_part.setdefault(row['part'], []).append(row)
    closest = []
    for state in checkpoint['native_bogie_sweep']:
        for end, result in state['ends'].items():
            if abs(result.get('minimum_free_clearance_mm', 1e9)-prior_minimum) < 1e-8:
                for pair in result['minimum_pairs']:
                    parts = [pair['moving'], pair['fixed']]
                    good = all(by_part.get(p) and all(r['status'] == 'PASS' and r['part'] not in
                               REMOVAL_PARTS|RELOCATED_PARTS for r in by_part[p]) for p in parts)
                    closest.append(dict(angle_deg=state['curve_direction_angle_deg'], end=end,
                                        pair=pair, unchanged_pair='PASS' if good else 'FAIL'))
    if not closest or any(r['unchanged_pair'] != 'PASS' for r in closest):
        failures.append(dict(reason='The previously measured limiting pair was not proven unchanged.'))
    report = dict(
        schema='BBA-R01-targeted-curve-amendment-1', status='FAIL' if failures else 'PASS',
        created_utc=amendment_clock.strftime('%Y-%m-%dT%H:%M:%SZ', amendment_clock.gmtime()),
        checked_master=package_path(old_master,root), checked_master_sha256=old_hash,
        final_master=package_path(final_master,root), final_master_sha256=final_hash,
        checked_manifest=package_path(old_manifest,root), final_manifest=package_path(final_manifest,root),
        checked_manifest_sha256=scope.digest(old_manifest), final_manifest_sha256=scope.digest(final_manifest),
        measured_checkpoint=dict(file=package_path(checkpoint_path,root), sha256=scope.digest(checkpoint_path),
                                 yaw_states=35, coupling_states=10, service_probes=2),
        executed_sweep_source=dict(file=package_path(executed_source,root), sha256=scope.digest(executed_source)),
        verification_sources=[dict(file='source/verify_curve_amendment.py',sha256=scope.digest(__file__)),
                              dict(file='source/compare_curve_scope.py',sha256=scope.digest(scope.__file__))],
        method='Complete moving/buffer native equivalence, fixed-body scoped equivalence, explicit headstock-removal subset proofs and fresh complete relocated-hose separation from analytically bounded continuous motion. This is not blanket fixed-geometry equivalence or a new 35-state sweep.',
        native_read_method='Saved BREP members extracted one component at a time, with recorded unit-scale LinkTransform=true placement chains applied. BREP/object placement agreement and manifest targets checked. No full FreeCAD document opened, recomputed or saved; final native recompute has its own report.',
        envelopes_mm=[[-120,-38,-32,32,-5.2,15.8],[38,120,-32,32,-5.2,15.8]],
        compared_parameters=old_params, changed_parameters=changed_parameters,
        saved_parameter_cell_contents_unchanged=not changed_cell_contents,
        coupling_pivots_mm=new_pivots, compared_instances=len(rows), comparisons=rows,
        removed_fixed_material=removed, relocated_hose_checks=relocations,
        continuous_motion_envelopes=envelopes, different_outside_scope=outside,
        retained_measured_minimum_mm=prior_minimum, limiting_pair_identity=closest,
        source_files_preserved=preserved, failures=failures,
        physical_running='NOT RUN', seconds=amendment_clock.time()-start,
        scope='Transfers only the specified finite yaw/coupling/interface/service checks to the corrected final master. Final native validity, static assembly contacts, exports, physical fits and running require their separate checks.')
    destination = root/'records/curve_scope_equivalence.json'
    destination.write_text(json.dumps(report,indent=2)+'\n')
    return report


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--project',type=Path,default=Path(__file__).resolve().parents[1])
    args = parser.parse_args()
    result = verify(args.project)
    print(json.dumps({k:result[k] for k in ['status','compared_instances','changed_parameters',
                                          'retained_measured_minimum_mm','source_files_preserved','seconds']},indent=2))
    if result['status'] != 'PASS':
        raise SystemExit(2)
