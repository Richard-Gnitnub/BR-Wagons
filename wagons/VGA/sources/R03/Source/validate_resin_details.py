#!/usr/bin/env python3
"""Independent, bounded R03 body-detail and coupon checks.

Imports standard FreeCAD and Part only. It reads a temporary snapshot of the
master, edits and restores coupon controls, and exercises a saved edited copy
in a fresh interpreter. It never writes the master or imports its builders.
"""
from pathlib import Path
import csv
import hashlib
import json
import math
import re
import shutil
import subprocess
import sys
import tempfile
import time

sys.path.append('/usr/lib/freecad/lib')
import FreeCAD as App
import Part

ROOT = Path(__file__).resolve().parents[1]
REPORT = ROOT / 'validation/resin_detail_controls.json'
AUDIT = ROOT / 'guide/r03/body_resin_changes.csv'
COUPONS = ['Resin_Fastener_Matrix', 'Resin_Groove_Channel_Matrix']
PANELS = [f'Panel_{side}_{end}' for side in ['Right', 'Left'] for end in ['A', 'B']]


def digest(path):
    with Path(path).open('rb') as stream:
        return hashlib.file_digest(stream, 'sha256').hexdigest()


def solid(doc, name):
    obj = doc.getObject(name)
    if obj is None:
        raise KeyError(name)
    return Part.getShape(obj, transform=True)


def metrics(s):
    b = s.BoundBox
    return {'valid': s.isValid(), 'closed': s.isClosed(), 'solids': len(s.Solids),
            'volume_mm3': s.Volume, 'area_mm2': s.Area,
            'bounds_mm': [b.XMin, b.YMin, b.ZMin, b.XMax, b.YMax, b.ZMax]}


def equal(a, b, tol=1e-7):
    return (a['valid'] == b['valid'] and a['closed'] == b['closed'] and a['solids'] == b['solids']
            and abs(a['volume_mm3']-b['volume_mm3']) < tol
            and abs(a['area_mm2']-b['area_mm2']) < tol
            and max(abs(x-y) for x,y in zip(a['bounds_mm'], b['bounds_mm'])) < tol)


def unique(values):
    return sorted(set(round(v, 9) for v in values))


def body_measurements(doc):
    d = doc.BodyDetails
    report = {'maximum_body_half_width_mm':doc.D.BodyWidth.Value/2,
              'controls': {p: getattr(d,p).Value for p in d.PropertiesList
                          if hasattr(getattr(d,p), 'Value')}, 'panels': [], 'end_sections': []}
    for panel in PANELS:
        side = 1 if 'Right' in panel else -1
        heads = []
        for rib in range(1,6):
            core = solid(doc, panel+f'_Rib{rib}_Core').BoundBox
            for row in range(15):
                for letter in ['L','R']:
                    h = solid(doc, panel+f'_Rib{rib}_Head_{row:02}_{letter}').BoundBox
                    heads.append({'diameter': (h.XLength+h.ZLength)/2,
                                  'relief': h.YMax-core.YMax if side>0 else core.YMin-h.YMin,
                                  'outer_y': h.YMax if side>0 else -h.YMin})
        lo = solid(doc,panel+'_RunnerEdge_0').BoundBox
        hi = solid(doc,panel+'_RunnerEdge_1').BoundBox
        rail = solid(doc,panel+'_LowerRail').BoundBox
        report['panels'].append({'panel':panel, 'head_count':len(heads),
            'head_diameter_min_mm':min(x['diameter'] for x in heads),
            'head_diameter_max_mm':max(x['diameter'] for x in heads),
            'head_relief_min_mm':min(x['relief'] for x in heads),
            'head_relief_max_mm':max(x['relief'] for x in heads),
            'head_outer_half_width_mm':max(x['outer_y'] for x in heads),
            'runner_edge_height_mm':lo.ZLength,
            'runner_step_mm':hi.ZMin-lo.ZMin,
            'runner_visible_recess_height_mm':hi.ZMin-lo.ZMax,
            'runner_visible_recess_depth_mm':lo.YMax-rail.YMax if side>0 else rail.YMin-lo.YMin,
            'centre_bead_width_mm':solid(doc,panel+'_CentreBead').BoundBox.XLength,
            'shoulder_crease_height_mm':solid(doc,panel+'_ShoulderCrease').BoundBox.ZLength,
            'final_solid':metrics(solid(doc,panel))})
    for obj in doc.Objects:
        if obj.TypeId != 'Part::Extrusion':
            continue
        if not re.match(r'End_[AB]_(Upright_|CrossChannel)',obj.Name):
            continue
        end=1 if obj.Name.startswith('End_A') else -1
        s=solid(doc,obj.Name)
        xs=unique(v.Point.x*end for v in s.Vertexes)
        ys=unique(v.Point.y for v in s.Vertexes)
        zs=unique(v.Point.z for v in s.Vertexes)
        item={'object':obj.Name, 'native_type':obj.TypeId}
        if '_Upright_' in obj.Name:
            item.update({'kind':'upright T section', 'flange_thickness_mm':xs[-1]-xs[-2],
                         'web_width_mm':ys[2]-ys[1], 'flange_face_width_mm':ys[-1]-ys[0]})
        else:
            item.update({'kind':'cross channel', 'lower_lip_thickness_mm':zs[1]-zs[0],
                         'upper_lip_thickness_mm':zs[-1]-zs[-2],
                         'web_including_sheet_overlap_mm':xs[1]-xs[0],
                         'web_projection_from_end_sheet_mm':xs[1]-doc.D.HeadstockLength.Value/2})
        report['end_sections'].append(item)
    return report


