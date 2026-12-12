#!/usr/bin/env python3
"""Independent VGA native validation: no construction-module imports.

The delivered FCStd is read only. Parameter trials and the save/reopen copy
stay under --work. Reports go to --out. This does not prove physical printing,
fit, loading or running performance.
"""
import argparse
from collections import Counter
import hashlib
import json
import math
from pathlib import Path
import subprocess
import sys
import time

try:
    import FreeCAD as App
except ImportError:
    sys.path.append('/usr/lib/freecad/lib')
    import FreeCAD as App
import Part

V=App.Vector
VOLUME_TOL=1e-5
BOUND_TOL=1e-5


def sha(path):
    with Path(path).open('rb') as f:return hashlib.file_digest(f,'sha256').hexdigest()


def write(path,data):
    Path(path).parent.mkdir(parents=True,exist_ok=True)
    Path(path).write_text(json.dumps(data,indent=2)+'\n')


def value(v):
    return float(v.Value) if hasattr(v,'Value') else float(v)


def state(doc):
    return [{'name':o.Name,'state':list(o.State)} for o in doc.Objects if any(s in ('Invalid','Error') for s in o.State)]


def metric(shape):
    if shape.isNull():
        return {'valid':False,'closed':False,'solids':0,'volume_mm3':0.,'area_mm2':0.,'bounds_mm':[[0.,0.,0.],[0.,0.,0.]],'extents_mm':[0.,0.,0.],'bbox_centre_mm':[0.,0.,0.],'centre_of_mass_mm':[0.,0.,0.],'error':'Null shape'}
    b=shape.BoundBox
    solids=shape.Solids
    total=sum(s.Volume for s in solids)
    c=sum((s.CenterOfMass*s.Volume for s in solids),V())/total if abs(total)>1e-12 else b.Center
    return {'valid':bool(shape.isValid()),'closed':bool(shape.isClosed()),'solids':len(shape.Solids),
        'volume_mm3':float(shape.Volume),'area_mm2':float(shape.Area),
        'bounds_mm':[[b.XMin,b.YMin,b.ZMin],[b.XMax,b.YMax,b.ZMax]],
        'extents_mm':[b.XLength,b.YLength,b.ZLength],
        'bbox_centre_mm':[(b.XMin+b.XMax)/2,(b.YMin+b.YMax)/2,(b.ZMin+b.ZMax)/2],
        'centre_of_mass_mm':[c.x,c.y,c.z]}


def shapes(doc,mapping):
    return {name:Part.getShape(doc.getObject(obj),transform=True).copy() for name,obj in mapping.items()}


def metrics(doc,mapping):
    return {n:metric(s) for n,s in shapes(doc,mapping).items()}


def valid_metric(m):
    return m['valid'] and m['closed'] and m['solids']==1 and m['volume_mm3']>0


def changed(a,b):
    return abs(a['volume_mm3']-b['volume_mm3'])>1e-5 or max(abs(x-y) for aa,bb in zip(a['bounds_mm'],b['bounds_mm']) for x,y in zip(aa,bb))>1e-6


def restore_difference(a,b):
    return {'volume_mm3':max(abs(a[n]['volume_mm3']-b[n]['volume_mm3']) for n in a),
        'area_mm2':max(abs(a[n]['area_mm2']-b[n]['area_mm2']) for n in a),
        'bounds_mm':max(abs(x-y) for n in a for aa,bb in zip(a[n]['bounds_mm'],b[n]['bounds_mm']) for x,y in zip(aa,bb)),
        'centre_mm':max(abs(x-y) for n in a for x,y in zip(a[n]['centre_of_mass_mm'],b[n]['centre_of_mass_mm']))}


def overlapping_boxes(a,b):
    aa=a.BoundBox;bb=b.BoundBox
    return (min(aa.XMax,bb.XMax)>max(aa.XMin,bb.XMin)+1e-7 and
        min(aa.YMax,bb.YMax)>max(aa.YMin,bb.YMin)+1e-7 and
        min(aa.ZMax,bb.ZMax)>max(aa.ZMin,bb.ZMin)+1e-7)


def clashes(shape_map,other_map=None):
    rows=[];culled=0;tested=0
    items=list(shape_map.items())
    pairs=[(a,b) for i,a in enumerate(items) for b in items[i+1:]] if other_map is None else [(a,b) for a in items for b in other_map.items()]
    for (na,a),(nb,b) in pairs:
        if not overlapping_boxes(a,b):culled+=1;continue
        tested+=1
        try:
            vol=a.common(b).Volume
            if vol>VOLUME_TOL:rows.append({'a':na,'b':nb,'intersection_mm3':vol})
        except Exception as e:rows.append({'a':na,'b':nb,'error':repr(e)})
    return {'pair_count':len(pairs),'bbox_culled':culled,'exact_common_tested':tested,
        'volume_tolerance_mm3':VOLUME_TOL,'positive_intersections_or_errors':rows,'pass':not rows}


def clearance(a,b,description):
    d,pts,info=a.distToShape(b)
    return {'description':description,'minimum_distance_mm':d,
        'witness_points_mm':[[[p.x,p.y,p.z],[q.x,q.y,q.z]] for p,q in pts[:3]],
        'note':'Zero distance may be intended assembly contact. Positive distance is CAD clearance only.'}


