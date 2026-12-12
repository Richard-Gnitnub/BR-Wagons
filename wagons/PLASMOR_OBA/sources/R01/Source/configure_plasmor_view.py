#!/usr/bin/env python3
"""Persist native BR Plasmor OBA R01 presentation metadata without rendering OpenGL.

Usage with a Python interpreter matched to the installed FreeCAD libraries:
    QT_QPA_PLATFORM=offscreen /usr/bin/python3 source/configure_plasmor_view.py \
        BR_Plasmor_OBA_R01.FCStd --evidence records/view_configuration.json
Use --output /path/copy.FCStd to preserve the input file during a trial.

Only stock view properties and the standard orthographic Camera record change.
No geometry is frozen, no Python proxy is added and no parameter is modified.
The CLI uses a stdin bootstrap so GUI startup cannot reinterpret this script's
arguments as documents to open. OpenGL warnings remain visible. The numerical
and saved-metadata checks do not establish successful viewport rendering.
"""
import argparse
import hashlib
import json
import math
import os
import re
from pathlib import Path
import sys
import zipfile
import xml.etree.ElementTree as ET


def arguments():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('file', type=Path)
    p.add_argument('--output', type=Path)
    p.add_argument('--manifest', type=Path)
    p.add_argument('--evidence', type=Path)
    p.add_argument('--hide-metal-references', action='store_true')
    return p.parse_args()


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def native_target(obj):
    """Resolve same-document definition links without copying or flattening."""
    seen = set()
    while obj.TypeId == 'App::Link':
        if obj.Name in seen:
            raise ValueError('Cyclic link while resolving appearance: ' + obj.Name)
        seen.add(obj.Name)
        linked = obj.LinkedObject
        obj = linked[0] if isinstance(linked, tuple) else linked
        if obj is None:
            raise ValueError('Unresolved appearance source')
    return obj


def geometry_snapshot(doc, rows):
    result = {}
    for row in rows:
        obj = doc.getObject(row['object_name'])
        shape = obj.Shape
        # OCC validity checking updates non-geometric Checked flags. Set them
        # consistently before serialising either comparison snapshot.
        valid = shape.isValid()
        b = shape.optimalBoundingBox(False)
        # Strip display triangulation from a copy before comparing exact BREP.
        # The original geometry and its native feature definition are untouched.
        brep = shape.cleaned().exportBrepToString()
        # GUI/native serialisation can normalise exact signed-zero tokens.
        # Preserve every nonzero coordinate and topology reference unchanged.
        brep = re.sub(r'(?<!\S)-0(?:\.0*)?(?=\s|$)', '0', brep)
        result[row['id']] = {
            'object': obj.Name, 'type': obj.TypeId, 'valid': valid,
            'solids': len(shape.Solids), 'faces': len(shape.Faces),
            'edges': len(shape.Edges), 'vertices': len(shape.Vertexes),
            'volume_mm3': shape.Volume, 'area_mm2': shape.Area,
            'bbox_mm': [b.XMin, b.YMin, b.ZMin, b.XMax, b.YMax, b.ZMax],
            'brep_sha256': hashlib.sha256(brep.encode() if isinstance(brep, str) else brep).hexdigest(),
        }
    return result


