from pathlib import Path
import sys, json, math, time, itertools, os, gc, faulthandler
sys.path.append('/usr/lib/freecad-python3/lib')
import FreeCAD as A,Part,Mesh
from FreeCAD import Vector as V
ROOT=Path(os.environ.get('VEA_OUTPUT',str(Path(__file__).resolve().parent.parent)))
FC=ROOT/'CAD/VEA_Vanwide_R02.FCStd'
faulthandler.enable()
d=A.openDocument(str(FC));d.recompute();p=d.Parameters
NAMES=[o.Name for o in d.Physical_Components.Group]
R={'tests':[],'dimensions':{},'components':{},'parameter_checks':[],'assembly_collisions':[], 'mesh_exports':[], 'limitations':['PreForm slicing, support, island and resin-profile checks NOT RUN.','Physical printing, post-curing, bearing fit and running tests NOT RUN.','Small detail positions remain tied to this prototype condition; broad variant changes need review.','Wall measurements are selected sections, not a certified global minimum.','Export deflection is a requested meshing target, not a measured error bound.']}
def add(name,status,method,evidence=None):
 R['tests'].append(dict(name=name,status=status,method=method,evidence=evidence));print(name,status,flush=True);checkpoint()
def checkpoint():
 (ROOT/'evidence/final_validation.json').write_text(json.dumps(R,indent=2))
def metrics(o):
 s=o.Shape;b=s.optimalBoundingBox()
 return dict(valid=s.isValid(),solids=len(s.Solids),volume_mm3=s.Volume,bbox_mm=[b.XLength,b.YLength,b.ZLength],bounds_mm=[b.XMin,b.YMin,b.ZMin,b.XMax,b.YMax,b.ZMax])
def healthy():
 errors=[(o.Name,o.getStatusString()) for o in d.Objects if 'Invalid' in o.State or 'Error' in o.State]
 assert not errors,errors
 for name in NAMES:
  o=d.getObject(name);assert not o.Shape.isNull() and o.Shape.isValid() and len(o.Shape.Solids)==1,name
 for group in [d.Assembled_View,d.Exploded_View]:
  for o in group.Group:
   assert o.LinkedObject.Name in NAMES
   assert abs(o.Shape.Volume-o.LinkedObject.Shape.Volume)<1e-5,(o.Name,'link volume')
 return True
healthy();baseline={n:metrics(d.getObject(n)) for n in NAMES};R['components']=baseline
add('Native component solids','PASS','Open saved FCStd, ordinary recompute, Shape.isValid(), one positive-volume solid per definition.',baseline)
sk=[o for o in d.Objects if o.TypeId=='Sketcher::SketchObject'];assert all(o.FullyConstrained for o in sk)
add('Native sketches','PASS','All saved sketches report FullyConstrained.',{'count':len(sk)})
custom=[(o.Name,o.TypeId) for o in d.Objects if o.TypeId.endswith('Python')]
assert not custom
add('Self-contained native construction','PASS','No custom Python proxy feature types; all final sources derive from native document features.',{'custom_proxy_types':custom,'component_definitions':len(NAMES),'assembled_instances':len(d.Assembled_View.Group)})
# Physical datum dimensions use actual native geometry or its linked placements.
print('MEASURE_BOUNDS',flush=True)
b=A.BoundBox()
for obj in d.Assembled_View.Group:
 b.add(obj.Shape.optimalBoundingBox())
 print('BOUND',obj.Name,flush=True)
gc.collect()
measures={'Length_over_buffers':(6574/76.2,b.XLength),'Width_over_fittings':(2590/76.2,b.YLength),'Roof_crown_above_rail':(3603/76.2,d.Roof.Shape.BoundBox.ZMax)}
# Negative number object names are normalised by FreeCAD; derive headstocks by labels/name prefix.
print('MEASURE_HEADS',flush=True)
heads=[o for o in d.Objects if o.Name.startswith('Headstock_') and o.TypeId=='Part::Box']
measures['Headstock_face_length']=(70,max(o.Shape.BoundBox.XMax for o in heads)-min(o.Shape.BoundBox.XMin for o in heads))
axles=[o for o in d.Bought_Wheelsets.Group if o.Name.startswith('Reference_Axle')]
measures['Wheelbase']=(40,max(o.Placement.Base.x for o in axles)-min(o.Placement.Base.x for o in axles))
print('MEASURES',measures,flush=True)
for k,(expected,observed) in measures.items():
 R['dimensions'][k]={'expected_mm':expected,'observed_mm':observed,'difference_mm':observed-expected};assert abs(observed-expected)<0.001,(k,expected,observed)
