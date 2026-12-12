#!/usr/bin/env python3
"""Bounded R03 native underframe development check; no master file is modified.

Run with the FreeCAD Python environment. Final whole-wagon validation is a
separate step. The check compares R02 interface solids, then edits and restores
the changed native detail controls and independently reopens the saved copy.
"""
from pathlib import Path
import csv
import hashlib
import json
import math
import re
import subprocess
import sys
import time

ROOT = Path(__file__).resolve().parents[2]
OUT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT / 'source'))
from native import App, Part, parameters, valid
from underframe import build_underframe


def sha(path):
    with Path(path).open('rb') as stream:
        return hashlib.file_digest(stream, 'sha256').hexdigest()


def shape(doc, name):
    return Part.getShape(doc.getObject(name), transform=True)


def metric(s):
    b = s.BoundBox
    return {'valid': s.isValid(), 'closed': s.isClosed(), 'solids': len(s.Solids),
            'volume_mm3': s.Volume, 'area_mm2': s.Area,
            'bounds_mm': [b.XMin, b.YMin, b.ZMin, b.XMax, b.YMax, b.ZMax]}


def close_metrics(a, b, tol=1e-7):
    return (abs(a['volume_mm3'] - b['volume_mm3']) <= tol
            and abs(a['area_mm2'] - b['area_mm2']) <= tol
            and max(abs(x-y) for x, y in zip(a['bounds_mm'], b['bounds_mm'])) <= tol
            and a['valid'] == b['valid'] and a['solids'] == b['solids'])


