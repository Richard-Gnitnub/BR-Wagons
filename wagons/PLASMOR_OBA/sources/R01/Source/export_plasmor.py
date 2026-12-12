#!/usr/bin/env python3
"""Export and independently reopen BR Plasmor OBA R01 exchange geometry.

Run with the Python interpreter matched to the installed FreeCAD libraries:
    /usr/bin/python3 source/export_plasmor.py
    /usr/bin/python3 source/export_plasmor.py --phase verify

The native FCStd and build_manifest.json are read-only inputs. Component
definitions, never exploded display links, provide export geometry. Printable
parts and fit coupons have individual STEP/STL files. Optional configurations,
when explicitly listed in the build manifest, remain separate from the assembly.
The empty assembly STEP excludes coupons, options and bought references.

All 3MF files are standard geometry-only packages: no supports, printer profile,
exposure, raft, layer settings, slicing or toolpaths. No mesh repair is performed.
"""
from pathlib import Path
import argparse
import csv
import hashlib
import itertools
import json
import math
import os
import re
import sys
import time
import traceback
import zipfile
import xml.etree.ElementTree as ET

os.environ.setdefault('QT_QPA_PLATFORM', 'offscreen')
for candidate in ('/usr/lib/freecad-python3/lib', '/usr/lib/freecad/lib',
                  '/usr/share/freecad/Mod'):
    if Path(candidate).exists():
        sys.path.insert(0, candidate)
import FreeCAD as App
import Part
import Mesh
import MeshPart

ROOT_DEFAULT = Path(__file__).resolve().parents[1]
CORE_NS = 'http://schemas.microsoft.com/3dmanufacturing/core/2015/02'
XML_NS = 'http://www.w3.org/XML/1998/namespace'
ET.register_namespace('', CORE_NS)
MESH_SETTINGS = {
    'fine': {'linear_mm': 0.005, 'angular_degrees': 2.0,
             'angular_radians': math.radians(2.0), 'relative': False},
    'resin': {'linear_mm': 0.01, 'angular_degrees': 5.0,
              'angular_radians': math.radians(5.0), 'relative': False},
    'fdm': {'linear_mm': 0.01, 'angular_degrees': 5.0,
            'angular_radians': math.radians(5.0), 'relative': False},
    'reference': {'linear_mm': 0.01, 'angular_degrees': 5.0,
                  'angular_radians': math.radians(5.0), 'relative': False},
}
BED = {'resin': (200.0, 125.0, 235.0), 'fdm': (256.0, 256.0, 256.0)}
EDGE_MM = {'resin': 10.0, 'fdm': 10.0}
SUPPORT_MARGIN_MM = {'resin': 10.0, 'fdm': 3.0}  # PER SIDE; FDM margin is a proposed brim allowance.
GAP_MM = {'resin': 20.0, 'fdm': 6.0}  # TOTAL gap; resin reserves 10 mm per facing part.
SUPPORT_HEIGHT_ALLOWANCE = {'resin': 6.0, 'fdm': 0.0}
MESH_BBOX_TOL_MM = 0.02
MESH_VOLUME_REL_TOL = 0.005
STEP_BBOX_TOL_MM = 0.01
STEP_VOL_ABS_MM3 = 0.01
STEP_VOL_REL = 0.001


def stamp():
    return time.strftime('%Y-%m-%dT%H:%M:%SZ', time.gmtime())


def sha(path):
    h = hashlib.sha256()
    with Path(path).open('rb') as f:
        for block in iter(lambda: f.read(1024 * 1024), b''):
            h.update(block)
    return h.hexdigest()


def save_json(path, record):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_name(path.name + '.writing')
    tmp.write_text(json.dumps(record, ensure_ascii=False, indent=2) + '\n')
    os.replace(tmp, path)


def rel(root, path):
    return str(Path(path).resolve().relative_to(root.resolve()))


def bounds(box):
    return [box.XMin, box.YMin, box.ZMin, box.XMax, box.YMax, box.ZMax]


def vertices_bounds(points):
    return ([min(p[k] for p in points) for k in range(3)] +
            [max(p[k] for p in points) for k in range(3)])


def combined_bounds(boxes):
    return ([min(b[k] for b in boxes) for k in range(3)] +
            [max(b[k] for b in boxes) for k in range(3, 6)])


def max_delta(a, b):
    return max(abs(x-y) for x, y in zip(a, b))


def signed_volume(points, faces):
    """Centred tetrahedral sum avoids FreeCAD float accumulation drift."""
    b = vertices_bounds(points)
    centre = [(b[k] + b[k+3]) / 2.0 for k in range(3)]
    local = [tuple(float(v[k])-centre[k] for k in range(3)) for v in points]
    def six(face):
        a, b, c = (local[i] for i in face)
        return (a[0]*(b[1]*c[2]-b[2]*c[1]) +
                a[1]*(b[2]*c[0]-b[0]*c[2]) +
                a[2]*(b[0]*c[1]-b[1]*c[0]))
    return math.fsum(six(face) for face in faces) / 6.0


def mesh_readback(root, path):
    """Read the ACTUAL file through stock FreeCAD Mesh, without processing."""
    mesh = Mesh.Mesh(str(path))
    points, faces = mesh.Topology
    if not points or not faces:
        raise ValueError('Empty mesh read from ' + str(path))
    volume = signed_volume(points, faces)
    record = {
        'file': rel(root, path), 'sha256': sha(path),
        'reader': 'Stock FreeCAD Mesh.Mesh; no repair or processing pass',
        'vertices': mesh.CountPoints, 'triangles': mesh.CountFacets,
        'solid': mesh.isSolid(), 'components': mesh.countComponents(),
        'non_manifold': mesh.hasNonManifolds(),
        'inconsistent_orientation': mesh.hasNonUniformOrientedFacets(),
        'corrupted_facets': mesh.hasCorruptedFacets(),
        'signed_volume_mm3': volume, 'freecad_mesh_volume_mm3': mesh.Volume,
        'volume_method': 'Centred signed tetrahedral sum with Python double precision and math.fsum',
        'bbox_mm': bounds(mesh.BoundBox),
        'self_intersection_search': 'NOT RUN; native validity, closedness, edge manifoldness and winding checked',
    }
    return mesh, record