def link_checks(doc,all_mapping):
    original=value(doc.AssemblyControls.Explode);rows=[]
    for scale in [0.,1.]:
        doc.AssemblyControls.Explode=scale;doc.recompute()
        for name,master_name in all_mapping.items():
            link=doc.getObject('Exploded_'+name)
            if link is None:continue
            master=doc.getObject(master_name)
            source=Part.getShape(master,transform=True).copy()
            actual=Part.getShape(link,transform=True).copy()
            expected=source.copy();expected.transformShape(link.LinkPlacement.toMatrix(),True)
            # LinkTransform keeps native master placement. Exact identity plus
            # measured placed bounds/volume checks covers nested source links.
            am,em=metric(actual),metric(expected)
            delta=restore_difference({'x':am},{'x':em})
            linked=link.LinkedObject
            if isinstance(linked,tuple):linked=linked[0]
            identity=linked.Name==master_name
            passed=identity and am['valid'] and am['closed'] and delta['bounds_mm']<=BOUND_TOL and delta['volume_mm3']<=.001
            rows.append({'name':name,'scale':scale,'master_name':master_name,'master_type':master.TypeId,
                'linked_object_identity':identity,'link_transform':bool(link.LinkTransform),
                'placement_translation_mm':[link.LinkPlacement.Base.x,link.LinkPlacement.Base.y,link.LinkPlacement.Base.z],
                'actual_bounds_mm':am['bounds_mm'],'expected_bounds_mm':em['bounds_mm'],'differences':delta,'pass':passed})
    doc.AssemblyControls.Explode=original;doc.recompute()
    return {'rows':rows,'pass':all(r['pass'] for r in rows),'restored_explode':value(doc.AssemblyControls.Explode)}


def dependency_review(doc,mapping):
    rows=[]
    for name,obj_name in mapping.items():
        obj=doc.getObject(obj_name);seen=set();stack=[obj]
        while stack:
            o=stack.pop()
            if o.Name in seen:continue
            seen.add(o.Name);stack.extend(o.OutList)
        bad=[n for n in seen if 'FeaturePython' in doc.getObject(n).TypeId or doc.getObject(n).TypeId=='Mesh::Feature']
        rows.append({'name':name,'dependency_count':len(seen),'mesh_or_python_construction_dependencies':bad,'pass':not bad})
    return {'parts':rows,'pass':all(r['pass'] for r in rows)}


def baseline_review(doc,mapping):
    ps=shapes(doc,mapping['parts']);ws=shapes(doc,mapping['bought_references'])
    allmap={**mapping['parts'],**mapping['coupons'],**mapping['bought_references'],**mapping.get('metal_references',{})}
    mm={n:metric(s) for n,s in shapes(doc,allmap).items()}
    pairs=clashes(ps);wheel=clashes(ws,ps)
    clear=[]
    for wn,w in ws.items():
        for pn in ['chassis','suspension_AL','suspension_AR','suspension_BL','suspension_BR']:
            if pn in ps and (wn[-1]==pn.split('_')[1][0] if pn.startswith('suspension_') else True):
                clear.append(clearance(w,ps[pn],wn+' to '+pn))
    for a,b in [('Fixed_Roof','End_A'),('Fixed_Roof','End_B'),('Panel_Right_A','Panel_Right_B'),('Panel_Left_A','Panel_Left_B'),
                ('Panel_Right_A','chassis'),('Panel_Left_A','chassis'),('End_A','chassis'),('End_B','chassis'),
                ('coupling_drawbar_A','chassis'),('coupling_drawbar_A','coupling_retainer_A'),
                ('ballast_cover','chassis')]:
        if a in ps and b in ps:clear.append(clearance(ps[a],ps[b],a+' to '+b))
    metal_rows=[]
    nominal_wire_gap=(value(doc.Fit.WireBore)-value(doc.BodyDetails.MetalWireDiameter))/2 if hasattr(doc.BodyDetails,'MetalWireDiameter') else None
    for name,shape in shapes(doc,mapping.get('metal_references',{})).items():
        end='End_A' if '_A_' in name else 'End_B'
        overlap=shape.common(ps[end]).Volume
        separation=clearance(shape,ps[end],name+' to '+end)
        separation.update({'metal_reference':name,'printed_end':end,'intersection_mm3':overlap,
                           'nominal_radial_wire_bore_clearance_mm':nominal_wire_gap,
                           'pass':overlap<=VOLUME_TOL and separation['minimum_distance_mm']+1e-6>=nominal_wire_gap,
                           'scope':'Nominal native metal-wire/end-fitting geometry only. Actual bent wire, printed bores, paint and glue require physical fitting.'})
        metal_rows.append(separation)
    detail_checks=[]
    if hasattr(doc.UFrame,'HandbrakePivotZ'):
        for side,sign in [('R',1),('L',-1)]:
            pivot=metric(Part.getShape(doc.getObject('HandbrakePivot'+side),transform=True))
            lever=metric(Part.getShape(doc.getObject('HandbrakeLever'+side),transform=True))
            grip_x=lever['bounds_mm'][1 if sign>0 else 0][0]
            for label,observed,target in [
                ('pivot axis X',pivot['bbox_centre_mm'][0],sign*(-5.3)),
                ('grip station X',grip_x,sign*12.),
                ('projected lever span',lever['extents_mm'][0],17.3),
                ('pivot axis Z',pivot['bbox_centre_mm'][2],5.85),
                ('grip centre Z',lever['bounds_mm'][1][2]-.30,11.70)]:
                detail_checks.append({'check':'Handbrake '+side+' '+label,
                                      'observed_mm':observed,'expected_mm':target,
                                      'tolerance_mm':1e-5,'pass':abs(observed-target)<=1e-5,
                                      'basis':'Retained R02 photo-scaled cosmetic layout in R03. These are CAD construction checks, not dimensioned prototype pivot evidence.'})
        detail_checks.append({'check':'Signed handbrake X control retains its negative datum',
                              'property_type':doc.UFrame.getTypeIdOfProperty('HandbrakePivotX'),
                              'actual_mm':value(doc.UFrame.HandbrakePivotX),'expected_mm':-5.3,
                              'pass':doc.UFrame.getTypeIdOfProperty('HandbrakePivotX')=='App::PropertyDistance' and abs(value(doc.UFrame.HandbrakePivotX)+5.3)<1e-5})
    types=Counter(o.TypeId for o in doc.Objects)
    deps=dependency_review(doc,{**mapping['parts'],**mapping['coupons']})
    result={'objects':len(doc.Objects),'object_types':dict(types),
        'component_counts':{'assembly':len(mapping['parts']),'fit_coupons':len(mapping['coupons']),'bought_references':len(mapping['bought_references']),'metal_references':len(mapping.get('metal_references',{}))},
        'expression_count':sum(len(o.ExpressionEngine) for o in doc.Objects),
        'feature_python_objects':[o.Name for o in doc.Objects if 'FeaturePython' in o.TypeId],
        'static_part_features':[o.Name for o in doc.Objects if o.TypeId=='Part::Feature'],
        'document_errors':state(doc),'components':mm,'native_dependencies':deps,
        'assembly_pairwise':pairs,'wheelset_pairwise':wheel,'clearances':clear,
        'metal_end_clearances':{'rows':metal_rows,'pass':all(r['pass'] for r in metal_rows)},
        'nominal_detail_layout':{'rows':detail_checks,'pass':all(r['pass'] for r in detail_checks)},
        'profile_fully_constrained':bool(doc.getObject('WagonEnvelopeSection').FullyConstrained),
        'scope':'Digital solid, contact and nominal wheel-envelope clearance checks only. Bought wheel/axle/bearing dimensions still need physical verification.'}
    result['pass']=not result['document_errors'] and not result['feature_python_objects'] and deps['pass'] and pairs['pass'] and wheel['pass'] and all(r['pass'] for r in metal_rows) and all(r['pass'] for r in detail_checks) and all(valid_metric(m) for m in mm.values())
    return result


