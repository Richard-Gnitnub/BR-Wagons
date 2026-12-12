"""Final OTA T01 presentation: native linked exploded view, no geometry proxies.
Run after build_ota_t01.py in FreeCAD GUI or a supported headless Qt session.
Colours and translations match render_ota_t01.py exactly.
"""
import os
import sys
import json
import re
from pathlib import Path
for module_path in ['/usr/lib/freecad-python3/lib', '/usr/lib/freecad/Mod']:
    if os.path.isdir(module_path) and module_path not in sys.path:
        sys.path.append(module_path)
import FreeCAD as A
import FreeCADGui as G

ROOT = Path(__file__).resolve().parent
manifest = json.loads((ROOT / 'build_manifest.json').read_text())

exec((ROOT / 'presentation_common.py').read_text(), globals())

G.showMainWindow()
doc = A.openDocument(str(ROOT / 'OTA_112380_T01.FCStd'))
existing = doc.getObject('ExplodedView')
if existing:
    for child in list(existing.Group):
        doc.removeObject(child.Name)
    doc.removeObject(existing.Name)
printed = [doc.getObject(name) for name in manifest['printed_parts']]
references = [doc.getObject(name) for name in manifest['reference_parts']]
if any(obj is None for obj in printed + references):
    raise RuntimeError('The native document does not match build_manifest.json.')
for obj in doc.Objects:
    if obj.ViewObject:
        for prop, value in [('Deviation',0.01),('AngularDeflection',5.0)]:
            if prop in obj.ViewObject.PropertiesList:
                setattr(obj.ViewObject,prop,value)
        try:
            obj.ViewObject.Visibility = False
        except Exception:
            pass
for obj in printed + references:
    obj.ViewObject.Visibility = True
    key = material_key(obj.Name, obj in references)
    try:
        obj.ViewObject.ShapeColor = PALETTE[key]
        obj.ViewObject.LineColor = (0.10, 0.12, 0.13)
        obj.ViewObject.DisplayMode = 'Flat Lines'
        obj.ViewObject.LineWidth = 1.0
        obj.ViewObject.Deviation = 0.01
        obj.ViewObject.AngularDeflection = 5.0
    except Exception:
        pass
for group in [doc.PrintedParts, doc.BoughtReference]:
    group.ViewObject.Visibility = True


exploded = doc.addObject('App::Part', 'ExplodedView')
exploded.Label = 'OTA EXPLODED — separate stakes, socket furniture, ends and floor'
links = []
for source in printed + references:
    link = doc.addObject('App::Link', 'Exploded_' + source.Name)
    link.setLink(source)
    link.LinkTransform = True
    dx, dy, dz = exploded_offset(source.Name)
    link.LinkPlacement = A.Placement(A.Vector(dx, dy, dz), A.Rotation())
    link.Label = source.Label
    exploded.addObject(link)
    links.append(link)
exploded.ViewObject.Visibility = False
for link in links:
    link.ViewObject.Visibility = False


def set_review_camera(direction):
    """Lower assembled angle makes the axle detail readable when the file opens."""
    z_axis = A.Vector(*direction)
    z_axis.normalize()
    x_axis = A.Vector(0, 0, 1).cross(z_axis)
    x_axis.normalize()
    y_axis = z_axis.cross(x_axis)
    view = G.activeDocument().activeView()
    view.setCameraOrientation(A.Rotation(x_axis, y_axis, z_axis, 'ZXY').Q)
    view.fitAll()


doc.recompute()
set_review_camera((145, -245, 125))
doc.saveAs(str(ROOT / 'OTA_112380_T01.FCStd'))
# The companion retains the complete native feature history and linked sources.
doc.PrintedParts.ViewObject.Visibility = False
doc.BoughtReference.ViewObject.Visibility = False
for obj in printed + references:
    obj.ViewObject.Visibility = False
exploded.ViewObject.Visibility = True
for link in links:
    link.ViewObject.Visibility = True
set_review_camera((155, -215, 125))
doc.saveCopy(str(ROOT / 'OTA_112380_T01_Exploded.FCStd'))
G.getMainWindow().hide()
A.closeDocument(doc.Name)
print('FREECAD_PRESENTATION_SAVED')
