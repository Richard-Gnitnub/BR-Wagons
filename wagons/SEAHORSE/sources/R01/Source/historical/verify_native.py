#!/usr/bin/env python3
"""Independent native geometry/behaviour checks on a disposable FCStd copy.

Never saves the supplied master. Results describe digital checks only.
Invoke with /usr/bin/python3 verify_native.py. The pack directory defaults to
this script's own directory; --root can select another complete pack.
The verified check algorithm is unchanged; only this default was made portable.
"""
import argparse,collections,hashlib,itertools,json,math,sys,time,traceback
from pathlib import Path
sys.path.extend(['/usr/lib/freecad/lib','/usr/lib/freecad/Mod'])
import FreeCAD as A,Part,Sketcher

SCRIPT_ROOT=Path(__file__).resolve().parent
ap=argparse.ArgumentParser();ap.add_argument('--root',type=Path,default=SCRIPT_ROOT)
ap.add_argument('--work',type=Path);ap.add_argument('--report',type=Path)
args=ap.parse_args();root=args.root.resolve();manifest=json.loads((root/'build_manifest.json').read_text())
master=root/manifest['native_file'];work=(args.work or root/'_validation_work.FCStd').resolve()
report=(args.report or root/'verification_native_independent.json').resolve()
source=root/manifest['source_file'];sha=lambda p:hashlib.sha256(p.read_bytes()).hexdigest()
master_hash=sha(master);source_hash=sha(source);started=time.time()
record={'model':manifest['model'],'master':str(master),'master_sha256_before':master_hash,'work_copy':str(work),
        'runtime':{'freecad':A.Version(),'python':sys.version,'occt':Part.OCC_VERSION},'checks':[],
        'not_run':['PreForm slicing and layer inspection','Physical print, curing, fit and running','FreeCAD OpenGL visual inspection','Global minimum wall analysis'],
        'method':'Read final FCStd, save separate work copy; native exact solid queries, parameter edits, source/link bounds and volume comparisons, sampled line intersections; restore and reopen work copy.'}


def checkpoint():
    record['elapsed_seconds']=round(time.time()-started,3)
    report.write_text(json.dumps(record,indent=2))


def check(name,passed,**data):
    item={'check':name,'status':'PASS' if passed else 'FAIL',**data};record['checks'].append(item)
    print(item['status'],name,flush=True);checkpoint();return passed


def bbox(shape):
    b=shape.BoundBox
    return [getattr(b,k) for k in ['XMin','XMax','YMin','YMax','ZMin','ZMax']]


def numeric(v):return float(v.Value if hasattr(v,'Value') else v)


def states(doc):
    return [{'name':o.Name,'type':o.TypeId,'state':list(o.State),'message':o.getStatusString()} for o in doc.Objects if 'Invalid' in o.State or 'Error' in o.State]


def snapshot(doc,names):
    result={}
    for n in names:
        s=doc.getObject(n).Shape
        result[n]={'null':s.isNull()}
        if not s.isNull():result[n].update(valid=s.isValid(),solids=len(s.Solids),volume_mm3=s.Volume,bounds_mm=bbox(s))
    return result


def same_snap(a,b,tol=1e-6):
    if a.keys()!=b.keys():return False
    for n in a:
        x,y=a[n],b[n]
        if x.get('null')!=y.get('null') or x.get('valid')!=y.get('valid') or x.get('solids')!=y.get('solids'):return False
        if not x.get('null'):
            if abs(x['volume_mm3']-y['volume_mm3'])>tol:return False
            if max(abs(u-v) for u,v in zip(x['bounds_mm'],y['bounds_mm']))>tol:return False
    return True


def valid_parts(doc,names):
    s=snapshot(doc,names)
    return all(not v['null'] and v['valid'] and v['solids']==1 and v['volume_mm3']>0 for v in s.values()),s