def mesh_pass(record, expected_components=1):
    return (record['solid'] and record['components'] == expected_components and
            not record['non_manifold'] and not record['inconsistent_orientation'] and
            not record['corrupted_facets'] and record['signed_volume_mm3'] > 0)


def mesher(shape, settings):
    return MeshPart.meshFromShape(
        Shape=shape, LinearDeflection=settings['linear_mm'],
        AngularDeflection=math.radians(settings['angular_degrees']),
        Relative=False)


def orientation(row):
    """Deterministic proposal; supports and physical printability are NOT RUN."""
    name = row['id'].replace('Optional_', '').replace('_Loading', '')
    axis, angle = (0, 0, 1), 0.0
    reason = ('As-modelled orientation, lowest geometric point at Z=0 in the individual STL. '
              'Fit/detail coupon orientation is a test proposal; actual supports and fit remain NOT RUN.')
    if name in ('Primary_Chassis', 'Coupon_Actual_Carrier_Frame'):
        axis, angle = (1, 0, 0), 180.0
        reason = ('FDM: broad former upper face towards the bed, underside ribs upwards. '
                  'Inspect first-layer flatness, recess bridging and screw access before slicing.')
    elif name == 'Coupon_Actual_NEM_Pocket':
        axis, angle = (1, 0, 0), 25.0
        reason = 'Resin: actual NEM coupon uses the same proposed 25-degree orientation as its cassette source.'
    elif name.startswith('RG_Carrier_'):
        axis, angle = (1, 0, 0), 90.0 if name.endswith('L') else -90.0
        reason = ('FDM: bearing cup mouth faces upwards and its axis is vertical. '
                  'Proposed orientation preserves cup access; actual bore size, strength and bearing fit are NOT RUN.')
    elif name.startswith(('End_','Extension_')):
        axis, angle = (0, 1, 0), 55.0 if name.endswith('A') else -55.0
        reason = ('Resin: end panel 35 degrees to the bed, exterior face upwards. '
                  'Propose supports on hidden feet and lower edges; both broad faces remain visible. '
                  'Inspect all contacts in the slicer; no supports are supplied.')
    elif name.startswith('Door_'):
        axis, angle = (1, 0, 0), -55.0 if name.startswith('Door_L') else 55.0
        reason = ('Resin: dropside door plane 35 degrees to the bed with the exterior upwards. '
                  'Support hidden hinge backs, lower edges and selected inner straps; '
                  'protect timber faces, pins, catches and square stops from support contacts.')
    elif name == 'Interior_Deck':
        axis, angle = (1, 0, 0), 20.0
        reason = ('Resin: visible floor upwards at 20 degrees to the bed. '
                  'Propose underside and hidden-edge support contacts; inspect long-panel warping and recess drainage.')
    elif name.startswith(('Post_Outer_', 'Post_Inner_')):
        axis, angle = (0, 1, 0), 55.0
        reason = ('Resin: stanchion shaft 35 degrees above the bed. '
                  'Support concealed/inward surfaces along the shaft; keep telescopic interfaces and wire bores clear.')
    elif name.startswith('Solebar_'):
        axis, angle = (1, 0, 0), -55.0 if name.endswith('L') else 55.0
        reason = ('Resin: solebar detail face upwards, 35 degrees to the bed, long axis along X. '
                  'Propose rear-face and mounting-land supports while protecting door bangers.')
    elif name.startswith('RG_Suspension_'):
        axis, angle = (1, 0, 0), -55.0 if name.endswith('L') else 55.0
        reason = ('Resin: exposed spring and axlebox face upwards; support concealed mounting lands. '
                  'Review interleaf recesses and slender links for drainage and support access.')
    elif name.startswith('RG_Handbrake_'):
        axis, angle = (1, 0, 0), 55.0 if name.endswith('A') else -55.0
        reason = ('Resin: outside lever face upwards with distributed supports on the hidden rear. '
                  'Long lever straightness and fine-link durability remain NOT RUN.')
    elif name.startswith('RG_Buffer_'):
        axis, angle = (0, 1, 0), 55.0 if '_A' in name else -55.0
        reason = ('Resin: convex buffer face upwards at an angle. '
                  'Place proposed contacts on the concealed shank and rear flange, preserving the head surface.')
    elif name.startswith('Headstock_'):
        axis, angle = (0, 1, 0), 55.0 if name.endswith('A') else -55.0
        reason = ('Resin: outward detail upwards; support concealed rear lands. '
                  'Keep buffer locating holes and coupling openings clear.')
    elif name.startswith('RG_DiscBrake_'):
        axis, angle = (1, 0, 0), 45.0
        reason = ('Resin: disc/caliper assembly angled 45 degrees. '
                  'Review both thin rotors, enclosed spaces and mounting links for support and cleaning access.')
    elif row['process'].lower() == 'resin' and not row.get('coupon'):
        axis, angle = (1, 0, 0), 25.0
        reason = ('Resin: proposed 25-degree lean. Inspect actual geometry and choose contacts on concealed '
                  'mounting surfaces; open bores and recesses must remain accessible for washing and curing.')
    return list(axis) + [angle], reason


def orient_shape(source, row):
    transform, reason = orientation(row)
    result = source.copy()
    if transform[3]:
        result.rotate(App.Vector(), App.Vector(*transform[:3]), transform[3])
    box = result.optimalBoundingBox(False)
    shift = [-box.XMin, -box.YMin, -box.ZMin]
    result.translate(App.Vector(*shift))
    return result, transform, shift, reason