def body_dimension_checks(measured):
    controls=measured['controls'];checks=[]
    panel_keys={'head_diameter_min_mm':'FastenerDiameter','head_diameter_max_mm':'FastenerDiameter',
        'head_relief_min_mm':'FastenerRelief','head_relief_max_mm':'FastenerRelief',
        'runner_edge_height_mm':'RunnerFaceHeight','runner_step_mm':'RunnerStep',
        'runner_visible_recess_depth_mm':'FastenerRelief','centre_bead_width_mm':'SealBeadWidth',
        'shoulder_crease_height_mm':'ShoulderBeadHeight'}
    for panel in measured['panels']:
        pairs=[(field,panel[field],controls[prop]) for field,prop in panel_keys.items()]
        pairs += [('runner_visible_recess_height_mm',panel['runner_visible_recess_height_mm'],controls['RunnerStep']-controls['RunnerFaceHeight']),
                  ('head_outer_half_width_mm',panel['head_outer_half_width_mm'],measured['maximum_body_half_width_mm'])]
        for field,actual,expected in pairs:
            checks.append({'object':panel['panel'],'feature':field,'actual_mm':actual,'expected_mm':expected,
                           'pass':abs(actual-expected)<1e-7})
    for section in measured['end_sections']:
        pairs=({'flange_thickness_mm':'EndChannelWall','web_width_mm':'EndChannelWeb',
                'flange_face_width_mm':'EndChannelWidth'} if section['kind']=='upright T section' else
               {'lower_lip_thickness_mm':'EndCrossWall','upper_lip_thickness_mm':'EndCrossWall',
                'web_projection_from_end_sheet_mm':'EndCrossWall'})
        for field,prop in pairs.items():
            checks.append({'object':section['object'],'feature':field,'actual_mm':section[field],
                'expected_mm':controls[prop],'pass':abs(section[field]-controls[prop])<1e-7})
    return checks


