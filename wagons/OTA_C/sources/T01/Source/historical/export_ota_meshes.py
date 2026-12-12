"""Explicit mesh export and geometry-only 3MF packing from native source parts.

The source FCStd is authoritative. STL and 3MF use the same fresh tessellation,
0.01 mm absolute linear deflection, 5 degrees, relative deviation disabled.
3MF Core package follows https://github.com/3MFConsortium/spec_core .
No printer, filament, process or support profile is embedded in the layout.
"""
import json
import math
from pathlib import Path
import zipfile
import xml.etree.ElementTree as ET
import FreeCAD as App
import MeshPart
import Part

NS = 'http://schemas.microsoft.com/3dmanufacturing/core/2015/02'
ET.register_namespace('', NS)


def export_step_parts(source_doc, parts, path):
    """Resolve link instances in a temporary, export-only document.

FreeCAD 1.0 Part.export omitted the nine direct stake links in the first
check. These temporary exchange copies are never saved as the native master.
"""
    name = 'OTA_STEP_Resolved_Export'
    if name in App.listDocuments():
        App.closeDocument(name)
    exchange = App.newDocument(name)
    try:
        resolved = []
        for source in parts:
            obj = exchange.addObject('Part::Feature', source.Name)
            obj.Label = source.Label
            obj.Shape = source.Shape.copy(True, False)
            resolved.append(obj)
        exchange.recompute()
        Part.export(resolved, str(path))
    finally:
        App.closeDocument(exchange.Name)
        App.setActiveDocument(source_doc.Name)


def orientation(obj, manifest):
    name = obj.Name
    if name in ('MainFrame', 'FixedCarrier', 'RockingCarrier'):
        return ((1, 0, 0), 180)
    if 'BearingHolder' in name or name.startswith('Solebar'):
        return ((1, 0, 0), 90 if 'Left' in name else -90)
    if name in manifest['end_parts']:
        return ((0, 1, 0), -90 if obj.Shape.BoundBox.Center.x > 0 else 90)
    if name in manifest['stake_parts']:
        return ((0, 1, 0), 90)
    if name in manifest.get('handbrake_parts', []):
        return ((1, 0, 0), -90)
    if name in manifest['side_furniture_parts']:
        return ((1, 0, 0), 90 if obj.Shape.BoundBox.Center.y > 0 else -90)
    if name in manifest.get('buffer_parts', []):
        return ((0, 1, 0), -90 if obj.Shape.BoundBox.Center.x > 0 else 90)
    return None


def export_all(doc, manifest, out):
    out = Path(out)
    (out / 'STL').mkdir(exist_ok=True)
    (out / 'render_meshes').mkdir(exist_ok=True)
    exports, scene, meshes = [], [], []
    for i, name in enumerate(manifest['printed_parts'], 1):
        obj = doc.getObject(name)
        shape = obj.Shape.copy(True, False)
        rot = orientation(obj, manifest)
        if rot:
            shape.rotate(App.Vector(), App.Vector(*rot[0]), rot[1])
        bb = shape.BoundBox
        shift = [-bb.XMin, -bb.YMin, -bb.ZMin]
        shape.translate(App.Vector(*shift))
        mesh = MeshPart.meshFromShape(Shape=shape, LinearDeflection=0.01,
                                     AngularDeflection=math.radians(5), Relative=False)
        filename = '%02d_%s.stl' % (i, name)
        mesh.write(str(out / 'STL' / filename))
        bb = mesh.BoundBox
        record = {'name': name, 'file': filename, 'triangles': mesh.CountFacets,
                  'bounds_mm': [bb.XLength, bb.YLength, bb.ZLength],
                  'rotation': rot, 'translation_mm': shift,
                  'linear_deflection_mm': 0.01, 'angular_deflection_degrees': 5,
                  'relative': False}
        exports.append(record)
        meshes.append((name, mesh))
        print('MESH', name, mesh.CountFacets, flush=True)
    for name in manifest['printed_parts'] + manifest['reference_parts']:
        shape = doc.getObject(name).Shape.copy(True, False)
        mesh = MeshPart.meshFromShape(Shape=shape, LinearDeflection=0.01,
                                     AngularDeflection=math.radians(5), Relative=False)
        path = out / 'render_meshes' / (name + '.stl')
        mesh.write(str(path))
        scene.append({'name': name, 'path': str(path),
                      'reference': name in manifest['reference_parts'],
                      'coupon': False, 'triangles': mesh.CountFacets})
    layout = write_3mf(meshes, out / 'OTA_112380_T01_Parts.3mf')
    manifest['stl_exports'] = exports
    manifest['mesh_settings'] = {'linear_deflection_mm': 0.01,
                                 'angular_deflection_degrees': 5,
                                 'angular_deflection_rad': math.radians(5),
                                 'relative': False, 'cached_triangulation_copied': False}
    manifest['geometry_only_3mf'] = layout
    (out / 'render_scene.json').write_text(json.dumps(scene, indent=2))
    (out / 'build_manifest.json').write_text(json.dumps(manifest, indent=2))
    return manifest


