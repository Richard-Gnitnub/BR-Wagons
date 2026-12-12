"""BR HAA R01 resin joint/detail coupon. Native FreeCAD, no custom proxies.
Run: /usr/bin/python3 build_resin_coupon.py (Debian FreeCAD library available).
Opening and editing the saved FCStd needs only standard FreeCAD.
"""
from pathlib import Path
import json, math, platform, sys
sys.path.append('/usr/lib/freecad-python3/lib')
import FreeCAD as App
import Part, Mesh, MeshPart

OUT=Path(__file__).resolve().parent
NAME='HAA_Resin_Coupon_R01'
if NAME in App.listDocuments(): App.closeDocument(NAME)
doc=App.newDocument(NAME)
params=doc.addObject('Spreadsheet::Sheet','Parameters')
rows=[
 ('BaseThickness','1.8 mm','Receiver plate; 1.5 to 2.2 mm'),
 ('TabLength','3 mm','Male rectangular length; 2.8 to 3.2 mm'),
 ('TabWidth','2 mm','Male rectangular width; 1.8 to 2.2 mm'),
 ('TabDepth','3 mm','Depth from underside of gauge handle'),
 ('ClearanceA','0.10 mm','Socket A per side, not diametral'),
 ('ClearanceB','0.15 mm','Socket B per side'),
 ('ClearanceC','0.20 mm','Socket C per side'),
 ('WireA','0.25 mm','First U-grab diameter, left to right'),
 ('WireB','0.30 mm','Second U-grab diameter'),
 ('WireC','0.35 mm','Third U-grab diameter'),
 ('WireD','0.40 mm','Fourth U-grab diameter'),
 ('GrabSpan','3 mm','Centre-to-centre unsupported span'),
 ('GrabHeight','3 mm','Crossbar centre above plate'),
 ('RivetA','0.20 mm','First rivet diameter, low Y'),
 ('RivetB','0.25 mm','Second rivet diameter'),
 ('RivetC','0.30 mm','Third rivet diameter, high Y'),
 ('RivetHeight','0.12 mm','Relief above plate'),
 ('WallA','0.6 mm','First wall thickness, low X'),
 ('WallB','0.8 mm','Second wall thickness'),
 ('WallC','1.0 mm','Third wall thickness'),
 ('WallHeight','4 mm','Wall height above plate'),
 ('ExplodeGap','10 mm','Display separation only')]
for i,(alias,value,note) in enumerate(rows,1):
 params.set('A'+str(i),alias); params.set('B'+str(i),value)
 params.setAlias('B'+str(i),alias); params.set('C'+str(i),note)
params.setColumnWidth('A',150);params.setColumnWidth('B',100);params.setColumnWidth('C',340)
doc.recompute()
native=[]
def expr(o,path,value):
 if isinstance(value,str): o.setExpression(path,value)
 else:
  if path.startswith('Placement.Base.'):
   setattr(o.Placement.Base,path.rsplit('.',1)[1],value)
  else: setattr(o,path,value)
def position(o,x,y,z):
 for a,v in zip('xyz',(x,y,z)): expr(o,'Placement.Base.'+a,v)
def box(name,l,w,h,x,y,z):
 o=doc.addObject('Part::Box',name);native.append(o)
 for k,v in [('Length',l),('Width',w),('Height',h)]:expr(o,k,v)
 position(o,x,y,z);return o
def cylinder(name,r,h,x,y,z,axis='Z'):
 o=doc.addObject('Part::Cylinder',name);native.append(o)
 expr(o,'Radius',r);expr(o,'Height',h)
 if axis=='X':o.Placement.Rotation=App.Rotation(App.Vector(0,1,0),90)
 position(o,x,y,z);return o
def sphere(name,r,x,y,z):
 o=doc.addObject('Part::Sphere',name);native.append(o);expr(o,'Radius',r)
 position(o,x,y,z);return o
def fusion(name,things):
 o=doc.addObject('Part::MultiFuse',name);o.Shapes=things;o.Refine=True;native.append(o);return o
def cut(name,base,tool):
 o=doc.addObject('Part::Cut',name);o.Base=base;o.Tool=tool;o.Refine=True;native.append(o);return o

base=box('Receiver_Plate',36,20,'Parameters.BaseThickness',0,0,0)
slots=[]
for letter,x in zip('ABC',(6,16,26)):
 c='Parameters.Clearance'+letter
 s=box('Socket_'+letter,'Parameters.TabLength + 2*'+c,
       'Parameters.TabWidth + 2*'+c,'Parameters.BaseThickness + 2 mm',
       str(x)+' mm - Parameters.TabLength/2 - '+c,
       '5 mm - Parameters.TabWidth/2 - '+c,-1)
 slots.append(s)