def expectation(label,observed,target,tolerance=1e-4):
    return {'check':label,'observed_change':float(observed),'expected_change':float(target),'tolerance':tolerance,'pass':abs(observed-target)<=tolerance}


def outer_flat_top(doc):
    shape=Part.getShape(doc.getObject('Panel_Right_A'),transform=True)
    target=value(doc.Fit.SideSkinHalf)
    heights=[]
    for face in shape.Faces:
        b=face.BoundBox
        if type(face.Surface).__name__=='Plane' and b.YLength<1e-6 and abs(b.YMax-target)<1e-5 and b.ZLength>3:
            heights.append(b.ZMax)
    if not heights:raise RuntimeError('No outer vertical panel face found for the shoulder-height measurement')
    return max(heights)


def mutations(doc,mapping,report_path,selected=None):
    allmap={**mapping['parts'],**mapping['coupons'],**mapping['bought_references'],**mapping.get('metal_references',{})}
    initial=metrics(doc,allmap)
    trials=[
      ('headstock_length',[('D','HeadstockLength',2.)]),
      ('body_width',[('D','BodyWidth',.8)]),
      ('body_height',[('D','BodyHeight',.8)]),
      ('panel_split',[('Fit','PanelSplit',2.)]),
      ('panel_wall',[('Fit','PanelWall',.2)]),
      ('joint_clearance',[('Fit','FitGap',.1)]),
      ('wheelbase',[('D','Wheelbase',2.)]),
      ('wheel_diameter',[('Fit','WheelDiameter',.5)]),
      ('buffer_height_spacing',[('D','BufferZ',.5),('D','BufferSpacing',.6)]),
      ('buffer_projection',[('D','BufferProjection',.5)]),
      ('coupling_height',[('Fit','CouplingCeiling',.3)]),
      ('coupling_setback',[('Fit','CouplingSetback',1.)]),
    ]
    if doc.Fit.getTypeIdOfProperty('PanelSplit')=='App::PropertyDistance':
        trials.append(('panel_split_negative',[('Fit','PanelSplit',-1.)]))
    if hasattr(doc.Fit,'RibLip'):
        trials.insert(5,('rib_lip',[('Fit','RibLip',.05)]))
    if hasattr(doc.Fit,'ShoulderDrop'):
        trials.insert(0,('shoulder_drop',[('Fit','ShoulderDrop',.5)]))
    if hasattr(doc.Fit,'RoofRise'):
        trials.insert(0,('roof_rise',[('Fit','RoofRise',.3)]))
    if hasattr(doc.BodyDetails,'EndCapThickness'):
        trials.insert(0,('end_cap_thickness',[('BodyDetails','EndCapThickness',.2)]))
    # R02/R03 fine-detail controls are tested through the resulting printable
    # solids, independently of their construction helpers. Positive and
    # subtractive details can increase or decrease the native material.
    detail_specs={
      'detail_fastener_diameter':('BodyDetails','FastenerDiameter',.08,['Panel_Right_A','Panel_Right_B','Panel_Left_A','Panel_Left_B']),
      'detail_end_channel_wall':('BodyDetails','EndChannelWall',.06,['End_A','End_B']),
      'detail_seal_roof_clearance':('BodyDetails','SealRoofClearance',.10,['Panel_Right_A','Panel_Right_B','Panel_Left_A','Panel_Left_B']),
      'detail_spring_seam':('UFrame','SpringSeamWidth',.04,['suspension_AL','suspension_AR','suspension_BL','suspension_BR']),
      'detail_link_span':('UFrame','LinkLowerHalfSpan',.4,['suspension_AL','suspension_AR','suspension_BL','suspension_BR']),
      'detail_crossmember_web':('UFrame','CrossmemberWeb',.10,['chassis']),
      'detail_brake_keeper_slot':('UFrame','HandbrakeKeeperSlot',.10,['chassis']),
      'detail_brake_pivot_height':('UFrame','HandbrakePivotZ',.30,['chassis']),
    }
    for trial_name,(obj,prop,delta,affected) in detail_specs.items():
        if doc.getObject(obj) is not None and hasattr(doc.getObject(obj),prop):
            trials.append((trial_name,[(obj,prop,delta)]))
    if selected:
        unknown=set(selected)-{n for n,edits in trials}
        if unknown:raise ValueError('Unknown selected parameter trials: '+repr(sorted(unknown)))
        trials=[row for row in trials if row[0] in selected]
    out=[]
    def bb(m,n,e,a):return m[n]['bounds_mm'][e][a]
    def ex(m,n,a):return m[n]['extents_mm'][a]
    def ce(m,n,a):return m[n]['bbox_centre_mm'][a]
    for name,edits in trials:
        print('MUTATION',name,flush=True)
        trial_started=time.monotonic()
        print('STAGE',name,'baseline metrics',flush=True)
        values=[]
        # A construction tool is measured only to corroborate the actual
        # physical bearing-hole datum; printable solids are also checked.
        bearing_before=metric(Part.getShape(doc.getObject('SM_BearingSeatAL'),transform=True))
        flat_top_before=outer_flat_top(doc) if name=='shoulder_drop' else None
        interface_names=['SM_BearingSeatAL','SM_BearingSeatBR','CouplingSocketVoid','CouplingPivotFixHole1','End_A_BufferHole_1']
        interface_before={n:metric(Part.getShape(doc.getObject(n),transform=True)) for n in interface_names} if name in detail_specs else {}
        rib_before={n:metric(Part.getShape(doc.getObject(n),transform=True)) for side in ['Right','Left'] for half in ['A','B'] for j in range(1,6) for n in [f'Panel_{side}_{half}_Rib{j}']} if name=='panel_split_negative' else {}
        pivot_before={n:metric(Part.getShape(doc.getObject(n),transform=True)) for n in ['HandbrakePivotL','HandbrakePivotR','HandbrakeLeverL','HandbrakeLeverR']} if name=='detail_brake_pivot_height' else {}
        before=metrics(doc,allmap)
        for obj,prop,delta in edits:
            o=doc.getObject(obj);orig=value(getattr(o,prop));values.append({'object':obj,'property':prop,'baseline':orig,'candidate':orig+delta})
            setattr(o,prop,orig+delta)
        stage_started=time.monotonic();print('STAGE',name,'candidate recompute',flush=True)
        doc.recompute();print('STAGE',name,'candidate recomputed in',time.monotonic()-stage_started,'seconds; validating shapes',flush=True)
        after=metrics(doc,allmap);errors=state(doc);checks=[]
        print('STAGE',name,'candidate shape metrics complete',flush=True)
        if name=='end_cap_thickness':
            checks.append(expectation('roof skin length responds to both thicker end caps',ex(after,'Fixed_Roof',0)-ex(before,'Fixed_Roof',0),-.4))
            for n in ['End_A','End_B']:
                delta=after[n]['volume_mm3']-before[n]['volume_mm3']
                checks.append({'check':n+' integral cap has measurable native material response','volume_growth_mm3':delta,'pass':delta>.01})
            checks.extend([expectation('end A outer face remains on roof datum',bb(after,'End_A',1,0)-bb(before,'End_A',1,0),0.),
                           expectation('end B outer face remains on roof datum',bb(after,'End_B',0,0)-bb(before,'End_B',0,0),0.)])
        elif name=='roof_rise':
            delta=after['Fixed_Roof']['volume_mm3']-before['Fixed_Roof']['volume_mm3']
            checks.append({'check':'reconstructed curved roof changes native material','volume_change_mm3':delta,'pass':abs(delta)>.01})
            checks.extend([expectation('roof crown remains at verified overall height',bb(after,'Fixed_Roof',1,2)-bb(before,'Fixed_Roof',1,2),0.),
                           expectation('roof underside/locator datum follows camber',bb(after,'Fixed_Roof',0,2)-bb(before,'Fixed_Roof',0,2),-.3)])
        elif name=='shoulder_drop':
            checks.append(expectation('actual outer vertical panel face top Z',outer_flat_top(doc)-flat_top_before,-.5))
            for n in ['Panel_Right_A','Panel_Right_B','Panel_Left_A','Panel_Left_B']:
                delta=after[n]['volume_mm3']-before[n]['volume_mm3']
                checks.append({'check':n+' reconstructed curved wall changes','volume_change_mm3':delta,'pass':abs(delta)>.01})
            checks.append(expectation('roof crown preserved by shoulder adjustment',bb(after,'Fixed_Roof',1,2)-bb(before,'Fixed_Roof',1,2),0.))
        elif name=='headstock_length':
            checks.append(expectation('fixed roof actual length',ex(after,'Fixed_Roof',0)-ex(before,'Fixed_Roof',0),2.))
            for n in ['Panel_Right_A','Panel_Right_B','Panel_Left_A','Panel_Left_B']:
                checks.append(expectation(n+' actual length',ex(after,n,0)-ex(before,n,0),1.))
            for n,sign in [('End_A',1),('End_B',-1),('Buffer_A_L',1),('Buffer_B_L',-1)]:
                checks.append(expectation(n+' actual centre X',ce(after,n,0)-ce(before,n,0),sign))
        elif name=='body_width':
            checks.extend([expectation('right outer panel face',bb(after,'Panel_Right_A',1,1)-bb(before,'Panel_Right_A',1,1),.4),
                           expectation('left outer panel face',bb(after,'Panel_Left_A',0,1)-bb(before,'Panel_Left_A',0,1),-.4),
                           expectation('end actual width',ex(after,'End_A',1)-ex(before,'End_A',1),.8)])
        elif name=='body_height':
            checks.extend([expectation('roof actual crown Z',bb(after,'Fixed_Roof',1,2)-bb(before,'Fixed_Roof',1,2),.8),
                           expectation('end actual crown Z',bb(after,'End_A',1,2)-bb(before,'End_A',1,2),.8)])
        elif name in ['panel_split','panel_split_negative']:
            split_delta=-1. if name=='panel_split_negative' else 2.
            for side in ['Right','Left']:
                checks.extend([expectation(side+' B panel end',bb(after,'Panel_'+side+'_B',1,0)-bb(before,'Panel_'+side+'_B',1,0),split_delta),
                               expectation(side+' A panel start',bb(after,'Panel_'+side+'_A',0,0)-bb(before,'Panel_'+side+'_A',0,0),split_delta)])
            if name=='panel_split_negative':
                checks.append(expectation('signed panel split property accepted negative candidate',value(doc.Fit.PanelSplit),-1.))
                for side in ['Right','Left']:
                    for half in ['A','B']:
                        for j in range(1,6):
                            feature=f'Panel_{side}_{half}_Rib{j}'
                            current=metric(Part.getShape(doc.getObject(feature),transform=True))
                            expected=-j/6. if half=='B' else -1.+j/6.
                            checks.append(expectation(feature+' actual rib station follows negative seam shift',current['bbox_centre_mm'][0]-rib_before[feature]['bbox_centre_mm'][0],expected))
                for coupon,expected in [('Fit_Panel_Foot',-.5),('Fit_Deck_Edge',-.5),('Fit_Rib_Runner_Detail',-1./6.)]:
                    checks.append(expectation(coupon+' actual coupon centre follows native panel detail',ce(after,coupon,0)-ce(before,coupon,0),expected))
        elif name=='panel_wall':
            for n in ['Panel_Right_A','Panel_Right_B','Panel_Left_A','Panel_Left_B']:
                growth=after[n]['volume_mm3']-before[n]['volume_mm3']
                checks.append({'check':n+' inward wall adds native material','volume_growth_mm3':growth,'pass':growth>1.})
            checks.extend([expectation('right external envelope preserved',bb(after,'Panel_Right_A',1,1)-bb(before,'Panel_Right_A',1,1),0.),
                           expectation('left external envelope preserved',bb(after,'Panel_Left_A',0,1)-bb(before,'Panel_Left_A',0,1),0.)])
        elif name=='joint_clearance':
            checks.extend([expectation('right A end gap changes real panel length',ex(after,'Panel_Right_A',0)-ex(before,'Panel_Right_A',0),-.1),
                           expectation('right B end gap changes real panel length',ex(after,'Panel_Right_B',0)-ex(before,'Panel_Right_B',0),-.1)])
            checks.append({'check':'deck and mating samples respond','changed_parts':[n for n in ['chassis','Fit_Roof_Socket','Fit_Panel_Foot','Fit_Deck_Edge'] if changed(before[n],after[n])],
                           'pass':changed(before['chassis'],after['chassis']) and changed(before['Fit_Roof_Socket'],after['Fit_Roof_Socket'])})
        elif name=='rib_lip':
            for n in ['Panel_Right_A','Panel_Right_B','Panel_Left_A','Panel_Left_B']:
                growth=after[n]['volume_mm3']-before[n]['volume_mm3']
                checks.append({'check':n+' rib flange has measurable native material response','volume_growth_mm3':growth,'pass':growth>.001})
        elif name=='wheelbase':
            for n,sign in [('wheelset_A',1),('wheelset_B',-1),('suspension_AL',1),('suspension_AR',1),('suspension_BL',-1),('suspension_BR',-1)]:
                checks.append(expectation(n+' centre X',ce(after,n,0)-ce(before,n,0),sign))
        elif name=='wheel_diameter':
            bearing_after=metric(Part.getShape(doc.getObject('SM_BearingSeatAL'),transform=True))
            checks.append(expectation('actual cylindrical bearing seat centre Z',bearing_after['bbox_centre_mm'][2]-bearing_before['bbox_centre_mm'][2],.25))
            for n in ['wheelset_A','wheelset_B']:
                checks.extend([expectation(n+' actual centre Z',ce(after,n,2)-ce(before,n,2),.25),expectation(n+' actual maximum Z',bb(after,n,1,2)-bb(before,n,1,2),.5)])
        elif name=='buffer_height_spacing':
            for n in ['Buffer_A_L','Buffer_A_R','Buffer_B_L','Buffer_B_R']:
                ysign=1 if ce(before,n,1)>0 else -1
                checks.extend([expectation(n+' actual centre Z',ce(after,n,2)-ce(before,n,2),.5),expectation(n+' actual centre Y',ce(after,n,1)-ce(before,n,1),ysign*.3)])
        elif name=='buffer_projection':
            for n in ['Buffer_A_L','Buffer_A_R']:
                checks.append(expectation(n+' buffer face X',bb(after,n,1,0)-bb(before,n,1,0),.5))
            for n in ['Buffer_B_L','Buffer_B_R']:
                checks.append(expectation(n+' buffer face X',bb(after,n,0,0)-bb(before,n,0,0),-.5))
        elif name=='coupling_height':
            for n in ['coupling_drawbar_A','coupling_drawbar_B','coupling_retainer_A','coupling_retainer_B']:
                checks.append(expectation(n+' real Z shift',ce(after,n,2)-ce(before,n,2),.3))
        elif name=='coupling_setback':
            checks.extend([expectation('A socket mouth X',bb(after,'coupling_drawbar_A',1,0)-bb(before,'coupling_drawbar_A',1,0),-1.),
                           expectation('B socket mouth X',bb(after,'coupling_drawbar_B',0,0)-bb(before,'coupling_drawbar_B',0,0),1.)])
        elif name in detail_specs:
            for component in detail_specs[name][3]:
                delta=after[component]['volume_mm3']-before[component]['volume_mm3']
                checks.append({'check':component+' final printable solid has measurable native detail response',
                               'volume_change_mm3':delta,'pass':abs(delta)>1e-5})
            for interface,original in interface_before.items():
                current=metric(Part.getShape(doc.getObject(interface),transform=True))
                difference=restore_difference({'x':original},{'x':current})
                checks.append({'check':interface+' running/assembly interface preserved during detail edit',
                               'differences':difference,'pass':difference['bounds_mm']<1e-7 and difference['volume_mm3']<1e-6})
            if name=='detail_brake_pivot_height':
                for side in ['L','R']:
                    pivot=metric(Part.getShape(doc.getObject('HandbrakePivot'+side),transform=True))
                    lever=metric(Part.getShape(doc.getObject('HandbrakeLever'+side),transform=True))
                    checks.append(expectation('HandbrakePivot'+side+' actual axis rises',pivot['bbox_centre_mm'][2]-pivot_before['HandbrakePivot'+side]['bbox_centre_mm'][2],.30))
                    checks.append(expectation('HandbrakeLever'+side+' grip upper edge remains fixed',lever['bounds_mm'][1][2]-pivot_before['HandbrakeLever'+side]['bounds_mm'][1][2],0.))
                    lug=Part.getShape(doc.getObject('HandbrakeRootLug'+side),transform=True)
                    for target in ['HandbrakePivot'+side,'UF_SolebarWeb'+side]:
                        overlap=lug.common(Part.getShape(doc.getObject(target),transform=True)).Volume
                        checks.append({'check':'HandbrakeRootLug'+side+' remains positively connected to '+target,'intersection_mm3':overlap,'pass':overlap>VOLUME_TOL})
                active=shapes(doc,{'chassis':mapping['parts']['chassis']})
                wheel_clash=clashes(active,shapes(doc,mapping['bought_references']))
                checks.append({'check':'changed pivot/lug/chassis remains clear of both wheelset envelopes','intersection_check':wheel_clash,'pass':wheel_clash['pass']})
            if name=='detail_seal_roof_clearance':
                roof=Part.getShape(doc.getObject(mapping['parts']['Fixed_Roof']),transform=True)
                for component in detail_specs[name][3]:
                    panel=Part.getShape(doc.getObject(mapping['parts'][component]),transform=True)
                    overlap=panel.common(roof).Volume
                    checks.append({'check':component+' remains clear of roof after junction-clearance edit','intersection_mm3':overlap,'pass':overlap<=VOLUME_TOL})
                    for suffix in ['_CentreSeal','_CentreBead']:
                        raised=Part.getShape(doc.getObject(component+suffix),transform=True)
                        gap=raised.distToShape(roof)[0]
                        checks.append({'check':component+suffix+' requested roof gap exists in actual raised geometry','measured_minimum_distance_mm':gap,
                                       'requested_clearance_mm':value(doc.BodyDetails.SealRoofClearance),'pass':gap+1e-6>=value(doc.BodyDetails.SealRoofClearance)})
        invalid=[n for n,m in after.items() if not valid_metric(m)]
        changed_parts=[n for n in before if changed(before[n],after[n])]
        for row in values:setattr(doc.getObject(row['object']),row['property'],row['baseline'])
        stage_started=time.monotonic();print('STAGE',name,'baseline restoration recompute',flush=True)
        doc.recompute();print('STAGE',name,'baseline recomputed in',time.monotonic()-stage_started,'seconds; validating restoration',flush=True)
        restored=metrics(doc,allmap);rd=restore_difference(before,restored);restore_errors=state(doc)
        restored_ok=not restore_errors and rd['bounds_mm']<=BOUND_TOL and rd['volume_mm3']<=.001 and rd['area_mm2']<=.001 and rd['centre_mm']<=BOUND_TOL
        rec={'name':name,'edits':values,'changed_components':changed_parts,'invalid_components':invalid,'document_errors':errors,
            'measured_expectations':checks,'restoration_errors':restore_errors,'restoration_max_differences':rd,
            'restoration_pass':restored_ok,'pass':not errors and not invalid and bool(changed_parts) and all(c['pass'] for c in checks) and restored_ok}
        rec['elapsed_seconds']=time.monotonic()-trial_started
        out.append(rec);write(report_path,{'experiments':out,'pass':all(r['pass'] for r in out),'complete':len(out)==len(trials)})
        print('COMPLETED',name,'pass',rec['pass'],'seconds',rec['elapsed_seconds'],flush=True)
    final=metrics(doc,allmap)
    return {'experiments':out,'complete':True,'final_restore_difference':restore_difference(initial,final),'pass':all(r['pass'] for r in out)}