def step_readback(root, path, expected_shapes):
    actual = Part.Shape()
    actual.read(str(path))
    step_text = Path(path).read_text(errors='replace')
    millimetres_declared = bool(re.search(
        r'SI_UNIT\s*\(\s*\.MILLI\.\s*,\s*\.METRE\.\s*\)', step_text))
    expected_solids = [s for sh in expected_shapes for s in sh.Solids]
    av = sorted(s.Volume for s in actual.Solids)
    ev = sorted(s.Volume for s in expected_solids)
    deltas = [a-e for a, e in zip(av, ev)]
    expected_box = combined_bounds([bounds(s.optimalBoundingBox(False)) for s in expected_shapes])
    if actual.isNull() or not actual.Solids:
        return {'file': rel(root, path), 'sha256': sha(path), 'status': 'FAIL',
                'reader': 'Stock FreeCAD Part.Shape.read', 'reason': 'Actual STEP is null or has no solids',
                'solids': len(actual.Solids), 'expected_solids': len(ev),
                'file_declares_SI_millimetre_length_unit': millimetres_declared,
                'expected_bbox_mm': expected_box}
    actual_box = bounds(actual.optimalBoundingBox(False))
    volume_good = len(av) == len(ev) and all(
        abs(d) <= max(STEP_VOL_ABS_MM3, abs(v)*STEP_VOL_REL)
        for d, v in zip(deltas, ev))
    good = (millimetres_declared and not actual.isNull() and actual.isValid() and
            all(s.isValid() for s in actual.Solids) and volume_good and
            max_delta(actual_box, expected_box) <= STEP_BBOX_TOL_MM)
    return {
        'file': rel(root, path), 'sha256': sha(path), 'status': 'PASS' if good else 'FAIL',
        'reader': 'Stock FreeCAD Part.Shape.read', 'readback_coordinate_units': 'millimetres',
        'file_declares_SI_millimetre_length_unit': millimetres_declared,
        'file_unit_status': 'PASS' if millimetres_declared else 'FAIL',
        'valid': actual.isValid(), 'solids': len(av), 'expected_solids': len(ev),
        'volume_mm3': actual.Volume, 'expected_volume_mm3': sum(ev),
        'sorted_solid_volume_deltas_mm3': deltas,
        'bbox_mm': actual_box, 'expected_bbox_mm': expected_box,
        'max_bbox_error_mm': max_delta(actual_box, expected_box),
        'bbox_tolerance_mm': STEP_BBOX_TOL_MM,
        'per_solid_volume_tolerance': {'absolute_mm3': STEP_VOL_ABS_MM3, 'relative': STEP_VOL_REL},
        'coordinate_system': 'Native assembled coordinates; X along wagon, Y across, Z above rail',
    }


def validate_stl(root, path, expected, print_file=False):
    mesh, record = mesh_readback(root, path)
    native_volume = expected['volume_mm3']
    record.update({
        'id': expected['id'], 'native_volume_mm3': native_volume,
        'relative_volume_error': abs(record['signed_volume_mm3']-native_volume)/native_volume,
        'expected_bbox_mm': expected['print_bbox_mm'] if print_file else expected['bbox_mm'],
        'mesh_settings': expected['meshing'], 'file_units': 'STL has no unit field; numeric coordinates are millimetres',
        'expected_triangles': expected['print_triangles'] if print_file else expected['assembled_triangles'],
        'expected_components': expected.get('solids', 1),
    })
    record['max_bbox_error_mm'] = max_delta(record['bbox_mm'], record['expected_bbox_mm'])
    record['bbox_tolerance_mm'] = MESH_BBOX_TOL_MM
    record['relative_volume_tolerance'] = MESH_VOLUME_REL_TOL
    record['minimum_z_required_mm'] = 0.0 if print_file else None
    good = (mesh_pass(record, expected.get('solids', 1)) and
            record['relative_volume_error'] < MESH_VOLUME_REL_TOL and
            record['max_bbox_error_mm'] < MESH_BBOX_TOL_MM and
            record['triangles'] == record['expected_triangles'] and
            (not print_file or abs(record['bbox_mm'][2]) < MESH_BBOX_TOL_MM))
    record['status'] = 'PASS' if good else 'FAIL'
    record['coordinate_system'] = 'Print-oriented, min X/Y/Z zero' if print_file else 'Native assembled coordinates'
    return mesh, record


def serialize_transform(yaw, tx, ty, tz=0.0):
    c, s = (1.0, 0.0) if yaw == 0 else (0.0, 1.0)
    # 3MF stores the transpose of a conventional column-vector 3x3 rotation,
    # followed by translation; these twelve entries follow the core format.
    values = [c, s, 0, -s, c, 0, 0, 0, 1, tx, ty, tz]
    return ' '.join(format(float(v), '.12g') for v in values)


def transform_point(point, text):
    t = [float(v) for v in text.split()]
    x, y, z = point
    return (t[0]*x+t[3]*y+t[6]*z+t[9],
            t[1]*x+t[4]*y+t[7]*z+t[10],
            t[2]*x+t[5]*y+t[8]*z+t[11])


def transformed_box(box, transform):
    points = [transform_point(p, transform) for p in itertools.product(
        (box[0], box[3]), (box[1], box[4]), (box[2], box[5]))]
    return vertices_bounds(points)