holes=doc.addObject('Part::Compound','Socket_Tools');holes.Links=slots;native.append(holes)
perforated=cut('Perforated_Receiver',base,holes)
detail=[]
# One/two/three dots identify sockets without depending on installed fonts.
for n,x in enumerate((6,16,26),1):
 for j in range(n):
  detail.append(cylinder('SocketMarker_%d_%d'%(n,j),0.35,0.2,x+(j-(n-1)/2)*1.2,1.2,'Parameters.BaseThickness - 0.05 mm'))
for letter,x in zip('ABCD',(3,10,17,24)):
 r='Parameters.Wire'+letter+'/2'
 for end in (0,1):
  ex=str(x)+' mm'+(' + Parameters.GrabSpan' if end else '')
  detail.append(cylinder('Grab_'+letter+'_Leg'+str(end+1),r,
   'Parameters.GrabHeight + 0.1 mm',ex,11,'Parameters.BaseThickness - 0.1 mm'))
  detail.append(sphere('Grab_'+letter+'_Bend'+str(end+1),r,ex,11,
   'Parameters.BaseThickness + Parameters.GrabHeight'))
 detail.append(cylinder('Grab_'+letter+'_Crossbar',r,'Parameters.GrabSpan',x,11,
  'Parameters.BaseThickness + Parameters.GrabHeight',axis='X'))
for letter,y in zip('ABC',(4,8,12)):
 detail.append(cylinder('Rivet_'+letter,'Parameters.Rivet'+letter+'/2',
  'Parameters.RivetHeight + 0.05 mm',33,y,'Parameters.BaseThickness - 0.05 mm'))
for letter,x in zip('ABC',(2,12,22)):
 detail.append(box('Wall_'+letter,8,'Parameters.Wall'+letter,
  'Parameters.WallHeight + 0.1 mm',x,16,'Parameters.BaseThickness - 0.1 mm'))
receiver=fusion('Receiver',[perforated]+detail)
receiver.Label='01 Receiver: sockets, U-grabs, rivets and walls'
handle=box('Gauge_Handle',8,6,1.5,2,2,'Parameters.BaseThickness')
tab=box('Male_Tab','Parameters.TabLength','Parameters.TabWidth','Parameters.TabDepth + 0.1 mm',
 '6 mm - Parameters.TabLength/2','5 mm - Parameters.TabWidth/2',
 'Parameters.BaseThickness - Parameters.TabDepth')
male=fusion('Male_Gauge',[handle,tab]);male.Label='02 Male gauge: 3 x 2 mm tab'
sources=doc.addObject('App::DocumentObjectGroup','Native_Definitions')
for o in native:sources.addObject(o)
assembly=doc.addObject('App::Part','Assembled_View')
exploded=doc.addObject('App::Part','Exploded_View');exploded.Placement.Base.x=45
links=[]
for group,prefix in [(assembly,'Assembled'),(exploded,'Exploded')]:
 for original in (receiver,male):
  link=doc.addObject('App::Link',prefix+'_'+original.Name);link.setLink(original);group.addObject(link)
  if group==exploded and original==male:link.setExpression('Placement.Base.z','Parameters.ExplodeGap')
  links.append(link)
doc.recompute()

def metrics(o):
 s=o.Shape;b=s.BoundBox
 return {'valid':s.isValid(),'solids':len(s.Solids),'volume_mm3':s.Volume,
 'bbox_mm':[b.XLength,b.YLength,b.ZLength],
 'bounds_mm':[b.XMin,b.YMin,b.ZMin,b.XMax,b.YMax,b.ZMax]}
def check():
 for o in (receiver,male):
  assert o.Shape.isValid() and len(o.Shape.Solids)==1 and o.Shape.Volume>0,(o.Name,metrics(o))
 for l in links:
  assert abs(l.Shape.Volume-l.LinkedObject.Shape.Volume)<1e-5,l.Name
 for o in doc.Objects:
  assert 'Invalid' not in o.State and 'Error' not in o.State,(o.Name,o.State)
