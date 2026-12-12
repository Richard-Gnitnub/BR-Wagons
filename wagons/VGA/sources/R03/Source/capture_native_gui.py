"""Run in FreeCAD's GUI Python console to save display settings and capture views.

The model is saved once after applying normal view properties and revision
metadata, then closed and
reopened. Captures use a byte-identical temporary copy. Geometry is never edited.
No third-party workbench, Python proxy or external renderer is involved.
"""
from pathlib import Path
import hashlib
import importlib.util
import json
import shutil
import traceback
import FreeCAD as App
import FreeCADGui as Gui
import Part
from PySide2 import QtCore, QtWidgets
from pivy import coin  # Loads the native camera-node SWIG wrapper before access.

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / 'validation/native_viewport'
WORK = ROOT / 'validation/native_viewport_work'
OUT.mkdir(parents=True, exist_ok=True)
WORK.mkdir(parents=True, exist_ok=True)
MASTER = ROOT / 'CAD/VGA_Native_R03.FCStd'
COPY = WORK / 'VGA_R03_display_copy.FCStd'
mapping = json.loads((ROOT / 'source/component_map.json').read_text())
names = list(mapping['parts'].values()) + list(mapping['coupons'].values())
def sha(path): return hashlib.sha256(Path(path).read_bytes()).hexdigest()
def volumes(doc):
    return {name: Part.getShape(doc.getObject(name), transform=True).Volume for name in names}

spec = importlib.util.spec_from_file_location('vga_r03_appearance', ROOT / 'source/gui_appearance.py')
appearance = importlib.util.module_from_spec(spec)
spec.loader.exec_module(appearance)
for previous in list(App.listDocuments().values()):
    if previous.FileName and Path(previous.FileName).resolve() == COPY.resolve():
        App.closeDocument(previous.Name)
doc = App.openDocument(str(MASTER))
before = volumes(doc)
for name in mapping['parts'].values():
    obj = doc.getObject(name)
    if 'Construction' in obj.PropertiesList:
        obj.Construction = obj.Construction.replace('R02 independent closed panel.', 'R03 independent closed panel.').replace('Small head sizes are FDM enlargements; no working-door claim.', 'Small head sizes are provisional resin manufacturing allowances; no working-door or physical print claim.')
appearance.apply_appearance(doc, reset_visibility=True)
Gui.activateWorkbench('PartWorkbench')
Gui.activeDocument().activeView().viewAxonometric()
Gui.activeDocument().activeView().fitAll()
doc.recompute()
doc.saveAs(str(MASTER))
expected = sha(MASTER)
(ROOT / 'validation/native_display_save.json').write_text(json.dumps({
    'method': 'Native FreeCAD GUI saved standard display properties and current revision metadata; geometry untouched.',
    'saved_sha256': expected, 'freecad_version': App.Version()}, indent=2))
App.closeDocument(doc.Name)
shutil.copy2(MASTER, COPY)
doc = App.openDocument(str(COPY))
after = volumes(doc)
settings = []
for name in names + list(mapping['metal_references'].values()):
    obj = doc.getObject(name)
    definition = obj if 'Deviation' in obj.ViewObject.PropertiesList else obj.getLinkedObject(True)
    settings.append({'object': name, 'display_definition': definition.Name,
                     'view_deviation_percent': float(definition.ViewObject.Deviation),
                     'angular_deflection_degrees': float(definition.ViewObject.AngularDeflection)})
assert all(abs(s['view_deviation_percent'] - .01) < 1e-8 and abs(s['angular_deflection_degrees'] - 5) < 1e-8 for s in settings)
maximum_change = max(abs(after[n] - before[n]) for n in names)
assert maximum_change < 1e-8
display = {'freecad_version': App.Version(), 'source_sha256': expected,
           'method': 'Actual FreeCAD GUI save, close and reopen of byte-identical copy. Separate fresh-process native checks are recorded independently.',
           'settings': settings, 'all_requested_values_saved': True,
           'geometry_volume_change_max_mm3': maximum_change,
           'assembled_visible': all(doc.getObject(n).ViewObject.Visibility for n in mapping['parts'].values()),
           'exploded_hidden': not doc.ExplodedParts.ViewObject.Visibility,
           'reference_mesh_hidden': not doc.SourceReferences.ViewObject.Visibility,
           'metal_details_visible': doc.MetalDetails.ViewObject.Visibility,
           'native_viewport_pixels_verified': False}