def pack_plates(rows, process):
    """Shelf-pack actual oriented STL bounds with explicit per-side allowances.

    The padded rectangle includes a support/brim reservation around each part.
    Its edge stays at least EDGE_MM from the printer boundary. Resin geometry
    is raised 6 mm in the 3MF; no supporting geometry is invented or supplied.
    """
    width, depth, height = BED[process]
    edge, margin = EDGE_MM[process], SUPPORT_MARGIN_MM[process]
    lift = SUPPORT_HEIGHT_ALLOWANCE[process]
    prepared = []
    for row in rows:
        b = row['actual_print_bbox_mm']
        sx, sy = b[3]-b[0], b[4]-b[1]
        yaw = 90 if sy > sx else 0
        w, h = (sy, sx) if yaw else (sx, sy)
        padded_w, padded_h = w+2*margin, h+2*margin
        if padded_w > width-2*edge or padded_h > depth-2*edge:
            raise ValueError('Part plus per-side support/brim allowance cannot fit the printer envelope: ' + row['id'])
        if b[5]-b[2]+lift > height:
            raise ValueError('Part plus proposed support-height allowance exceeds envelope: ' + row['id'])
        prepared.append((row, yaw, padded_w, padded_h))
    prepared.sort(key=lambda item: (-item[2], -item[3], item[0]['id']))
    plates, items = [], []
    x = y = edge
    shelf = 0.0
    for row, yaw, padded_w, padded_h in prepared:
        if x+padded_w > width-edge+1e-7:
            x, y, shelf = edge, y+shelf, 0.0
        if y+padded_h > depth-edge+1e-7:
            if items:
                plates.append(items)
            items = []
            x = y = edge
            shelf = 0.0
        local = transformed_box(row['actual_print_bbox_mm'], serialize_transform(yaw, 0, 0))
        t = serialize_transform(yaw, x+margin-local[0], y+margin-local[1], lift-local[2])
        items.append({'id': row['id'], 'stl': row['stl'], 'transform': t,
                      'yaw_degrees': yaw, 'bbox_mm': transformed_box(row['actual_print_bbox_mm'], t),
                      'reserved_footprint_xy_mm': [x, y, x+padded_w, y+padded_h],
                      'support_or_brim_margin_per_side_mm': margin,
                      'triangles': row['print_triangles'], 'volume_mm3': row['actual_print_volume_mm3'],
                      'source_mesh_status': row['stl_readback_status'], 'coupon': row.get('coupon', False),
                      'option': bool(row.get('option') or row.get('optional'))})
        x += padded_w
        shelf = max(shelf, padded_h)
    if items:
        plates.append(items)
    return plates


def write_3mf(root, path, items, process):
    """Vertices/faces come from actual delivered STL readback, never a repaired mesh."""
    model = ET.Element('{%s}model' % CORE_NS,
                       {'unit': 'millimeter', '{%s}lang' % XML_NS: 'en-GB'})
    for name, value in (
        ('Title', path.stem),
        ('Description', 'GEOMETRY ONLY; no supports, printer profile, exposure, layers or toolpaths. '
         + 'Printer envelope ' + ' x '.join(map(str, BED[process])) + ' mm. '
         + str(GAP_MM[process]) + ' mm TOTAL between geometry bounding boxes; '
         + str(EDGE_MM[process]) + ' mm per bed edge outside the reserved footprints. '
         + str(SUPPORT_MARGIN_MM[process]) + ' mm support/brim reservation PER SIDE of every part. '
         + str(SUPPORT_HEIGHT_ALLOWANCE[process]) + ' mm below-part support height reserved by lifting geometry; supports NOT supplied. '
         + 'Created by BR Plasmor OBA R01 export_plasmor.py; coordinates in millimetres.'),
    ):
        ET.SubElement(model, '{%s}metadata' % CORE_NS, {'name': name}).text = value
    resources = ET.SubElement(model, '{%s}resources' % CORE_NS)
    build = ET.SubElement(model, '{%s}build' % CORE_NS)
    for index, item in enumerate(items, 1):
        source = Mesh.Mesh(str(root/item['stl']))
        points, faces = source.Topology
        obj = ET.SubElement(resources, '{%s}object' % CORE_NS,
                            {'id': str(index), 'type': 'model', 'name': item['id']})
        mesh = ET.SubElement(obj, '{%s}mesh' % CORE_NS)
        vs = ET.SubElement(mesh, '{%s}vertices' % CORE_NS)
        fs = ET.SubElement(mesh, '{%s}triangles' % CORE_NS)
        for xyz in points:
            ET.SubElement(vs, '{%s}vertex' % CORE_NS,
                          dict(zip(('x', 'y', 'z'), (format(float(v), '.12g') for v in xyz))))
        for face in faces:
            ET.SubElement(fs, '{%s}triangle' % CORE_NS,
                          dict(zip(('v1', 'v2', 'v3'), map(str, face))))
        ET.SubElement(build, '{%s}item' % CORE_NS,
                      {'objectid': str(index), 'transform': item['transform']})
    types = b'''<?xml version="1.0" encoding="UTF-8"?><Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types"><Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/><Default Extension="model" ContentType="application/vnd.ms-package.3dmanufacturing-3dmodel+xml"/></Types>'''
    rels = b'''<?xml version="1.0" encoding="UTF-8"?><Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships"><Relationship Target="/3D/3dmodel.model" Id="rel0" Type="http://schemas.microsoft.com/3dmanufacturing/2013/01/3dmodel"/></Relationships>'''
    with zipfile.ZipFile(path, 'w', zipfile.ZIP_DEFLATED, compresslevel=6) as z:
        for member, payload in (('[Content_Types].xml', types), ('_rels/.rels', rels),
                                ('3D/3dmodel.model', ET.tostring(model, encoding='utf-8', xml_declaration=True))):
            info = zipfile.ZipInfo(member, date_time=(2026, 11, 27, 0, 0, 0))
            info.compress_type = zipfile.ZIP_DEFLATED
            z.writestr(info, payload)


def aabb_xy_gap(a, b):
    dx = max(a[0]-b[3], b[0]-a[3], 0)
    dy = max(a[1]-b[4], b[1]-a[4], 0)
    return math.hypot(dx, dy)