add('Principal dimensions','PASS','Measure actual assembled links and source headstock/axle/crown geometry; threshold 0.001 mm.',R['dimensions'])
# Complete pairwise check of ten physical assembled components, excluding bought reference wheels.
for a,b in itertools.combinations(d.Assembled_View.Group,2):
 ba,bb=a.Shape.BoundBox,b.Shape.BoundBox
 if ba.intersect(bb):v=a.Shape.common(b.Shape).Volume
 else:v=0.0
 status='PASS' if v<0.001 else 'FAIL'
 R['assembly_collisions'].append({'a':a.Name,'b':b.Name,'volume_mm3':v,'status':status})
add('Assembly interference','PASS' if all(x['status']=='PASS' for x in R['assembly_collisions']) else 'FAIL','45 pairwise common-volume checks; 0.001 mm³ threshold excludes numerical face-contact residue.',{'maximum_mm3':max(x['volume_mm3'] for x in R['assembly_collisions'])})
# Direct section length through selected walls.
def section_length(obj,a,b):
 q=obj.Shape.common(Part.makeLine(V(*a),V(*b)))
 return sum(e.Length for e in q.Edges)
wall0=section_length(d.BodyShell,(27,0,25),(27,25,25));roof0=section_length(d.Roof,(0,0,40),(0,0,50))
assert abs(wall0-.9)<1e-6,(wall0,'side wall');assert abs(roof0-.8)<1e-6,(roof0,'crown wall')
add('Selected skin sections','PASS','Native line/solid intersections at side x27,z25 and roof crown x0,y0.',{'side_wall_mm':wall0,'roof_crown_mm':roof0,'coverage':'Two representative clear regions; not global minimum'})
# Plain roof surface is analytical rather than converted mesh polygons.
surface_types=sorted(set(type(f.Surface).__name__ for f in d.Roof_Thin_Curved_Skin.Shape.Faces))
assert 'Cylinder' in surface_types
add('Analytical roof','PASS','Inspect native curved roof surface classes.',{'surface_types':surface_types})
# Native feature measurements against the R02 photographic/diagram study.
def exact_bounds(o): return o.Shape.optimalBoundingBox()
fidelity={
 'door_pocket_mouth_mm':[exact_bounds(d.getObject('Door_Pocket_Profile_1_1_1_1')).XLength,exact_bounds(d.getObject('Door_Pocket_Profile_1_1_1_1')).ZLength],
 'pocket_back_skin_mm':section_length(d.BodyShell,(15.5,0,30.25),(15.5,25,30.25)),
 'upper_grab_wire_height_mm':exact_bounds(d.getObject('Door_Bent_Grab_1_1_1')).ZLength,
 'lower_grab_wire_height_mm':exact_bounds(d.getObject('Door_Bent_Grab_1_1_0')).ZLength,
 'pressed_rib_relief_mm':exact_bounds(d.getObject('End_Pressed_Rib_1_00')).XMax-35,
 'pressed_rib_span_mm':exact_bounds(d.getObject('End_Pressed_Rib_1_00')).YLength,
 'pressed_rib_footprint_height_mm':exact_bounds(d.getObject('End_Pressed_Rib_1_00_Section_0')).ZLength,
 'bonnet_width_mm':exact_bounds(d.getObject('Vent_Open_Bonnet_1')).YLength,
 'bonnet_projection_mm':exact_bounds(d.getObject('Vent_Open_Bonnet_1')).XMax-35,
 'end_lap_centre_z_mm':d.getObject('End_Mid_Lap_1').Placement.Base.z+d.getObject('End_Mid_Lap_1').Height.Value/2,
 'diagonal_strap_width_mm':min(e.Length for e in d.getObject('Diagonal_Strap_Profile_1_1').Shape.Edges),
 'upper_meeting_plate_height_mm':exact_bounds(d.getObject('Centre_Top_Plate_1_1')).ZLength,
 'body_source_width_outside_BR_envelope_mm3':d.BodyShell.Shape.common(Part.makeBox(100,5,60,V(-50,p.OverallWidth.Value/2,0))).Volume}
for key,val in [('pocket_back_skin_mm',.62),('upper_grab_wire_height_mm',4.2),('lower_grab_wire_height_mm',4.05),('pressed_rib_relief_mm',.29),('pressed_rib_span_mm',28.8),('pressed_rib_footprint_height_mm',.94),('bonnet_width_mm',10.5),('bonnet_projection_mm',2.8),('end_lap_centre_z_mm',29.75),('diagonal_strap_width_mm',1.0),('upper_meeting_plate_height_mm',2.4)]:
 assert abs(fidelity[key]-val)<.001,(key,fidelity[key],val)
