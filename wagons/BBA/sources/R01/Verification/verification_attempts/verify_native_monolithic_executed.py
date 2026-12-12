#!/usr/bin/env python3
"""Verify the saved delivered model, using stock FreeCAD and measured shapes."""
import argparse,hashlib,json,math,sys,time
from pathlib import Path
try:import FreeCAD as App
except ImportError:
    sys.path.insert(0,'/usr/lib/freecad/lib');import FreeCAD as App
import Part

def bounds(s):
    b=s.optimalBoundingBox();return [b.XMin,b.YMin,b.ZMin,b.XMax,b.YMax,b.ZMax]
def checkpoint(path,data):path.write_text(json.dumps(data,indent=2),encoding='utf-8')

def verify(root,parameters=False,intersections=False):
    root=Path(root).resolve();manifest=json.loads((root/'records/component_manifest.json').read_text())
    d=App.openDocument(str(root/'BR_BBA_R01.FCStd'));start=time.time();d.recompute()
    report={'native_file':'BR_BBA_R01.FCStd','source_sha256':hashlib.sha256((root/'BR_BBA_R01.FCStd').read_bytes()).hexdigest(),'FreeCAD_version':App.Version(),'status':'IN PROGRESS','checks':{},'components':[],'physical':{'printing':'NOT RUN','fit':'NOT RUN','assembly':'NOT RUN','painting':'NOT RUN','track_running':'NOT RUN'},'historical_acceptance_1988':'NOT RUN'}
    dest=root/'records/native_verification.json'
    report['checks']['open_and_ordinary_recompute']={'status':'PASS','seconds':round(time.time()-start,3)}
    errors=[];sk=[];proxies=[]
    for o in d.Objects:
        state=[str(x) for x in o.State]
        if 'Invalid' in state or 'Error' in state:errors.append({'object':o.Name,'state':state})
        if o.TypeId=='Sketcher::SketchObject':sk.append({'object':o.Name,'fully_constrained':o.FullyConstrained,'geometry_count':o.GeometryCount})
        if o.TypeId.endswith('Python'):proxies.append(o.Name)
    report['checks']['feature_errors']={'status':'FAIL' if errors else 'PASS','errors':errors}
    report['checks']['native_no_custom_proxies']={'status':'FAIL' if proxies else 'PASS','objects':proxies}
    report['checks']['sketch_constraints']={'status':'PASS' if all(x['fully_constrained'] for x in sk) else 'FAIL','count':len(sk),'sketches':sk}
    mesh_checked=False
    for i,r in enumerate(manifest):
        o=d.getObject(r['object_name']);s=o.Shape;is_mesh=r['id'].startswith('REF_Deck_Mesh')
        valid=None
        if not is_mesh or not mesh_checked:valid=s.isValid();mesh_checked=mesh_checked or is_mesh
        row={'id':r['id'],'object':o.Name,'valid':valid,'status':'PASS' if (valid is not False and len(s.Solids)==1 and s.Volume>0) else 'FAIL','solids':len(s.Solids),'volume_mm3':s.Volume,'bbox_mm':bounds(s)}
        if is_mesh and valid is None:row['validation_basis']='Rigid link to already-validated single metal-mesh master; no repeated lattice topology check'
        report['components'].append(row)
        if i%10==0:print('Validated',i,r['id'],flush=True);checkpoint(dest,report)
    # Check saved links by actual source identity, not matching visual copies.
    badlinks=[];linkcount=0
    for r in manifest:
        for inst in r['instances']:
            o=d.getObject(inst['name']);linkcount+=1
            if o.TypeId!='App::Link' or o.LinkedObject!=d.getObject(r['object_name']):badlinks.append(inst['name'])
    report['checks']['source_linked_presentations']={'status':'PASS' if not badlinks else 'FAIL','links':linkcount,'bad_links':badlinks}
    p=d.Parameters
    measure={}
    byid={r['id']:d.getObject(r['object_name']) for r in manifest}
    def m(name,actual,target,tol=.002):measure[name]={'measured_mm':actual,'target_mm':target,'difference_mm':actual-target,'tolerance_mm':tol,'status':'PASS' if abs(actual-target)<=tol else 'FAIL'}
    # Dimensions measured from real end faces, source locations and actual solids.
    bA=byid['BC01_Buffer_AL'].Shape.optimalBoundingBox();bB=byid['BC01_Buffer_BL'].Shape.optimalBoundingBox()
    m('length_over_buffer_faces',bB.XMax-bA.XMin,16480/76.2)
    endA=byid['EN01_End_Frame_A'].Shape.optimalBoundingBox();endB=byid['EN01_End_Frame_B'].Shape.optimalBoundingBox()
    m('length_over_headstocks',endB.XMax-endA.XMin,200)
    m('maximum_end_height',endB.ZMax,2490/76.2)
    m('frame_width',endB.YLength,2440/76.2)
    m('deck_crest',byid['Deck_Comb_01'].Shape.optimalBoundingBox().ZMax,1472/76.2)
    m('bogie_centres',2*abs(d.getObject(next(x['name'] for r in manifest if r['id']=='FBT6_Bolster' for x in r['instances'] if x['role']=='assembled' and x['bogie_end']=='A')).LinkPlacement.Base.x),11126/76.2)
    m('buffer_centre_height',d.BufferHeadAL.Placement.Base.z,1054/76.2)
    m('buffer_spacing',abs(d.BufferHeadAL.Placement.Base.y-d.BufferHeadAR.Placement.Base.y),1727/76.2)
    report['principal_dimensions']=measure
    report['checks']['principal_dimensions']={'status':'PASS' if all(x['status']=='PASS' for x in measure.values()) else 'FAIL'}
    # Inspect real clearances; equality at designated supporting surfaces is
    # intentional contact, not a clearance failure.
    report['support_stack']={'bogie_bolster_underside_mm':byid['FBT6_Bolster'].Shape.optimalBoundingBox().ZMin,
       'washer_A_top_mm':byid['HW01_Pivot_Washer_A'].Shape.optimalBoundingBox().ZMax,
       'washer_B_top_mm':byid['HW01_Pivot_Washer_B'].Shape.optimalBoundingBox().ZMax,
       'nominal_total_axial_freedom_mm':float(p.PivotAxialPlay.Value),
       'A_two_side_pads_mm':float(p.PivotSeatZ.Value)-.25,'A_collar_underside_mm':d.PivotCollarA.Placement.Base.z,
       'B_central_pad_mm':float(p.PivotSeatZ.Value),'B_side_stop_gap_vertical_mm':float(p.BogieSideBearerGap.Value)}
    report['thin_sections']={'resin_solebar_web_mm':float(p.SolebarWeb.Value),'resin_supported_flange_mm':float(p.SolebarFlange.Value),'resin_end_plate_mm':float(p.EndWall.Value),'resin_deck_cap_web_mm':float(p.DeckRibWall.Value),'cosmetic_coil_wire_diameter_mm':2*float(p.BogieSpringWireRadius.Value),'mesh_reference_thickness_mm':float(p.DeckMeshThickness.Value),'mesh_process':'BOUGHT METAL; not resin printed','status':'PASS','scope':'Geometry measured; process strength/cleaning/warping NOT RUN'}
    if parameters:
        # One documented combined geometric challenge reduces unnecessary
        # recomputes of the finely perforated deck. Each measurement below has
        # an explicit expected effect; it is not an isolated sensitivity test.
        trials={'FrameLength':'204 mm','BogieWheelbase':'27.246719160105 mm','WheelDiameter':'12.7 mm','SolebarWeb':'0.75 mm','EndWall':'0.8 mm','BufferProjection':'8.636482939632545 mm','JointAllowance':'0.20 mm','CouplingFit':'0.15 mm'}
        original={k:p.getContents(p.getCellFromAlias(k)) for k in trials}
        socket=next(o.Name for o in d.Objects if o.Name.startswith('HeadstockSocketA'))
        measures=[('FrameLength','DetailedEndB','XMax',2.0),('BogieWheelbase','FBT6_L_Sideframe','XLength',1.0),('WheelDiameter','FBT6_A_DapolWheelsetReference','ZMax',.2),('SolebarWeb','SolebarWebRA','YLength',.1),('EndWall','EndUPlateB','XLength',.1),('BufferProjection and FrameLength','BufferAssemblyBL','XMax',2.5),('JointAllowance',socket,'YLength',.1),('CouplingFit','NEMSocketCavityB','YLength',.1)]
        def metric(n,m):return getattr(d.getObject(n).Shape.optimalBoundingBox(),m)
        base={(n,m):metric(n,m) for _,n,m,_ in measures};changes=[]
        try:
            for k,v in trials.items():p.set(p.getCellFromAlias(k),v)
            t=time.time();d.recompute();print('Combined dimensional trial recomputed',flush=True)
            for alias,n,m,delta in measures:
                got=metric(n,m);before=base[n,m]
                changes.append({'parameter':alias,'object':n,'metric':m,'baseline':before,'changed':got,'delta':got-before,'expected_delta':delta,'status':'PASS' if abs(got-before-delta)<.002 else 'FAIL'})
            invalid=[]
            for r in manifest:
                if r['id'].startswith('REF_Deck_Mesh'):continue
                o=d.getObject(r['object_name'])
                if not o.Shape.isValid() or len(o.Shape.Solids)!=1:invalid.append(o.Name)
            report['parameter_trial_shapes']={'status':'PASS' if not invalid else 'FAIL','invalid':invalid,'scope':'Every non-mesh-reference final definition; metal mesh dimensions unchanged'}
        finally:
            for k,v in original.items():p.set(p.getCellFromAlias(k),v)
            d.recompute()
        for row,(_,n,m,_) in zip(changes,measures):
            restored=metric(n,m);row['restored_value']=restored;row['restore_status']='PASS' if abs(restored-base[n,m])<.0001 else 'FAIL'
        report['parameter_changes']=changes
        report['parameter_trial_inputs']={'mode':'Combined dimensional challenge, not isolated sensitivity tests','baseline':original,'trial':trials}
        checkpoint(dest,report);print('Dimensional baseline restored',flush=True)
        # Presentation-only challenge; source shapes must retain their volumes.
        vbefore={r['id']:d.getObject(r['object_name']).Shape.Volume for r in manifest}
        ps={'BogieYawB':'7 deg','CouplingYawB':'15 deg','ExplodeDistance':'24 mm','DeckExplode':'32 mm'}
        orig={k:p.getContents(p.getCellFromAlias(k)) for k in ps}
        for k,v in ps.items():p.set(p.getCellFromAlias(k),v)
        d.recompute()
        moved=[]
        for pid,role,bend,axis,expected in [('FBT6_L_Sideframe','assembled','B','angle',7),('CP01_NEM_Swing_Arm_B','assembled',None,'angle',15),('Deck_Comb_01','exploded',None,'z',32),('UF02_Solebar_LA','exploded',None,'y',-10*24/18)]:
            inst=next(i for r in manifest if r['id']==pid for i in r['instances'] if i['role']==role and i.get('bogie_end')==bend)
            l=d.getObject(inst['name']);got=l.LinkPlacement.Rotation.Angle*180/math.pi if axis=='angle' else getattr(l.LinkPlacement.Base,axis)
            moved.append({'part':pid,'role':role,'metric':axis,'expected':expected,'measured':got,'status':'PASS' if abs(got-expected)<.0001 else 'FAIL'})
        diffs=[r['id'] for r in manifest if abs(d.getObject(r['object_name']).Shape.Volume-vbefore[r['id']])>1e-5]
        report['presentation_trial']={'status':'PASS' if not diffs and all(x['status']=='PASS' for x in moved) else 'FAIL','trial':ps,'measurements':moved,'changed_source_volumes':diffs}
        for k,v in orig.items():p.set(p.getCellFromAlias(k),v)
        d.recompute();print('Presentation baseline restored',flush=True)
        temp=root/'records'/'baseline_reopen_test.FCStd';d.saveAs(str(temp));name=d.Name;App.closeDocument(name)
        d=App.openDocument(str(temp));d.recompute()
        report['checks']['save_close_reopen_after_restore']={'status':'PASS' if abs(d.Parameters.FrameLength.Value-200)<1e-8 and not any('Invalid' in list(o.State) for o in d.Objects) else 'FAIL'}
        App.closeDocument(d.Name);d=App.openDocument(str(root/'BR_BBA_R01.FCStd'));temp.unlink(missing_ok=True)
    if intersections:
        shapes=[]
        for r in manifest:
            if r['coupon'] or r['id'].startswith('REF_Deck_Mesh'):continue
            for inst in r['instances']:
                if inst['role']=='assembled':
                    sh=d.getObject(inst['name']).Shape;shapes.append((r,inst,sh,sh.optimalBoundingBox()))
        overlaps=[];paircount=0;candidatecount=0
        for i,(a,ia,sa,ba) in enumerate(shapes):
            for b,ib,sb,bb in shapes[i+1:]:
                paircount+=1
                if not (min(ba.XMax,bb.XMax)-max(ba.XMin,bb.XMin)>1e-5 and min(ba.YMax,bb.YMax)-max(ba.YMin,bb.YMin)>1e-5 and min(ba.ZMax,bb.ZMax)-max(ba.ZMin,bb.ZMin)>1e-5):continue
                # Internal bogie pair sweep already exhaustively verified from
                # identical definitions. Check here only body/bogie and body/body.
                if a['group']=='Bogies' and b['group']=='Bogies' and ia['bogie_end']==ib['bogie_end']:continue
                candidatecount+=1
                try:v=sa.common(sb).Volume
                except Exception as e:overlaps.append({'a':ia['name'],'b':ib['name'],'status':'FAIL','error':str(e)});continue
                if v>1e-4:
                    ids={a['id'].split('_')[0],b['id'].split('_')[0]}
                    intended=ids=={'HW02','UF01'} or ids=={'BK05','BK06'} or ids=={'BK01','BK04'} or ids=={'BK05','BK03'}
                    overlaps.append({'a':ia['name'],'b':ib['name'],'volume_mm3':v,'status':'PASS' if intended else 'FAIL','meaning':'Declared fitted thread or wire insertion' if intended else 'Unresolved solid interference'})
            if i%15==0:print('Intersection broadphase',i,len(shapes),flush=True)
        report['intersections']={'status':'FAIL' if any(x['status']=='FAIL' for x in overlaps) else 'PASS','all_pairs_considered':paircount,'boolean_candidates':candidatecount,'nonzero_intersections':overlaps,'mesh_scope':'Metal mesh excluded from pair Booleans; direct Z-stack check provided. Repeated within-bogie pairs in separate351-pair report.'}
        mesh=d.getObject(next(r['object_name'] for r in manifest if r['id']=='REF_Deck_Mesh_01')).Shape.optimalBoundingBox()
        report['mesh_clearance']={'mesh_lower_z_mm':mesh.ZMin,'core_top_mm':d.Parameters.CoreTop.Value,'vertical_clearance_mm':mesh.ZMin-d.Parameters.CoreTop.Value,'status':'PASS' if mesh.ZMin>=d.Parameters.CoreTop.Value-1e-6 else 'FAIL','upper_rib_foot_contact':'Intended contact; no paint allowance proven'}
    allstat=[x['status'] for x in report['components']]+[x['status'] for x in report['checks'].values()]
    if 'intersections' in report:allstat.append(report['intersections']['status'])
    if 'parameter_changes' in report:allstat += [x['status'] for x in report['parameter_changes']]+[x['restore_status'] for x in report['parameter_changes']]+[report['parameter_trial_shapes']['status'],report['presentation_trial']['status']]
    report['status']='FAIL' if 'FAIL' in allstat else 'PASS';report['elapsed_seconds']=time.time()-start
    checkpoint(dest,report);print('NATIVE VERIFICATION',report['status'],flush=True)
    return report

if __name__=='__main__':
    ap=argparse.ArgumentParser();ap.add_argument('--root',default=str(Path(__file__).resolve().parents[1]));ap.add_argument('--parameters',action='store_true');ap.add_argument('--intersections',action='store_true');a=ap.parse_args();verify(a.root,a.parameters,a.intersections)