def main(args):
    source = args.file.resolve()
    target = (args.output or args.file).resolve()
    manifest_path = (args.manifest or source.parent/'records/build_manifest.json').resolve()
    evidence = (args.evidence or target.with_name(target.stem+'_view_configuration.json')).resolve()
    manifest = json.loads(manifest_path.read_text())
    if manifest.get('errors'):
        raise ValueError('Build manifest contains unresolved geometry errors')
    rows = manifest['parts']
    original_hash = sha(source)
    manifest_hash = sha(manifest_path)
    sys.argv = ['freecad']
    os.environ.setdefault('QT_QPA_PLATFORM', 'offscreen')
    for candidate in ('/usr/lib/freecad-python3/lib', '/usr/lib/freecad/lib'):
        if Path(candidate).exists():
            sys.path.insert(0, candidate)
    import FreeCAD as App
    for sub in ('Ext', 'Mod/Part', 'Mod/MeshPart', 'Mod/PartDesign'):
        sys.path.append(str(Path(App.getResourceDir())/sub))
    import FreeCADGui as Gui
    if not App.GuiUp:
        Gui.showMainWindow()
    Gui.getMainWindow().hide()
    doc = App.openDocument(str(source))
    doc.recompute()
    print('OBA_VIEW_OPENED', len(doc.Objects), 'native objects;', len(rows), 'manifest instances', flush=True)
    before = geometry_snapshot(doc, rows)
    object_types_before = [(o.Name, o.TypeId) for o in doc.Objects if o.TypeId != 'App::DocumentObjectGroup']
    link_targets_before = {o.Name: o.LinkedObject.Name for o in doc.Objects if o.TypeId == 'App::Link'}
    # The release builder uses these same stock groups. Adding the requested
    # hierarchy changes organisational containers only, never CAD features.
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    from organise_native import organise
    organise(doc, rows)
    P = doc.getObject('Parameters')
    def val(name):
        q = getattr(P, name)
        return float(q.Value if hasattr(q, 'Value') else q)
    threshold = val('DeckHeight')+val('JointClearance')+0.6*val('DoorHeight')
    red = (0.76, 0.27, 0.065)
    grey = (0.28, 0.32, 0.19)
    steel = (0.62, 0.64, 0.65)
    white = (0.87, 0.86, 0.79)
    paint_notes = []
    exceptions = []
    for obj in doc.Objects:
        vo = getattr(obj, 'ViewObject', None)
        if vo is None:
            continue
        vo.Visibility = False
        if hasattr(vo, 'Deviation'):
            vo.Deviation = 0.01  # Native FreeCAD display value is PERCENT.
        if hasattr(vo, 'AngularDeflection'):
            vo.AngularDeflection = 5.0  # Degrees.
        if hasattr(vo, 'LineColor'):
            vo.LineColor = (0.09, 0.09, 0.09)
        if hasattr(vo, 'LineWidth'):
            vo.LineWidth = 0.7
        if hasattr(vo, 'PointSize'):
            vo.PointSize = 1.5
        if obj.TypeId != 'App::Link' and hasattr(vo, 'Deviation') and hasattr(vo, 'DisplayMode'):
            vo.DisplayMode = 'Flat Lines'
        if obj.TypeId == 'App::Link' and hasattr(vo, 'OverrideMaterial'):
            vo.OverrideMaterial = False
    # Apply each appearance to its true native definition. Several instances
    # may share it; all such uses must agree. A linked trial coupon inherits
    # the vehicle colour instead of changing its shared functional source.
    assigned = {}
    instances = []
    ordered = sorted(rows, key=lambda row: bool(row.get('coupon')))
    for row in ordered:
        obj = doc.getObject(row['object_name'])
        native = native_target(obj)
        ident = row['id']
        paint_ident = ident.replace('Optional_', '').replace('_Loading', '')
        base = tuple(row.get('color', grey))
        fc = []
        crossing = 0
        whites = 0
        white_grips = 0
        for face in obj.Shape.Faces:
            c = face.CenterOfMass
            colour = base
            if row.get('paint') == 'plasmor_door_split':
                colour = red if c.z >= threshold else grey
                bb = face.BoundBox
                if bb.ZMin < threshold-0.01 and bb.ZMax > threshold+0.01:
                    crossing += 1
            if False and paint_ident.startswith('Door_L'):
                index = int(paint_ident[-1])-1
                centre_x = (index-1.5)*val('DoorPitch')
                z = val('DeckHeight')+val('JointClearance')+0.15*val('DoorHeight')
                radius = min(math.hypot(c.x-centre_x-j*0.30*val('DoorPanelWidth'), c.z-z)
                             for j in (-1, 1))
                if radius <= 0.44 and c.y <= -val('BodyWidth')/2+0.015:
                    colour = white
                    whites += 1
            if False and ident == 'RG_Handbrake_B':
                angle = math.radians(val('HandbrakeSlope'))
                grip_x = val('HandbrakeBPivotX')-(val('HandbrakeBLength')-0.7)*math.cos(angle)
                grip_z = val('HandbrakeBZ')-(val('HandbrakeBLength')-0.7)*math.sin(angle)
                if math.hypot(c.x-grip_x, c.z-grip_z) <= 0.47:
                    colour = white
                    white_grips += 1
            if ident.startswith('RG_Buffer_'):
                if abs(c.x) >= val('FrameLength')/2+val('BufferProjection')-0.65:
                    colour = steel
            # End interiors retain the supplied red material. No preserved
            # repaint or unreadable reverse-side lettering is invented here.
            fc.append(colour)
        if len(fc) != len(native.Shape.Faces):
            raise ValueError('Instance/source face mapping differs: ' + ident)
        if native.Name in assigned:
            prior = assigned[native.Name]
            if row.get('coupon') and prior['colours'] != fc:
                exceptions.append({'part': ident, 'source': native.Name,
                                   'scope': 'Linked coupon inherits existing vehicle-source appearance; no geometry copied.'})
                fc = prior['colours']
            elif prior['colours'] != fc:
                raise ValueError('Conflicting colours on shared native source: '+ident+' / '+prior['part_ids'][0])
            prior['part_ids'].append(ident)
        else:
            native.ViewObject.ShapeColor = base
            native.ViewObject.DiffuseColor = fc
            assigned[native.Name] = {'part_ids': [ident], 'colours': fc}
        instances.append({'part_id': ident, 'definition': obj.Name, 'appearance_source': native.Name,
                          'assigned_faces': len(fc), 'white_circular_fitting_faces': whites,
                          'white_handbrake_grip_faces': white_grips,
                          'faces_spanning_red_grey_boundary': crossing})
        if crossing:
            paint_notes.append({'part': ident, 'faces_crossing_boundary': crossing,
                'scope': 'Per-face native colouring uses the face centre. Long straps spanning the paint line are approximate; no topology changed for paint.'})
    definitions = {r['object_name'] for r in rows}
    for row in rows:
        if row.get('coupon') or row.get('optional') or row.get('option'):
            continue
        for prefix, visible in (('A_', True), ('E_', False)):
            obj = doc.getObject(prefix+row['id'])
            if obj is None:
                raise ValueError('Missing presentation link '+prefix+row['id'])
            obj.ViewObject.Visibility = visible and not (args.hide_metal_references and row.get('reference'))
            obj.ViewObject.OverrideMaterial = False
    for name in ('Construction', 'ComponentDefinitions', 'BoughtHardware', 'Coupons', 'Exploded', 'OptionalParts', 'RaisedStanchions', 'StaticLoading', 'ExhibitionLoad', 'RepresentativeLowLoad', 'RemovableLoads'):
        obj = doc.getObject(name)
        if obj:
            obj.ViewObject.Visibility = False
    for name in ('Assembled', 'ReadFirst'):
        obj = doc.getObject(name)
        if obj:
            obj.ViewObject.Visibility = True
    for name in definitions:
        doc.getObject(name).ViewObject.Visibility = False
    doc.recompute()
    after = geometry_snapshot(doc, rows)
    unchanged = all({k: v for k, v in record.items() if k != 'brep_sha256'} ==
                    {k: v for k, v in after[name].items() if k != 'brep_sha256'}
                    for name, record in before.items())
    cache_digest_changes = [name for name in before
                            if before[name]['brep_sha256'] != after[name]['brep_sha256']]
    native_tree_unchanged = object_types_before == [(o.Name, o.TypeId) for o in doc.Objects if o.TypeId != 'App::DocumentObjectGroup']
    links_preserved = link_targets_before == {o.Name: o.LinkedObject.Name for o in doc.Objects if o.TypeId == 'App::Link'}
    appearance_checks = []
    for name, item in assigned.items():
        actual = list(doc.getObject(name).ViewObject.DiffuseColor)
        delta = max((abs(float(a[k])-b[k]) for a, b in zip(actual, item['colours']) for k in range(3)), default=0.0)
        appearance_checks.append({'source': name, 'part_ids': item['part_ids'],
            'expected_face_colours': len(item['colours']), 'actual_face_colours': len(actual),
            'max_assigned_rgb_error': delta, 'passed': len(actual) == len(item['colours']) and delta < 1e-6})
    visibility_expected = {o.Name: bool(o.ViewObject.Visibility) for o in doc.Objects if o.ViewObject}
    direction = App.Vector(-1, -1, 0.75)
    direction.normalize()
    camera_x = App.Vector(0, 0, 1).cross(direction)
    camera_x.normalize()
    camera_y = direction.cross(camera_x)
    rotation = App.Rotation(camera_x, camera_y, direction, 'ZXY')
    centre = App.Vector(0, 0, val('ExtendedEndHeight')/2)
    position = centre+direction*240.0
    axis = rotation.Axis
    camera_text = ('OrthographicCamera {\n  viewportMapping ADJUST_CAMERA\n'
        f'  position {position.x:.9f} {position.y:.9f} {position.z:.9f}\n'
        f'  orientation {axis.x:.12f} {axis.y:.12f} {axis.z:.12f} {rotation.Angle:.12f}\n'
        '  aspectRatio 1\n  nearDistance 1\n  farDistance 1000\n'
        '  focalDistance 240\n  height 155\n}\n')
    target.parent.mkdir(parents=True, exist_ok=True)
    doc.saveAs(str(target))
    # This offscreen runtime cannot provide a usable OpenGL viewport. Insert
    # only a standard Camera record after the ordinary native GUI save.
    with zipfile.ZipFile(target) as z:
        archive = [(info, z.read(info.filename)) for info in z.infolist()]
        comment = z.comment
    members = {info.filename: data for info, data in archive}
    gui = ET.fromstring(members['GuiDocument.xml'])
    camera = gui.find('Camera')
    if camera is None:
        camera = ET.SubElement(gui, 'Camera')
    camera.set('settings', camera_text)
    xmlbytes = ET.tostring(gui, encoding='utf-8', xml_declaration=True)
    temporary = target.with_suffix('.gui_tmp.FCStd')
    with zipfile.ZipFile(temporary, 'w') as z:
        z.comment = comment
        for info, data in archive:
            z.writestr(info, xmlbytes if info.filename == 'GuiDocument.xml' else data)
    os.replace(temporary, target)
    display_checks = []
    visibility_checks = []
    with zipfile.ZipFile(target) as z:
        preserved_members = all(z.read(name) == data for name, data in members.items() if name != 'GuiDocument.xml')
        xml = ET.fromstring(z.read('GuiDocument.xml'))
        providers = {v.attrib['name']: v for v in xml.findall('.//ViewProvider')}
        for name, item in assigned.items():
            vals = {p.attrib['name']: list(p)[0].attrib for p in providers[name].findall('Properties/Property') if len(p)}
            dev = float(vals['Deviation']['value'])
            angle = float(vals['AngularDeflection']['value'])
            material = vals.get('ShapeAppearance', {}).get('file')
            material_bytes = len(z.read(material)) if material else 0
            display_checks.append({'source': name, 'part_ids': item['part_ids'],
                'deviation_percent': dev, 'angular_degrees': angle,
                'material_file': material, 'material_bytes': material_bytes,
                'passed': abs(dev-0.01) < 1e-10 and abs(angle-5.0) < 1e-10 and material_bytes > 0})
        for name, wanted in visibility_expected.items():
            node = providers[name].find("Properties/Property[@name='Visibility']/Bool")
            if node is not None:
                actual = node.attrib['value'] == 'true'
                visibility_checks.append({'object': name, 'expected': wanted, 'actual': actual, 'passed': actual == wanted})
        saved_camera = xml.find('Camera').attrib.get('settings', '')
    source_preserved = source == target or sha(source) == original_hash
    manifest_preserved = sha(manifest_path) == manifest_hash
    result = {'schema': 'OBA-native-view-metadata-1', 'source': str(source), 'file': str(target),
        'manifest': str(manifest_path), 'manifest_sha256': manifest_hash, 'runtime': App.Version(),
        'geometry_unchanged': unchanged, 'native_feature_tree_unchanged': native_tree_unchanged,
        'links_preserved': links_preserved, 'link_count': len(link_targets_before),
        'source_unchanged_when_copy': source_preserved, 'manifest_unchanged': manifest_preserved,
        'geometry_comparison': ('Every manifest source: validity, topology counts, exact volume/area and analytical bounding box before/after, plus native object types and link targets. '
                                'Final delivered-versus-fresh-build symmetric Boolean comparison is an independent release check.'),
        'brep_digest_scope': ('Informational only: even cleaned BREP serialisation changes the third topology state bit when GUI triangulation marks faces checked. '
                             'The observed diff changed 0101000 to 0111000 without changing geometric data; signed-zero spelling also normalises on save.'),
        'display_cache_digest_changes': cache_digest_changes,
        'geometry_before': before, 'geometry_after': after,
        'native_feature_tree_scope': 'Feature identities/types unchanged; requested stock organisational groups may be added.',
        'logical_component_groups': [{ 'name': o.Name, 'label': o.Label, 'children': [c.Name for c in o.Group]}
                                     for o in doc.Objects if o.Name.startswith('Module_') or o.Name == 'IntegralDoorFittings'],
        'non_gui_members_preserved_during_camera_patch': preserved_members,
        'paint_threshold_z_mm': threshold, 'instance_appearance_mapping': instances,
        'assigned_appearance_checks': appearance_checks, 'display_xml_checks': display_checks,
        'visibility_xml_checks': visibility_checks, 'shared_source_exceptions': exceptions,
        'camera': {'status': 'PASS' if saved_camera == camera_text else 'FAIL', 'saved_standard_camera': saved_camera,
                   'scope': 'Numerical orthographic camera persisted; viewport visual inspection NOT RUN.'},
        'paint_notes': paint_notes + [{'scope': 'Illustrative CAD colours; no calibrated paint specification. Donor white circular fittings and handbrake allocation are not carried into110535 livery. Thin pale separator and warning artwork are supplied separately; per-face native colours are approximate. No unreadable or unseen lettering added.'}],
        'opening_visual_inspection': 'NOT RUN', 'gui_render': 'NOT RUN: offscreen OpenGL context unavailable; warnings are not suppressed.',
        'saved_gui_colour_deserialisation': 'NOT RUN; assigned face arrays and actual saved material records verified separately.',
        'mesh_render': 'NOT RUN by this script; separate CPU rendering is independent.'}
    checks = appearance_checks+display_checks+visibility_checks
    result['status'] = 'PASS' if all((unchanged, native_tree_unchanged, links_preserved, source_preserved,
        manifest_preserved, preserved_members, saved_camera == camera_text, all(r['passed'] for r in checks))) else 'FAIL'
    evidence.parent.mkdir(parents=True, exist_ok=True)
    evidence.write_text(json.dumps(result, indent=2)+'\n')
    print('OBA_VIEW_METADATA', result['status'], str(evidence), flush=True)
    return 0 if result['status'] == 'PASS' else 1