def coupling_sweep(doc,mapping):
    original=[value(doc.AssemblyControls.CouplingAngleA),value(doc.AssemblyControls.CouplingAngleB)]
    others={n:v for n,v in mapping['parts'].items() if 'coupling_drawbar' not in n}
    static=shapes(doc,{**others,**mapping['bought_references']});rows=[]
    swing=value(doc.Fit.CouplingSwing)
    for angle in [swing*q/3 for q in [-3,-2,-1,0,1,2,3]]:
        doc.AssemblyControls.CouplingAngleA=angle;doc.AssemblyControls.CouplingAngleB=angle;doc.recompute()
        active=shapes(doc,{n:v for n,v in mapping['parts'].items() if 'coupling_drawbar' in n})
        c=clashes(active,static)
        rows.append({'angle_degrees':angle,'clashes':c,'bounds':{n:metric(s)['bounds_mm'] for n,s in active.items()},
                     'clearance_to_chassis_mm':{n:s.distToShape(static['chassis'])[0] for n,s in active.items()},'pass':c['pass'] and not state(doc)})
    doc.AssemblyControls.CouplingAngleA=original[0];doc.AssemblyControls.CouplingAngleB=original[1];doc.recompute()
    radius=value(doc.Fit.MinimumRadius);wheelbase=value(doc.D.Wheelbase)
    half=wheelbase/2;sag=radius-math.sqrt(radius*radius-half*half)
    angle=math.degrees(math.asin(half/radius))
    return {'samples':rows,'pass':all(r['pass'] for r in rows),
        'radius_mm':radius,'wheelbase_mm':wheelbase,'tested_coupling_swing_degrees':swing,'axle_chord_centre_inward_offset_mm':sag,'axle_attack_angle_degrees':angle,
        'scope':'Seven static drawbar positions each end, nominal wheel envelopes and simple rigid axle-chord geometry. Not a continuous swept-volume proof or a wheel/rail/coupling running simulation. Actual back-to-back, flange geometry, axle play and adjacent stock remain unqualified.'}


