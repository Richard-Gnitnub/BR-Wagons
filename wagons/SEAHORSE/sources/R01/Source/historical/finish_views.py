"""Save native FreeCAD presentation. Does not alter the component geometry.
Run with QT_QPA_PLATFORM=offscreen /usr/bin/python3 finish_views.py here, or
run the file in an ordinary FreeCAD GUI Python console on another machine.
"""
import os,sys,json
from pathlib import Path
for p in ['/usr/lib/freecad/lib','/usr/lib/freecad/Mod','/usr/lib/freecad/Mod/Part','/usr/lib/freecad-python3/lib']:
    if os.path.isdir(p) and p not in sys.path:sys.path.append(p)
import FreeCAD as A,FreeCADGui as G
ROOT=Path(__file__).resolve().parent
NAME='Seahorse_DC112040_R01'
mf=json.loads((ROOT/'build_manifest.json').read_text())
scene=json.loads((ROOT/'render_scene.json').read_text())
colours={x['name']:tuple(x['color']) for x in scene}
G.showMainWindow()
d=A.openDocument(str(ROOT/(NAME+'.FCStd')))
for o in d.Objects:
    if o.ViewObject:
        try:o.ViewObject.Visibility=False
        except Exception:pass
        try:o.ViewObject.Deviation=0.01;o.ViewObject.AngularDeflection=2.0
        except Exception:pass
for n in mf['printed_parts']+mf['reference_parts']:
    o=d.getObject(n)
    try:
        o.ViewObject.ShapeColor=colours[n];o.ViewObject.LineColor=(0.12,0.14,0.15)
        o.ViewObject.DisplayMode='Flat Lines';o.ViewObject.LineWidth=0.75
    except Exception:pass
    for prefix in ['Assembled_','Exploded_']:
        link=d.getObject(prefix+n)
        try:link.ViewObject.Visibility=prefix=='Assembled_'
        except Exception:pass
d.AssembledView.ViewObject.Visibility=True
d.ExplodedView.ViewObject.Visibility=False
d.ComponentDefinitions.ViewObject.Visibility=False;d.BoughtPartDefinitions.ViewObject.Visibility=False
d.TrialCoupons.ViewObject.Visibility=False
def camera(direction):
    z=A.Vector(*direction);z.normalize();x=A.Vector(0,0,1).cross(z);x.normalize();y=z.cross(x)
    v=G.activeDocument().activeView();v.setAnimationEnabled(False);v.setCameraOrientation(A.Rotation(x,y,z,'ZXY').Q);v.fitAll()
camera((105,-230,145));d.recompute();d.save()
for n in mf['printed_parts']+mf['reference_parts']:
    d.getObject('Assembled_'+n).ViewObject.Visibility=False
    d.getObject('Exploded_'+n).ViewObject.Visibility=True
d.AssembledView.ViewObject.Visibility=False;d.ExplodedView.ViewObject.Visibility=True
camera((110,-235,180));d.recompute();d.saveCopy(str(ROOT/(NAME+'_Exploded.FCStd')))
G.getMainWindow().hide();A.closeDocument(d.Name)
print('NATIVE_VIEWS_SAVED')
