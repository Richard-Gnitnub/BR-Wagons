#!/usr/bin/env python3
"""Independent native Bass checks, performed only on a disposable FCStd copy.

The delivered master and accepted OCA source are read but never saved by this
script. Run with /usr/bin/python3 verify_native.py. The report records digital
geometry/behaviour checks; it does not qualify a physical print or train.
"""
import argparse
import collections
import hashlib
import itertools
import json
import math
import sys
import time
import traceback
from pathlib import Path

for location in ['/usr/lib/freecad/lib', '/usr/lib/freecad/Mod']:
    if location not in sys.path:
        sys.path.append(location)
import FreeCAD as A
import Part

ap = argparse.ArgumentParser()
ap.add_argument('--root', type=Path, default=Path(__file__).resolve().parent)
ap.add_argument('--work', type=Path)
ap.add_argument('--report', type=Path)
args = ap.parse_args()
root = args.root.resolve()
manifest = json.loads((root / 'build_manifest.json').read_text())
old_manifest = json.loads((root / 'source/oca_t05_manifest.json').read_text())
master = root / manifest['native_file']
source = root / manifest['source_file']
r01_source = root / 'source/Bass_ZDA_R01_Baseline.FCStd'
side_rebuild = json.loads((root / 'side_baseline_rebuild.json').read_text())
parameter_rows = side_rebuild['parameter_rows']
work = (args.work or root / '_validation_work.FCStd').resolve()
report = (args.report or root / 'verification_native_independent.json').resolve()
if work in [master.resolve(), source.resolve()]:
    raise ValueError('The disposable work file must differ from both sources.')
work.parent.mkdir(parents=True, exist_ok=True)
report.parent.mkdir(parents=True, exist_ok=True)
sha = lambda p: hashlib.sha256(p.read_bytes()).hexdigest()
master_hash, source_hash, r01_hash = sha(master), sha(source), sha(r01_source)
started = time.time()
record = {
    'model': manifest['model'], 'master': str(master),
    'master_sha256_before': master_hash, 'source_sha256_before': source_hash,'r01_baseline_sha256':r01_hash,
    'work_copy': str(work),
    'runtime': {'freecad': A.Version(), 'python': sys.version,
                'occt': Part.OCC_VERSION},
    'checks': [],
    'not_run': ['PreForm slicing, supports and layer inspection',
                'Physical print, curing, fit and running',
                'Global minimum wall analysis',
                'FreeCAD OpenGL visual inspection'],
    'method': ('Open final native file, save/reopen a separate work copy; '
               'inspect final solids; compare all accepted source solids; '
               'change native spreadsheet controls and measure geometry/links; '
               'restore; check selected wall lines and new-component collisions; '
               'save and reopen restored work copy.')}


def checkpoint():
    record['elapsed_seconds'] = round(time.time() - started, 3)
    report.write_text(json.dumps(record, indent=2))


def check(name, passed, **data):
    item = {'check': name, 'status': 'PASS' if passed else 'FAIL', **data}
    record['checks'].append(item)
    print(item['status'], name, flush=True)
    checkpoint()
    return passed


def bbox(shape):
    b = shape.BoundBox
    return [getattr(b, k) for k in
            ['XMin', 'XMax', 'YMin', 'YMax', 'ZMin', 'ZMax']]


def numeric(value):
    return float(value.Value if hasattr(value, 'Value') else value)


def states(document):
    return [{'name': o.Name, 'type': o.TypeId, 'state': list(o.State),
             'message': o.getStatusString()}
            for o in document.Objects
            if 'Invalid' in o.State or 'Error' in o.State]


def snapshot(document, names):
    result = {}
    for name in names:
        obj = document.getObject(name)
        if obj is None:
            result[name] = {'null': True, 'missing': True}
            continue
        shape = obj.Shape
        result[name] = {'null': shape.isNull()}
        if not shape.isNull():
            result[name].update(valid=shape.isValid(), solids=len(shape.Solids),
                                volume_mm3=shape.Volume, bounds_mm=bbox(shape))
    return result


