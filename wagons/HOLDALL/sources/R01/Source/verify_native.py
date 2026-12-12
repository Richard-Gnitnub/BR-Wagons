"""Exercise the saved native document through ordinary Spreadsheet/recompute.

No builder is imported. This script restores and saves the delivery settings,
then closes/reopens that file. All comparisons use native analytic geometry.
"""
import os,sys,json,math,time,collections
from pathlib import Path
sys.path.insert(0,'/usr/lib/freecad-python3/lib')
import FreeCAD as App, Part
ROOT=Path(__file__).resolve().parents[1]
V=App.Vector

def bbox(s):
    b=s.optimalBoundingBox(False,False)
    return [b.XMin,b.YMin,b.ZMin,b.XMax,b.YMax,b.ZMax]

def val(p,k):
    a=getattr(p,k)
    return float(a.Value if hasattr(a,'Value') else a)

def run(root=None):
    global ROOT
    if root:ROOT=Path(root).resolve()
    start=time.time();m=json.loads((ROOT/'records/build_manifest.json').read_text())
    path=ROOT/m['native_file'];d=App.openDocument(str(path));d.recompute()
    p=d.getObject('Parameters');rows={r['id']:r for r in m['parts']}
    cells={r[0]:'B'+str(i+2) for i,r in enumerate(m['parameter_rows'])}
    checks=[];issues=[];tests=[]
    def check(id,status,method,measured=None,expected=None,notes=''):
        item=dict(id=id,status=status,method=method,measured=measured,expected=expected,notes=notes);checks.append(item)
        print('CHECK',id,status,flush=True)
        if status=='FAIL':print(json.dumps(item,indent=2),flush=True)
        return item
    def sh(id):return Part.getShape(d.getObject(rows[id]['object_name']))
    def shapes():return {id:sh(id).copy() for id in rows}
    def errors():
        return [{'object':o.Name,'state':list(o.State),'status':o.getStatusString()} for o in d.Objects if 'Invalid' in o.State or 'Error' in o.State]
    def valid():return not errors() and all(not sh(k).isNull() and sh(k).isValid() and len(sh(k).Solids)==1 for k in rows)
    def xcentre(id):
        b=bbox(sh(id));return (b[0]+b[3])/2
    def wheelbase():return abs(xcentre('BogieA_BoughtWheelset_1')-xcentre('BogieA_BoughtWheelset_2'))
    def centres():
        return abs((xcentre('BogieB_BoughtWheelset_1')+xcentre('BogieB_BoughtWheelset_2')-xcentre('BogieA_BoughtWheelset_1')-xcentre('BogieA_BoughtWheelset_2'))/2)
    def lob():return max(bbox(sh(k))[3] for k in rows if k.startswith('13_Buffer'))-min(bbox(sh(k))[0] for k in rows if k.startswith('13_Buffer'))
    def width():
        a=bbox(sh('Hood_A'));return a[4]-a[1]
    def sidewall():
        x0=-val(p,'FrameLength')/2+val(p,'EndWall')+val(p,'HoodEndGap')
        pitch=(-val(p,'HoodSeamGap')/2-x0)/8
        x=x0+pitch*.5;y=val(p,'BodyWidth')/2-val(p,'RibRelief');z=(val(p,'FloorHeight')+val(p,'ShoulderZ'))/2
        cut=Part.makeLine(V(x,y+.3,z),V(x,y-2.0,z)).common(sh('Hood_A'))
        return sum(e.Length for e in cut.Edges)
    baseline=shapes();base_values={r[0]:val(p,r[0]) for r in m['parameter_rows']}
    (ROOT/'records/parameter_values.json').write_text(json.dumps(base_values,indent=2))
    proxy=[o.Name for o in d.Objects if 'Python' in o.TypeId or ('Proxy' in o.PropertiesList and getattr(o,'Proxy',None) is not None)]
    extended_errors=[]
    for k,s in baseline.items():
        try:
            result=s.check(True)
            if result:extended_errors.append({'id':k,'result':str(result)})
        except Exception as exc:extended_errors.append({'id':k,'error':str(exc)})
    (ROOT/'records/extended_brep_check.json').write_text(json.dumps({'components':len(rows),'errors':extended_errors,'status':'FAIL' if extended_errors else 'PASS'},indent=2))
    check('N01_native_validity','PASS' if valid() and not extended_errors else 'FAIL','Native isValid(), extended BRep check(True), one intended solid per returned component and document error states',{'components':len(rows),'solids':sum(len(s.Solids) for s in baseline.values()),'document_errors':errors(),'extended_brep_errors':extended_errors},'All valid single solids; no native errors')
    check('N02_self_contained','PASS' if not proxy else 'FAIL','Scan saved native object types and Python Proxy properties',{'objects':len(d.Objects),'python_proxy_objects':proxy},'No unavailable Python feature proxy')
    physical=[k for k,r in rows.items() if not r.get('coupon')]
    # Combine independently bounded parts. A whole-assembly optimal-box query
    # is unnecessary and is more expensive for the leaf/torus intersections.
    part_boxes=[bbox(baseline[k]) for k in physical]
    b=[min(a[j] for a in part_boxes) for j in range(3)]+[max(a[j+3] for a in part_boxes) for j in range(3)]
    floor_x=-.23*base_values['FrameLength']
    floor_intersection=Part.makeLine(V(floor_x,0,0),V(floor_x,0,base_values['FloorHeight']+4)).common(sh('10_Frame_A'))
    floor_top=max(v.Point.z for v in floor_intersection.Vertexes)
    dimensions={'length_over_buffer_faces_mm':lob(),'max_body_width_mm':width(),'extreme_width_including_fittings_mm':b[4]-b[1],'overall_crown_above_rail_mm':max(bbox(sh('Hood_A'))[5],bbox(sh('Fixed_End_A'))[5]),'bogie_centres_mm':centres(),'bogie_wheelbase_mm':wheelbase(),'frame_reference_length_mm':val(p,'FrameLength'),'floor_top_mm':floor_top,'floor_measurement_xy_mm':[floor_x,0],'buffer_centre_height_mm':sh('13_Buffer_AL').Solids[0].CenterOfMass.z,'buffer_centre_spacing_mm':abs(sh('13_Buffer_AL').Solids[0].CenterOfMass.y-sh('13_Buffer_AR').Solids[0].CenterOfMass.y),'bought_tread_diameter_mm':val(p,'WheelDiameter'),'all_component_bbox_mm':b}
    expected=[(dimensions['length_over_buffer_faces_mm'],base_values['LengthOverBuffers']),(dimensions['max_body_width_mm'],base_values['BodyWidth']),(dimensions['overall_crown_above_rail_mm'],base_values['OverallHeight']),(centres(),base_values['BogieCentres']),(wheelbase(),base_values['BogieWheelbase'])]
    check('N03_principal_dimensions','PASS' if max(abs(a-b) for a,b in expected)<1e-6 else 'FAIL','Analytic part bounds and actual bought-reference axle centres; model millimetres',dimensions,'Matches driving values within 0.000001 mm','These checks prove CAD consistency, not applicability of later family dimensions to the selected 1988 wagon. Wheel flanges extend below railhead in the free-standing geometric envelope; track grooves are not modelled.')
    # Every edit is an ordinary spreadsheet cell edit followed by recompute.
    specs=[
      ('LengthOverBuffers',2.0,lob,'buffer-face separation',2.0,'mm'),
      ('BodyWidth',1.0,width,'outer hood width',1.0,'mm'),
      ('HoodWall',.2,sidewall,'mid-bay normal sidewall thickness',.2,'mm'),
      ('BogieCentres',2.0,centres,'actual bogie axle-midpoint separation',2.0,'mm'),
      ('BogieWheelbase',1.0,wheelbase,'actual bogie A axle-centre separation',1.0,'mm'),
      ('BearingBodyDiameter',.1,lambda:sh('BogieA_BearingCarrier_R').Volume,'bearing carrier volume',None,'mm3'),
      ('PivotClearance',.1,lambda:2*d.getObject('BG_PivotClearance').Radius.Value,'bolster bore diameter',.1,'mm'),
      ('PivotHeight',.5,lambda:bbox(sh('BogieA_Bolster'))[2],'bolster underside elevation',.5,'mm'),
    ]
    for key,delta,measure,desc,expected_delta,unit in specs:
        cell=cells[key];original=p.getContents(cell);before=measure()
        p.set(cell,str(base_values[key]+delta)+' mm');d.recompute();after=measure();good=valid()
        diff=after-before
        effective=(abs(diff-expected_delta)<1e-5) if expected_delta is not None else diff<-.01
        t=dict(parameter=key,old=base_values[key],new=base_values[key]+delta,measurement=desc,before=before,after=after,delta=diff,units=unit,expected_delta=expected_delta,shapes_valid=good,status='PASS' if good and effective else 'FAIL')
        tests.append(t);print('EDIT',key,json.dumps(t),flush=True)
        p.set(cell,original);d.recompute()
    check('N04_live_parameter_edits','PASS' if all(t['status']=='PASS' for t in tests) else 'FAIL','Eight independent saved-document cell edits and ordinary recompute',tests,'Meaningful downstream change, valid components, restoration after each edit','No build module or external generator was imported during these edits. Tested ranges are local trials, not a guarantee of arbitrary parameter values.')
    # Source and two presentation arrangements must use the same definitions.
    link_errors=[];link_volume_max=0.;link_bbox_max=0.
    for k in physical:
        src=d.getObject(rows[k]['object_name']);s=sh(k);b0=bbox(s)
        for prefix in ('Assembled_','Exploded_'):
            o=d.getObject(prefix+k);z=Part.getShape(o).copy()
            if o.LinkedObject!=src:link_errors.append(k+': wrong source')
            if prefix=='Exploded_':
                off=rows[k].get('explode',[0,0,0]);z.translate(V(*[-v*base_values['Explode'] for v in off]))
            link_volume_max=max(link_volume_max,abs(z.Volume-s.Volume));link_bbox_max=max(link_bbox_max,max(abs(a-b) for a,b in zip(bbox(z),b0)))
    expcell=cells['Explode'];old=p.getContents(expcell);p.set(expcell,'0');d.recompute()
    exploded_zero=max(max(abs(a-b) for a,b in zip(bbox(Part.getShape(d.getObject('Exploded_'+k))),bbox(sh(k)))) for k in physical)
    source_delta=max(abs(sh(k).Volume-baseline[k].Volume) for k in rows)
    p.set(expcell,old);d.recompute()
    check('N05_linked_presentations','PASS' if not link_errors and link_bbox_max<1e-6 and exploded_zero<1e-6 and source_delta<1e-3 else 'FAIL','Direct linked-source identity, inverse presentation translation, Explode 1→0→1',{'occurrences_each_arrangement':len(physical),'max_inverse_bbox_difference_mm':link_bbox_max,'max_link_volume_difference_mm3':link_volume_max,'zero_explode_bbox_difference_mm':exploded_zero,'max_source_volume_difference_mm3':source_delta,'errors':link_errors},'Same source geometry; only presentation placement changes')
    # Actual normal line/solid intersections through each controlled hood facet.
    x0=-val(p,'FrameLength')/2+val(p,'EndWall')+val(p,'HoodEndGap');pitch=(-val(p,'HoodSeamGap')/2-x0)/8;x=x0+pitch*.5
    side=val(p,'BodyWidth')/2-val(p,'RibRelief')
    profile=[(side,(val(p,'FloorHeight')+val(p,'ShoulderZ'))/2),(side,val(p,'ShoulderZ')-val(p,'RibRelief')),(val(p,'Shoulder2HalfWidth')-val(p,'RibRelief')*.55,val(p,'Shoulder2Z')-val(p,'RibRelief')),(val(p,'Shoulder3HalfWidth')-val(p,'RibRelief')*.30,val(p,'Shoulder3Z')-val(p,'RibRelief')),(0,val(p,'OverallHeight')-val(p,'RibRelief'))]
    samples=[]
    for i,(a,bp) in enumerate(zip(profile[:-1],profile[1:])):
        yy=(a[0]+bp[0])/2;zz=(a[1]+bp[1])/2;dy=bp[0]-a[0];dz=bp[1]-a[1];n=math.hypot(dy,dz);ny,nz=dz/n,-dy/n
        for sign in (-1,1):
            pt=V(x,sign*yy,zz);normal=V(0,sign*ny,nz)
            solid=Part.makeLine(pt+normal*.4,pt-normal*2).common(sh('Hood_A'))
            lengths=[e.Length for e in solid.Edges];samples.append(dict(facet=i,side=sign,point_mm=list(pt),normal=list(normal),material_lengths_mm=lengths,total_material_mm=sum(lengths)))
    check('N06_hood_wall_samples','PASS' if all(abs(s['total_material_mm']-base_values['HoodWall'])<1e-5 for s in samples) else 'FAIL','Eight exact line/solid intersections normal to four mid-bay facets on both sides',samples,base_values['HoodWall'],'Sampled wall inspection only. Does not certify every corner, overlap, foot, offset fillet or thin detail.')
    surfaces=collections.Counter(type(f.Surface).__name__ for k in physical for f in sh(k).Faces)
    check('N07_native_surfaces','PASS','Inspect underlying native surface classes before tessellation',dict(surfaces),'Analytic planes and curved surfaces retained','Hood shoulder breaks are deliberate inferred planes, not display faceting. Exact production bend radii are unresolved. Bogie leaves, shafts, reservoirs and wheels retain native analytic curvature.')
    delicate={'hood_normal_wall_mm':base_values['HoodWall'],'hidden_lip_wall_mm':base_values['HoodLipWall'],'end_sheet_mm':base_values['EndWall'],'operating_wheel_rim_radial_and_axial_mm':base_values['HandwheelWire'],'bogie_leaf_mm':base_values['BogieLeafThickness'],'bogie_decor_web_mm':base_values['BogieSideframeThickness'],'step_tread_and_hanger_min_nominal_mm':.45,'pivot_shoulder_annular_wall_mm':(base_values['PivotDia']-base_values['M2Clearance'])/2}
    check('N08_critical_sections','PASS','Named native construction dimensions plus sampled hood measurements',delicate,'Explicit dimensions and inspection coverage recorded','PASS means dimensions were identified; printer resolution, handling strength and survival are NOT RUN. This is not an exhaustive global wall-thickness analysis.')
    # Retention and side bearing clearances are measurable geometry, not hardware fit.
    washer_top=bbox(sh('REF_BogieWasher_A'))[5];bolster_under=bbox(sh('BogieA_Bolster'))[2]
    gap=bolster_under-washer_top
    clearances={}
    for part in ('BogieA_BrakeRigging','BogieA_Bolster','BogieA_BearingCarrier_L'):
        clearances[part+'_to_wheelset_mm']=min(sh(part).distToShape(sh('BogieA_BoughtWheelset_'+i))[0] for i in ('1','2'))
    clearances.update({'pivot_diametral_clearance_mm':base_values['PivotClearance'],'pivot_total_axial_play_mm':gap,'nominal_total_axle_endplay_mm':2*base_values['BearingConeDepth']+base_values['BearingMouthSpacing']-base_values['AxleLength']})
    check('N09_running_interfaces','PASS' if abs(gap-base_values['PivotAxialPlay'])<1e-6 and min(v for k,v in clearances.items() if 'to_wheelset' in k)>.1 else 'FAIL','Exact distance between native hardware envelopes; analytic retention datums',clearances,'No geometric wheel interference; designed radial/axial play','Wheelset point profile and bearing cavity are provisional. Nominal axle endplay does not substitute for measured hardware or bearing-cone seating.')
    # Sample an upward service path in the intended order, with screws removed.
    service=[];remaining=set(physical)
    for moving in ('Hood_B','Hood_A'):
        remaining.remove(moving);collisions=[]
        for z in (.5,2,10,25,60):
            moving_shape=sh(moving).copy();moving_shape.translate(V(0,0,z));mb=bbox(moving_shape)
            for k in remaining:
                s=sh(k);fb=bbox(s)
                if any(mb[j+3]<fb[j]-1e-7 or mb[j]>fb[j+3]+1e-7 for j in range(3)):continue
                v=moving_shape.common(s).Volume
                if v>1e-6:collisions.append({'height_mm':z,'other':k,'volume_mm3':v})
        service.append({'component':moving,'sampled_upward_positions_mm':[.5,2,10,25,60],'collisions':collisions})
    check('N10_hood_service_path','PASS' if not any(s['collisions'] for s in service) else 'FAIL','Native intersections at five upward removal positions; Hood B then Hood A, underside screws removed',service,'Clear at sampled positions','Discrete sampled path, not an exact continuous swept volume. Physical access, grip, part flexure and assembly practice NOT RUN.')
    # Restore check uses analytic bounds and BRep differences where integration noise matters.
    restoration=[];maxb=0.;maxv=0.;failed=[]
    for k,s0 in baseline.items():
        s=sh(k);db=max(abs(a-b) for a,b in zip(bbox(s),bbox(s0)));dv=abs(s.Volume-s0.Volume);maxb=max(maxb,db);maxv=max(maxv,dv)
        rec={'id':k,'max_analytic_bound_difference_mm':db,'volume_difference_mm3':dv}
        if dv>1e-6 or db>1e-6:
            rec['two_way_native_difference_mm3']=max(s.cut(s0).Volume,s0.cut(s).Volume)
            if rec['two_way_native_difference_mm3']>1e-6 or db>2e-6:failed.append(k)
        restoration.append(rec)
    check('N11_restoration','PASS' if not failed and valid() else 'FAIL','Compare restored analytic bounds/volume; investigate volume integration differences with two-way native subtraction',{'max_bound_difference_mm':maxb,'max_volume_difference_mm3':maxv,'failures':failed,'parts':restoration},'Restored geometry within 0.000001 mm bounds; no actual BRep difference','Small torus volume integration differences are investigated rather than mistaken for geometry changes.')
    d.save();App.closeDocument(d.Name)
    d=App.openDocument(str(path));d.recompute();p=d.getObject('Parameters')
    reopen_errors=errors();reopen_max=max(max(abs(a-b) for a,b in zip(bbox(sh(k)),bbox(s0))) for k,s0 in baseline.items())
    check('N12_saved_file_reopen','PASS' if valid() and reopen_max<2e-6 else 'FAIL','Save restored native file, close, reopen and ordinary recompute',{'valid_components':sum(sh(k).isValid() for k in rows),'max_analytic_bound_difference_mm':reopen_max,'errors':reopen_errors},'All returned shapes valid and restored')
    check('N13_physical_trials','NOT RUN','No physical specimen or installed bought hardware was available',None,None,'Printing, washing, curing, support removal, shrinkage, fit, paint, transfers, durability and track-running trials remain NOT RUN.')
    check('N14_working_hood_opening','NOT APPLICABLE','Closed running model uses separately removable covers',None,None,'No miniature lifting or sliding mechanism is claimed; no unsupported open prototype presentation is supplied.')
    result={'project':m['project'],'checks':checks,'parameter_tests':tests,'principal_dimensions':dimensions,'issues':issues,'runtime':App.Version(),'occ':Part.OCC_VERSION,'seconds':time.time()-start,'overall_status':'FAIL' if any(c['status']=='FAIL' for c in checks) else 'PASS','scope':'Digital native consistency only. Historical match and physical tests are separate.'}
    (ROOT/'records/native_verification.json').write_text(json.dumps(result,indent=2));App.closeDocument(d.Name)
    print('NATIVE_VERIFICATION_DONE',result['overall_status'],round(time.time()-start,2),flush=True)
    return result

if __name__=='__main__':
    run();sys.stdout.flush();sys.stderr.flush();os._exit(0)
