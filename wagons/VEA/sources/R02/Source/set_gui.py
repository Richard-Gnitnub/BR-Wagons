from pathlib import Path
import sys,os,json
sys.path.append('/usr/lib/freecad-python3/lib')
import FreeCAD as A,FreeCADGui as G
ROOT=Path(os.environ.get('VEA_OUTPUT',str(Path(__file__).resolve().parent.parent)))
G.showMainWindow()
d=A.openDocument(str(ROOT/'CAD/VEA_Vanwide_R02.FCStd'));d.recompute()
for o in d.Objects:
 try:o.Visibility=False
 except:pass
colours={'BodyShell':(.57,.65,.72),'Roof':(.38,.44,.50),'Underframe':(.22,.26,.29),'Hydraulic_Buffer':(.26,.29,.32),'RG_Suspension_RH':(.25,.29,.32),'RG_Suspension_LH':(.25,.29,.32),'RG_Air_Brake_Tray':(.22,.27,.30)}
def set_colour(view,colour):
 # FreeCAD 1.0 persists ShapeAppearance; its legacy ShapeColor accessor is
 # available but is absent from PropertiesList. Reassign the material list
 # after editing its value objects so the document records the change.
 if 'ShapeAppearance' in view.PropertiesList:
  materials=list(view.ShapeAppearance) or [A.Material()]
  for material in materials:material.DiffuseColor=tuple(colour)+(1.0,)
  view.ShapeAppearance=materials
 elif hasattr(view,'ShapeColor'):
  view.ShapeColor=colour
 else:
  raise RuntimeError('No supported shape colour property on '+view.Object.Name)
for n,c in colours.items():
 v=d.getObject(n).ViewObject
 set_colour(v,c)
 if 'LineColor' in v.PropertiesList:v.LineColor=(.12,.14,.16)
 if 'Deviation' in v.PropertiesList:v.Deviation=.01
 if 'AngularDeflection' in v.PropertiesList:v.AngularDeflection=2.0
 if 'DisplayMode' in v.PropertiesList:v.DisplayMode='Flat Lines'
for grp in [d.Assembled_View,d.Exploded_View]:
 for l in grp.Group:
  l.Visibility=True
  v=l.ViewObject
  if 'Deviation' in v.PropertiesList:v.Deviation=.01
  if 'AngularDeflection' in v.PropertiesList:v.AngularDeflection=2.0
for o in d.Bought_Wheelsets.Group:
 o.Visibility=True
 set_colour(o.ViewObject,(.12,.14,.16))
 if 'Deviation' in o.ViewObject.PropertiesList:o.ViewObject.Deviation=.01
 if 'AngularDeflection' in o.ViewObject.PropertiesList:o.ViewObject.AngularDeflection=2.0
for g in [d.Native_Construction,d.Physical_Components,d.Exploded_View]:g.Visibility=False
for g in [d.Assembled_View,d.Bought_Wheelsets]:g.Visibility=True
notes=d.getObject('Read_Me') or d.addObject('App::DocumentObjectGroup','Read_Me')
notes.Label='READ ME — verified scope and print limits'
for name,text in [('Prototype','BR VEA Vanwide, VE001B long-link air-braked condition, 1980s geometry study; unnumbered.'),('Scale','OO 1:76.2. Millimetres. X longitudinal, Y transverse, Z up; Z0 is rail top; origin mid-wheelbase.'),('Evidence','BR diagram VE001B issue 3 (Book 320 part 4, PDF page 52); John Dedman 230079 (1987); Steve Jones 230038 (1983); Hugh Llewelyn shared-body photographs; supplied TT mesh reference.'),('Editing','Use Parameters for supported thickness, fit, wheelbase and presentation edits. Prototype datums are not a promise of arbitrary variants; details retain fixed reference positions.'),('Printing','10 physical parts from 7 definitions. Print 4 Hydraulic_Buffer copies. Treat the complete detailed underframe as resin. Buy metal wheelsets, measured bearings and fine screw couplings. Form air hoses from 0.35 mm wire; use fine metal chain for loose door chains.'),('Qualification','Digital geometry and export checks are recorded separately from PreForm and physical trials, which have NOT RUN. Read the supplied PDF guide and JSON evidence.'),('Runtime','Built and checked with FreeCAD 1.0.0 / OCCT 7.8.1. Standard native features, no custom Python proxy dependency.')]:
 if name not in notes.PropertiesList:notes.addProperty('App::PropertyString',name,'Project')
 setattr(notes,name,text)
notes.Visibility=False
d.Label='VEA Vanwide R02 — OO finescale resin'
try:
 view=G.activeDocument().activeView();view.viewAxonometric();view.fitAll()
except Exception as e:pass
record={'method':'Offscreen FreeCAD GUI creates and persists View properties and arrangement visibility; no OpenGL visual inspection.','deviation_percent':.01,'angular_degrees':2,'source_colours':colours,'assembled_visible':d.Assembled_View.Visibility,'exploded_visible':d.Exploded_View.Visibility,'construction_visible':d.Native_Construction.Visibility,'actual_OpenGL_view_inspected':False}
d.recompute();d.saveAs(str(ROOT/'CAD/VEA_Vanwide_R02.FCStd'))
(ROOT/'evidence/gui_persistence.json').write_text(json.dumps(record,indent=2))
os._exit(0)
