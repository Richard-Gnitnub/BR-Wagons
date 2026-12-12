"""Targeted native R02 verification. Never saves over the delivered document."""
from pathlib import Path
import hashlib
import json
import math
import shutil
import sys
import time
import traceback

sys.path[:] = [p for p in sys.path if 'VBB_R02/source' not in p and 'VBB_R01/source' not in p]
sys.path.insert(0, '/usr/lib/freecad-python3/lib')
import FreeCAD as App
import Part

ROOT=Path(__file__).resolve().parents[1]
ORIGINAL=ROOT/'VBB_R02.FCStd'
OUT=ROOT/'evidence/roof_native_validation.json'
EXHAUSTIVE_BASELINE=OUT.parent/'roof_exhaustive_baseline.json'
COPY=ROOT/'evidence/runtime_work/R02_roof_validation.FCStd'
COPY.parent.mkdir(parents=True,exist_ok=True)

def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
run_started=time.monotonic()
report={'file':str(ORIGINAL),'sha256':sha(ORIGINAL),'checks':[],'status':'RUNNING',
        'method':'Stock FreeCAD on an independent file copy; each forward edit uses ordinary recompute. Reset between trials by closing without saving and reopening the unchanged copy. Reverse-edit restoration is not repeated here. No build helpers are imported and no native file is saved.',
        'scope':'Changed body/roof geometry and two representative parameter edits. Unchanged running-gear tests are not duplicated.',
        'physical_checks':'Not run: print/cure shrinkage, assembly fit, support/slicer and rolling checks.'}
report['distance_method']='For the final native Part::MultiFuse body, distance from its union to the external roof is the minimum of exact distances from all nine native input shapes. No tolerance change, surface approximation or builder import. The default result is cross-checked once against the preserved exhaustive whole-body baseline for the same file SHA.'

def output():OUT.write_text(json.dumps(report,indent=2)+'\n')
def check(name,passed,**data):
    v={'name':name,'passed':bool(passed),**data};report['checks'].append(v)
    print(json.dumps(v),flush=True);output()
def bounds(sh):
    b=sh.optimalBoundingBox();return [b.XMin,b.YMin,b.ZMin,b.XMax,b.YMax,b.ZMax]

shutil.copy2(ORIGINAL,COPY)
print('OPENING_AND_RECOMPUTING_COPY',flush=True)
d=App.openDocument(str(COPY));d.recompute()
print('OPENED',time.monotonic()-run_started,flush=True)
p=d.getObject('Parameters')
body=next(o for o in d.Objects if 'PartID' in o.PropertiesList and o.PartID=='01_BodyShell')
roof=next(o for o in d.Objects if 'PartID' in o.PropertiesList and o.PartID=='02_Roof')

def val(n):
    v=getattr(p,n);return float(v.Value if hasattr(v,'Value') else v)
def section_top():
    x=val('FrameLength')/2-val('WallThickness')/2
    line=Part.makeLine(App.Vector(x,15,30),App.Vector(x,15,55))
    return max(v.Point.z for v in body.Shape.common(line).Vertexes)
def union_distance():
    if body.TypeId!='Part::MultiFuse' or len(body.Shapes)!=9:
        raise RuntimeError('Expected the final nine-input native MultiFuse body; refusing an unsupported decomposition.')
    if body.Placement.Base.Length>1e-10 or abs(body.Placement.Rotation.Angle)>1e-10:
        raise RuntimeError('Body placement is not identity; native child-space distance needs an explicit transform.')
    entries=[];best=None
    for child in body.Shapes:
        started=time.monotonic()
        result=child.Shape.distToShape(roof.Shape)
        entries.append({'name':child.Name,'type':child.TypeId,'distance_mm':result[0],
                        'seconds':time.monotonic()-started})
        print('UNION_INPUT_GAP',child.Name,result[0],entries[-1]['seconds'],flush=True)
        if best is None or result[0]<best[0]:best=result
    return best,entries