def write_3mf(meshes, path):
    """Shelf layout on a 240 mm working square, separate objects at Z=0."""
    margin, gap, limit = 5.0, 3.0, 245.0
    ordered = sorted(meshes, key=lambda x: x[1].BoundBox.YLength, reverse=True)
    x, y, row_height = margin, margin, 0.0
    positions = {}
    for name, mesh in ordered:
        bb = mesh.BoundBox
        if x + bb.XLength > limit:
            x, y, row_height = margin, y + row_height + gap, 0.0
        if y + bb.YLength > limit:
            raise ValueError('The geometry-only layout exceeds the working plate; split it explicitly.')
        positions[name] = [x, y, 0.0]
        x += bb.XLength + gap
        row_height = max(row_height, bb.YLength)
    model = ET.Element('{%s}model' % NS, {'unit': 'millimeter',
                       '{http://www.w3.org/XML/1998/namespace}lang': 'en-GB'})
    meta = ET.SubElement(model, '{%s}metadata' % NS, {'name': 'Title'})
    meta.text = 'OTA 112380 T01 — separate geometry-only components'
    resources = ET.SubElement(model, '{%s}resources' % NS)
    build = ET.SubElement(model, '{%s}build' % NS)
    records = []
    for i, (name, mesh) in enumerate(meshes, 1):
        obj = ET.SubElement(resources, '{%s}object' % NS,
                            {'id': str(i), 'type': 'model', 'name': name})
        elem = ET.SubElement(obj, '{%s}mesh' % NS)
        vertices = ET.SubElement(elem, '{%s}vertices' % NS)
        triangles = ET.SubElement(elem, '{%s}triangles' % NS)
        points, facets = mesh.Topology
        for pt in points:
            ET.SubElement(vertices, '{%s}vertex' % NS,
                          dict(zip(('x', 'y', 'z'), ('%.9g' % q for q in pt))))
        for face in facets:
            ET.SubElement(triangles, '{%s}triangle' % NS,
                          dict(zip(('v1', 'v2', 'v3'), (str(q) for q in face))))
        pos = positions[name]
        ET.SubElement(build, '{%s}item' % NS,
                      {'objectid': str(i), 'transform': '1 0 0 0 1 0 0 0 1 %.9g %.9g %.9g' % tuple(pos)})
        records.append({'name': name, 'object_id': i, 'vertices': len(points),
                        'triangles': len(facets), 'translation_mm': pos})
    types = ('<?xml version="1.0" encoding="UTF-8"?>'
             '<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types">'
             '<Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/>'
             '<Default Extension="model" ContentType="application/vnd.ms-package.3dmanufacturing-3dmodel+xml"/>'
             '</Types>')
    rels = ('<?xml version="1.0" encoding="UTF-8"?>'
            '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
            '<Relationship Target="/3D/3dmodel.model" Id="rel0" Type="http://schemas.microsoft.com/3dmanufacturing/2013/01/3dmodel"/>'
            '</Relationships>')
    with zipfile.ZipFile(path, 'w', zipfile.ZIP_DEFLATED, compresslevel=6) as z:
        z.writestr('[Content_Types].xml', types)
        z.writestr('_rels/.rels', rels)
        z.writestr('3D/3dmodel.model', ET.tostring(model, encoding='UTF-8', xml_declaration=True))
    return {'file': path.name, 'unit': 'millimetre', 'profile_embedded': False,
            'part_count': len(records), 'parts': records,
            'working_plate_mm': [250, 250], 'layout_height_mm': y + row_height}