def coupon_dimension_checks(doc,measured):
    c=doc.ResinCouponControls;checks=[]
    for head in measured['heads']:
        dia=getattr(c,'HeadDiameter'+str(head['column'])).Value
        relief=getattr(c,'HeadRelief'+str(head['row'])).Value
        checks.append({'cell':f"Head row{head['row']} col{head['column']} {head['side']}",
            'pass':abs(head['diameter_mm']-dia)<1e-8 and abs(head['exposed_relief_mm']-relief)<1e-8 and head['positive_rib_overlap_mm3']>0})
    for groove in measured['grooves']:
        checks.append({'cell':'Groove row'+str(groove['row']),
            'pass':abs(groove['width_mm']-getattr(c,'GrooveWidth'+str(groove['row'])).Value)<1e-8
            and abs(groove['depth_below_plate_face_mm']-c.GrooveDepth.Value)<1e-8})
    for wall in measured['channel_walls']:
        checks.append({'cell':f"Channel row{wall['row']} {wall['side']}",
            'pass':abs(wall['wall_mm']-getattr(c,'ChannelWall'+str(wall['row'])).Value)<1e-8
            and abs(wall['projection_mm']-c.ChannelProjection.Value)<1e-8})
    for name in COUPONS:
        checks.append({'cell':name+' origin corner','pass':measured['indexing'][name]['corner_check_pass']})
    for name in ['fastener_column_mark_counts','fastener_row_mark_counts','groove_row_mark_counts']:
        checks.append({'cell':name,'pass':measured['indexing'][name]==[1,2,3,4]})
    return checks


def coupon_measurements(doc):
    report={'heads':[],'grooves':[],'channel_walls':[],'indexing':{}}
    for row in range(4):
        for col in range(4):
            rib=solid(doc,f'ResinMatrixRib_{row}_{col}')
            for letter in ['L','R']:
                h=solid(doc,f'ResinMatrixHead_{row}_{col}_{letter}');b=h.BoundBox
                report['heads'].append({'row':row+1,'column':col+1,'side':letter,
                    'diameter_mm':(b.XLength+b.YLength)/2,
                    'exposed_relief_mm':b.ZMax-rib.BoundBox.ZMax,
                    'positive_rib_overlap_mm3':h.common(rib).Volume})
    for row in range(4):
        g=solid(doc,f'ResinGroove_{row}').BoundBox
        report['grooves'].append({'row':row+1,'width_mm':g.YLength,
            'depth_below_plate_face_mm':solid(doc,'ResinGrooveBase').BoundBox.ZMax-g.ZMin})
        for letter in ['L','R']:
            b=solid(doc,f'ResinChannel_{row}_{letter}').BoundBox
            report['channel_walls'].append({'row':row+1,'side':letter,'wall_mm':b.YLength,
                'projection_mm':b.ZMax-solid(doc,'ResinGrooveBase').BoundBox.ZMax})
    for name,base in [('Resin_Fastener_Matrix','ResinFastenerBase'),
                      ('Resin_Groove_Channel_Matrix','ResinGrooveBase')]:
        s=solid(doc,name);b=solid(doc,base).BoundBox
        points=[(b.XMin+.5,b.YMin+.5),(b.XMax-.5,b.YMin+.5),
                (b.XMax-.5,b.YMax-.5),(b.XMin+.5,b.YMax-.5)]
        inside=[s.isInside(App.Vector(x,y,b.ZLength/2),1e-8,True) for x,y in points]
        report['indexing'][name]={'view':'feature face +Z, X right and Y up; square cut-out at lower left',
            'corner_material_present_LL_LR_UR_UL':inside,'corner_check_pass':inside==[False,True,True,True]}
    report['indexing']['fastener_column_mark_counts']=[len([o for o in doc.Objects if o.Name.startswith(f'ResinFastenerColumnMark_{i}_')]) for i in range(4)]
    report['indexing']['fastener_row_mark_counts']=[len([o for o in doc.Objects if o.Name.startswith(f'ResinFastenerRowMark_{i}_')]) for i in range(4)]
    report['indexing']['groove_row_mark_counts']=[len([o for o in doc.Objects if o.Name.startswith(f'ResinGrooveRowMark_{i}_')]) for i in range(4)]
    return report


def local_volume(doc, which):
    # Volumes cut from the final solids isolate each simultaneously edited cell.
    if which=='groove':
        box=Part.makeBox(8,2,2,App.Vector(-10,1,0))
        return solid(doc,COUPONS[1]).common(box).Volume
    if which=='channel':
        box=Part.makeBox(8,2,1,App.Vector(2,-3,1.4))
        return solid(doc,COUPONS[1]).common(box).Volume
    box=Part.makeBox(3,16,.5,App.Vector(-3.5,-8,1.8))
    return solid(doc,COUPONS[0]).common(box).Volume