check()
baseline={o.Name:metrics(o) for o in (receiver,male)}
edits=[]
for alias,changed,restore,obj_name,dimension,expected in [
 ('ClearanceB','0.18 mm','0.15 mm','Socket_B','Length',3.36),
 ('WireC','0.38 mm','0.35 mm','Grab_C_Crossbar','Radius',0.19),
 ('WallB','0.9 mm','0.8 mm','Wall_B','Width',0.9),
 ('TabLength','3.2 mm','3 mm','Male_Tab','Length',3.2)]:
 params.set(alias,changed);doc.recompute();check()
 actual=getattr(doc.getObject(obj_name),dimension).Value
 assert abs(actual-expected)<1e-6
 after={o.Name:metrics(o) for o in (receiver,male)}
 assert abs(after['Receiver']['volume_mm3']-baseline['Receiver']['volume_mm3'])>1e-6
 edits.append({'parameter':alias,'changed_to':changed,'measured_feature':obj_name+'.'+dimension,
 'observed_mm':actual,'result':'PASS','receiver_volume_changed_mm3':after['Receiver']['volume_mm3']-baseline['Receiver']['volume_mm3'],
 'male_volume_changed_mm3':after['Male_Gauge']['volume_mm3']-baseline['Male_Gauge']['volume_mm3'],
 'all_four_links_followed':True})
 params.set(alias,restore);doc.recompute();check()
 for o in (receiver,male):assert abs(o.Shape.Volume-baseline[o.Name]['volume_mm3'])<1e-5
overlap=receiver.Shape.common(male.Shape).Volume
assert overlap<1e-7,overlap
if App.GuiUp:
 import FreeCADGui as Gui
 for o in native:o.Visibility=False
 sources.Visibility=False
 for o in (receiver,male)+tuple(links):
  v=o.ViewObject
  if 'Deviation' in v.PropertiesList:v.Deviation=0.01
  if 'AngularDeflection' in v.PropertiesList:v.AngularDeflection=5
 for l in links:l.Visibility=True
 assembly.Visibility=False;exploded.Visibility=True
 Gui.activeDocument().activeView().viewAxonometric();Gui.activeDocument().activeView().fitAll()
else:
 for o in native:o.Visibility=False
 sources.Visibility=False
 for l in links:l.Visibility=True
 assembly.Visibility=False;exploded.Visibility=True
doc.recompute()
fcstd=OUT/(NAME+'.FCStd');doc.saveAs(str(fcstd));App.closeDocument(doc.Name)
doc=App.openDocument(str(fcstd));doc.recompute()
receiver=doc.getObject('Receiver');male=doc.getObject('Male_Gauge')
links=[doc.getObject(n) for n in ['Assembled_Receiver','Assembled_Male_Gauge','Exploded_Receiver','Exploded_Male_Gauge']]
check()
for o in (receiver,male):assert abs(o.Shape.Volume-baseline[o.Name]['volume_mm3'])<1e-5
exports=[]
for o in (receiver,male):
 mesh=MeshPart.meshFromShape(Shape=o.Shape,LinearDeflection=0.005,AngularDeflection=math.radians(2),Relative=False)
 file=OUT/('Coupon_'+o.Name+'.stl');mesh.write(str(file));readback=Mesh.Mesh(str(file))
 assert readback.isSolid(),o.Name+' mesh not solid'
 exports.append({'file':file.name,'triangles':readback.CountFacets,'mesh_isSolid':readback.isSolid(),
 'bounds_mm':[readback.BoundBox.XMin,readback.BoundBox.YMin,readback.BoundBox.ZMin,readback.BoundBox.XMax,readback.BoundBox.YMax,readback.BoundBox.ZMax]})
report={'subject':'HAA R01 supplementary resin joint and detail coupon','units':'mm',
 'FreeCAD_version':App.Version(),'Python_version':platform.python_version(),'OCC_version':Part.OCC_VERSION,
 'native_editing':'Native Part primitives, Boolean features, spreadsheet expressions; no custom proxies.',
 'parameters':rows,'baseline':baseline,'parameter_edits':edits,'restoration':'PASS','reopen_recompute':'PASS',
 'assembled_interference_mm3':overlap,'interference':'PASS','link_checks':'PASS',
 'mesh_settings':{'linear_deflection_mm':0.005,'angular_deflection_degrees':2,'relative':False},
 'exports':exports,'CAD_and_STL':'PASS','slicing':'NOT RUN','physical_fit_and_strength':'NOT RUN',
 'GUI_visual_inspection':'NOT RUN','limitations':[
 'No supported PreForm job or printed trial was produced.',
 'Fine details deliberately explore potentially fragile sizes; survival is a test outcome, not a promise.',
 'STL coordinates preserve assembly datums; male tab extends below Z=0 and should be placed/tilted in PreForm.',
 'Straight U-grab stems meet a rounded crossbar; coupon is a material/detail test, not a prototype part.',
 'Representative one-at-a-time edits only; arbitrary parameter combinations are not qualified.']}
(OUT/'coupon_validation.json').write_text(json.dumps(report,indent=2)+'\n')
print('COUPON_PASS',str(fcstd),json.dumps(exports),flush=True)