def link_check(doc,names):
    failures=[];count=0
    for n in names:
        source=doc.getObject(n)
        for prefix in ['Assembled_','Exploded_']:
            link=doc.getObject(prefix+n);count+=1
            if link is None:
                failures.append({'name':prefix+n,'error':'Missing link'});continue
            try:
                delta=link.LinkPlacement.Base
                expected=[x+delta[i//2] for i,x in enumerate(bbox(source.Shape))]
                actual=bbox(link.Shape)
                volume_error=abs(link.Shape.Volume-source.Shape.Volume)
                bound_error=max(abs(a-b) for a,b in zip(actual,expected))
                if link.TypeId!='App::Link' or link.LinkedObject!=source or volume_error>1e-6 or bound_error>1e-6:
                    failures.append({'name':link.Name,'linked_source':getattr(link.LinkedObject,'Name',None),
                                     'volume_error_mm3':volume_error,'bounds_error_mm':bound_error,
                                     'actual_bounds_mm':actual,'expected_bounds_mm':expected})
            except Exception as e:failures.append({'name':prefix+n,'error':repr(e)})
    return count,failures


def frame_intersection(a,b,tol=1e-7):
    aa,bb=a.BoundBox,b.BoundBox
    return all(min(getattr(aa,k+'Max'),getattr(bb,k+'Max'))-max(getattr(aa,k+'Min'),getattr(bb,k+'Min'))>tol for k in ['X','Y','Z'])


# Work in an independent file from the outset, then reopen that file.
doc=A.openDocument(str(master));doc.recompute();doc.saveAs(str(work));A.closeDocument(doc.Name)
doc=A.openDocument(str(work));doc.recompute()
printed=manifest['printed_parts'];refs=manifest['reference_parts'];retained=manifest['retained_parts'];new=manifest['new_parts']
allnames=printed+refs
baseline=snapshot(doc,allnames)
base_end={n:baseline[n] for n in retained}
check('Native recompute states',not states(doc),errors=states(doc),object_count=len(doc.Objects))
passed,parts_state=valid_parts(doc,printed)
check('Final manufactured parts are valid single solids',passed,parts=parts_state)
check('Native self-contained construction',not [o.Name for o in doc.Objects if 'Python' in o.TypeId or o.TypeId in ['Part::Feature','PartDesign::Feature']],
      custom_or_frozen_objects=[{'name':o.Name,'type':o.TypeId} for o in doc.Objects if 'Python' in o.TypeId or o.TypeId in ['Part::Feature','PartDesign::Feature']],types=dict(collections.Counter(o.TypeId for o in doc.Objects)))
sketches=[o for o in doc.Objects if o.TypeId=='Sketcher::SketchObject']
check('Sketch constraints',all(o.FullyConstrained for o in sketches),count=len(sketches),underconstrained=[o.Name for o in sketches if not o.FullyConstrained])
count,failures=link_check(doc,allnames)
check('Both linked arrangements match source geometry',not failures,link_count=count,failures=failures)

src=A.openDocument(str(source));src.recompute();preservation={}
for n in retained:
    before=src.getObject(n).Shape;after=doc.getObject(n).Shape
    raw_before=before.exportBrepToString();raw_after=after.exportBrepToString()
    identical=raw_before==raw_after
    symdiff=0.0 if identical else before.cut(after).Volume+after.cut(before).Volume
    preservation[n]={'brep_serialisation_identical':identical,'symmetric_difference_mm3':symdiff,
                     'volume_delta_mm3':after.Volume-before.Volume,
                     'maximum_bound_change_mm':max(abs(x-y) for x,y in zip(bbox(before),bbox(after)))}
A.closeDocument(src.Name)
check('Accepted underframe and ends preserved',all(abs(v['volume_delta_mm3'])<1e-6 and v['maximum_bound_change_mm']<1e-7 and v['symmetric_difference_mm3']<1e-6 for v in preservation.values()),parts=preservation,source_hash_matches_manifest=source_hash==manifest['source_sha256'])

# Principal dimensions from actual final shapes, not merely parameter cells.
p=doc.Parameters;s=doc.Seahorse
actual={
 'wheelbase_mm':doc.WheelsetReferenceB.Shape.BoundBox.Center.x-doc.WheelsetReferenceA.Shape.BoundBox.Center.x,
 'end_top_mm':doc.BodyEndB.Shape.BoundBox.ZMax,
 'side_top_mm':doc.FixedSideRight.Shape.BoundBox.ZMax,
 'side_length_mm':doc.FixedSideRight.Shape.BoundBox.XLength,
 'side_end_gap_mm':numeric(p.BodyInsideLength)/2-doc.FixedSideRight.Shape.BoundBox.XMax,
 'side_outer_width_mm':doc.FixedSideRight.Shape.BoundBox.YMax-doc.FixedSideLeft.Shape.BoundBox.YMin,
 'floor_length_mm':doc.SmoothFloorInsert.Shape.BoundBox.XLength,
 'floor_width_mm':doc.SmoothFloorInsert.Shape.BoundBox.YLength,
 'floor_thickness_mm':doc.SmoothFloorInsert.Shape.BoundBox.ZLength,
 'floor_side_gap_right_mm':doc.FixedSideRight.Shape.BoundBox.YMin-doc.SmoothFloorInsert.Shape.BoundBox.YMax,
 'floor_side_gap_left_mm':doc.SmoothFloorInsert.Shape.BoundBox.YMin-doc.FixedSideLeft.Shape.BoundBox.YMax,
 'floor_end_gap_mm':numeric(p.BodyInsideLength)/2-doc.SmoothFloorInsert.Shape.BoundBox.XMax,
 'overall_length_over_buffer_heads_mm':doc.HydraulicBufferBR.Shape.BoundBox.XMax-doc.HydraulicBufferAR.Shape.BoundBox.XMin,
}
expected={'wheelbase_mm':6320/76.2,'end_top_mm':2203/76.2,'side_top_mm':numeric(s.LowSideTop),'side_length_mm':numeric(s.SideLength),
          'side_end_gap_mm':numeric(s.SideEndGap),'side_outer_width_mm':2570/76.2,'floor_length_mm':numeric(s.FloorLength),
          'floor_width_mm':numeric(s.FloorWidth),'floor_thickness_mm':numeric(s.FloorThickness),
          'floor_side_gap_right_mm':numeric(s.FloorEdgeGap),'floor_side_gap_left_mm':numeric(s.FloorEdgeGap),'floor_end_gap_mm':numeric(s.FloorEdgeGap),
          'overall_length_over_buffer_heads_mm':(10450+2*520)/76.2}
check('Principal dimensions and static assembly clearances',all(abs(actual[k]-expected[k])<1e-6 for k in actual),measured_mm=actual,expected_mm=expected,
      interpretation='OCA diagram anchors and declared Seahorse photo/model parameters; no independent drawing for the Seahorse side height/rib positions.')

# Sample wall lines away from ribs, corners, holes and end stiffeners.
samples=[]
for n,sign in [('FixedSideRight',1),('FixedSideLeft',-1)]:
    z=numeric(p.FloorTop)+numeric(s.LowSideHeight)/2
    for x in [-25.0,0.0,25.0]:
        line=Part.makeLine(A.Vector(x,sign*15.0,z),A.Vector(x,sign*17.2,z))
        measured=doc.getObject(n).Shape.common(line).Length
        samples.append({'part':n,'station_x_mm':x,'z_mm':z,'thickness_mm':measured,'expected_mm':numeric(s.SideWall)})
for n,sign in [('BodyEndA',-1),('BodyEndB',1)]:
    z=26.0;line=Part.makeLine(A.Vector(sign*68.0,0,z),A.Vector(sign*70.0,0,z))
    samples.append({'part':n,'station_y_mm':0.0,'z_mm':z,'thickness_mm':doc.getObject(n).Shape.common(line).Length,'expected_mm':numeric(p.EndWallThickness)})
for x in [-40.0,0.0,40.0]:
    line=Part.makeLine(A.Vector(x,0,15),A.Vector(x,0,18))
    samples.append({'part':'SmoothFloorInsert','station_x_mm':x,'station_y_mm':0.0,'thickness_mm':doc.SmoothFloorInsert.Shape.common(line).Length,'expected_mm':numeric(s.FloorThickness)})
check('Sampled skin, end and floor thicknesses',all(abs(v['thickness_mm']-v['expected_mm'])<1e-6 for v in samples),samples=samples,
      coverage='11 line-intersection samples only; not a global minimum-thickness claim.')

rows=manifest['parameter_rows']
def edit_trial(alias,delta,judge,summary):
    cell='B'+str(rows[alias]);original=doc.Seahorse.getContents(cell);oldvalue=numeric(getattr(doc.Seahorse,alias))
    before=snapshot(doc,allnames);links_before={n:bbox(doc.getObject(n).Shape) for n in ['Assembled_FixedSideRight','Exploded_FixedSideRight','Assembled_SmoothFloorInsert','Exploded_SmoothFloorInsert']}
    try:
        doc.Seahorse.set(cell,'='+format(oldvalue+delta,'.12g')+' mm');doc.recompute()
        after=snapshot(doc,allnames)
        effect=judge(before,after,links_before)
        _,link_errors=link_check(doc,allnames);valid,details=valid_parts(doc,printed)
        okay=effect['pass'] and valid and not states(doc) and not link_errors
        check('Parameter edit: '+alias,okay,old_value_mm=oldvalue,new_value_mm=oldvalue+delta,expected_behaviour=summary,effect=effect,
              part_validity=valid,native_errors=states(doc),link_errors=link_errors)
    except Exception as e:
        check('Parameter edit: '+alias,False,error=repr(e),traceback=traceback.format_exc())
    finally:
        doc.Seahorse.set(cell,original);doc.recompute()
        after_restore=snapshot(doc,allnames)
        check('Parameter restore: '+alias,same_snap(baseline,after_restore) and not states(doc),native_errors=states(doc),baseline_bounds_and_volumes_restored=same_snap(baseline,after_restore))


def height_effect(before,after,links_before):
    d=after['FixedSideRight']['bounds_mm'][5]-before['FixedSideRight']['bounds_mm'][5]
    lv=after['FixedSideLeft']['volume_mm3']-before['FixedSideLeft']['volume_mm3']
    rv=after['FixedSideRight']['volume_mm3']-before['FixedSideRight']['volume_mm3']
    unchanged=same_snap({n:before[n] for n in retained},{n:after[n] for n in retained})
    return {'pass':abs(d-0.5)<1e-6 and lv>0 and rv>0 and unchanged,'top_change_mm':d,'right_volume_change_mm3':rv,'left_volume_change_mm3':lv,'retained_parts_unchanged':unchanged}
edit_trial('LowSideHeight',0.5,height_effect,'Both fixed sides gain 0.5 mm top height and volume; retained OCA parts stay unchanged; both arrangements follow.')


def wall_effect(before,after,links_before):
    inner=after['FixedSideRight']['bounds_mm'][2]-before['FixedSideRight']['bounds_mm'][2]
    outer=after['FixedSideRight']['bounds_mm'][3]-before['FixedSideRight']['bounds_mm'][3]
    width=lambda x:x['SmoothFloorInsert']['bounds_mm'][3]-x['SmoothFloorInsert']['bounds_mm'][2]
    fd=width(after)-width(before)
    gap=after['FixedSideRight']['bounds_mm'][2]-after['SmoothFloorInsert']['bounds_mm'][3]
    unchanged=same_snap({n:before[n] for n in retained},{n:after[n] for n in retained})
    return {'pass':abs(inner+0.1)<1e-6 and abs(outer)<1e-6 and abs(fd+0.2)<1e-6 and abs(gap-numeric(doc.Seahorse.FloorEdgeGap))<1e-6 and unchanged,
            'right_inner_face_change_mm':inner,'right_outer_envelope_change_mm':outer,'floor_width_change_mm':fd,'right_floor_clearance_mm':gap,'retained_parts_unchanged':unchanged}
edit_trial('SideWall',0.1,wall_effect,'Thickens each fixed side inward by 0.1 mm, preserves outside envelope and retained ends; floor narrows 0.2 mm and per-edge gap stays constant.')


def explode_body_effect(before,after,links_before):
    ex=bbox(doc.Exploded_FixedSideRight.Shape);ass=bbox(doc.Assembled_FixedSideRight.Shape)
    move=ex[2]-links_before['Exploded_FixedSideRight'][2]
    am=max(abs(a-b) for a,b in zip(ass,links_before['Assembled_FixedSideRight']))
    unchanged=same_snap(before,after)
    return {'pass':abs(move-6)<1e-6 and am<1e-6 and unchanged,'exploded_right_side_y_change_mm':move,'assembled_max_bound_change_mm':am,'all_source_shapes_unchanged':unchanged}
edit_trial('ExplodeBody',6.0,explode_body_effect,'Exploded right side moves +6 mm in Y; assembled view and every source shape remain unchanged.')


def explode_floor_effect(before,after,links_before):
    ex=bbox(doc.Exploded_SmoothFloorInsert.Shape);ass=bbox(doc.Assembled_SmoothFloorInsert.Shape)
    move=ex[4]-links_before['Exploded_SmoothFloorInsert'][4]
    am=max(abs(a-b) for a,b in zip(ass,links_before['Assembled_SmoothFloorInsert']))
    unchanged=same_snap(before,after)
    return {'pass':abs(move-6)<1e-6 and am<1e-6 and unchanged,'exploded_floor_z_change_mm':move,'assembled_max_bound_change_mm':am,'all_source_shapes_unchanged':unchanged}
edit_trial('ExplodeFloor',6.0,explode_floor_effect,'Exploded floor moves +6 mm in Z; assembled view and every source shape remain unchanged.')

# Positive-volume collisions involving at least one new component.
# Exact retained geometry was already established above; it is not requalified here.
newset=set(new);candidate_count=0;exact_count=0;collisions=[];boolean_errors=[];near_contacts=[]
for a,b in itertools.combinations(allnames,2):
    if a not in newset and b not in newset:continue
    candidate_count+=1;sa=doc.getObject(a).Shape;sb=doc.getObject(b).Shape
    if not frame_intersection(sa,sb):continue
    exact_count+=1
    try:
        common=sa.common(sb);volume=common.Volume
        if volume>1e-6:
            collisions.append({'a':a,'b':b,'volume_mm3':volume,'bounds_mm':bbox(common)})
    except Exception as e:boolean_errors.append({'a':a,'b':b,'error':repr(e)})
check('New component collision screen',not collisions and not boolean_errors,candidate_pairs=candidate_count,exact_boolean_pairs=exact_count,
      positive_volume_intersections=collisions,boolean_errors=boolean_errors,positive_volume_tolerance_mm3=1e-6,
      scope='All pairs involving a new manufactured component, including all printed parts and bought-part reference envelopes. Baseline-only pairs excluded because retained geometry is identical; physical fits are untested.')

# Save restored copy, close it, reopen and recompute; never writes master.
doc.recompute();doc.saveAs(str(work));A.closeDocument(doc.Name)
doc=A.openDocument(str(work));doc.recompute();reopened=snapshot(doc,allnames)
count,failures=link_check(doc,allnames)
check('Restored work copy saves and reopens',same_snap(baseline,reopened) and not states(doc) and not failures,
      baseline_restored=same_snap(baseline,reopened),native_errors=states(doc),link_count=count,link_errors=failures)
A.closeDocument(doc.Name)
record['master_sha256_after']=sha(master);record['source_sha256_after']=sha(source)
check('Master and accepted source files unchanged',record['master_sha256_after']==master_hash and record['source_sha256_after']==source_hash)
record['overall_status']='PASS' if all(x['status']=='PASS' for x in record['checks']) else 'FAIL'
record['pass_count']=sum(x['status']=='PASS' for x in record['checks']);record['fail_count']=sum(x['status']=='FAIL' for x in record['checks'])
checkpoint();print('VALIDATION_COMPLETE',record['overall_status'],report,flush=True)