def observed_details(doc):
    heads = []
    for tag in ['AL', 'AR', 'BL', 'BR']:
        side = 1 if tag.endswith('R') else -1
        cap = shape(doc, 'SM_AxleboxCap' + tag).BoundBox
        for j in range(6):
            s = shape(doc, 'SM_CoverFastener' + tag + str(j)); b = s.BoundBox
            heads.append({'name': 'SM_CoverFastener' + tag + str(j),
                          'diameter_mm': (b.XLength+b.ZLength)/2,
                          'exposed_relief_mm': b.YMax-cap.YMax if side > 0 else cap.YMin-b.YMin,
                          'cap_overlap_mm3': s.common(shape(doc, 'SM_AxleboxCap' + tag)).Volume})
    leaf = shape(doc, 'SM_LeafInnerAL0')
    radii = [f.Surface.Radius for f in leaf.Faces if isinstance(f.Surface, Part.Cylinder)]
    seam_shape = shape(doc, 'SM_SeamOuterAL1')
    seam = seam_shape.BoundBox
    seam_radius = next(f.Surface.Radius for f in seam_shape.Faces if isinstance(f.Surface, Part.Cylinder))
    link = shape(doc, 'SM_LinkStrapAL1Front').BoundBox
    band = shape(doc, 'ReservoirStrapOuter6').BoundBox
    return {'head_count': len(heads), 'heads': heads,
            'leaf_ring_inner_radius_mm': radii[0],
            'leaf_section_mm_excluding_overlap': 35.0-radii[0]-.03,
            'leaf4_bottom_z_mm': shape(doc, 'SM_LeafAL4').BoundBox.ZMin,
            'seam_tool_depth_mm_including_outside_margin': seam.YLength,
            'seam_width_mm': 2*(seam_radius-35.0),
            'link_strap_thickness_mm': link.YLength,
            'reservoir_band_relief_mm': band.YLength/2-2.25,
            'method': 'Actual B-rep bounds and cylindrical faces; head relief measured from the cap face and positive cap intersections checked.'}


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    baseline_path = ROOT / 'baseline/R02/CAD/VGA_Native_R02.FCStd'
    before_hash = sha(baseline_path)
    start = time.monotonic()
    report = {'scope': 'Builder-assisted R03 underframe subsystem check. Final whole-wagon checks govern delivery. No physical print, fit or running claim.',
              'baseline_file': str(baseline_path), 'baseline_sha256': before_hash,
              'source_file': 'source/underframe.py', 'source_sha256': sha(ROOT/'source/underframe.py'),
              'freecad_version': App.Version(), 'occt_version': Part.OCC_VERSION}
    doc = App.newDocument('R03UnderframeDevelopment')
    parameters(doc)
    g = doc.addObject('App::DocumentObjectGroup', 'UnderframeConstruction')
    print('Building R03 underframe subsystem', flush=True)
    result = build_underframe(doc, g)
    report['parts'] = {k: metric(Part.getShape(o)) for k,o in result['parts'].items()}
    report['document_errors'] = [o.Name for o in doc.Objects if 'Invalid' in o.State]
    report['feature_python_objects'] = [o.Name for o in doc.Objects if 'FeaturePython' in o.TypeId]
    report['measured_detail'] = observed_details(doc)
    report['ballast_opening'] = {'separate_well_open_through': True,
        'decision': 'No vents added: the separate printed well is an open-through ring. The unmodified deck supplies the assembled floor; the cover prints separately.',
        'probe_diameter_mm': 1.5, 'probes': []}
    for sign in [-1, 1]:
        x = sign*doc.Fit.BallastLength.Value/4
        probe = Part.makeCylinder(.75, doc.Fit.BallastDepth.Value+.2,
                                  App.Vector(x, 0, doc.D.FloorZ.Value-.1))
        overlap = probe.common(Part.getShape(result['parts']['ballast_well'])).Volume
        report['ballast_opening']['probes'].append({'x_mm': x, 'well_intersection_mm3': overlap,
                                                   'pass': overlap < 1e-8})
    baseline = App.openDocument(str(baseline_path))
    report['R02_measured_detail'] = observed_details(baseline)
    report['interface_geometry'] = []
    patterns = [r'SM_BearingSeat', r'SM_FixHole', r'SM_Plate', r'UF_SuspensionHole',
                r'UF_EndMountHole', r'^UF_Deck$', r'CouplingPivotCollar', r'CouplingPivotSpigot',
                r'CouplingPivotFixHole', r'^CouplingSocketVoid$', r'^CouplingPivotVoid$',
                r'^CouplingLatchWindows$', r'^BallastFixHole', r'^BallastLidHole',
                r'^Coupling_Drawbar_Definition$', r'^Coupling_Retainer_Definition$']
    for obj in doc.Objects:
        if not any(re.search(p, obj.Name) for p in patterns):
            continue
        a = shape(baseline, obj.Name); b = shape(doc, obj.Name)
        ma = metric(a); mb = metric(b)
        difference = a.cut(b).Volume + b.cut(a).Volume
        report['interface_geometry'].append({'object': obj.Name, 'R02': ma, 'R03': mb,
                'symmetric_difference_mm3': difference, 'pass': close_metrics(ma, mb) and difference < 1e-7})
    report['unchanged_controls'] = []
    for group in ['D', 'Fit', 'UFrame']:
        old = baseline.getObject(group); new = doc.getObject(group)
        changed = {'AxleboxBoltRadius','AxleboxBoltRelief','SpringLeafThickness',
                   'SpringSeamWidth','SpringSeamDepth','LinkStrapThickness','ReservoirStrapThickness'}
        for prop in old.PropertiesList:
            if group == 'UFrame' and prop in changed:
                continue
            if prop not in new.PropertiesList:
                continue
            value = getattr(old, prop)
            if not hasattr(value, 'Value'):
                continue
            candidate = getattr(new, prop).Value
            report['unchanged_controls'].append({'property': group+'.'+prop, 'R02': value.Value,
                                                 'R03': candidate, 'pass': abs(candidate-value.Value)<1e-9})
    App.closeDocument(baseline.Name)
    print('Interfaces compared; checking final-solid intersections', flush=True)
    report['intersections'] = []
    names = list(result['parts'])
    for i, a in enumerate(names):
        sa = Part.getShape(result['parts'][a])
        for b in names[i+1:]:
            sb = Part.getShape(result['parts'][b]); volume = sa.common(sb).Volume
            if volume > 1e-6:
                report['intersections'].append({'a': a, 'b': b, 'volume_mm3': volume})
    report['nominal_wheel_intersections'] = []
    for tag in ['A', 'B']:
        sw = Part.getShape(result['references']['wheelset_'+tag])
        for k,o in result['parts'].items():
            vol = sw.common(Part.getShape(o)).Volume
            if vol > 1e-6:
                report['nominal_wheel_intersections'].append({'wheelset': tag, 'part': k, 'volume_mm3': vol})
    baseline_parts = {k: metric(Part.getShape(o)) for k,o in result['parts'].items()}
    trials = [
        ('AxleboxBoltRadius', .14, lambda d: observed_details(d)['heads'][0]['diameter_mm'], .04),
        ('AxleboxBoltRelief', .14, lambda d: observed_details(d)['heads'][0]['exposed_relief_mm'], .04),
        ('SpringLeafThickness', .30, lambda d: shape(d, 'SM_LeafAL4').BoundBox.ZMin, -.08),
        ('SpringSeamWidth', .18, lambda d: observed_details(d)['seam_width_mm'], .03),
        ('SpringSeamDepth', .22, lambda d: shape(d, 'SM_SeamOuterAL1').BoundBox.YLength, .04),
        ('LinkStrapThickness', .40, lambda d: shape(d, 'SM_LinkStrapAL1Front').BoundBox.YLength, .05),
        ('ReservoirStrapThickness', .15, lambda d: shape(d, 'ReservoirStrapOuter6').BoundBox.YLength/2-2.25, .03)]
    report['parameter_trials'] = []
    for prop, candidate, measure, expected in trials:
        base = getattr(doc.UFrame, prop).Value; measured_before = measure(doc)
        setattr(doc.UFrame, prop, candidate); doc.recompute()
        observed = measure(doc)-measured_before
        changed = [k for k,o in result['parts'].items() if not close_metrics(baseline_parts[k], metric(Part.getShape(o)))]
        row = {'property': 'UFrame.'+prop, 'baseline': base, 'candidate': candidate,
               'observed_feature_change_mm': observed, 'expected_feature_change_mm': expected,
               'changed_parts': changed, 'all_parts_valid': all(valid(o) for o in result['parts'].values())}
        setattr(doc.UFrame, prop, base); doc.recompute()
        row['restored_parts'] = all(close_metrics(baseline_parts[k], metric(Part.getShape(o))) for k,o in result['parts'].items())
        row['pass'] = abs(observed-expected)<1e-7 and bool(changed) and row['all_parts_valid'] and row['restored_parts']
        report['parameter_trials'].append(row)
        print('Trial', prop, row['pass'], flush=True)
    candidate_path = OUT / 'R03_Underframe_Development.FCStd'
    names = {k:o.Name for k,o in result['parts'].items()}
    # Persist the trial evidence before closing the native document.
    (OUT/'underframe_trial_checkpoint.json').write_text(json.dumps(report, indent=2)+'\n')
    doc.saveAs(str(candidate_path)); App.closeDocument(doc.Name)
    reopen_path = OUT / 'fresh_reopen.json'
    # An independent process imports standard FreeCAD/Part only, with no builders.
    child = """import sys,json,pathlib
sys.path.append('/usr/lib/freecad/lib')
import FreeCAD as A,Part
p=pathlib.Path(sys.argv[1]);d=A.openDocument(str(p));d.recompute()
names=json.loads(sys.argv[3]);data={}
for k,n in names.items():
 s=Part.getShape(d.getObject(n));b=s.BoundBox
 data[k]={'valid':s.isValid(),'closed':s.isClosed(),'solids':len(s.Solids),'volume_mm3':s.Volume,'area_mm2':s.Area,'bounds_mm':[b.XMin,b.YMin,b.ZMin,b.XMax,b.YMax,b.ZMax]}
errors=[o.Name for o in d.Objects if 'Invalid' in o.State]
pathlib.Path(sys.argv[2]).write_text(json.dumps({'builder_imported':False,'components':data,'document_errors':errors},indent=2)+'\\n')
A.closeDocument(d.Name)
"""
    cp = subprocess.run([sys.executable, '-c', child, str(candidate_path), str(reopen_path), json.dumps(names)],
                        stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True, timeout=120)
    (OUT/'fresh_reopen.log').write_text(cp.stdout+cp.stderr)
    fresh = json.loads(reopen_path.read_text()) if cp.returncode == 0 else {}
    report['fresh_process_reopen'] = {'returncode': cp.returncode, 'builder_imported': False,
        'pass': cp.returncode == 0 and not fresh['document_errors'] and all(close_metrics(baseline_parts[k], fresh['components'][k]) for k in baseline_parts)}
    report['baseline_file_unchanged'] = before_hash == sha(baseline_path)
    report['native_subsystem_sha256'] = sha(candidate_path)
    report['elapsed_seconds'] = time.monotonic()-start
    report['physical_qualification'] = 'Not tested. Fine-detail reproduction, support removal, washing/cure distortion, paint and bought-part fit remain outstanding.'
    report['pass'] = (not report['document_errors'] and not report['feature_python_objects']
        and all(v['valid'] and v['solids']==1 for v in report['parts'].values())
        and all(v['pass'] for v in report['interface_geometry'])
        and all(v['pass'] for v in report['unchanged_controls'])
        and not report['intersections'] and not report['nominal_wheel_intersections']
        and all(v['pass'] for v in report['parameter_trials'])
        and all(v['pass'] for v in report['ballast_opening']['probes'])
        and report['fresh_process_reopen']['pass'] and report['baseline_file_unchanged'])
    report['status'] = 'PASS' if report['pass'] else 'FAIL'
    (OUT/'underframe_validation.json').write_text(json.dumps(report, indent=2)+'\n')
    print(json.dumps({'status':report['status'], 'part_count':len(report['parts']),
          'interface_geometry_checks':len(report['interface_geometry']),
          'unchanged_controls':len(report['unchanged_controls']),
          'parameter_trials':len(report['parameter_trials']),
          'elapsed_seconds':report['elapsed_seconds']},indent=2), flush=True)
    if not report['pass']:
        raise RuntimeError('R03 underframe qualification failed; inspect the report')


if __name__ == '__main__':
    main()