assert max(abs(v-t) for v,t in zip(fidelity['door_pocket_mouth_mm'],[4.4,2.35]))<.001
assert fidelity['body_source_width_outside_BR_envelope_mm3']<1e-7
add('R02 reference-detail geometry','PASS','Measure actual native features against documented trace-informed targets. Targets carry photographic uncertainty; these are CAD conformity checks, not prototype survey accuracy.',fidelity)
wheelchecks=[]
for part in [d.RG_Suspension_RH,d.RG_Suspension_LH,d.Underframe,d.RG_Air_Brake_Tray]:
 for wheel in d.Bought_Wheelsets.Group:
  v=part.Shape.common(wheel.Shape).Volume
  assert v<.001,(part.Name,wheel.Name,v)
  wheelchecks.append({'part':part.Name,'reference':wheel.Name,'common_mm3':v})
shoe=d.getObject('RG_RH_B_Brake_Block_R');tread=d.getObject('Reference_Wheel_1_1')
clearance=shoe.Shape.distToShape(tread.Shape)[0];assert abs(clearance-.35)<1e-6
add('R02 bought-wheel and brake clearance','PASS','Direct common volumes against each native reference wheel, flange and axle. Representative brake block-to-tread minimum distance; bought-part geometry remains provisional.',{'block_tread_distance_mm':clearance,'pairwise':wheelchecks})

for alias,new,old in [('WallThickness','1.0 mm','0.9 mm'),('RoofThickness','0.9 mm','0.8 mm'),('Wheelbase','42 mm','40 mm'),('BearingBore','2.2 mm','2 mm'),('JointClearance','0.20 mm','0.15 mm'),('ExplodeGap','20 mm','16 mm'),('PocketDepth','0.32 mm','0.28 mm'),('BonnetWidth','11 mm','10.5 mm'),('BonnetProjection','3 mm','2.8 mm'),('CorrugationRelief','0.32 mm','0.29 mm'),('HandleDiameter','0.36 mm','0.32 mm'),('BrakeShoeClearance','0.50 mm','0.35 mm')]:
 print('EDIT',alias,new,flush=True);p.set(alias,new);d.recompute();healthy();obs={}
 if alias=='WallThickness':
  val=section_length(d.BodyShell,(27,0,25),(27,25,25));assert abs(val-1)<1e-6;assert d.BodyShell.Shape.Volume>baseline['BodyShell']['volume_mm3'];obs={'wall_section_mm':val,'body_volume_mm3':d.BodyShell.Shape.Volume}
 elif alias=='RoofThickness':
  val=section_length(d.Roof,(0,0,40),(0,0,50));assert abs(val-.9)<1e-6;assert d.Roof.Shape.Volume>baseline['Roof']['volume_mm3'];obs={'roof_section_mm':val,'roof_volume_mm3':d.Roof.Shape.Volume,'body_roof_common_mm3':d.Roof.Shape.common(d.BodyShell.Shape).Volume};assert obs['body_roof_common_mm3']<.001
 elif alias=='Wheelbase':
  seats=[o for o in d.Objects if 'Bearing_Seat_Tool' in o.Name];xs=sorted(set(round(o.Placement.Base.x,6) for o in seats));assert xs==[-21.0,21.0];assert sorted(round(o.Placement.Base.x,6) for o in axles)==[-21.0,21.0];obs={'bearing_seat_x_mm':xs,'reference_axles_follow':True}
 elif alias=='BearingBore':
  expected=2*math.pi*(1.1**2-1**2)*1.5
  for n in ['RG_Suspension_RH','RG_Suspension_LH']:
   loss=baseline[n]['volume_mm3']-d.getObject(n).Shape.Volume;assert abs(loss-expected)<1e-5,(loss,expected);obs[n]={'removed_mm3':loss,'expected_mm3':expected}
 elif alias=='JointClearance':
  floorL=d.Floor_Plate.Shape.BoundBox.XLength;expect=70-2*.9-2*.2;assert abs(floorL-expect)<1e-6;obs={'floor_length_mm':floorL,'per_side_clearance_mm':.2}
 elif alias=='ExplodeGap':
  assert abs(d.Exploded_Roof.Placement.Base.z-40)<1e-6;obs={'exploded_roof_offset_z_mm':d.Exploded_Roof.Placement.Base.z,'body_offset_z_mm':d.Exploded_BodyShell.Placement.Base.z}

 elif alias=='PocketDepth':
  val=section_length(d.BodyShell,(15.5,0,30.25),(15.5,25,30.25));assert abs(val-.58)<1e-6;obs={'pocket_back_skin_mm':val}
 elif alias=='BonnetWidth':
  val=exact_bounds(d.getObject('Vent_Open_Bonnet_1')).YLength;assert abs(val-11)<1e-6;obs={'bonnet_width_mm':val}
 elif alias=='BonnetProjection':
  val=exact_bounds(d.getObject('Vent_Open_Bonnet_1')).XMax-35;assert abs(val-3)<1e-6;obs={'bonnet_projection_mm':val}
 elif alias=='CorrugationRelief':
  val=exact_bounds(d.getObject('End_Pressed_Rib_1_00')).XMax-35;assert abs(val-.32)<1e-6;obs={'pressed_rib_relief_mm':val}
 elif alias=='HandleDiameter':
  val=d.getObject('Door_Bent_Grab_1_1_1_Section').Geometry[0].Radius*2;assert abs(val-.36)<1e-6;obs={'grab_section_diameter_mm':val,'overall_body_width_mm':exact_bounds(d.BodyShell).YLength};assert abs(obs['overall_body_width_mm']-p.OverallWidth.Value)<.001
 elif alias=='BrakeShoeClearance':
  val=shoe.Shape.distToShape(tread.Shape)[0];assert abs(val-.5)<1e-6;obs={'block_tread_distance_mm':val}
 p.set(alias,old);d.recompute();healthy()
 delta=max(abs(d.getObject(n).Shape.Volume-baseline[n]['volume_mm3']) for n in NAMES);assert delta<1e-5,(alias,delta)
 R['parameter_checks'].append({'parameter':alias,'baseline':old,'changed':new,'observed':obs,'restored':True,'maximum_restored_volume_difference_mm3':delta,'status':'PASS'});checkpoint();print('EDIT_PASS',alias,flush=True)
