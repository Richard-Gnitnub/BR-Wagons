"""Final T05 presentation: native linked exploded view, no geometry proxies.
Run after build_oca_t04.py in FreeCAD GUI or a supported headless Qt session.
Colours and translations match render_oca_t04.py exactly.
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

def side_sign(name):
    """Outboard direction from final CAD names, including compact hardware tags."""
    if 'Left' in name:
        return -1
    if 'Right' in name:
        return 1
    match = re.search(r'(?:Holder|Sideframe)(?:Bolt|Nut)Reference[AB]([LR])', name)
    if match:
        return -1 if match.group(1) == 'L' else 1
    raise ValueError('Cannot identify left/right side of ' + name)


def exploded_offset(name):
    if name == manifest['floor_part']:
        return (0, 0, 40)
    if name in manifest['door_parts']:
        return (0, 14 * side_sign(name), 14)
    if name in manifest['stanchion_parts']:
        return (0, 10 * side_sign(name), 28)
    if name in manifest['end_parts']:
        return (-20 if name.endswith('A') else 20, 0, 10)
    return (0, 0, 0)


def material_key(name, reference=False, coupon=False):
    if reference: return 'metal'
    if coupon: return 'coupon'
    if name == manifest['floor_part']: return 'floor'
    if name in manifest['door_parts']+manifest['stanchion_parts']+manifest['end_parts']: return 'body'
    if name == 'MainFrame': return 'frame'
    if name.startswith('Solebar'): return 'sideframe'
    if name in ('FixedCarrier','RockingCarrier'): return 'carrier'
    return 'holder'

PALETTE = {
    'frame': (0.20,0.24,0.25), 'sideframe': (0.22,0.25,0.26),
    'carrier': (0.26,0.29,0.30), 'holder': (0.25,0.28,0.29),
    'body': (0.38,0.12,0.075), 'floor': (0.38,0.33,0.25),
    'metal': (0.30,0.33,0.35), 'coupon': (0.76,0.55,0.23),
}


G.showMainWindow()
doc = A.openDocument(str(ROOT / 'OCA_Wagon_T05.FCStd'))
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
    except Exception:
        pass
for group in [doc.PrintedParts, doc.BoughtReference]:
    group.ViewObject.Visibility = True
doc.BearingFitCoupon.ViewObject.ShapeColor = PALETTE['coupon']
doc.Calibration.ViewObject.Visibility = False
doc.BearingFitCoupon.ViewObject.Visibility = False

exploded = doc.addObject('App::Part', 'ExplodedView')
exploded.Label = 'BODY EXPLODED — separate doors, posts, ends and lift-out floor'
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
doc.saveAs(str(ROOT / 'OCA_Wagon_T05.FCStd'))
# The companion retains the complete native feature history and linked sources.
doc.PrintedParts.ViewObject.Visibility = False
doc.BoughtReference.ViewObject.Visibility = False
for obj in printed + references:
    obj.ViewObject.Visibility = False
exploded.ViewObject.Visibility = True
for link in links:
    link.ViewObject.Visibility = True
set_review_camera((155, -215, 170))
doc.saveCopy(str(ROOT / 'OCA_Wagon_T05_Exploded.FCStd'))
G.getMainWindow().hide()
A.closeDocument(doc.Name)
print('FREECAD_PRESENTATION_SAVED')