def verify_3mf(root, path, plate):
    """Inspect actual ZIP/XML then independently use the stock 3MF mesh reader."""
    problems = []
    with zipfile.ZipFile(path) as z:
        if z.testzip():
            problems.append('ZIP CRC check failed')
        required = {'[Content_Types].xml', '_rels/.rels', '3D/3dmodel.model'}
        if not required.issubset(z.namelist()):
            problems.append('Required 3MF package members missing')
        xml = ET.fromstring(z.read('3D/3dmodel.model'))
    if xml.attrib.get('unit') != 'millimeter':
        problems.append('3MF unit is not millimeter')
    objects = {o.attrib['id']: o for o in xml.findall('{%s}resources/{%s}object' % (CORE_NS, CORE_NS))}
    built = xml.findall('{%s}build/{%s}item' % (CORE_NS, CORE_NS))
    expected = {i['id']: i for i in plate['items']}
    if len(built) != len(expected) or len(objects) != len(expected):
        problems.append('Object/build count differs from expected part count')
    seen, records, boxes = set(), [], []
    total_triangles = 0
    volume_total = 0.0
    for instance in built:
        obj = objects[instance.attrib['objectid']]
        name = obj.attrib.get('name')
        if name not in expected or name in seen:
            problems.append('Unexpected or repeated object name: ' + str(name))
            continue
        seen.add(name)
        item = expected[name]
        points = [tuple(float(v.attrib[k]) for k in ('x', 'y', 'z')) for v in
                  obj.findall('{%s}mesh/{%s}vertices/{%s}vertex' % (CORE_NS, CORE_NS, CORE_NS))]
        faces = [tuple(int(f.attrib[k]) for k in ('v1', 'v2', 'v3')) for f in
                 obj.findall('{%s}mesh/{%s}triangles/{%s}triangle' % (CORE_NS, CORE_NS, CORE_NS))]
        index_good = all(len(set(f)) == 3 and min(f) >= 0 and max(f) < len(points) for f in faces)
        if not index_good:
            problems.append('Invalid triangle indices: ' + name)
            continue
        original = Mesh.Mesh(str(root/item['stl']))
        op, of = original.Topology
        same_faces = len(of) == len(faces) and all(tuple(a) == tuple(b) for a, b in zip(of, faces))
        coordinate_error = (max(abs(float(a[k])-b[k]) for a, b in zip(op, points) for k in range(3))
                            if len(op) == len(points) else float('inf'))
        t = instance.attrib.get('transform', '1 0 0 0 1 0 0 0 1 0 0 0')
        if len(t.split()) != 12:
            problems.append('Invalid transform length: ' + name)
            continue
        placed = [transform_point(p, t) for p in points]
        bb = vertices_bounds(placed)
        volume = signed_volume(points, faces)
        transform_error = max_delta([float(v) for v in t.split()],
                                    [float(v) for v in item['transform'].split()])
        good = (same_faces and coordinate_error < 1e-7 and transform_error < 1e-8 and
                max_delta(bb, item['bbox_mm']) < 1e-5 and
                abs(volume-item['volume_mm3']) < max(1e-6, item['volume_mm3']*1e-7) and
                item['source_mesh_status'] == 'PASS')
        if not good:
            problems.append('Object source-mesh or transformed-geometry comparison failed: ' + name)
        records.append({'id': name, 'status': 'PASS' if good else 'FAIL',
                        'vertices': len(points), 'triangles': len(faces),
                        'same_triangle_indices_as_stl': same_faces, 'max_vertex_error_mm': coordinate_error,
                        'transform': t, 'transformed_bbox_mm': bb, 'signed_volume_mm3': volume})
        boxes.append(bb)
        total_triangles += len(faces)
        volume_total += volume
    if seen != set(expected):
        problems.append('One or more expected parts missing')
    bed = plate['bed_mm']
    edge = plate['edge_allowance_per_side_mm']
    gap = plate['part_gap_total_mm']
    margin = plate['part_support_or_brim_margin_per_side_mm']
    lift = plate['support_height_allowance_mm']
    within = all(b[0] >= edge+margin-1e-5 and b[1] >= edge+margin-1e-5 and
                 abs(b[2]-lift) <= 1e-5 and b[3] <= bed[0]-edge-margin+1e-5 and
                 b[4] <= bed[1]-edge-margin+1e-5 and b[5] <= bed[2]+1e-5 for b in boxes)
    gaps = [aabb_xy_gap(a, b) for a, b in itertools.combinations(boxes, 2)]
    separation = all(g >= gap-1e-5 for g in gaps)
    if not within:
        problems.append('Envelope or edge/support allowance violated')
    if not separation:
        problems.append('Part footprints overlap or have less than the recorded total separation')
    report = {'file': rel(root, path), 'sha256': sha(path), 'units': xml.attrib.get('unit'),
              'xml_readback': 'PASS' if not problems else 'FAIL', 'xml_errors': problems,
              'objects': records, 'bed_mm': bed, 'edge_allowance_per_side_mm': edge,
              'part_support_or_brim_margin_per_side_mm': margin,
              'minimum_part_gap_total_mm': gap, 'observed_minimum_xy_aabb_gap_mm': min(gaps) if gaps else None,
              'support_height_allowance_mm': plate['support_height_allowance_mm'],
              'transformed_bounds_pass': within, 'nonoverlap_and_spacing_pass': separation,
              'scope': 'GEOMETRY ONLY; neither supported resin project nor Bambu slicer job'}
    try:
        mesh, native = mesh_readback(root, path)
        native['expected_components'] = len(expected)
        native['expected_triangles'] = total_triangles
        native['expected_stl_volume_mm3'] = volume_total
        native['volume_delta_mm3'] = native['signed_volume_mm3']-volume_total
        native['expected_bbox_mm'] = combined_bounds(boxes)
        native['max_bbox_error_mm'] = max_delta(native['bbox_mm'], native['expected_bbox_mm'])
        good = (mesh_pass(native, len(expected)) and native['triangles'] == total_triangles and
                abs(native['volume_delta_mm3']) <= max(0.02, abs(volume_total)*5e-5) and
                native['max_bbox_error_mm'] < MESH_BBOX_TOL_MM)
        native['status'] = 'PASS' if good else 'FAIL'
        del mesh
    except Exception as exc:
        message = str(exc)
        unsupported = any(s in message.lower() for s in ('unsupported', 'not supported', 'unknown file format'))
        native = {'status': 'NOT RUN' if unsupported else 'FAIL', 'exception': repr(exc),
                  'reason': 'Stock FreeCAD Mesh reader could not reopen this 3MF; XML readback is recorded separately.'}
    report['freecad_mesh_readback'] = native
    report['status'] = 'FAIL' if problems or native['status'] == 'FAIL' else 'PASS'
    return report


def reference_rows(doc, rows):
    # The explicit build manifest is authoritative. Never gather construction
    # primitives or presentation copies as extra manufacturing instances.
    return [dict(r, reference_kind='formed_wire' if r['id'].startswith('Wire_') else 'hardware', do_not_print=True)
            for r in rows if r.get('reference')]