def reopen_only(args,mapping):
    source_sha=sha(args.model)
    doc=App.openDocument(str(args.model));doc.recompute()
    # Read identities from the saved copy itself. The concurrently rebuilt
    # main project's external map may legitimately have gained components.
    allmap={}
    for group_name in ['PrintedComponents','FitCoupons','MetalDetails']:
        group=doc.getObject(group_name)
        if group:
            for obj in group.Group:allmap[str(getattr(obj,'PrintPartID',obj.Name))]=obj.Name
    group=doc.getObject('BoughtInReferences')
    if group:
        for obj in group.Group:
            allmap[obj.Name.replace('Reference_Wheelset_','wheelset_')]=obj.Name
    mm=metrics(doc,allmap)
    r={'fresh_process_without_builder_import':True,'source_sha256':source_sha,'document_errors':state(doc),'components':mm,
       'feature_python_objects':[o.Name for o in doc.Objects if 'FeaturePython' in o.TypeId]}
    r['native_fingerprint']=native_fingerprint(doc)
    r['pass']=not r['document_errors'] and not r['feature_python_objects'] and all(valid_metric(v) for v in mm.values())
    r['source_file_unchanged']=sha(args.model)==source_sha
    if args.compare_to:
        verified=json.loads(args.compare_to.read_text())
        original=verified.get('components',verified.get('baseline',{}).get('components',{}))
        previous_fp=verified.get('native_fingerprint',verified.get('save_close_fresh_reopen',{}).get('native_fingerprint',{}))
        same_keys=set(original)==set(mm)
        delta=restore_difference(original,mm) if same_keys else None
        fp=r['native_fingerprint']
        graph_equal=previous_fp.get('native_dependency_expression_sha256')==fp['native_dependency_expression_sha256']
        control_equal=previous_fp.get('numeric_control_sha256')==fp['numeric_control_sha256']
        counts_equal=previous_fp.get('object_count')==fp['object_count'] and previous_fp.get('expression_count')==fp['expression_count'] and previous_fp.get('object_types')==fp['object_types']
        passed=bool(same_keys and delta and delta['volume_mm3']<.001 and delta['bounds_mm']<BOUND_TOL and delta['centre_mm']<BOUND_TOL and graph_equal and control_equal and counts_equal)
        r['comparison_to_verified_snapshot']={'report':str(args.compare_to),'snapshot_fcstd_sha256':verified.get('source_sha256'),
             'component_names_identical':same_keys,'metric_differences':delta,'native_dependency_expressions_identical':graph_equal,
             'numeric_controls_identical':control_equal,'object_and_expression_counts_identical':counts_equal,'pass':passed}
        r['pass']=r['pass'] and passed
    r['pass']=r['pass'] and r['source_file_unchanged']
    write(args.out,r);App.closeDocument(doc.Name)


