#!/usr/bin/env python3
"""Measure final native solids, fill the audit, and analyse stated curve geometry.

Measurements are distinct from prototype source dimensions and print allowances.
No model geometry is changed. Run in FreeCAD's Python environment.
"""
import sys,math,json,csv,hashlib
from pathlib import Path
sys.path.append('/usr/lib/freecad/lib')
import FreeCAD as App,Part
ROOT=Path(__file__).resolve().parents[1]

def main():
 p=ROOT/'CAD/VGA_Native_R03.FCStd';d=App.openDocument(str(p));d.recompute()
 mapping=json.loads((ROOT/'source/component_map.json').read_text())
 def obj(n):
  o=d.getObject(mapping['parts'].get(n,n))
  if o is None:raise KeyError(n)
  return o
 def shape(n):return Part.getShape(obj(n),transform=True)
 def bb(n):return shape(n).BoundBox
 def val(o,k):return float(getattr(o,k).Value)
 def interval(n,a,b):
  cut=shape(n).common(Part.makeLine(App.Vector(*a),App.Vector(*b)))
  return sum(e.Length for e in cut.Edges)
 def ccentre(n):return obj(n).Placement.Base
 allbb=[bb(n) for n in mapping['parts']]
 m={}
 m['overall_length']=max(b.XMax for b in allbb)-min(b.XMin for b in allbb)
 m['overall_width']=max(b.YMax for b in allbb)-min(b.YMin for b in allbb)
 m['crown_height']=max(b.ZMax for b in allbb)
 m['headstock_length']=bb('End_A_Headstock').XMax-bb('End_B_Headstock').XMin
 m['roof_span_including_end_caps']=bb('End_A_ArchedCap').XMax-bb('End_B_ArchedCap').XMin
 m['central_roof_skin_length']=bb('Fixed_Roof').XLength
 m['external_end_sheet_planes']=bb('End_A_Sheet').XMax-bb('End_B_Sheet').XMin
 m['inside_end_sheet_planes']=bb('End_A_Sheet').XMin-bb('End_B_Sheet').XMax
 m['floor_top']=bb('UF_Deck').ZMax
 m['deck_thickness']=interval('chassis',(-35,0,12),(-35,0,17))
 seatA=ccentre('SM_BearingSeatAL');seatB=ccentre('SM_BearingSeatBL')
 m['wheelbase']=seatA.x-seatB.x;m['axle_positions']=[seatB.x,seatA.x];m['axle_height']=seatA.z
 m['wheel_tread_diameter']=bb('WheelTreadAm1').XLength
 ba=bb('Buffer_A_L');br=bb('Buffer_A_R');be=bb('Buffer_B_L')
 m['buffer_centre_height']=(ba.ZMin+ba.ZMax)/2
 m['buffer_spacing']=(br.YMin+br.YMax-ba.YMin-ba.YMax)/2
 m['buffer_projection']=ba.XMax-bb('End_A_Headstock').XMax
 m['buffer_head_diameter']=ba.YLength
 m['axle_to_near_buffer_face']=ba.XMax-seatA.x
 m['panel_span']=bb('Panel_Right_B').XLength
 m['panel_seam']=bb('Panel_Right_A').XMin-bb('Panel_Right_B').XMax
 # Actual planar sheet faces, rather than the parameter values.
 flat=[]
 for n in ['Panel_Right_B','Panel_Left_B']:
  sy=1 if 'Right' in n else -1
  chord=shape(n).common(Part.makeLine(App.Vector(-35,sy*12,30),App.Vector(-35,sy*21,30)))
  outer_y=max((v.Point.y for v in chord.Vertexes),key=abs)
  faces=[f for f in shape(n).Faces if f.BoundBox.YLength<1e-7 and f.BoundBox.ZLength>20 and abs(f.CenterOfMass.y-outer_y)<1e-7]
  outer=max(faces,key=lambda f:f.Area)
  flat.append(outer.CenterOfMass.y)
  if n=='Panel_Right_B':m['exposed_flat_sheet_top_below_fold']=outer.BoundBox.ZMax
 m['shoulder_tangent_height']=d.WagonEnvelopeSection.Geometry[0].EndPoint.y
 m['flat_sheet_face_separation']=max(flat)-min(flat)
 m['panel_wall_right_sample']=interval('Panel_Right_B',(-35,12,30),(-35,21,30))
 m['panel_wall_left_sample']=interval('Panel_Left_B',(-35,-21,30),(-35,-12,30))
 m['internal_flat_sheet_width']=m['flat_sheet_face_separation']-m['panel_wall_right_sample']-m['panel_wall_left_sample']
 m['end_wall_sample']=interval('End_A',(80,0,27),(86,0,27)) # Between the R02 cross-channels
 m['roof_wall_crown_sample']=interval('Fixed_Roof',(-35,0,45),(-35,0,53))
 R=val(d.Fit,'RoofRadius');cz=val(d.D,'BodyHeight')-R
 radial=[]
 for deg in [-25,-15,0,15,25]:
  a=math.radians(deg);u=(math.sin(a),math.cos(a))
  radial.append({'angle_degrees':deg,'wall_mm':interval('Fixed_Roof',(-35,(R-3)*u[0],cz+(R-3)*u[1]),(-35,(R+1)*u[0],cz+(R+1)*u[1]))})
 m['roof_wall_radial_samples']=radial
 eave=[v.Point.z for v in shape('FixedRoofShell').Vertexes if abs(abs(v.Point.y)-val(d.Fit,'FixedRoofWidth')/2)<1e-6]
 m['roof_eave_height']=max(eave);m['roof_rise']=m['crown_height']-m['roof_eave_height']
 m['fixed_roof_junction_width']=bb('Roof_CentralRange').YLength
 cap=bb('End_A_ArchedCap');m['end_cap_height']=cap.ZLength;m['end_cap_thickness']=cap.XLength
 rf=shape('Panel_Right_B_Rib1_Core');faces=[f for f in rf.Faces if f.BoundBox.YLength<1e-7]
 front=max(faces,key=lambda f:f.CenterOfMass.y)
 m['rib_face_width']=front.BoundBox.XLength;m['rib_projection']=front.CenterOfMass.y-max(flat)
 m['rib_overall_head_projection']=bb('Panel_Right_B_Rib1').YMax-max(flat)
 m['fastener_diameter']=2*val(obj('R02_RibFastenerDefinition'),'Radius')
 m['fastener_head_relief']=m['rib_overall_head_projection']-m['rib_projection']
 m['rib_pitch']=(bb('Panel_Right_B_Rib2').XMin+bb('Panel_Right_B_Rib2').XMax-bb('Panel_Right_B_Rib1').XMin-bb('Panel_Right_B_Rib1').XMax)/2
 m['bearing_seat_diameter']=2*val(obj('SM_BearingSeatAL'),'Radius')
 m['bearing_seat_depth']=val(d.Fit,'BearingSeatDepth')
 m['bearing_carrier_inner_gap']=val(d.Fit,'BearingCarrierGap')
 m['buffer_mount_bore']=2*val(obj('End_A_BufferHole_1'),'Radius')
 m['roof_key_socket_clearance']=shape('Fit_Roof_Key').distToShape(shape('Fit_Roof_Socket'))[0]
 m['solebar_low_z']=bb('UF_SolebarWebL').ZMin
 m['solebar_end_bottom_z']=val(d.UFrame,'SolebarEndBottom')
 m['reservoir_centre_xyz']=[float(x) for x in obj('BrakeReservoirBarrel').Shape.CenterOfMass]
 m['brake_cylinder_centre_xyz']=[float(x) for x in obj('BrakeCylinder').Shape.CenterOfMass]
 m['chassis_length']=bb('UF_Deck').XLength
 layout={'inside_length':val(d.D,'InsideLength'),'inside_width_prototype':2620/76.2,'aperture_each':val(d.D,'Aperture'),
  'central_allowance':val(d.D,'CentrePostWidth'),'clear_opening_height':val(d.D,'ClearDoorHeight'),'upper_opening_datum':val(d.D,'FloorZ')+val(d.D,'ClearDoorHeight'),
  'journal_spacing_prototype':val(d.D,'JournalSpacing'),'journal_diameter_prototype':140/76.2}
 audit={
 'Length over buffers':m['overall_length'],'Length over headstocks':m['headstock_length'],'Length over roof including end caps':m['roof_span_including_end_caps'],
 'External body length':f"{m['external_end_sheet_planes']:.6f} between end-sheet outer planes; cap extremities separate",
 'Internal length datum':f"{layout['inside_length']:.6f} reference; {m['inside_end_sheet_planes']:.6f} printed sheet clearance, local tabs reduce access",
 'Overall transverse envelope':m['overall_width'],'Width over principal side ribs':m['overall_width'],'Flat sheet face separation':m['flat_sheet_face_separation'],
 'Internal width datum':f"{layout['inside_width_prototype']:.6f} reference; {m['internal_flat_sheet_width']:.6f} printed clear width between flat sheets",
 'Overall crown height above rail':m['crown_height'],'Wheelbase':m['wheelbase'],'Axle positions from wagon midpoint':abs(seatA.x),'Wheel tread diameter':m['wheel_tread_diameter'],
 'Axle height above rail':m['axle_height'],'Floor top above rail':m['floor_top'],'Buffer centres above rail':m['buffer_centre_height'],
 'Buffer transverse centre spacing':m['buffer_spacing'],'Buffer projection':m['buffer_projection'],'Buffer head diameter':m['buffer_head_diameter'],
 'Axle centre to nearer buffer face':m['axle_to_near_buffer_face'],'Full-size journal centre spacing':f"{layout['journal_spacing_prototype']:.6f} read-only evidence; not OO bearing geometry",
 'Full-size journal diameter':f"{layout['journal_diameter_prototype']:.6f} reference only; OO axle diameter2.000000",
 'Clear door aperture length each half':f"{layout['aperture_each']:.6f} layout only; physical closed panel {m['panel_span']:.6f}",
 'Central allowance between apertures':f"{layout['central_allowance']:.6f} layout only; visible closed seam {m['panel_seam']:.6f}",
 'Clear door aperture height':f"{layout['clear_opening_height']:.6f} layout only; fixed closed doors",
 'Upper opening datum above rail':f"{layout['upper_opening_datum']:.6f} layout only; separate shoulder tangent {m['shoulder_tangent_height']:.6f}",
 'Fixed roof width':m['fixed_roof_junction_width'],'Fixed roof eave-to-crown rise':m['roof_rise'],
 'Arched end-cap total height':f"height{m['end_cap_height']:.6f}; wall{m['end_cap_thickness']:.6f}; central skin length{m['central_roof_skin_length']:.6f}",
 'Main vertical rib face width':m['rib_face_width'],'Main vertical rib projection':f"{m['rib_projection']:.6f} rib face; {m['rib_overall_head_projection']:.6f} including fastener heads",'Principal rib pitch':m['rib_pitch'],
 'Panel wall thickness side A':m['panel_wall_right_sample'],'Panel wall thickness side B':m['panel_wall_left_sample'],
 'End wall thickness':m['end_wall_sample'],'Roof wall thickness':m['roof_wall_crown_sample'],'Deck thickness':m['deck_thickness'],
 'Mating clearance per face':m['roof_key_socket_clearance'],'Bearing seat bore diameter':m['bearing_seat_diameter'],
 'Bearing seat axial depth':f"{m['bearing_seat_depth']:.6f} receiving-cylinder nominal; actual brass insert unmeasured",
 'Inboard bearing-carrier gap':m['bearing_carrier_inner_gap'],'Buffer mounting bore':m['buffer_mount_bore'],
 'Prototype minimum curve singly':'590.551181 reference only; not physical running test',
 'Prototype minimum curve close coupled':'721.784777 reference only; not physical running test',
 'R03 CAD curve-check radius':val(d.Fit,'MinimumRadius'),
 'Solebar depths and equipment positions':f"solebar bottom Z{m['solebar_low_z']:.3f} centre/{m['solebar_end_bottom_z']:.3f} ends; reservoir centre{m['reservoir_centre_xyz']}; cylinder centre{m['brake_cylinder_centre_xyz']}; all inferred",
 'Panel overlap and guide geometry':f"closed panel span{m['panel_span']:.6f}; centre seam{m['panel_seam']:.3f}; seal width{val(d.BodyDetails,'CentreSealWidth'):.3f}/depth{val(d.BodyDetails,'SealProjection'):.3f}; no working guides"
 }
 csvp=ROOT/'guide/dimensional_audit.csv'
 with csvp.open(newline='') as f:rd=csv.DictReader(f);fields=rd.fieldnames;rows=list(rd)
 for row in rows:
  key=row['feature']
  if key in ['R01 CAD curve-check radius','R02 CAD curve-check radius']:key='R03 CAD curve-check radius';row['feature']=key
  result=audit.get(key)
  if result is None and 'tangent' in key.lower():result=m['shoulder_tangent_height']
  if result is None:raise KeyError('Unmapped audit row '+key)
  row['actual_cad_mm']=f'{result:.6f}' if isinstance(result,(int,float)) else result
 with csvp.open('w',newline='') as f:wr=csv.DictWriter(f,fields);wr.writeheader();wr.writerows(rows)
 wall={'method':'Native B-rep solid/common-line chord measurements. Broad side, end and crown sampled away from ribs; five roof radial lines. Not a global thin-wall proof. Small ribs, leaf tips and recesses deliberately thinner than structural shells.',
       'roof_radial':radial,'side_right':m['panel_wall_right_sample'],'side_left':m['panel_wall_left_sample'],'end':m['end_wall_sample'],'deck':m['deck_thickness'],
       'end_sample_chord_mm':[[80,0,27],[86,0,27]],
       'sampled_shells_match_1p4mm':all(abs(r['wall_mm']-1.4)<1e-6 for r in radial) and all(abs(m[k]-1.4)<1e-6 for k in ['panel_wall_right_sample','panel_wall_left_sample','end_wall_sample']),
       'fine_detail_minima_mm':{'hat_rib_attached_flange_projection':.1,'leaf_lamella_nominal_step':val(d.UFrame,'SpringLeafThickness'),'cap_recess_back_wall':val(d.BodyDetails,'EndCapThickness')-val(d.BodyDetails,'CapRecessDepth'),'buffer_bolt_diameter':.36,'panel_fastener_diameter':m['fastener_diameter'],'panel_fastener_relief':m['fastener_head_relief'],'end_flange_thickness':val(d.BodyDetails,'EndChannelWall'),'end_crosschannel_edge':val(d.BodyDetails,'EndCrossWall')},
       'physical_fit_and_finish_tested':False,
       'leaf_section_scope':'Nominal leaf step is a driving control, not the full radial section. The independently measured0.31 mm section includes native overlap; see guide/r03/underframe_resin_changes.csv.'}
 # Chord geometry is useful for body throw/articulation, but lacks measured
 # wheel flange/rail section and the actual bought coupling head geometry.
 curves=[];a=m['wheelbase']/2;b=m['overall_length']/2
 for rad in [val(d.Fit,'MinimumRadius'),45000/76.2,55000/76.2]:
  rc=math.sqrt(rad*rad-a*a)
  curves.append({'track_centreline_radius_mm':rad,'axle_yaw_to_local_rail_tangent_degrees':math.degrees(math.asin(a/rad)),
   'body_centre_inward_throw_mm':rad-rc,'buffer_centre_end_outward_throw_mm':math.sqrt(rc*rc+b*b)-rad,
   'equal_wagon_articulation_estimate_degrees':math.degrees(math.atan(b/rc)),
   'available_each_way_drawbar_sweep_degrees':val(d.Fit,'CouplingSwing'),
   'articulation_estimate_inside_tested_sweep':math.degrees(math.atan(b/rc))<=val(d.Fit,'CouplingSwing')})
 curve={'method':'Planar circular-track chord construction with actual model wheelbase and buffer-face span. Rail Z=0; no cant, transition or reverse curve.',
  'wheelset_basis':{'tread_diameter_mm':m['wheel_tread_diameter'],'axle_length_mm':val(d.Fit,'AxleLength'),'back_to_back_assumption_mm':val(d.Fit,'BackToBack'),'wheel_width_assumption_mm':val(d.Fit,'WheelWidth'),'flange_depth_assumption_mm':val(d.Fit,'FlangeDepth')},
  'coupling_basis':'Native pivot/socket at model datums; equal adjacent wagons; articulation estimate uses buffer-face station as ideal joint. Actual coupling-head projection, clip and swing envelope are unmeasured, so this cannot establish coupled minimum radius.',
  'results':curves,'proven_minimum_model_radius_mm':None,'physical_running_tested':False,
  'limits':['Rigid two-axle model, no functional compensation.','CAD interference sweeps are separate in independent_native_final.json.','Wheel/rail contact, flange rubbing, buffer locking, coupling-head collision and reverse-curve behaviour require physical tests with selected hardware.']}
 report={'model_sha256':hashlib.sha256(p.read_bytes()).hexdigest(),'units':'mm; OO1:76.2; Z railhead','measurement_method':'Actual native solids, feature faces/axes and section chords. Reference-only datums explicitly labelled.','measurements_mm':m,'reference_layout_mm':layout,'audit_rows':len(rows)}
 (ROOT/'validation/dimensional_measurements.json').write_text(json.dumps(report,indent=2))
 (ROOT/'validation/wall_samples.json').write_text(json.dumps(wall,indent=2))
 (ROOT/'validation/curve_assessment.json').write_text(json.dumps(curve,indent=2))
 from collections import Counter
 surfaces={}
 for name in ['Panel_Right_B','Panel_Left_A','Fixed_Roof','End_A','Buffer_A_L','suspension_AL','chassis']:
  sh=shape(name);types=Counter(type(f.Surface).__name__ for f in sh.Faces)
  curved=[]
  for face in sh.Faces:
   sf=face.Surface
   if hasattr(sf,'Radius'):curved.append({'surface':type(sf).__name__,'radius_mm':float(sf.Radius)})
  surfaces[name]={'surface_types':dict(types),'analytic_radii':curved}
 evidence={'method':'Direct inspection of native B-rep surfaces and the solved master sketch; independent of shading and mesh subdivision.',
  'master_profile_fully_constrained':d.WagonEnvelopeSection.FullyConstrained,
  'master_curves':[{'type':type(g).__name__,'radius_mm':float(g.Radius) if hasattr(g,'Radius') else None} for g in d.WagonEnvelopeSection.Geometry],
  'components':surfaces,'feature_python_objects':[o.Name for o in d.Objects if 'FeaturePython' in o.TypeId],
  'reference_mesh_objects':[o.Name for o in d.Objects if o.TypeId.startswith('Mesh::')],
  'interpretation':'Straight side fields are analytic planes; reconstructed shoulders/roof and spring leaves include analytic cylinders, and domed buffer faces include spheres. The source STL is an aligned reference only. Curvature was rebuilt before controlled meshing.'}
 (ROOT/'validation/native_surface_evidence.json').write_text(json.dumps(evidence,indent=2))
 print(json.dumps({'dimensions':m,'wall_checks':wall['sampled_shells_match_1p4mm'],'audit_rows':len(rows),'curve':curves},indent=2))
 if not wall['sampled_shells_match_1p4mm']:raise RuntimeError('Structural wall sample differs from intended wall')
if __name__=='__main__':main()
