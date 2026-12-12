#!/usr/bin/env python3
"""Read the final native master and record bounded dimensional/wall evidence."""
import sys,json,math,hashlib
from pathlib import Path
sys.path.insert(0,'/usr/lib/freecad/lib')
import FreeCAD as A,Part
ROOT=Path(__file__).resolve().parents[1]
path=ROOT/'CAD/TTA_TT077A_R01.FCStd'
D=A.openDocument(str(path));D.recompute();P=D.Parameters
def num(alias):
 q=getattr(P,alias)
 return float(q.Value) if hasattr(q,'Value') else float(q)
checks=[]
def check(name,measured,target,tol,method):
 checks.append({'name':name,'measured_mm':measured,'target_mm':target,'tolerance_mm':tol,'method':method,'status':'PASS' if abs(measured-target)<=tol else 'FAIL'})
check('Over headstocks',D.Underframe.Shape.BoundBox.XLength,7900/76.2,0.001,'Actual native frame bounding box')
buffers=[o for o in D.Assembled.Group if o.Name.startswith('A_Buffer_')]
check('Over buffer faces',max(o.Shape.BoundBox.XMax for o in buffers)-min(o.Shape.BoundBox.XMin for o in buffers),9140/76.2,0.001,'Actual linked buffer extrema')
check('Wheelbase',abs(D.getObject('HW_Wheelset1').Shape.BoundBox.Center.x-D.getObject('HW_Wheelset_1').Shape.BoundBox.Center.x),5000/76.2,0.001,'Actual hardware reference axle-centre separation from symmetric mesh/CAD extents')
check('Barrel outside diameter',2*D.BarrelOuter.Radius.Value,2700/76.2,0.001,'Native cylindrical surface parameter; inferred prototype input')
check('Buffer centre height',D.getObject('A_Buffer_1_1').Placement.Base.z,1060/76.2,0.001,'Actual linked buffer datum above Z=0 rail datum')
check('Inferred frame outside width',D.Underframe.Shape.BoundBox.YLength,2440/76.2,0.001,'Native frame extrema; 2440 +/-50 prototype inferred')
wall={'barrel':[],'head':[]}
barrel=D.TankBarrel.Shape;head=D.TankEndCap.Shape
r=num('TankDiameter')/2;cl=num('TankCentreHeight');dep=num('HeadDepth')
for x in(-30,-10,20):
 for deg in(0,45,90,135,180,225,270,315):
  t=math.radians(deg);n=A.Vector(0,math.cos(t),math.sin(t));p=A.Vector(x,r*math.cos(t),cl+r*math.sin(t))
  line=Part.makeLine(p+n*0.2,p-n*2.2)
  inside=line.common(barrel)
  lengths=[e.Length for e in inside.Edges]
  wall['barrel'].append({'x':x,'angle_deg':deg,'material_segments_mm':lengths,'status':'PASS' if len(lengths)==1 and abs(lengths[0]-num('TankWall'))<0.002 else 'REVIEW'})
for deg in(0,15,30,45,60,75):
 t=math.radians(deg);p=A.Vector(dep*math.cos(t),0,cl+r*math.sin(t));n=A.Vector(math.cos(t)/dep,0,math.sin(t)/r);n.normalize()
 inside=Part.makeLine(p+n*0.2,p-n*3).common(head)
 wall['head'].append({'angle_deg':deg,'material_segments_mm':[e.Length for e in inside.Edges]})
head_values=[x for a in wall['head'] for x in a['material_segments_mm']]
wall['head_sampled_minimum_mm']=min(head_values) if head_values else None
wall['scope']='24 barrel radial sections away from apertures, six head normal rays. Not a global minimum-thickness proof; thin lip, ribs, ladders and local intersections are separate features.'
result={'native_sha256':hashlib.sha256(path.read_bytes()).hexdigest(),'dimensions':checks,'wall_samples':wall,'status':'PASS' if all(c['status']=='PASS' for c in checks) and all(c['status']=='PASS' for c in wall['barrel']) else 'FAIL','actual_maximum_mesh_to_cad_error':'NOT RUN','full_triangle_self_intersection':'NOT RUN','interactive_FreeCAD_OpenGL_inspection':'NOT RUN; off-screen context unavailable','physical_print_fit_and_running':'NOT RUN','PreForm_supports_cups_layer_preview':'NOT RUN; slicer unavailable'}
(ROOT/'evidence/dimensions_and_walls.json').write_text(json.dumps(result,indent=2))
print(json.dumps(result,indent=2))