def state(label='state'):
    measured_at=time.monotonic()
    print('MEASURING',label,flush=True)
    dist,inputs=union_distance()
    print('GAP_MEASURED',label,dist[0],time.monotonic()-measured_at,flush=True)
    rb=bounds(roof.Shape)
    hem_line=Part.makeLine(App.Vector(10,val('RoofWidth')/2-1,rb[2]+.25),
                           App.Vector(10,val('RoofWidth')/2+1,rb[2]+.25))
    hem_thickness=sum(e.Length for e in roof.Shape.common(hem_line).Edges)
    radii=sorted(set(round(f.Surface.Radius,9) for f in roof.Shape.Faces
                     if hasattr(f.Surface,'Radius') and f.Surface.Radius>20))
    result={'body_valid':body.Shape.isValid(),'roof_valid':roof.Shape.isValid(),
            'body_solids':len(body.Shape.Solids),'roof_solids':len(roof.Shape.Solids),
            'body_bbox':bounds(body.Shape),'roof_bbox':rb,
            'actual_hem_thickness_at_section_mm':hem_thickness,
            'body_volume_mm3':body.Shape.Volume,'roof_volume_mm3':roof.Shape.Volume,
            'exact_minimum_clearance_mm':dist[0],
            'exact_union_input_distances':inputs,
            'closest_pair_mm':[[[v.x,v.y,v.z] for v in pair] for pair in dist[1][:3]],
            'overlap_mm3':body.Shape.common(roof.Shape).Volume,
            'roof_cylindrical_face_radii_mm':radii,
            'end_wall_section_top_at_y15_mm':section_top()}
    result['measurement_seconds']=time.monotonic()-measured_at
    print('MEASURED',label,result['measurement_seconds'],flush=True)
    return result