def write_audit(old,new):
    reasons={
        'EndChannelWall':('Native upright outer flange thickness','Finer supported flange; broad face width and position retained.'),
        'EndChannelWeb':('Native upright web width','Finer central support; traced end-frame positions retained.'),
        'EndCrossWall':('Native channel lip and exposed web thickness','Finer supported channel section; height and projection retained.'),
        'FastenerDiameter':('Actual linked head cylinder diameter','Reduces prior printing enlargement; source marks remain approximate, not dimensioned heads.'),
        'FastenerRelief':('Actual head projection above native rib face','Finer supported relief; derived rib face shifts outward to retain the accepted total body width.'),
        'SealBeadWidth':('Actual centre-seal bead longitudinal width','Finer raised centre-joint lip; broad seal and mating clearances retained.'),
        'ShoulderBeadHeight':('Actual shoulder-crease strip vertical height','Finer crease; retained native upper-body profile controls curvature.'),
        'RunnerFaceHeight':('Actual lower-runner edge height','Finer supported edges on the retained lower rail.'),
        'RunnerStep':('Actual lower-runner start-height spacing','Increases visible recess between the two edges; this is a shallow recess, not a through gap.'),
        'RibFaceProjection':('Derived rib face projection','Dependency: Fit.RibDepth minus FastenerRelief preserves maximum outer width.')}
    rows=[]
    for prop,(feature,reason) in reasons.items():
        rows.append([feature,'BodyDetails.'+prop,old['controls'][prop],new['controls'][prop],
                     'mm model dimension','Resin trial manufacturing allowance; inherited prototype layout',reason,
                     'Native B-rep positions, cylinders and section vertices; see validation/resin_detail_controls.json'])
    a=old['panels'][0];b=new['panels'][0]
    rows.append(['Visible runner recess height','RunnerStep - RunnerFaceHeight',
                 a['runner_visible_recess_height_mm'],b['runner_visible_recess_height_mm'],'mm model dimension',
                 'Consequential manufacturing geometry','Recess depth is 0.10 mm in R03; the lower rail remains behind it.',
                 'Measured gap between the two native runner-edge solids on all four panels'])
    AUDIT.parent.mkdir(parents=True,exist_ok=True)
    with AUDIT.open('w',newline='') as stream:
        writer=csv.writer(stream);writer.writerow(['Feature','Driving control','R02','R03','Units','Evidence class','Reason','Verification'])
        writer.writerows([[round(x,6) if isinstance(x,float) else x for x in row] for row in rows])