def concise_summary(report):
    b=report['baseline'];p=report.get('parameter_experiments',{});links=report.get('link_checks',{});sweep=report.get('coupling_clearance',{})
    return {'status':'PASS' if report.get('pass') else 'FAIL','source_fcstd':report['source_fcstd'],
        'source_sha256':report['source_sha256'],'source_unchanged':report.get('source_unchanged'),
        'objects':b['objects'],'expressions':b['expression_count'],'component_counts':b['component_counts'],
        'invalid_components':[n for n,m in b['components'].items() if not valid_metric(m)],
        'feature_python_count':len(b['feature_python_objects']),
        'master_profile_fully_constrained':b['profile_fully_constrained'],
        'assembly_clashes':b['assembly_pairwise']['positive_intersections_or_errors'],
        'wheelset_clashes':b['wheelset_pairwise']['positive_intersections_or_errors'],
        'parameter_families_tested':len(p.get('experiments',[])),
        'parameter_failures':[x['name'] for x in p.get('experiments',[]) if not x['pass']],
        'linked_instance_checks':len(links.get('rows',[])),
        'linked_instance_failures':[{'name':x['name'],'scale':x['scale']} for x in links.get('rows',[]) if not x['pass']],
        'coupling_positions_per_end':len(sweep.get('samples',[])),
        'coupling_failures':[x['angle_degrees'] for x in sweep.get('samples',[]) if not x['pass']],
        'save_close_fresh_reopen_pass':report.get('save_close_fresh_reopen',{}).get('pass'),
        'clearances_mm':{x['description']:x['minimum_distance_mm'] for x in b['clearances']},
        'metal_end_clearances_mm':{x['description']:x['minimum_distance_mm'] for x in b.get('metal_end_clearances',{}).get('rows',[])},
        'metal_clearance_pass':b.get('metal_end_clearances',{}).get('pass',True),
        'nominal_detail_layout_pass':b.get('nominal_detail_layout',{}).get('pass',True),
        'radius_assessment':{k:sweep.get(k) for k in ['radius_mm','wheelbase_mm','tested_coupling_swing_degrees','axle_chord_centre_inward_offset_mm','axle_attack_angle_degrees']},
        'physical_print_fit_running':'Not tested; CAD clearances and assumed bought-part envelopes require fit coupons and actual running trials.',
        'elapsed_seconds':report.get('elapsed_seconds')}


