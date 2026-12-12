#!/usr/bin/env python3
"""Save and read back native FreeCAD display properties in an offscreen process.

The offscreen environment can persist standard GUI properties but cannot provide
an OpenGL framebuffer. Preview images are independently rendered export meshes.
"""
import os,sys,json,hashlib,zipfile,xml.etree.ElementTree as ET,math
from pathlib import Path
sys.path.extend(['/usr/lib/freecad/lib','/usr/share/freecad/Ext','/usr/share/freecad/Mod/Part','/usr/share/freecad/Mod/MeshPart'])
import FreeCAD as App,FreeCADGui as Gui,Part
ROOT=Path(__file__).resolve().parents[1]
_console_print=print
def print(*args,**kwargs):
    with (ROOT/'validation/display_progress.txt').open('a') as log:
        log.write(' '.join(map(str,args))+'\n')
    _console_print(*args,**kwargs)

def colour(name):
    n=name.lower()
    if n.startswith('metal'):return (.46,.49,.50)
    if n.startswith('panel'):return (.67,.68,.64)
    if n.startswith('end'):return (.58,.085,.055)
    if 'roof' in n:return (.12,.14,.15)
    if 'buffer' in n:return (.25,.27,.27)
    if 'wheel' in n:return (.22,.23,.24)
    if n.startswith('fit'):return (.73,.49,.16)
    return (.12,.14,.16)

def run():
    path=ROOT/'CAD/VGA_Native_R02.FCStd'
    mapping=json.loads((ROOT/'source/component_map.json').read_text())
    from PySide2 import QtCore,QtWidgets
    app=QtWidgets.QApplication.instance() or QtWidgets.QApplication(['VGA display verifier'])
    prefs=App.ParamGet('User parameter:BaseApp/Preferences/General')
    old_workbench=prefs.GetString('AutoloadModule','')
    prefs.SetString('AutoloadModule','PartWorkbench')
    print('GUI INIT',flush=True)
    Gui.showMainWindow();Gui.getMainWindow().hide()
    prefs.SetString('AutoloadModule',old_workbench)
    print('GUI HIDDEN',flush=True)
    def inspect_dialog():
        for w in QtWidgets.QApplication.topLevelWidgets():
            if isinstance(w,QtWidgets.QMessageBox) and w.isVisible():
                print('DIALOG',w.windowTitle(),w.text(),w.informativeText(),flush=True)
    timer=QtCore.QTimer();timer.timeout.connect(inspect_dialog);timer.start(1000)
    print('OPEN',flush=True)
    d=App.openDocument(str(path));print('OPENED',flush=True);d.recompute();print('RECOMPUTED',flush=True)
    names=list(mapping['parts'].values())+list(mapping['coupons'].values())
    before={n:Part.getShape(d.getObject(n),transform=True).Volume for n in names}
    if '--verify' in sys.argv:
        before={r['object_name']:r['volume_mm3'] for r in json.loads((ROOT/'validation/build_report.json').read_text())['parts']}
    for o in ([] if '--verify' in sys.argv else d.Objects):
        if o.ViewObject:
            v=o.ViewObject
            if 'Deviation' in v.PropertiesList:v.Deviation=.01
            if 'AngularDeflection' in v.PropertiesList:v.AngularDeflection=5.
            if 'LineWidth' in v.PropertiesList:v.LineWidth=1.
            if 'LineColor' in v.PropertiesList:v.LineColor=(.12,.13,.14)
            if 'ShapeAppearance' in v.PropertiesList:
                mat=App.Material();mat.DiffuseColor=(*colour(o.Name),1.)
                v.ShapeAppearance=[mat]
            v.Visibility=False
    visible=['ReadFirst','D','Fit','AssemblyControls','BodyDetails','UFrame','PrintedComponents','BoughtInReferences','MetalDetails']+list(mapping['parts'].values())+list(mapping['bought_references'].values())+list(mapping.get('metal_references',{}).values())
    if '--verify' not in sys.argv:
        for n in visible:d.getObject(n).ViewObject.Visibility=True
        print('SAVE',flush=True);d.saveAs(str(path));print('SAVED',flush=True)
        (ROOT/'validation/native_display_save.json').write_text(json.dumps({'method':'Native GUI properties saved by FreeCAD itself','saved_sha256':hashlib.sha256(path.read_bytes()).hexdigest(),'verify_in_fresh_process_required':True},indent=2))
        return
    settings=[]
    for n in names+list(mapping.get('metal_references',{}).values()):
        o=d.getObject(n);v=o.ViewObject
        # Links inherit geometry display from their source definition.
        if 'Deviation' not in v.PropertiesList:o=o.getLinkedObject(True);v=o.ViewObject
        settings.append({'object':n,'display_definition':o.Name,'view_deviation_percent':float(v.Deviation),
                         'angular_deflection_degrees':float(v.AngularDeflection)})
    report={'freecad_version':App.Version(),'method':'Actual native GUI property save in one process, closed process, and fresh FreeCAD GUI process reopen/readback. Offscreen, no rendered viewport pixels.',
            'settings':settings,'all_requested_values_saved':all(abs(s['view_deviation_percent']-.01)<1e-8 and abs(s['angular_deflection_degrees']-5)<1e-8 for s in settings),
            'geometry_volume_change_max_mm3':max(abs(Part.getShape(d.getObject(n),transform=True).Volume-before[n]) for n in names),
            'assembled_visible':all(d.getObject(n).ViewObject.Visibility for n in mapping['parts'].values()),
            'exploded_hidden':not d.ExplodedParts.ViewObject.Visibility,'reference_mesh_hidden':not d.SourceReferences.ViewObject.Visibility,
            'metal_details_visible':bool(d.getObject('MetalDetails')) and d.MetalDetails.ViewObject.Visibility and all(d.getObject(n).ViewObject.Visibility for n in mapping.get('metal_references',{}).values()),
            'native_viewport_pixels_verified':False,'preview_method':'This offscreen readback does not capture pixels. Independent exported-mesh renders and separately recorded native desktop captures are distinct visual evidence.'}
    (ROOT/'validation/native_display.json').write_text(json.dumps(report,indent=2))
    print(json.dumps({k:v for k,v in report.items() if k!='settings'},indent=2),flush=True)
    if not report['all_requested_values_saved']:raise RuntimeError('Saved display values differ from requested values')

if __name__=='__main__':
    try:run()
    except BaseException:
        import traceback
        (ROOT/'validation/display_error.txt').write_text(traceback.format_exc())
        os._exit(1)
    os._exit(0)