def same_snap(first, second, tol=1e-6):
    if first.keys() != second.keys():
        return False
    for name in first:
        x, y = first[name], second[name]
        if any(x.get(k) != y.get(k) for k in ['null', 'valid', 'solids']):
            return False
        if not x.get('null'):
            if abs(x['volume_mm3'] - y['volume_mm3']) > tol:
                return False
            if max(abs(u-v) for u, v in zip(x['bounds_mm'], y['bounds_mm'])) > tol:
                return False
    return True


def valid_parts(document, names):
    result = snapshot(document, names)
    passed = all(not v['null'] and v['valid'] and v['solids'] == 1
                 and v['volume_mm3'] > 0 for v in result.values())
    return passed, result


def link_check(document, names):
    failures, count = [], 0
    for name in names:
        src = document.getObject(name)
        for prefix in ['Assembled_', 'Exploded_']:
            link = document.getObject(prefix + name)
            count += 1
            if link is None:
                failures.append({'name': prefix+name, 'error': 'Missing link'})
                continue
            try:
                delta = link.LinkPlacement.Base
                expected = [x+delta[i//2] for i, x in enumerate(bbox(src.Shape))]
                actual = bbox(link.Shape)
                ve = abs(link.Shape.Volume - src.Shape.Volume)
                be = max(abs(a-b) for a, b in zip(actual, expected))
                if (link.TypeId != 'App::Link' or link.LinkedObject != src
                        or ve > 1e-6 or be > 1e-6):
                    failures.append({'name': link.Name,
                                     'linked_source': getattr(link.LinkedObject, 'Name', None),
                                     'volume_error_mm3': ve, 'bounds_error_mm': be})
            except Exception as exc:
                failures.append({'name': prefix+name, 'error': repr(exc)})
    return count, failures


def bounds_overlap(a, b, tol=1e-7):
    aa, bb = a.BoundBox, b.BoundBox
    return all(min(getattr(aa, k+'Max'), getattr(bb, k+'Max'))
               - max(getattr(aa, k+'Min'), getattr(bb, k+'Min')) > tol
               for k in ['X', 'Y', 'Z'])


doc = A.openDocument(str(master))
doc.recompute()
doc.saveAs(str(work))
A.closeDocument(doc.Name)
doc = A.openDocument(str(work))
doc.recompute()
printed = manifest['printed_parts']
refs = manifest['reference_parts']
retained = manifest['retained_parts']
new = manifest['new_parts']
allnames = printed + refs
baseline = snapshot(doc, allnames)
check('Native recompute states', not states(doc), errors=states(doc),
      object_count=len(doc.Objects))
passed, part_state = valid_parts(doc, printed)
check('Final manufactured parts are valid single solids', passed,
      part_count=len(printed), parts=part_state)
bad = [{'name': o.Name, 'type': o.TypeId} for o in doc.Objects
       if 'Python' in o.TypeId or o.TypeId in ['Part::Feature', 'PartDesign::Feature']]
check('Native self-contained construction', not bad, custom_or_frozen_objects=bad,
      types=dict(collections.Counter(o.TypeId for o in doc.Objects)))
sketches = [o for o in doc.Objects if o.TypeId == 'Sketcher::SketchObject']
check('Sketch constraints', all(o.FullyConstrained for o in sketches),
      count=len(sketches), underconstrained=[o.Name for o in sketches if not o.FullyConstrained])
count, failures = link_check(doc, allnames)
check('Both linked arrangements match source geometry', not failures,
      link_count=count, failures=failures)

src = A.openDocument(str(source))
src.recompute()
preservation = {}
for name in retained:
    before, after = src.getObject(name).Shape, doc.getObject(name).Shape
    identical = before.exportBrepToString() == after.exportBrepToString()
    difference = 0.0 if identical else before.cut(after).Volume + after.cut(before).Volume
    preservation[name] = {
        'brep_serialisation_identical': identical,
        'symmetric_difference_mm3': difference,
        'volume_delta_mm3': after.Volume-before.Volume,
        'maximum_bound_change_mm': max(abs(x-y) for x, y in zip(bbox(before), bbox(after)))}
A.closeDocument(src.Name)
expected_retained = old_manifest['printed_parts']
preserved = (retained == expected_retained and len(retained) == 22
             and source_hash == manifest['source_sha256']
             and all(abs(v['volume_delta_mm3']) < 1e-6
                     and v['maximum_bound_change_mm'] < 1e-7
                     and v['symmetric_difference_mm3'] < 1e-6
                     for v in preservation.values()))
check('All 22 components match the isolated R02 side-corrected OCA baseline', preserved,
      parts=preservation, expected_retained_names=expected_retained,
      source_hash_matches_manifest=source_hash == manifest['source_sha256'])

r01=A.openDocument(str(r01_source));r01.recompute()
changed_names={n for n in printed if n.startswith(('BodyDoor','BodyStanchion','HandbrakeAssembly')) or n=='TimberFloorInsertBody'}
unchanged_names=[n for n in printed if n not in changed_names]
continuity={}
for name in printed:
    before,after=r01.getObject(name).Shape,doc.getObject(name).Shape
    identical=before.exportBrepToString()==after.exportBrepToString()
    lost,gained=(0.0,0.0) if identical else (before.cut(after).Volume,after.cut(before).Volume)
    continuity[name]={'intended_changed':name in changed_names,'brep_serialisation_identical':identical,
                      'old_minus_new_mm3':lost,'new_minus_old_mm3':gained,
                      'volume_delta_mm3':after.Volume-before.Volume,
                      'maximum_bound_change_mm':max(abs(a-b) for a,b in zip(bbox(before),bbox(after)))}
A.closeDocument(r01.Name)
check('R01 continuity: 21 unchanged parts and 13 bounded side/brake/floor revisions',
      len(unchanged_names)==21 and len(changed_names)==13 and
      all(v['old_minus_new_mm3']+v['new_minus_old_mm3']<1e-7 and abs(v['volume_delta_mm3'])<1e-6
          and v['maximum_bound_change_mm']<1e-7 for n,v in continuity.items() if n in unchanged_names) and
      all(continuity[n]['old_minus_new_mm3']+continuity[n]['new_minus_old_mm3']>1e-6 for n in changed_names),
      unchanged_names=unchanged_names,revised_names=sorted(changed_names),parts=continuity)

p, s = doc.Parameters, doc.Bass
def side_section(name,sign,z,x=10.0):
    line=Part.makeLine(A.Vector(x,sign*15,z),A.Vector(x,sign*17.3,z))
    intersection=doc.getObject(name).Shape.common(line)
    if intersection.isNull() or intersection.Length<=0:raise RuntimeError('Missing door section '+name)
    return intersection.BoundBox
right_floor=side_section('BodyDoorRightB',1,numeric(p.FloorTop)-0.1)
left_floor=side_section('BodyDoorLeftB',-1,numeric(p.FloorTop)-0.1)
actual = {
    'wheelbase_mm': doc.WheelsetReferenceB.Shape.BoundBox.Center.x - doc.WheelsetReferenceA.Shape.BoundBox.Center.x,
    'frame_length_mm': doc.MainFrame.Shape.BoundBox.XLength,
    'body_top_mm': doc.BodyEndB.Shape.BoundBox.ZMax,
    'body_outer_width_mm': doc.BodyDoorRightB.Shape.BoundBox.YMax - doc.BodyDoorLeftB.Shape.BoundBox.YMin,
    'between_door_inner_faces_mm': doc.BodyDoorRightB.Shape.BoundBox.YMin - doc.BodyDoorLeftB.Shape.BoundBox.YMax,
    'floor_top_mm': doc.TimberFloorInsertBody.Shape.BoundBox.ZMax,
    'floor_length_mm': doc.TimberFloorInsertBody.Shape.BoundBox.XLength,
    'floor_width_mm': doc.TimberFloorInsertBody.Shape.BoundBox.YLength,
    'floor_thickness_mm': doc.TimberFloorInsertBody.Shape.BoundBox.ZLength,
    'floor_right_edge_gap_mm': right_floor.YMin - doc.TimberFloorInsertBody.Shape.BoundBox.YMax,
    'floor_left_edge_gap_mm': doc.TimberFloorInsertBody.Shape.BoundBox.YMin - left_floor.YMax,
    'floor_end_gap_mm': numeric(p.BodyInsideLength)/2 - doc.TimberFloorInsertBody.Shape.BoundBox.XMax,
    'buffer_head_diameter_mm': doc.HydraulicBufferBR.Shape.BoundBox.YLength,
    'buffer_centre_height_mm': doc.HydraulicBufferBR.Shape.BoundBox.Center.z,
    'length_over_buffer_heads_mm': doc.HydraulicBufferBR.Shape.BoundBox.XMax - doc.HydraulicBufferAR.Shape.BoundBox.XMin,
}
expected = {
    'wheelbase_mm': 6320/76.2, 'frame_length_mm': 10450/76.2,
    'body_top_mm': 2203/76.2, 'body_outer_width_mm': 2570/76.2,
    'between_door_inner_faces_mm': 2*numeric(p.BodyPrintedInnerY), 'floor_top_mm': 1298/76.2,
    'floor_length_mm': numeric(p.FloorInsertLength),
    'floor_width_mm': numeric(p.FloorInsertWidth),
    'floor_thickness_mm': numeric(p.FloorInsertThickness),
    'floor_right_edge_gap_mm': numeric(p.FloorEdgeClearance)+numeric(p.DoorWallThickness)-numeric(p.BodySheetAllowance),
    'floor_left_edge_gap_mm': numeric(p.FloorEdgeClearance)+numeric(p.DoorWallThickness)-numeric(p.BodySheetAllowance),
    'floor_end_gap_mm': numeric(p.FloorEdgeClearance),
    'buffer_head_diameter_mm': 457/76.2,
    'buffer_centre_height_mm': 1060/76.2,
    'length_over_buffer_heads_mm': (10450+2*520)/76.2,
}
check('Principal dimensions and static assembly clearances',
      all(abs(actual[k]-expected[k]) < 1e-6 for k in actual),
      measured_mm=actual, expected_mm=expected,
      interpretation='BR OC001A outer anchors retained. Resin door walls thicken inward; upper model interior is 0.8 mm narrower than nominal prototype inner-sheet datum. Floor clearance measured at X10, Z floor minus 0.1 mm within the local rebate, not from whole-door bounds.')

samples = []
for name, sign in [('BodyDoorRightB', 1), ('BodyDoorLeftB', -1)]:
    for x in [-10.0, 10.0]:
        line = Part.makeLine(A.Vector(x, sign*15, 22), A.Vector(x, sign*17.2, 22))
        samples.append({'part': name, 'x_mm': x, 'z_mm': 22,
                        'thickness_mm': doc.getObject(name).Shape.common(line).Length,
                        'expected_mm': numeric(p.DoorWallThickness)})
for name, sign in [('BodyEndA', -1), ('BodyEndB', 1)]:
    line = Part.makeLine(A.Vector(sign*68, 0, 26), A.Vector(sign*70, 0, 26))
    samples.append({'part': name, 'y_mm': 0, 'z_mm': 26,
                    'thickness_mm': doc.getObject(name).Shape.common(line).Length,
                    'expected_mm': numeric(p.EndWallThickness)})
# The centred transverse pattern has a groove at X0 at the delivered 45-groove
# baseline. Its midpoint between seams and a groove are both sampled.
groove_count = int(numeric(p.FloorGrooveCount))
pitch = numeric(p.FloorPlankPitch)
first_groove = -(groove_count-1)*pitch/2
groove_x = first_groove + (groove_count//2)*pitch
for x, is_groove in [(groove_x, True), (groove_x+pitch/2, False), (-40.0, False)]:
    line = Part.makeLine(A.Vector(x, 0, 15), A.Vector(x, 0, 18))
    samples.append({'part': 'TimberFloorInsertBody', 'x_mm': x, 'y_mm': 0,
                    'station': 'groove' if is_groove else 'plank surface',
                    'thickness_mm': doc.TimberFloorInsertBody.Shape.common(line).Length,
                    'expected_mm': numeric(p.FloorInsertThickness) - (numeric(p.FloorGrooveDepth) if is_groove else 0)})
check('Sampled door, end and floor thicknesses',
      all(abs(v['thickness_mm']-v['expected_mm']) < 1e-6 for v in samples),
      samples=samples, coverage='Nine exact line-intersection samples, including the floor beneath a groove; not a global minimum-thickness claim.')


def edit_trial(sheet_name, alias, delta, judge, description):
    sheet = doc.getObject(sheet_name)
    row_map = manifest['parameter_rows'] if sheet_name == 'Bass' else parameter_rows
    cell = 'B'+str(row_map[alias])
    original = sheet.getContents(cell)
    oldvalue = numeric(getattr(sheet, alias))
    before = snapshot(doc, allnames)
    before_links = {prefix+n: bbox(doc.getObject(prefix+n).Shape)
                    for n in allnames for prefix in ['Assembled_', 'Exploded_']}
    try:
        sheet.set(cell, '='+format(oldvalue+delta, '.12g')+' mm')
        doc.recompute()
        after = snapshot(doc, allnames)
        effect = judge(before, after, before_links, oldvalue, delta)
        _, errors = link_check(doc, allnames)
        valid, _ = valid_parts(doc, printed)
        check('Parameter edit: '+sheet_name+'.'+alias,
              effect['pass'] and valid and not states(doc) and not errors,
              old_value_mm=oldvalue, new_value_mm=oldvalue+delta,
              expected_behaviour=description, effect=effect,
              part_validity=valid, native_errors=states(doc), link_errors=errors)
    except Exception as exc:
        check('Parameter edit: '+sheet_name+'.'+alias, False,
              error=repr(exc), traceback=traceback.format_exc())
    finally:
        sheet.set(cell, original)
        doc.recompute()
        restored = snapshot(doc, allnames)
        check('Parameter restore: '+sheet_name+'.'+alias,
              same_snap(baseline, restored) and not states(doc),
              baseline_bounds_and_volumes_restored=same_snap(baseline, restored),
              native_errors=states(doc))


def buffer_effect(before, after, before_links, oldvalue, delta):
    details = {}
    expected_volume = math.pi*((oldvalue+delta)**2-oldvalue**2)/4*numeric(s.BufferHeadThickness)
    for name in ['HydraulicBufferBR', 'HydraulicBufferBL', 'HydraulicBufferAR', 'HydraulicBufferAL']:
        a, b = before[name], after[name]
        ychange = (b['bounds_mm'][3]-b['bounds_mm'][2])-(a['bounds_mm'][3]-a['bounds_mm'][2])
        zchange = (b['bounds_mm'][5]-b['bounds_mm'][4])-(a['bounds_mm'][5]-a['bounds_mm'][4])
        xchange = max(abs(b['bounds_mm'][i]-a['bounds_mm'][i]) for i in [0, 1])
        dv = b['volume_mm3']-a['volume_mm3']
        details[name] = {'diameter_y_change_mm': ychange, 'diameter_z_change_mm': zchange,
                         'maximum_x_bound_change_mm': xchange, 'volume_change_mm3': dv,
                         'expected_volume_change_mm3': expected_volume,
                         'pass': abs(ychange-delta) < 1e-6 and abs(zchange-delta) < 1e-6
                                 and xchange < 1e-6 and abs(dv-expected_volume) < 1e-6}
    unchanged = same_snap({n: before[n] for n in retained}, {n: after[n] for n in retained})
    return {'pass': all(v['pass'] for v in details.values()) and unchanged,
            'buffers': details, 'all_22_retained_parts_unchanged': unchanged}


# Unchanged buffer edit behaviour is covered by the retained R01 validation.


def wall_effect(before, after, before_links, oldvalue, delta):
    skin_width = doc.BodyDoorRightBSkin.Shape.BoundBox.YLength
    outer_before = before['BodyDoorRightB']['bounds_mm'][3]-before['BodyDoorLeftB']['bounds_mm'][2]
    outer_after = after['BodyDoorRightB']['bounds_mm'][3]-after['BodyDoorLeftB']['bounds_mm'][2]
    door_names = old_manifest['door_parts']
    gains = {n: after[n]['volume_mm3']-before[n]['volume_mm3'] for n in door_names}
    other=[n for n in allnames if n not in door_names and n!='TimberFloorInsertBody']
    invariant=same_snap({n:before[n] for n in other},{n:after[n] for n in other})
    inner_change=after['BodyDoorRightB']['bounds_mm'][2]-before['BodyDoorRightB']['bounds_mm'][2]
    skin_outer=doc.BodyDoorRightBSkin.Shape.BoundBox.YMax
    rib_depth=doc.BodyDoorRightBRib1LegABody.Shape.BoundBox.YLength
    old_floor_width=before['TimberFloorInsertBody']['bounds_mm'][3]-before['TimberFloorInsertBody']['bounds_mm'][2]
    new_floor_width=after['TimberFloorInsertBody']['bounds_mm'][3]-after['TimberFloorInsertBody']['bounds_mm'][2]
    floor_width_change=new_floor_width-old_floor_width
    return {'pass': abs(skin_width-(oldvalue+delta)) < 1e-6
                    and abs(outer_after-outer_before) < 1e-6 and all(v > 0 for v in gains.values())
                    and abs(inner_change+delta)<1e-6 and invariant
                    and abs(skin_outer-wall_baseline['skin_outer'])<1e-7
                    and abs(rib_depth-wall_baseline['rib_depth'])<1e-7 and abs(floor_width_change+2*delta)<1e-6,
            'actual_skin_width_mm': skin_width,
            'overall_width_change_mm': outer_after-outer_before,
            'door_volume_changes_mm3': gains,
            'right_inner_face_change_mm':inner_change,'rib_depth_mm':rib_depth,
            'all_non_door_non_floor_parts_unchanged':invariant,'fitted_floor_width_change_mm':floor_width_change,
            'interpretation': 'Native wall thickens inward; exterior sheet datum, rail envelope and channel depth remain fixed. Frame/end seats stay fixed; the separate fitted floor narrows to retain removal clearance.'}


wall_baseline={'skin_outer':doc.BodyDoorRightBSkin.Shape.BoundBox.YMax,'rib_depth':doc.BodyDoorRightBRib1LegABody.Shape.BoundBox.YLength}
edit_trial('Parameters', 'DoorWallThickness', 0.05, wall_effect,
           'All six native door skins gain 0.05 mm inward thickness; exterior sheet and channel depth remain fixed. The fitted floor narrows 0.10 mm; frame/end seats and all other parts remain unchanged. Both link arrangements follow.')


def allowance_effect(before,after,before_links,oldvalue,delta):
    skin=doc.BodyDoorRightBSkin.Shape.BoundBox
    inner_move=after['BodyDoorRightB']['bounds_mm'][2]-before['BodyDoorRightB']['bounds_mm'][2]
    exterior_move=skin.YMax-wall_baseline['skin_outer']
    rib_change=doc.BodyDoorRightBRib1LegABody.Shape.BoundBox.YLength-wall_baseline['rib_depth']
    others=[n for n in allnames if n not in old_manifest['door_parts'] and n!='TimberFloorInsertBody']
    invariant=same_snap({n:before[n] for n in others},{n:after[n] for n in others})
    width_before=before['BodyDoorRightB']['bounds_mm'][3]-before['BodyDoorLeftB']['bounds_mm'][2]
    width_after=after['BodyDoorRightB']['bounds_mm'][3]-after['BodyDoorLeftB']['bounds_mm'][2]
    floor_change=(after['TimberFloorInsertBody']['bounds_mm'][3]-after['TimberFloorInsertBody']['bounds_mm'][2])-(before['TimberFloorInsertBody']['bounds_mm'][3]-before['TimberFloorInsertBody']['bounds_mm'][2])
    return {'pass':abs(inner_move-delta)<1e-6 and abs(exterior_move-delta)<1e-6
                   and abs(rib_change+delta)<1e-6 and abs(width_after-width_before)<1e-6 and abs(floor_change-2*delta)<1e-6 and invariant,
            'right_inner_face_move_mm':inner_move,'right_sheet_exterior_move_mm':exterior_move,
            'rib_depth_change_mm':rib_change,'overall_width_change_mm':width_after-width_before,
            'fitted_floor_width_change_mm':floor_change,'all_non_door_non_floor_parts_unchanged':invariant}


edit_trial('Parameters','BodySheetAllowance',0.02,allowance_effect,
           'Estimated sheet datum moves out 0.02 mm; fixed-thickness skin follows and channel depth reduces 0.02 mm within unchanged overall width. The fitted floor widens 0.04 mm; all other geometry stays unchanged.')


pivot_baseline_x=doc.HandbrakePivotBoss.Shape.BoundBox.Center.x
def pivot_effect(before,after,before_links,oldvalue,delta):
    move=doc.HandbrakePivotBoss.Shape.BoundBox.Center.x-pivot_baseline_x
    brake_names=['HandbrakeAssemblyLeft','HandbrakeAssemblyRight']
    changes={n:after[n]['volume_mm3']-before[n]['volume_mm3'] for n in brake_names}
    others=[n for n in allnames if n not in brake_names]
    invariant=same_snap({n:before[n] for n in others},{n:after[n] for n in others})
    return {'pass':abs(move-delta)<1e-6 and all(abs(v)>1e-7 for v in changes.values()) and invariant,
            'constructed_pivot_x_move_mm':move,'brake_volume_changes_mm3':changes,
            'all_non_brake_parts_unchanged':invariant}


edit_trial('Bass','HandbrakePivotOffsetX',0.3,pivot_effect,
           'Native pivot boss moves 0.30 mm in X; the short crank contour and both mirrored brake assemblies recompute. Every non-brake source remains unchanged.')


def floor_effect(before, after, before_links, oldvalue, delta):
    name = 'TimberFloorInsertBody'
    a, b = before[name]['bounds_mm'], after[name]['bounds_mm']
    dx = (b[1]-b[0])-(a[1]-a[0])
    dy = (b[3]-b[2])-(a[3]-a[2])
    dg = after['BodyDoorRightB']['bounds_mm'][2]-b[3]
    other_names = [n for n in allnames if n != name]
    unchanged = same_snap({n: before[n] for n in other_names}, {n: after[n] for n in other_names})
    return {'pass': abs(dx+2*delta) < 1e-6 and abs(dy+2*delta) < 1e-6
                    and abs(dg-(oldvalue+delta)) < 1e-6 and unchanged,
            'length_change_mm': dx, 'width_change_mm': dy,
            'measured_right_edge_clearance_mm': dg, 'all_other_parts_unchanged': unchanged}


# Unchanged floor-control edit behaviour is covered by R01; the new rebate is
# checked geometrically above and independently in the side review.


def explode_effect(before, after, before_links, oldvalue, delta):
    movements = {}
    tests = [('BodyDoorRightB', 2, delta), ('BodyDoorLeftB', 2, -delta),
             ('BodyEndB', 0, delta), ('BodyEndA', 0, -delta)]
    for name, index, expected_move in tests:
        key = 'Exploded_'+name
        movement = bbox(doc.getObject(key).Shape)[index]-before_links[key][index]
        movements[key] = {'axis': 'Y' if index == 2 else 'X', 'change_mm': movement,
                          'expected_mm': expected_move,
                          'pass': abs(movement-expected_move) < 1e-6}
    assembly_change = max(max(abs(a-b) for a, b in zip(
        bbox(doc.getObject('Assembled_'+n).Shape), before_links['Assembled_'+n])) for n in allnames)
    unchanged = same_snap(before, after)
    return {'pass': all(v['pass'] for v in movements.values()) and assembly_change < 1e-6 and unchanged,
            'selected_exploded_movements': movements,
            'maximum_assembled_bound_change_mm': assembly_change,
            'all_source_shapes_unchanged': unchanged}


edit_trial('Bass', 'ExplodeBody', 6, explode_effect,
           'Exploded sides move another 6 mm outwards in Y and ends another 6 mm in X; every physical source and every assembled link remain unchanged.')

newset = changed_names
candidate_count = exact_count = 0
collisions, boolean_errors = [], []
for a, b in itertools.combinations(allnames, 2):
    if a not in newset and b not in newset:
        continue
    candidate_count += 1
    sa, sb = doc.getObject(a).Shape, doc.getObject(b).Shape
    if not bounds_overlap(sa, sb):
        continue
    exact_count += 1
    try:
        common = sa.common(sb)
        if common.Volume > 1e-6:
            collisions.append({'a': a, 'b': b, 'volume_mm3': common.Volume,
                               'bounds_mm': bbox(common)})
    except Exception as exc:
        boolean_errors.append({'a': a, 'b': b, 'error': repr(exc)})
check('Revised side/post/brake/floor component collision screen', not collisions and not boolean_errors,
      candidate_pairs=candidate_count, exact_boolean_pairs=exact_count,
      positive_volume_intersections=collisions, boolean_errors=boolean_errors,
      positive_volume_tolerance_mm3=1e-6,
      scope='All pairs involving one of the 13 revised door/post/brake/floor components against all manufactured and reference shapes. Unchanged-part pair results are inherited from R01. Physical fits are untested; vertical floor removal has a separate exact swept-footprint audit.')

doc.recompute()
doc.saveAs(str(work))
A.closeDocument(doc.Name)
doc = A.openDocument(str(work))
doc.recompute()
reopened = snapshot(doc, allnames)
count, failures = link_check(doc, allnames)
check('Restored work copy saves and reopens',
      same_snap(baseline, reopened) and not states(doc) and not failures,
      baseline_restored=same_snap(baseline, reopened), native_errors=states(doc),
      link_count=count, link_errors=failures)
A.closeDocument(doc.Name)
record['master_sha256_after'], record['source_sha256_after'] = sha(master), sha(source)
check('Master and accepted source files unchanged',
      record['master_sha256_after'] == master_hash and record['source_sha256_after'] == source_hash and sha(r01_source)==r01_hash)
record['overall_status'] = 'PASS' if all(x['status'] == 'PASS' for x in record['checks']) else 'FAIL'
record['pass_count'] = sum(x['status'] == 'PASS' for x in record['checks'])
record['fail_count'] = sum(x['status'] == 'FAIL' for x in record['checks'])
checkpoint()
print('VALIDATION_COMPLETE', record['overall_status'], report, flush=True)
raise SystemExit(0 if record['overall_status'] == 'PASS' else 1)