def preflight(doc, manifest):
    errors = list(manifest.get('errors', []))
    for row in manifest['parts']:
        obj = doc.getObject(row['object_name'])
        if not obj or not hasattr(obj, 'Shape') or obj.Shape.isNull():
            errors.append({'id': row['id'], 'reason': 'Missing or null component definition'})
            continue
        shape = obj.Shape
        if not shape.isValid() or len(shape.Solids) != 1:
            errors.append({'id': row['id'], 'reason': 'Expected one valid native solid',
                           'valid': shape.isValid(), 'solids': len(shape.Solids)})
        if (max_delta(bounds(shape.optimalBoundingBox(False)), row['bbox']) > 1e-5 or
                abs(shape.Volume-row['volume_mm3']) > max(1e-5, abs(shape.Volume)*1e-7)):
            errors.append({'id': row['id'], 'reason': 'Native file differs from supplied build manifest'})
    for obj in doc.Objects:
        if 'Invalid' in obj.State or 'Error' in obj.State:
            errors.append({'object': obj.Name, 'state': list(obj.State), 'reason': obj.getStatusString()})
    return errors


def write_orientation_csv(root, rows):
    fields = ['id', 'process', 'coupon', 'option', 'rotation_axis_angle_degrees',
              'translation_mm', 'print_bbox_mm', 'orientation_reason', 'support_validation']
    with (root/'records/print_orientations.csv').open('w', newline='') as f:
        writer = csv.DictWriter(f, fieldnames=fields)
        writer.writeheader()
        for row in rows:
            writer.writerow({
                'id': row['id'], 'process': row['process'], 'coupon': row.get('coupon', False),
                'option': bool(row.get('option') or row.get('optional')),
                'rotation_axis_angle_degrees': json.dumps(row['print_rotation_axis_angle']),
                'translation_mm': json.dumps(row['print_translation_mm']),
                'print_bbox_mm': json.dumps(row['print_bbox_mm']),
                'orientation_reason': row['orientation_reason'], 'support_validation': 'NOT RUN',
            })


def export_assembly_step(source_document, rows, path):
    """Use transient exchange carriers to preserve labels and nested-link shapes.

    They exist only in a separate, unsaved in-memory document. The delivered
    FCStd remains the original native feature tree and is never rewritten here.
    This runtime omits App::Links in Part.export and crashes in Part.makeCompound.
    Exporting ordinary temporary exchange carriers avoids both observed faults.
    """
    temporary = App.newDocument('OBA_ExchangeExport')
    try:
        exported = []
        for row in rows:
            item = temporary.addObject('Part::Feature', row['id'])
            item.Label = row['id']
            item.Shape = source_document.getObject(row['object_name']).Shape.copy()
            exported.append(item)
        temporary.recompute()
        Part.export(exported, str(path))
    finally:
        App.closeDocument(temporary.Name)
        App.setActiveDocument(source_document.Name)