add('Representative edits and links','PASS','Twelve independent spreadsheet edits, ordinary recompute, expected measured geometry, link-source volume equality in both arrangements, exact baseline restoration.',R['parameter_checks'])
# Reopen a saved restored copy in a fresh document, with no builder/proxy dependency.
tmp=ROOT/'evidence'/'_reopen_check.FCStd';d.saveAs(str(tmp));A.closeDocument(d.Name);d=A.openDocument(str(tmp));d.recompute();p=d.Parameters;healthy();tmp.unlink()
for n in NAMES:assert abs(d.getObject(n).Shape.Volume-baseline[n]['volume_mm3'])<1e-5
add('Save close reopen recompute','PASS','Restored native document saved, closed, reopened and recomputed; all components and links remain valid.')
# Reimport the delivered actual meshes, not in-memory generation targets.
for n in NAMES:
 f=ROOT/'STL'/(n+'.stl');m=Mesh.Mesh(str(f));assert m.isSolid(),n
 mb=m.BoundBox;cb=d.getObject(n).Shape.optimalBoundingBox()
 err=max(abs(getattr(mb,k)-getattr(cb,k)) for k in ['XMin','YMin','ZMin','XMax','YMax','ZMax']);assert err<.001,(n,err)
 R['mesh_exports'].append({'name':n,'file':f.name,'triangles':m.CountFacets,'watertight_FreeCAD_isSolid':bool(m.isSolid()),'maximum_bbox_difference_mm':err})
add('Actual STL reimport','PASS','Read each delivered STL; FreeCAD Mesh.isSolid and native/mesh bounds agreement within 0.001 mm using optimal native bounds (swept-torus bounding boxes otherwise overestimate).',R['mesh_exports'])
# Geometry-only STEP with native surface p-curves retained; no healing.
from export_step import export_and_verify_steps
step_results=export_and_verify_steps(d,ROOT)
add('Actual STEP reimport','PASS','Export with retained surface p-curves and boundary-equivalent reservoir-sphere parameterisation in the tray exchange copy; reimport without healing; valid seven/ten solids, per-solid native bounds/volume comparison and zero tray boolean differences.',step_results)
add('PreForm slicing','NOT RUN','PreForm and a verified resin/profile combination are unavailable in this environment.')
add('Physical manufacture and running','NOT RUN','No resin print, post-cure, bearing coupon or track-running trial has been performed.')
add('FreeCAD OpenGL visual inspection','NOT RUN','Hosted OpenGL context unavailable. Actual geometry inspected in independent CPU renders; GUI-property persistence checked separately.')
R['summary']='Digital CAD and export verification complete; slicing, physical fit and running qualification remain outstanding.'
R['complete']=True;checkpoint();print('VALIDATION_COMPLETE',flush=True)