def native_fingerprint(doc):
    graph=[]
    for o in sorted(doc.Objects,key=lambda x:x.Name):
        graph.append({'name':o.Name,'type':o.TypeId,'dependencies':sorted(x.Name for x in o.OutList),
                      'expressions':sorted((str(p),str(e)) for p,e in o.ExpressionEngine)})
    controls=[]
    for name in ['D','Fit','BodyDetails','UFrame','AssemblyControls','ResinCouponControls']:
        obj=doc.getObject(name)
        if obj is None:continue
        for prop in sorted(obj.PropertiesList):
            typ=obj.getTypeIdOfProperty(prop)
            if typ in ['App::PropertyLength','App::PropertyDistance','App::PropertyAngle','App::PropertyFloat']:
                controls.append({'object':name,'property':prop,'type':typ,'value':value(getattr(obj,prop))})
    encode=lambda x:json.dumps(x,sort_keys=True,separators=(',',':')).encode()
    return {'object_count':len(doc.Objects),'expression_count':sum(len(o.ExpressionEngine) for o in doc.Objects),
        'object_types':dict(Counter(o.TypeId for o in doc.Objects)),
        'native_dependency_expression_sha256':hashlib.sha256(encode(graph)).hexdigest(),
        'numeric_control_sha256':hashlib.sha256(encode(controls)).hexdigest(),
        'numeric_controls':controls,
        'definition':'Sorted native object names/types/dependencies/expressions, plus numeric dimensional/control properties. GUI appearance and visibility are deliberately excluded.'}