def export_all(root, doc, manifest, source_hashes, with_reference_step=False):
    for folder in ('exports/step/parts', 'exports/stl/resin', 'exports/stl/fdm',
                   'exports/assembled_mesh', 'exports/3mf', 'records'):
        (root/folder).mkdir(parents=True, exist_ok=True)
    exported = {'schema': 'OBA-export-manifest-1', 'project': 'BR Plasmor OBA R01',
                'started_utc': stamp(), 'units': 'millimetres', 'source_hashes': source_hashes,
                'pipeline_basis': 'Adapted from the inspected OTA Ex-VDA R01 exporter; identified BR OBA R01 geometry retained where independently compared.',
                'runtime': App.Version(), 'occ': Part.OCC_VERSION, 'meshing': MESH_SETTINGS,
                'step_method': ('Individual native source Shape.exportStep; labelled assembly export through '
                                'transient exchange carriers in a separate unsaved document. '
                                'This avoids observed nested-App::Link omission by Part.export and a '
                                'Part.makeCompound runtime crash. No carrier is saved in the native FCStd.'),
                'parts': [], 'references': [], 'steps': [], 'layouts': [],
                'limits': ['Requested deflection is a mesher target, not a measured global surface-error bound.',
                           'All print orientations and support allowances are proposals; supports/slicing/physical printing NOT RUN.',
                           'Reference hardware envelopes are DO NOT PRINT.',
                           'Digital readback tolerances test file fidelity, not physical manufacturing accuracy.']}
    rows = [r for r in manifest['parts'] if not r.get('reference')]
    for index, row in enumerate(rows, 1):
        print('EXPORT', index, '/', len(rows), row['id'], flush=True)
        obj = doc.getObject(row['object_name'])
        shape = obj.Shape.copy()
        process = row['process'].lower()
        settings = MESH_SETTINGS['fine'] if row['id'].startswith(('RG_Buffer_', 'RG_Suspension_')) else MESH_SETTINGS[process]
        data = dict(row, bbox_mm=bounds(shape.optimalBoundingBox(False)), volume_mm3=shape.Volume,
                    solids=len(shape.Solids), meshing=settings, do_not_print=False)
        assembled = root/'exports/assembled_mesh'/(row['id']+'.stl')
        am = mesher(shape, settings)
        am.write(str(assembled))
        data.update(assembled_stl=rel(root, assembled), path=rel(root, assembled), assembled_triangles=am.CountFacets)
        del am
        step = root/'exports/step/parts'/(row['id']+'.step')
        shape.exportStep(str(step))
        data['step'] = rel(root, step)
        data['step_sha256'] = sha(step)
        data['assembled_stl_sha256'] = sha(assembled)
        data['source_native_sha256'] = source_hashes['native_fcstd']
        data['source_manifest_sha256'] = source_hashes['build_manifest']
        print_shape, rotation, shift, reason = orient_shape(shape, row)
        stl = root/'exports/stl'/process/(row['id']+'.stl')
        pm = mesher(print_shape, settings)
        pm.write(str(stl))
        data.update(stl=rel(root, stl), print_triangles=pm.CountFacets,
                    print_bbox_mm=bounds(print_shape.optimalBoundingBox(False)),
                    print_rotation_axis_angle=rotation, print_translation_mm=shift,
                    orientation_reason=reason, support_validation='NOT RUN')
        del pm
        actual, check = validate_stl(root, stl, data, print_file=True)
        data.update(actual_print_bbox_mm=check['bbox_mm'], actual_print_volume_mm3=check['signed_volume_mm3'],
                    stl_readback_status=check['status'], stl_sha256=check['sha256'])
        del actual
        exported['parts'].append(data)
        save_json(root/'records/export_manifest.json', exported)
    refs = reference_rows(doc, manifest['parts'])
    for index, row in enumerate(refs, 1):
        print('REFERENCE MESH', index, '/', len(refs), row['id'], flush=True)
        obj = doc.getObject(row['object_name'])
        shape = obj.Shape.copy()
        settings = MESH_SETTINGS['fine'] if row['id'].startswith('HW_Wheelset_') else MESH_SETTINGS['reference']
        mesh = mesher(shape, settings)
        path = root/'exports/assembled_mesh'/(row['id']+'.stl')
        mesh.write(str(path))
        exported['references'].append(dict(row, assembled_stl=rel(root, path), path=rel(root, path),
            assembled_triangles=mesh.CountFacets, bbox_mm=bounds(shape.optimalBoundingBox(False)),
            volume_mm3=shape.Volume, solids=len(shape.Solids), meshing=settings))
        del mesh
    vehicle = [r for r in exported['parts'] if not r.get('coupon') and not r.get('option') and not r.get('optional')]
    path = root/'exports/step/BR_Plasmor_OBA_R01_Empty_Assembly.step'
    export_assembly_step(doc, vehicle, path)
    exported['steps'].append({'file': rel(root, path), 'ids': [r['id'] for r in vehicle],
                              'scope': 'Printable empty-wagon components only; no bought references, coupons or optional configurations'})
    if with_reference_step:
        hardware = [r for r in exported['references'] if r['reference_kind'] == 'hardware']
        path = root/'exports/step/BR_Plasmor_OBA_R01_Hardware_Reference_DO_NOT_PRINT.step'
        export_assembly_step(doc, hardware, path)
        exported['steps'].append({'file': rel(root, path), 'ids': [r['id'] for r in hardware],
                                  'scope': 'DO NOT PRINT: bought hardware envelopes only', 'reference': True})
        path = root/'exports/step/BR_Plasmor_OBA_R01_Complete_Assembly_With_References.step'
        complete = vehicle + exported['references']
        export_assembly_step(doc, complete, path)
        exported['steps'].append({'file': rel(root, path), 'ids': [r['id'] for r in complete],
                                  'scope': 'Complete display assembly, including unverified bought hardware and formed-wire envelopes. Reference bodies are not manufacturing parts.', 'reference': True})
    for process in ('resin', 'fdm'):
        plates = pack_plates([r for r in exported['parts'] if r['process'].lower() == process], process)
        for index, items in enumerate(plates, 1):
            name = 'BR_Plasmor_OBA_R01_%s_GeometryOnly_%02d.3mf' % (process.capitalize(), index)
            path = root/'exports/3mf'/name
            write_3mf(root, path, items, process)
            exported['layouts'].append({'file': rel(root, path), 'process': process,
                                        'bed_mm': list(BED[process]), 'items': items,
                                        'edge_allowance_per_side_mm': EDGE_MM[process],
                                        'part_gap_total_mm': GAP_MM[process],
                                        'part_support_or_brim_margin_per_side_mm': SUPPORT_MARGIN_MM[process],
                                        'support_height_allowance_mm': SUPPORT_HEIGHT_ALLOWANCE[process],
                                        'scope': 'GEOMETRY ONLY; no supports, slicer or machine settings'})
    write_orientation_csv(root, exported['parts'])
    sheet = doc.getObject('Parameters')
    paint_threshold = (float(sheet.DeckHeight)+float(sheet.JointClearance)+float(sheet.DoorHeight)*0.6
                       if sheet is not None else None)
    resolved_parameters = {}
    for parameter in manifest.get('parameters', []):
        try:
            value = getattr(sheet, parameter[0])
            resolved_parameters[parameter[0]] = float(value.Value if hasattr(value, 'Value') else value)
        except (AttributeError, TypeError, ValueError):
            pass
    render = {'schema': 'OBA-render-mesh-map-1', 'units': 'millimetres',
              'coordinates': 'Native assembled coordinates; X longitudinal, Y transverse, Z above rail',
              'parameters_mm_or_declared_unit': resolved_parameters,
              'configurations': manifest.get('configurations', []),
              'source_hashes': source_hashes,
              'note': 'All paths are actual source-feature meshes in assembled coordinates. Use coupon/option/reference flags. Reference meshes are DO NOT PRINT.',
              'paint_rules': {'plasmor_door_split': {
                  'method': 'Split appearance at an assembled-coordinate Z plane; geometry remains unchanged.',
                  'z_threshold_mm': paint_threshold, 'above_colour_rgb': [0.76, 0.27, 0.065],
                  'below_colour_rgb': [0.28, 0.32, 0.19],
                  'basis': '110535,15April1989; render colour approximations. Opposite side unobserved.'}},
              'parts': exported['parts'] + exported['references']}
    save_json(root/'exports/assembled_mesh/render_manifest.json', render)
    exported['finished_utc'] = stamp()
    save_json(root/'records/export_manifest.json', exported)
    return exported


