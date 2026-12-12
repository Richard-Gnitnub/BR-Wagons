"""Apply and verify the R01 native display profile. Does not alter geometry.

QT_QPA_PLATFORM=offscreen /usr/bin/python3 set_native_display.py MODEL.FCStd MANIFEST.json
The saved view is configured through FreeCADGui. An offscreen OpenGL failure
means the actual native viewport cannot be visually inspected in this runtime.
"""
import sys,json
from pathlib import Path
sys.path.extend(['/usr/lib/freecad-python3/lib','/usr/share/freecad/Mod/Part'])
import FreeCAD as App, FreeCADGui as Gui

path=Path(sys.argv[1]).resolve(); manifest=json.loads(Path(sys.argv[2]).read_text())
Gui.showMainWindow()
doc=App.openDocument(str(path))
count=0
for o in doc.Objects:
    vo=o.ViewObject
    if hasattr(vo,'Deviation'):
        vo.Deviation=0.01;vo.AngularDeflection=5.0;count+=1
        if hasattr(vo,'LineWidth'):vo.LineWidth=1.0
    if o.TypeId not in ['App::Part','App::Link','Spreadsheet::Sheet']:
        vo.Visibility=False
for c in manifest['components']:
    o=doc.getObject(c['name']);o.ViewObject.ShapeColor=tuple(c['color'])
    o.ViewObject.LineColor=(0.12,0.13,0.14)
    if hasattr(o.ViewObject,'DisplayMode'):o.ViewObject.DisplayMode='Flat Lines'
    o.ViewObject.Visibility=False
    for prefix in ('A_','E_'):
        doc.getObject(prefix+c['name']).ViewObject.Visibility=True
doc.Assembled_View.ViewObject.Visibility=True
doc.Exploded_View.ViewObject.Visibility=False
doc.Native_Construction.ViewObject.Visibility=False
doc.Supplied_STL_Reference_Only.ViewObject.Visibility=False
Gui.activeDocument().activeView().viewAxonometric()
Gui.activeDocument().activeView().fitAll()
camera=Gui.activeDocument().activeView().getCamera()
doc.recompute();doc.save()
App.closeDocument(doc.Name)
doc=App.openDocument(str(path));doc.recompute()
checked=[]
for c in manifest['components']:
    o=doc.getObject(c['name']);vo=o.ViewObject
    checked.append({'name':o.Name,'deviation_percent':vo.Deviation,
       'angular_degrees':vo.AngularDeflection.Value,'colour':list(vo.ShapeColor),
       'source_hidden':not vo.Visibility})
result={'status':'PASS' if all(abs(x['deviation_percent']-.01)<1e-9 and abs(x['angular_degrees']-5)<1e-9 and x['source_hidden'] for x in checked) else 'FAIL',
        'objects_configured':count,'component_settings_after_reopen':checked,
        'assembled_visible':doc.Assembled_View.ViewObject.Visibility,
        'exploded_hidden':not doc.Exploded_View.ViewObject.Visibility,
        'camera':camera,
        'native_viewport_visual_inspection':'NOT RUN: offscreen runtime lacks OpenGL context; actual STL renders inspected separately.'}
out=path.parent/'validation'/'native_display.json';out.parent.mkdir(exist_ok=True)
out.write_text(json.dumps(result,indent=2)+'\n')
print(json.dumps({'status':result['status'],'configured':count,'components':len(checked)}),flush=True)
App.closeDocument(doc.Name)