def main():
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument('--model',type=Path,required=True);ap.add_argument('--mapping',type=Path,required=True)
    ap.add_argument('--out',type=Path,required=True);ap.add_argument('--work',type=Path,required=True)
    ap.add_argument('--baseline-only',action='store_true');ap.add_argument('--reopen-only',action='store_true')
    ap.add_argument('--compare-to',type=Path,help='For reopen-only: compare measured geometry and native fingerprints with a completed validation report')
    ap.add_argument('--trials',nargs='+',help='Run only these named parameter families; baseline, links, coupling and reopen checks still run')
    args=ap.parse_args();args.model=args.model.resolve();args.work=args.work.resolve();args.out=args.out.resolve()
    args.work.mkdir(parents=True,exist_ok=True);mapping=json.loads(args.mapping.read_text())
    if args.reopen_only:return reopen_only(args,mapping)
    original_sha=sha(args.model);started=time.monotonic();doc=App.openDocument(str(args.model));doc.recompute()
    print('BASELINE REVIEW',len(doc.Objects),flush=True)
    report={'source_fcstd':str(args.model),'source_sha256':original_sha,'fresh_process_without_builder_import':True,
            'freecad_version':list(App.Version()),'occt_version':Part.OCC_VERSION}
    report['baseline']=baseline_review(doc,mapping);write(args.out,report)
    print('BASELINE',report['baseline']['pass'],'intersections',report['baseline']['assembly_pairwise']['positive_intersections_or_errors'],'wheel',report['baseline']['wheelset_pairwise']['positive_intersections_or_errors'],flush=True)
    if args.baseline_only:
        report['pass']=report['baseline']['pass'];report['source_unchanged']=sha(args.model)==original_sha
        write(args.out,report);App.closeDocument(doc.Name);return
    if not report['baseline']['pass']:
        report['pass']=False;report['source_unchanged']=sha(args.model)==original_sha
        report['elapsed_seconds']=time.monotonic()-started
        write(args.out,report);App.closeDocument(doc.Name)
        raise RuntimeError('Baseline validity or clearance failed; detail mutation trials were not run.')
    report['link_checks']=link_checks(doc,{**mapping['parts'],**mapping['bought_references'],**mapping.get('metal_references',{})});write(args.out,report)
    report['parameter_experiments']=mutations(doc,mapping,args.out.with_name('native_mutations_progress.json'),args.trials);write(args.out,report)
    report['coupling_clearance']=coupling_sweep(doc,mapping);write(args.out,report)
    trial=args.work/'VGA_Native_Reopen_Trial.FCStd';doc.saveAs(str(trial));App.closeDocument(doc.Name)
    fresh=args.work/'fresh_process_reopen.json'
    command=[sys.executable,str(Path(__file__).resolve()),'--model',str(trial),'--mapping',str(args.mapping.resolve()),'--out',str(fresh),'--work',str(args.work),'--reopen-only']
    log=args.work/'fresh_process_reopen.log'
    with log.open('w') as f:p=subprocess.run(command,stdout=f,stderr=subprocess.STDOUT,timeout=240)
    reread=json.loads(fresh.read_text()) if fresh.exists() else {'pass':False,'error':'No fresh-process report'}
    original_components=report['baseline']['components']
    delta=restore_difference(original_components,reread['components']) if 'components' in reread else None
    reread['baseline_metric_differences']=delta;reread['subprocess_returncode']=p.returncode
    reread['pass']=reread['pass'] and p.returncode==0 and delta is not None and delta['bounds_mm']<BOUND_TOL and delta['volume_mm3']<.001
    report['save_close_fresh_reopen']=reread;report['source_unchanged']=sha(args.model)==original_sha
    report['elapsed_seconds']=time.monotonic()-started
    report['pass']=all([report['baseline']['pass'],report['link_checks']['pass'],report['parameter_experiments']['pass'],report['coupling_clearance']['pass'],reread['pass'],report['source_unchanged']])
    write(args.out,report)
    write(args.out.with_name(args.out.stem+'_summary.json'),concise_summary(report))
    print(json.dumps({'pass':report['pass'],'seconds':report['elapsed_seconds'],'report':str(args.out)},indent=2),flush=True)


if __name__=='__main__':main()