def verify_all(root, doc, exported, source_hashes):
    report = {'schema': 'OBA-actual-export-readback-1', 'project': 'BR Plasmor OBA R01',
              'started_utc': stamp(), 'runtime': App.Version(), 'occ': Part.OCC_VERSION,
              'source_hashes': source_hashes, 'validator_sha256': sha(Path(__file__)),
              'stl': [], 'assembled_meshes': [], 'reference_meshes': [], 'step': [], 'three_mf': [],
              'errors': [], 'warnings': [],
              'scope': 'Actual delivered files reopened; no repair. Physical printing, support generation, slicing and running NOT RUN.'}
    def keep(kind, record):
        report[kind].append(record)
        if record['status'] == 'FAIL':
            report['errors'].append({'file': record['file'], 'reason': kind+' readback failed'})
        if kind == 'three_mf' and record['freecad_mesh_readback']['status'] == 'NOT RUN':
            report['warnings'].append({'file': record['file'], 'reason': '3MF native reader unavailable; actual XML inspection completed'})
        report['status'] = 'FAIL' if report['errors'] else 'PASS'
        save_json(root/'records/export_readback.json', report)
    all_rows = exported['parts'] + exported['references']
    lookup = {r['id']: r for r in all_rows}
    for index, row in enumerate(exported['parts'], 1):
        print('READBACK', index, '/', len(exported['parts']), row['id'], flush=True)
        for kind, filename, printing in (
                ('stl', row['stl'], True), ('assembled_meshes', row['assembled_stl'], False)):
            mesh, record = validate_stl(root, root/filename, row, print_file=printing)
            keep(kind, record)
            del mesh
        keep('step', step_readback(root, root/row['step'], [doc.getObject(row['object_name']).Shape]))
    for row in exported['references']:
        mesh, record = validate_stl(root, root/row['assembled_stl'], row)
        record['do_not_print'] = True
        record['reference_kind'] = row['reference_kind']
        record['manufacturing_acceptance'] = 'NOT APPLICABLE: reference envelope only'
        keep('reference_meshes', record)
        del mesh
    for item in exported['steps']:
        shapes = [doc.getObject(lookup[i]['object_name']).Shape for i in item['ids']]
        record = step_readback(root, root/item['file'], shapes)
        record['scope'] = item['scope']
        keep('step', record)
    for plate in exported['layouts']:
        print('3MF READBACK', plate['file'], flush=True)
        keep('three_mf', verify_3mf(root, root/plate['file'], plate))
    expected_ids = sorted(row['id'] for row in exported['parts'])
    actual_ids = sorted(item['id'] for plate in exported['layouts'] for item in plate['items'])
    quantities_match = expected_ids == actual_ids
    report['all_printable_instances_in_3mf'] = {
        'status': 'PASS' if quantities_match else 'FAIL',
        'expected_instances': len(expected_ids), 'actual_instances': len(actual_ids),
        'method': 'Compare the complete sorted instance-ID lists; linked copies are not deduplicated.'}
    if not quantities_match:
        report['errors'].append({'reason': '3MF layouts do not contain every printable manifest instance exactly once'})
    report['finished_utc'] = stamp()
    report['status'] = 'FAIL' if report['errors'] else 'PASS'
    save_json(root/'records/export_readback.json', report)
    return report


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument('--root', '--root-dir', dest='root_dir', type=Path, default=ROOT_DEFAULT, help='Output project root; defaults also locate native model and build manifest here.')
    ap.add_argument('--cad', type=Path)
    ap.add_argument('--manifest', type=Path)
    ap.add_argument('--phase', choices=('all', 'export', 'verify'), default='all')
    ap.add_argument('--reference-step', action='store_true', help='Also export a clearly named bought-hardware reference STEP')
    args = ap.parse_args()
    root = args.root_dir.resolve()
    (root/'records').mkdir(parents=True, exist_ok=True)
    native = (args.cad or root/'BR_Plasmor_OBA_R01.FCStd').resolve()
    manifest_path = (args.manifest or root/'records/build_manifest.json').resolve()
    hashes = {'native_fcstd': sha(native), 'build_manifest': sha(manifest_path)}
    doc = None
    result = None
    try:
        manifest = json.loads(manifest_path.read_text())
        if manifest.get('errors'):
            raise ValueError('Native build manifest records errors; finish the native correction before exporting.')
        doc = App.openDocument(str(native))
        doc.recompute()
        problems = preflight(doc, manifest)
        if problems:
            save_json(root/'records/export_preflight.json', {'status': 'FAIL', 'errors': problems})
            raise ValueError('Native preflight failed; no files exported. See export_preflight.json')
        save_json(root/'records/export_preflight.json', {'status': 'PASS', 'component_count': len(manifest['parts']),
            'method': 'Reopen/recompute, valid one-solid definitions, manifest dimension/volume comparison',
            'native_saved': False})
        if args.phase in ('all', 'export'):
            exported = export_all(root, doc, manifest, hashes, args.reference_step)
        else:
            exported = json.loads((root/'records/export_manifest.json').read_text())
            if exported['source_hashes'] != hashes:
                raise ValueError('Native FCStd or build manifest changed since exports; regenerate before verifying.')
        if args.phase in ('all', 'verify'):
            result = verify_all(root, doc, exported, hashes)
        else:
            result = {'status': 'NOT RUN', 'reason': 'Export-only phase requested; full file readback remains pending'}
    except Exception as exc:
        failure = {'status': 'FAIL', 'exception': repr(exc), 'traceback': traceback.format_exc(),
                   'source_hashes': hashes, 'timestamp_utc': stamp()}
        partial_path = root/'records/export_readback.json'
        if partial_path.exists():
            partial = json.loads(partial_path.read_text())
            if partial.get('source_hashes') == hashes:
                failure['partial_results_before_exception'] = partial
        save_json(root/'records/export_failure.json', failure)
        print(traceback.format_exc(), flush=True)
        result = failure
    finally:
        if doc:
            App.closeDocument(doc.Name)   # Deliberately never save the native master.
    preserved = hashes == {'native_fcstd': sha(native), 'build_manifest': sha(manifest_path)}
    result['native_and_build_manifest_preserved'] = 'PASS' if preserved else 'FAIL'
    if not preserved:
        result['status'] = 'FAIL'
    if args.phase != 'export' or result['status'] == 'FAIL':
        save_json(root/'records/export_readback.json', result)
    print(result['status'], 'actual export readback', flush=True)
    return 1 if result['status'] == 'FAIL' else 0


if __name__ == '__main__':
    code = main()
    sys.stdout.flush()
    sys.stderr.flush()
    # FreeCAD's embedded runtime can otherwise retain GUI teardown state.
    os._exit(code)