if __name__ == '__main__':
    args = arguments()
    payload = {k: str(v.resolve()) if isinstance(v, Path) else v for k, v in vars(args).items()}
    script = str(Path(__file__).resolve())
    # Initialise GUI before importing the task module and restoring arguments.
    code = ("import sys,os,importlib.util\nfrom pathlib import Path\nfrom types import SimpleNamespace\n"
        "os.environ.setdefault('QT_QPA_PLATFORM','offscreen')\n"
        "for p in ('/usr/lib/freecad-python3/lib','/usr/lib/freecad/lib'):\n"
        " if Path(p).exists():sys.path.insert(0,p)\n"
        "import FreeCAD as App\n"
        "for sub in ('Ext','Mod/Part','Mod/MeshPart','Mod/PartDesign'):\n"
        " sys.path.append(str(Path(App.getResourceDir())/sub))\n"
        "import FreeCADGui as Gui\nGui.showMainWindow()\nGui.getMainWindow().hide()\n"
        "spec=importlib.util.spec_from_file_location('oba_view_metadata',"+repr(script)+")\n"
        "module=importlib.util.module_from_spec(spec)\nspec.loader.exec_module(module)\n"
        "payload="+repr(payload)+"\n"
        "payload={k:Path(v) if k in ('file','output','manifest','evidence') and v is not None else v for k,v in payload.items()}\n"
        "rc=module.main(SimpleNamespace(**payload))\nsys.stdout.flush()\nsys.stderr.flush()\nos._exit(rc)\n")
    read_fd, write_fd = os.pipe()
    os.write(write_fd, code.encode())
    os.close(write_fd)
    os.dup2(read_fd, 0)
    os.close(read_fd)
    os.execv(sys.executable, [sys.executable, '-'])