def main():
    started=time.monotonic()
    master=ROOT/'CAD/VGA_Native_R03.FCStd'
    baseline=ROOT/'baseline/R02/CAD/VGA_Native_R02.FCStd'
    report={'scope':'Independent native body-detail measurements and two resin-coupon control trials. Whole-wagon validation is separate; no physical or slicer qualification.',
            'freecad_version':App.Version(),'occt_version':Part.OCC_VERSION,
            'master_path':str(master),'builder_imported':False,'R02_sha256':digest(baseline)}
    with tempfile.TemporaryDirectory(prefix='vga_r03_resin_details_') as folder:
        folder=Path(folder);snapshot=folder/'R03_review_snapshot.FCStd'
        shutil.copyfile(master,snapshot);report['snapshot_sha256']=digest(snapshot)
        print('Opening independent native snapshot',flush=True)
        doc=App.openDocument(str(snapshot));doc.recompute()
        before=body_measurements(doc);report['R03_body']=before
        olddoc=App.openDocument(str(baseline));old=body_measurements(olddoc);report['R02_body']=old
        changed={p for p in before['controls'] if p in old['controls'] and abs(before['controls'][p]-old['controls'][p])>1e-8}
        report['body_detail_control_checks']=body_dimension_checks(before)
        report['changed_body_controls']=sorted(changed)
        report['preserved_body_geometry']=[]
        keep=['EnvelopeSolid','PanelEnvelopeWall','RoofEnvelopeWall','EndInsetEnvelope','Fixed_Roof',
              'End_A_Sheet','End_B_Sheet','End_A_Headstock','End_B_Headstock']
        keep += [p+s for p in PANELS for s in ['_Skin','_InternalFoot3']]
        for name in keep:
            a=solid(olddoc,name);b=solid(doc,name)
            difference=a.cut(b).Volume+b.cut(a).Volume
            report['preserved_body_geometry'].append({'object':name,'symmetric_difference_mm3':difference,
                'metrics_equal':equal(metrics(a),metrics(b)),'pass':difference<1e-7 and equal(metrics(a),metrics(b))})
        report['preserved_panel_bounds']=[{'panel':a['panel'],
            'pass':max(abs(x-y) for x,y in zip(a['final_solid']['bounds_mm'],b['final_solid']['bounds_mm']))<1e-7}
            for a,b in zip(old['panels'],before['panels'])]
        App.closeDocument(olddoc.Name)
        write_audit(old,before)
        print('Native body sections and retained envelope measured',flush=True)
        report['coupon_baseline']=coupon_measurements(doc)
        report['coupon_baseline_dimension_checks']=coupon_dimension_checks(doc,report['coupon_baseline'])
        base_shapes={n:solid(doc,n).copy() for n in COUPONS}
        base_metrics={n:metrics(s) for n,s in base_shapes.items()}
        report['coupon_baseline_solids']=base_metrics
        local_before={k:local_volume(doc,k) for k in ['head','groove','channel']}
        controls=doc.ResinCouponControls
        changes={'HeadDiameter2':(.20,.25),'GrooveWidth3':(.15,.20),'ChannelWall2':(.20,.25)}
        for prop,(a,b) in changes.items():
            if abs(getattr(controls,prop).Value-a)>1e-9:
                raise RuntimeError('Unexpected baseline control '+prop)
            setattr(controls,prop,b)
        doc.recompute()
        edited=coupon_measurements(doc)
        report['coupon_edited_dimension_checks']=coupon_dimension_checks(doc,edited)
        report['coupon_edited']=edited
        report['coupon_edited_solids']={n:metrics(solid(doc,n)) for n in COUPONS}
        expected={'head':math.pi*(.25**2-.20**2)/4*2*(.06+.08+.10+.12),
                  'groove':-8*.15*.05,'channel':2*8*.70*.05}
        report['final_solid_local_volume_response']=[{'region':k,'observed_change_mm3':local_volume(doc,k)-local_before[k],
            'expected_change_mm3':expected[k],'pass':abs(local_volume(doc,k)-local_before[k]-expected[k])<1e-7}
            for k in expected]
        checks=[('HeadDiameter2', [h['diameter_mm'] for h in edited['heads'] if h['column']==2],.25),
                ('GrooveWidth3',[g['width_mm'] for g in edited['grooves'] if g['row']==3],.20),
                ('ChannelWall2',[w['wall_mm'] for w in edited['channel_walls'] if w['row']==2],.25)]
        report['parameter_trials']=[{'property':'ResinCouponControls.'+p,'baseline':changes[p][0],
            'candidate':v,'actual_native_values_mm':values,'pass':all(abs(x-v)<1e-8 for x in values)} for p,values,v in checks]
        report['body_unchanged_by_coupon_edits']=all(equal(a['final_solid'],metrics(solid(doc,a['panel']))) for a in before['panels'])
        edited_file=folder/'R03_coupon_controls_edited.FCStd';doc.saveAs(str(edited_file))
        for p,(a,b) in changes.items():setattr(controls,p,a)
        doc.recompute()
        report['restoration']=[{'object':n,'metrics_equal':equal(base_metrics[n],metrics(solid(doc,n))),
            'symmetric_difference_mm3':base_shapes[n].cut(solid(doc,n)).Volume+solid(doc,n).cut(base_shapes[n]).Volume}
            for n in COUPONS]
        report['document_errors']=[o.Name for o in doc.Objects if 'Invalid' in o.State]
        report['custom_python_features']=[o.Name for o in doc.Objects if 'FeaturePython' in o.TypeId]
        App.closeDocument(doc.Name)
        print('Coupon controls responded and restored; checking fresh-process regeneration',flush=True)
        child=r'''import sys,json
sys.path.append('/usr/lib/freecad/lib')
import FreeCAD as A,Part
d=A.openDocument(sys.argv[1]);d.recompute();names=json.loads(sys.argv[2])
def metric(o):
 s=Part.getShape(o,transform=True);b=s.BoundBox
 return {'valid':s.isValid(),'closed':s.isClosed(),'solids':len(s.Solids),'volume_mm3':s.Volume,'area_mm2':s.Area,'bounds_mm':[b.XMin,b.YMin,b.ZMin,b.XMax,b.YMax,b.ZMax]}
edited={n:metric(d.getObject(n)) for n in names}
values={p:getattr(d.ResinCouponControls,p).Value for p in ['HeadDiameter2','GrooveWidth3','ChannelWall2']}
d.ResinCouponControls.HeadDiameter2=.20;d.ResinCouponControls.GrooveWidth3=.15;d.ResinCouponControls.ChannelWall2=.20;d.recompute()
restored={n:metric(d.getObject(n)) for n in names}
errors=[o.Name for o in d.Objects if 'Invalid' in o.State]
print('RESIN_RESULT='+json.dumps({'edited':edited,'edited_controls':values,'restored':restored,'document_errors':errors,'builder_imported':False}))
A.closeDocument(d.Name)
'''
        cp=subprocess.run([sys.executable,'-c',child,str(edited_file),json.dumps(COUPONS)],capture_output=True,text=True,timeout=120)
        found=[s[len('RESIN_RESULT='):] for s in cp.stdout.splitlines() if s.startswith('RESIN_RESULT=')]
        fresh=json.loads(found[-1]) if found else {'document_errors':['No result'],'returncode':cp.returncode,'stderr':cp.stderr}
        fresh['pass']=cp.returncode==0 and not fresh['document_errors'] and all(
            equal(report['coupon_edited_solids'][n],fresh['edited'][n]) and equal(base_metrics[n],fresh['restored'][n]) for n in COUPONS)
        report['fresh_process_reopen_and_restore']=fresh
    report['R02_file_unchanged']=digest(baseline)==report['R02_sha256']
    report['master_written_by_check']=False
    report['physical_qualification']='Not performed. Wash, cure, support removal, paint, fit and printed detail reproduction remain outstanding.'
    report['elapsed_seconds']=time.monotonic()-started
    report['pass']=(all(x['pass'] for x in report['preserved_body_geometry'])
        and all(x['pass'] for x in report['body_detail_control_checks'])
        and all(x['pass'] for x in report['coupon_baseline_dimension_checks'])
        and all(x['pass'] for x in report['coupon_edited_dimension_checks'])
        and all(x['pass'] for x in report['preserved_panel_bounds'])
        and all(x['pass'] for x in report['parameter_trials'])
        and all(x['pass'] for x in report['final_solid_local_volume_response'])
        and all(x['metrics_equal'] and x['symmetric_difference_mm3']<1e-7 for x in report['restoration'])
        and all(x['valid'] and x['closed'] and x['solids']==1 for x in report['coupon_baseline_solids'].values())
        and all(x['valid'] and x['closed'] and x['solids']==1 for x in report['coupon_edited_solids'].values())
        and report['body_unchanged_by_coupon_edits'] and report['fresh_process_reopen_and_restore']['pass']
        and not report['document_errors'] and not report['custom_python_features'] and report['R02_file_unchanged'])
    report['status']='PASS' if report['pass'] else 'FAIL'
    REPORT.parent.mkdir(parents=True,exist_ok=True)
    REPORT.write_text(json.dumps(report,indent=2)+'\n')
    print(json.dumps({'status':report['status'],'body_geometry_comparisons':len(report['preserved_body_geometry']),
        'linked_body_heads_measured':sum(x['head_count'] for x in report['R03_body']['panels']),
        'native_end_sections_measured':len(report['R03_body']['end_sections']),
        'coupon_control_trials':len(report['parameter_trials']),'elapsed_seconds':report['elapsed_seconds']},indent=2),flush=True)
    if not report['pass']:raise RuntimeError('Resin detail check failed; inspect '+str(REPORT))


if __name__=='__main__':main()