try:
    baseline=state('baseline');report['baseline']=baseline
    prior=json.loads(EXHAUSTIVE_BASELINE.read_text())
    check('native union decomposition matches established whole-body baseline',
          prior['sha256']==report['sha256'] and abs(prior['baseline']['exact_minimum_clearance_mm']-baseline['exact_minimum_clearance_mm'])<1e-8,
          baseline_reference=str(EXHAUSTIVE_BASELINE),baseline_reference_sha256=sha(EXHAUSTIVE_BASELINE),
          exhaustive_gap_mm=prior['baseline']['exact_minimum_clearance_mm'],decomposed_gap_mm=baseline['exact_minimum_clearance_mm'])
    b=baseline['roof_bbox'];actual_width=b[4]-b[1]
    actual_radius=max(baseline['roof_cylindrical_face_radii_mm'])
    actual_rise=actual_radius-math.sqrt(actual_radius**2-(actual_width/2)**2)
    check('R02 production roof envelope and circular rise',
          abs(actual_width-2692/76.2)<1e-6 and abs(b[5]-3746/76.2)<1e-6 and abs(actual_rise-5.4)<1e-6,
          measured_width_mm=actual_width,measured_crown_mm=b[5],measured_radius_mm=actual_radius,measured_rise_mm=actual_rise,
          target_rise_mm=5.4,source_uncertainty_mm=0.3)
    check('R02 hem bottom and fixed thickness',
          abs(b[2]-(3746/76.2-7.34))<1e-6 and abs(baseline['actual_hem_thickness_at_section_mm']-.25)<1e-8,
          measured_hem_bottom_mm=b[2],measured_hem_thickness_mm=baseline['actual_hem_thickness_at_section_mm'])
    check('body and roof have declared minimum joint allowance',
          baseline['exact_minimum_clearance_mm']>=val('JointClearance')-1e-6 and baseline['overlap_mm3']<1e-6,
          minimum_mm=baseline['exact_minimum_clearance_mm'],required_mm=val('JointClearance'),overlap_mm3=baseline['overlap_mm3'])
    check('changed components remain valid single solids',
          baseline['body_valid'] and baseline['roof_valid'] and baseline['body_solids']==1 and baseline['roof_solids']==1)
    report['edits']=[]
    for alias,new in [('JointClearance',.2),('RoofRise',5.5)]:
        addr=p.getCellFromAlias(alias);old=p.getContents(addr);before=val(alias)
        print('EDIT',alias,before,'TO',new,flush=True)
        edit_started=time.monotonic()
        p.set(addr,str(new)+' mm');d.recompute()
        recompute_seconds=time.monotonic()-edit_started
        print('EDIT_RECOMPUTED',alias,recompute_seconds,flush=True)
        changed=state(alias)
        changed_errors=[{'name':o.Name,'state':list(o.State)} for o in d.Objects
                        if any(s in o.State for s in ('Error','Invalid'))]
        valid=changed['body_valid'] and changed['roof_valid'] and changed['body_solids']==1 and changed['roof_solids']==1 and not changed_errors
        if alias=='JointClearance':
            ok=valid and changed['exact_minimum_clearance_mm']>=new-1e-6 and changed['body_volume_mm3']<baseline['body_volume_mm3']
            ok=ok and max(abs(x-y) for x,y in zip(changed['roof_bbox'],baseline['roof_bbox']))<1e-6
        else:
            radius=max(changed['roof_cylindrical_face_radii_mm'])
            rise=radius-math.sqrt(radius**2-(actual_width/2)**2)
            ok=valid and abs(rise-new)<1e-6 and abs(changed['roof_bbox'][5]-baseline['roof_bbox'][5])<1e-6
            ok=ok and abs(changed['roof_bbox'][2]-baseline['roof_bbox'][2]+new-before)<1e-6
            ok=ok and abs(changed['end_wall_section_top_at_y15_mm']-baseline['end_wall_section_top_at_y15_mm'])>.01
            ok=ok and changed['exact_minimum_clearance_mm']>=val('JointClearance')-1e-6
        report['edits'].append({'alias':alias,'baseline':before,'changed_to':new,
                                'recompute_seconds':recompute_seconds,'state':changed,
                                'native_feature_errors':changed_errors})
        check(alias+' updates actual native geometry coherently',ok,minimum_clearance_mm=changed['exact_minimum_clearance_mm'])
        print('RESET_BY_CLOSE_WITHOUT_SAVE_AND_REOPEN',alias,flush=True)
        App.closeDocument(d.Name)
        d=None
        d=App.openDocument(str(COPY));d.recompute()
        p=d.getObject('Parameters')
        body=next(o for o in d.Objects if 'PartID' in o.PropertiesList and o.PartID=='01_BodyShell')
        roof=next(o for o in d.Objects if 'PartID' in o.PropertiesList and o.PartID=='02_Roof')
        reset={'method':'Close without save and reopen unchanged copy; no ordinary reverse edit.',
               'file_copy_unchanged':sha(COPY)==report['sha256'],
               'parameter_back_to_baseline':abs(val(alias)-before)<1e-9,
               'body_volume_delta_mm3':body.Shape.Volume-baseline['body_volume_mm3'],
               'roof_volume_delta_mm3':roof.Shape.Volume-baseline['roof_volume_mm3'],
               'body_bbox':bounds(body.Shape),'roof_bbox':bounds(roof.Shape)}
        reset['passed']=reset['file_copy_unchanged'] and reset['parameter_back_to_baseline'] and abs(reset['body_volume_delta_mm3'])<1e-5 and abs(reset['roof_volume_delta_mm3'])<1e-5
        reset['passed']=reset['passed'] and max(abs(a-b) for a,b in zip(reset['body_bbox'],baseline['body_bbox']))<1e-6 and max(abs(a-b) for a,b in zip(reset['roof_bbox'],baseline['roof_bbox']))<1e-6
        report['edits'][-1]['reset']=reset
        print('RESET_COMPLETE',alias,reset['passed'],flush=True)
    check('baseline geometry reset by unsaved close and reopen between trials',
          all(e['reset']['passed'] for e in report['edits']),
          reverse_edit_restoration='NOT REPEATED; this run deliberately resets by reopen')
    errors=[{'name':o.Name,'state':list(o.State)} for o in d.Objects if any(s in o.State for s in ('Error','Invalid'))]
    check('no recompute errors after targeted edits',not errors,errors=errors)
except BaseException:
    report['exception']=traceback.format_exc()
    report['status']='ERROR'
    raise
finally:
    if d is not None:
        App.closeDocument(d.Name)
    report['sha256_after']=sha(ORIGINAL)
    check('delivered R02 original unchanged',report['sha256']==report['sha256_after'])
    report['status']='ERROR' if report.get('exception') else ('PASS' if all(c['passed'] for c in report['checks']) else 'FAIL')
    report['elapsed_seconds']=time.monotonic()-run_started
    output()
    print(report['status'],flush=True)
