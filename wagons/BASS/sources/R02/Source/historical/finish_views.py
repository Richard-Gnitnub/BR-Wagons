"""Save native FreeCAD presentation. Does not alter the component geometry.
Run with QT_QPA_PLATFORM=offscreen /usr/bin/python3 finish_views.py here, or
run the file in an ordinary FreeCAD GUI Python console on another machine.
"""
import os,sys,json
from pathlib import Path
for p in ['/usr/lib/freecad/lib','/usr/lib/freecad/Mod','/usr/lib/freecad/Mod/Part','/usr/lib/freecad-python3/lib']:
    if os.path.isdir(p) and p not in sys.path:sys.path.append(p)
import FreeCAD as App,FreeCADGui as Gui
# FreeCAD's embedded startup commands use these canonical console aliases.
A=App;G=Gui
ROOT=Path(__file__).resolve().parent
NAME='Bass_ZDA_R02'
mf=json.loads((ROOT/'build_manifest.json').read_text())
raw=json.loads((ROOT/'render_scene.json').read_text());scene=raw['objects'] if isinstance(raw,dict) else raw
colours={x['name']:tuple(x['color']) for x in scene}
rules={x['name']:x.get('face_color_rules',[]) for x in scene}
height_rules={x['name']:x.get('height_color_rule') for x in scene}
def inside(value,pair):return (pair[0] is None or value>=pair[0]) and (pair[1] is None or value<=pair[1])
def matched(c,r):
    for key,absolute in [('centroid_bounds_mm',False),('centroid_abs_bounds_mm',True)]:
        for axis,pair in r.get(key,{}).items():
            value=getattr(c,axis);value=abs(value) if absolute else value
            if not inside(value,pair):return False
    radial=r.get('radial_mm')
    if radial:
        distance=sum((getattr(c,a)-v)**2 for a,v in zip(radial['axes'],radial['centre']))**0.5
        if not inside(distance,radial['radius']):return False
    return True
# Use a clean argument list for embedded GUI startup.
sys.argv=['FreeCAD']
if not A.GuiUp:G.showMainWindow()
G.getMainWindow().hide()
print('OPENING_NATIVE',flush=True)
d=A.openDocument(str(ROOT/(NAME+'.FCStd')))
print('NATIVE_OPENED',flush=True)
for o in d.Objects:
    if o.ViewObject:
        try:o.ViewObject.Visibility=False
        except Exception:pass
        try:o.ViewObject.Deviation=0.01;o.ViewObject.AngularDeflection=2.0
        except Exception:pass
for n in mf['printed_parts']+mf['reference_parts']:
    print('PAINT',n,flush=True)
    o=d.getObject(n)
    try:
        o.ViewObject.ShapeColor=colours[n];o.ViewObject.LineColor=(0.12,0.14,0.15)
        o.ViewObject.DisplayMode='Flat Lines';o.ViewObject.LineWidth=0.75
        face_colours=[]
        for f in o.Shape.Faces:
            colour=colours[n]
            for rule in rules[n]:
                if matched(f.CenterOfMass,rule):colour=tuple(rule['color'])
            # Native face colours cannot split a face at the paint line.
            # Tint only faces wholly below it; never colour tall corner faces dark.
            hr=height_rules[n]
            if hr and f.BoundBox.ZMax<=hr['below_z_mm']+1e-7:colour=tuple(hr['color'])
            face_colours.append(colour)
        if rules[n] or height_rules[n]:o.ViewObject.DiffuseColor=face_colours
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
print('SAVING_ASSEMBLED',flush=True)
camera((105,-230,145));d.recompute();d.save()
print('ASSEMBLED_SAVED',flush=True)
for n in mf['printed_parts']+mf['reference_parts']:
    d.getObject('Assembled_'+n).ViewObject.Visibility=False
    d.getObject('Exploded_'+n).ViewObject.Visibility=True
d.AssembledView.ViewObject.Visibility=False;d.ExplodedView.ViewObject.Visibility=True
print('SAVING_EXPLODED',flush=True)
camera((110,-235,180));d.recompute();d.saveCopy(str(ROOT/(NAME+'_Exploded.FCStd')))
G.getMainWindow().hide();A.closeDocument(d.Name)
print('NATIVE_VIEWS_SAVED')