(ROOT / 'validation/native_display.json').write_text(json.dumps(display, indent=2))
view = Gui.activeDocument().activeView()
report = {'status': 'CAPTURED_AWAITING_VISUAL_REVIEW', 'freecad_version': App.Version(),
          'source_sha256': expected, 'copy_sha256': sha(COPY),
          'source': str(MASTER), 'copy': str(COPY),
          'method': 'Actual live FreeCAD GUI, native OpenGL activeView.saveImage and QScreen.grabWindow.',
          'geometry_changed': False, 'copy_document_saved': False,
          'settings': settings, 'all_requested_display_settings_read_from_saved_copy': True,
          'exploded_link_definitions': [{'link': o.Name, 'immediate_definition': o.LinkedObject.Name,
                                        'resolved_definition': o.getLinkedObject(True).Name} for o in doc.ExplodedParts.Group],
          'captures': [], 'native_pixels_visually_reviewed': False}

def arrangement(exploded):
    for obj in doc.Objects:
        if obj.ViewObject: obj.ViewObject.Visibility = False
    selected = ['ExplodedParts'] if exploded else ['PrintedComponents', 'BoughtInReferences', 'MetalDetails']
    for name in selected:
        group = doc.getObject(name); group.ViewObject.Visibility = True
        for obj in group.Group: obj.ViewObject.Visibility = True
    Gui.Selection.clearSelection()
    for widget in Gui.getMainWindow().findChildren(QtWidgets.QDockWidget):
        if widget.objectName() in ['Python console', 'Report view']: widget.hide()
    Gui.updateGui()
    view.viewAxonometric(); view.fitAll()
    camera = view.getCameraNode()
    if hasattr(camera, 'height'): camera.height.setValue(camera.height.getValue() * 1.30)
    Gui.updateGui()
    return {name: bool(doc.getObject(name).ViewObject.Visibility) for name in
            ['PrintedComponents', 'BoughtInReferences', 'MetalDetails', 'ExplodedParts', 'FitCoupons', 'Construction', 'SourceReferences']}

def capture(label, state):
    path = OUT / ('native_' + label + '_view.png')
    view.saveImage(str(path), 1800, 1100, 'Current')
    gui = OUT / ('native_' + label + '_gui.png')
    view.redraw(); Gui.updateGui(); QtWidgets.QApplication.processEvents()
    window = Gui.getMainWindow()
    window.screen().grabWindow(int(window.winId())).save(str(gui))
    report['captures'].append({'arrangement': label, 'group_visibility': state,
        'viewport_file': str(path.relative_to(ROOT)), 'viewport_sha256': sha(path),
        'gui_file': str(gui.relative_to(ROOT)), 'gui_sha256': sha(gui)})

def failure():
    report['status'] = 'FAILED'; report['error'] = traceback.format_exc()
    (OUT / 'native_viewport_capture.json').write_text(json.dumps(report, indent=2))
    App.Console.PrintError(report['error'])

def finish():
    try:
        capture('exploded', exploded_state)
        arrangement(False)
        final = volumes(doc)
        report['maximum_volume_change_mm3'] = max(abs(final[n] - before[n]) for n in names)
        report['source_unchanged'] = sha(MASTER) == expected
        report['copy_unchanged'] = sha(COPY) == expected
        assert report['maximum_volume_change_mm3'] < 1e-8
        assert report['source_unchanged'] and report['copy_unchanged']
        (OUT / 'native_viewport_capture.json').write_text(json.dumps(report, indent=2))
        App.Console.PrintMessage('R03 native assembled/exploded captures complete; source and copy bytes unchanged.\n')
    except Exception: failure()

def second():
    global exploded_state
    try:
        capture('assembled', assembled_state)
        exploded_state = arrangement(True)
        QtCore.QTimer.singleShot(1600, finish)
    except Exception: failure()

assembled_state = arrangement(False)
QtCore.QTimer.singleShot(1600, second)
