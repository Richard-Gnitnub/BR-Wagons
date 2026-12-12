#!/usr/bin/env python3
"""Export native VGA solids, controlled meshes and geometry-only 3MF plates.

Routine model edits use the saved FCStd and FreeCAD recompute alone. This
script only refreshes interchange/print exports; it does not build or change
the native component definitions. Run with FreeCAD's Python environment.

Public API:
    export_model(doc, parts, coupons, root, print_rotations=None)
where parts/coupons map stable export names to native FreeCAD objects.

CLI:
    /usr/bin/python3 source/export_model.py --model CAD/VGA_Native_R03.FCStd --root .
The CLI reads only the PrintedComponents and FitCoupons group members.
"""
from __future__ import annotations

import argparse
from collections import Counter
import hashlib
import json
import math
from pathlib import Path
import re
import sys
import xml.etree.ElementTree as ET
from xml.sax.saxutils import escape, quoteattr
import zipfile

try:
    import FreeCAD as App
except ImportError:
    sys.path.append('/usr/lib/freecad/lib')
    import FreeCAD as App
import Part
import Mesh
import MeshPart

V = App.Vector
CORE = 'http://schemas.microsoft.com/3dmanufacturing/core/2015/02'
NS = {'m': CORE}
STANDARD_LINEAR_MM = .01
STANDARD_ANGULAR_DEG = 5.
FINE_LINEAR_MM = .005
FINE_ANGULAR_DEG = 2.
BUILD_X_MM = 200.
BUILD_Y_MM = 125.
BUILD_Z_MM = 235.
SUPPORT_RESERVE_MM = 5.
EDGE_MM = 2.
SEPARATION_MM = 2.
MODEL_ELEVATION_MM = 6.
TOP_MARGIN_MM = 2.


def sha(path):
    with Path(path).open('rb') as f:
        return hashlib.file_digest(f, 'sha256').hexdigest()


def write_json(path, data):
    Path(path).write_text(json.dumps(data, indent=2) + '\n')


def bounds(shape_or_mesh):
    b = shape_or_mesh.BoundBox
    return [[b.XMin, b.YMin, b.ZMin], [b.XMax, b.YMax, b.ZMax]]


def dimensions(bb):
    return [hi - lo for lo, hi in zip(bb[0], bb[1])]


def max_bound_difference(a, b):
    return max(abs(x-y) for aa, bb in zip(a, b) for x, y in zip(aa, bb))


def clean_name(name):
    value = re.sub(r'[^A-Za-z0-9_.-]+', '_', str(name)).strip('._')
    if not value:
        raise ValueError('Empty export name')
    return value


def shape_metrics(shape):
    return {'valid': bool(shape.isValid()), 'closed': bool(shape.isClosed()),
            'solid_count': len(shape.Solids), 'face_count': len(shape.Faces),
            'volume_mm3': shape.Volume, 'area_mm2': shape.Area,
            'bounds_mm': bounds(shape)}


def mesh_metrics(mesh):
    return {'points': mesh.CountPoints, 'triangles': mesh.CountFacets,
            'closed_solid': bool(mesh.isSolid()),
            'has_nonmanifolds': bool(mesh.hasNonManifolds()),
            'nonuniform_oriented_facets': int(mesh.countNonUniformOrientedFacets()),
            'connected_components': int(mesh.countComponents()),
            'volume_mm3': mesh.Volume, 'bounds_mm': bounds(mesh)}


def mesh_ok(metrics, expected_solids):
    return (metrics['closed_solid'] and not metrics['has_nonmanifolds']
            and metrics['nonuniform_oriented_facets'] == 0
            and metrics['connected_components'] == expected_solids
            and metrics['volume_mm3'] > 0)


def vector_xyz(vector):
    return [float(vector.x), float(vector.y), float(vector.z)]


def rotation_from_euler_xyz(values):
    """Fixed-axis rotations: X first, then Y, then Z; degrees explicitly."""
    if len(values) != 3:
        raise ValueError('PrintRotation must contain X, Y, Z angles in degrees')
    rx = App.Rotation(V(1, 0, 0), float(values[0]))
    ry = App.Rotation(V(0, 1, 0), float(values[1]))
    rz = App.Rotation(V(0, 0, 1), float(values[2]))
    return rz.multiply(ry).multiply(rx)


def print_rotation(name, obj, mapping=None):
    supplied = (mapping or {}).get(name)
    note = str(getattr(obj, 'PrintNote', ''))
    if isinstance(supplied, dict):
        note = supplied.get('note', note)
        supplied = supplied.get('rotation')
    if supplied is not None:
        if isinstance(supplied, (list, tuple)):
            return rotation_from_euler_xyz(supplied), note, 'explicit export mapping, fixed XYZ degrees'
        if hasattr(supplied, 'Q'):
            return supplied, note, 'explicit FreeCAD Rotation mapping'
        raise TypeError('Unsupported print rotation mapping for ' + name)
    raw = getattr(obj, 'PrintRotation', None)
    if raw:
        values = json.loads(str(raw))
        return rotation_from_euler_xyz(values), note, 'native PrintRotation property, fixed XYZ degrees'
    axis = str(getattr(obj, 'PrintAxis', '')).strip().upper().replace(' ', '')
    if axis:
        axes = {'X': (1,0,0), '+X': (1,0,0), 'X+': (1,0,0), '-X': (-1,0,0), 'X-': (-1,0,0),
                'Y': (0,1,0), '+Y': (0,1,0), 'Y+': (0,1,0), '-Y': (0,-1,0), 'Y-': (0,-1,0),
                'Z': (0,0,1), '+Z': (0,0,1), 'Z+': (0,0,1), '-Z': (0,0,-1), 'Z-': (0,0,-1)}
        if axis not in axes:
            raise ValueError(f'Unrecognised PrintAxis {axis!r} on {name}; use +X/-X/+Y/-Y/+Z/-Z')
        return App.Rotation(V(*axes[axis]), V(0,0,1)), note, 'native PrintAxis mapped upwards to print +Z'
    return App.Rotation(), note or 'As modelled, minimum Z moved to bed; inspect orientation before printing.', 'identity fallback'


def mesh_setting(name, obj):
    # Preserve the requested standard/fine policy. A bounded R03 probe showed
    # that optional uniform finer meshing exhausted the runtime before the
    # first panel was exported. Standard panel meshes remain explicit native
    # tessellations; their actual sections and fine-feature crops are reviewed.
    setting = str(getattr(obj, 'MeshQuality', '')).lower()
    fine = setting == 'fine' or (setting != 'standard' and any(k in name.lower() for k in ['buffer', 'spring', 'suspension']))
    if fine:
        return FINE_LINEAR_MM, FINE_ANGULAR_DEG, 'Fine requested curve/interface export: buffer, suspension or bearing/buffer-bore coupon'
    return STANDARD_LINEAR_MM, STANDARD_ANGULAR_DEG, 'Requested standard export. Detail/comparison coupons use the same meshing policy as the wagon panels.'


def export_component(name, obj, root, print_rotations=None, assembly_part=True):
    name = clean_name(name)
    shape = Part.getShape(obj, transform=True).copy()
    expected = int(getattr(obj, 'ExpectedSolids', 1))
    if shape.isNull():
        raise ValueError('Null printable shape: ' + name)
    sm = shape_metrics(shape)
    if not (sm['valid'] and sm['closed'] and sm['volume_mm3'] > 0 and sm['solid_count'] == expected):
        raise ValueError(f'Invalid native printable component {name}: {sm}')
    linear, degrees, quality_note = mesh_setting(name, obj)
    radians = math.radians(degrees)
    print('  MESH', name, linear, 'mm', degrees, 'degrees absolute', flush=True)
    mesh = MeshPart.meshFromShape(Shape=shape, LinearDeflection=linear,
                                  AngularDeflection=radians, Relative=False)
    print('  MESHED', name, mesh.CountFacets, 'facets', flush=True)
    native_mesh = mesh_metrics(mesh)
    if not mesh_ok(native_mesh, expected):
        raise ValueError(f'Native meshing produced an invalid printable mesh {name}: {native_mesh}')
    asm = root / 'exports/assembly' / (name + '.stl')
    mesh.write(str(asm))
    rotation, note, rotation_basis = print_rotation(name, obj, print_rotations)
    pm = Mesh.Mesh(mesh)
    pm.transform(App.Placement(V(), rotation).toMatrix())
    b = pm.BoundBox
    shift = V(-b.XMin, -b.YMin, -b.ZMin)
    pm.transform(App.Placement(shift, App.Rotation()).toMatrix())
    printable = root / 'exports/print' / (name + '.stl')
    pm.write(str(printable))
    # Genuine STL file reads, independently reconstructed by FreeCAD Mesh.
    asm_back = Mesh.Mesh(str(asm))
    print_back = Mesh.Mesh(str(printable))
    am, mm = mesh_metrics(asm_back), mesh_metrics(print_back)
    stl_check = {
        'assembly': am, 'print': mm,
        'assembly_facet_count_matches_export': am['triangles'] == native_mesh['triangles'],
        'print_facet_count_matches_export': mm['triangles'] == native_mesh['triangles'],
        'assembly_stl_bounds_delta_mm': max_bound_difference(bounds(mesh), am['bounds_mm']),
        'print_stl_bounds_delta_mm': max_bound_difference(bounds(pm), mm['bounds_mm']),
        'numeric_roundtrip_bound_tolerance_mm': .00003,
    }
    stl_check['pass'] = bool(mesh_ok(am, expected) and mesh_ok(mm, expected)
        and stl_check['assembly_facet_count_matches_export'] and stl_check['print_facet_count_matches_export']
        and stl_check['assembly_stl_bounds_delta_mm'] <= .00003
        and stl_check['print_stl_bounds_delta_mm'] <= .00003)
    step = root / 'exports/step' / (name + '.step')
    shape.exportStep(str(step))
    step_back = Part.read(str(step))
    spm = shape_metrics(step_back)
    step_check = {'native': sm, 'reimported': spm,
        'volume_difference_mm3': abs(spm['volume_mm3'] - sm['volume_mm3']),
        'maximum_bounds_difference_mm': max_bound_difference(sm['bounds_mm'], spm['bounds_mm']),
        'volume_tolerance_mm3': max(.001, abs(sm['volume_mm3']) * 1e-6),
        'bounds_tolerance_mm': .005,
        'method': 'Actual STEP export and Part.read reimport. Volume/bounds are diagnostics, not a complete surface-equivalence proof.'}
    step_check['pass'] = bool(spm['valid'] and spm['closed'] and spm['solid_count'] == expected
        and step_check['volume_difference_mm3'] <= step_check['volume_tolerance_mm3']
        and step_check['maximum_bounds_difference_mm'] <= step_check['bounds_tolerance_mm'])
    bb = mm['bounds_mm']; ext = dimensions(bb)
    fits = (ext[0] + 2*SUPPORT_RESERVE_MM + 2*EDGE_MM <= BUILD_X_MM
            and ext[1] + 2*SUPPORT_RESERVE_MM + 2*EDGE_MM <= BUILD_Y_MM
            and ext[2] + MODEL_ELEVATION_MM + TOP_MARGIN_MM <= BUILD_Z_MM)
    row = {'name': name, 'object_name': obj.Name, 'label': obj.Label, 'native_type': obj.TypeId,
        'assembly_part': assembly_part, 'expected_solids': expected, 'native_metrics': sm,
        'volume_mm3': sm['volume_mm3'], 'assembly_bounds_mm': sm['bounds_mm'],
        'print_bounds_mm': bb, 'print_extents_mm': ext,
        'print_rotation_quaternion_xyzw': list(rotation.Q),
        'print_translation_mm': vector_xyz(shift), 'print_rotation_basis': rotation_basis,
        'print_note': note,
        'assembly_stl': str(asm.relative_to(root)), 'print_stl': str(printable.relative_to(root)),
        'step': str(step.relative_to(root)), 'assembly_sha256': sha(asm), 'print_sha256': sha(printable),
        'step_sha256': sha(step), 'facets': mm['triangles'], 'vertices': mm['points'],
        'mesh_settings': {'linear_deflection_mm': linear, 'angular_deflection_degrees': degrees,
            'angular_deflection_radians': radians, 'relative': False, 'note': quality_note,
            'interpretation': 'Requested meshing tolerances; maximum surface deviation has not been measured.'},
        'fits_form_studio_1_reserved_envelope': bool(fits),
        'reimport_checks': {'stl': stl_check, 'step': step_check},
        'scope': 'Digital CAD/mesh interchange only; no physical print/fit/running claim.'}
    row['export_checks_passed'] = stl_check['pass'] and step_check['pass'] and bool(fits)
    return row, shape


def pack_plates(rows):
    """Conservative layout with independent support-placement reserves; no supports generated."""
    ordered = sorted(rows, key=lambda r: (-r['print_extents_mm'][1], -r['print_extents_mm'][0], r['name']))
    plates = []
    for row in ordered:
        w, h, z = row['print_extents_mm']
        if not row['fits_form_studio_1_reserved_envelope']:
            raise ValueError(f'{row["name"]} does not fit the reserved Form Studio 1 layout volume')
        rw, rh = w + 2*SUPPORT_RESERVE_MM + SEPARATION_MM, h + 2*SUPPORT_RESERVE_MM + SEPARATION_MM
        placed = False
        for plate in plates:
            for shelf in plate['shelves']:
                if rh <= shelf['height'] + 1e-8 and shelf['x'] + rw <= BUILD_X_MM - EDGE_MM + SEPARATION_MM:
                    placement = (shelf['x'] + SUPPORT_RESERVE_MM, shelf['y'] + SUPPORT_RESERVE_MM, MODEL_ELEVATION_MM)
                    shelf['x'] += rw; placed = True
                    plate['parts'].append({'row': row, 'translation': placement}); break
            if placed: break
            yy = EDGE_MM + sum(s['height'] for s in plate['shelves'])
            if yy + rh <= BUILD_Y_MM - EDGE_MM + SEPARATION_MM:
                plate['shelves'].append({'x': EDGE_MM + rw, 'y': yy, 'height': rh})
                plate['parts'].append({'row': row, 'translation': (EDGE_MM + SUPPORT_RESERVE_MM, yy + SUPPORT_RESERVE_MM, MODEL_ELEVATION_MM)})
                placed = True; break
        if not placed:
            plates.append({'parts': [{'row': row, 'translation': (EDGE_MM + SUPPORT_RESERVE_MM, EDGE_MM + SUPPORT_RESERVE_MM, MODEL_ELEVATION_MM)}],
                'shelves': [{'x': EDGE_MM + rw, 'y': EDGE_MM, 'height': rh}]})
    return plates


def n(value):
    return format(float(value), '.17g')


def model_xml(plate, root):
    """Yield XML using the coordinates read back from the delivered binary STL."""
    yield '<?xml version="1.0" encoding="UTF-8"?>\n'
    yield f'<model unit="millimeter" xml:lang="en-GB" xmlns="{CORE}">\n'
    yield '<metadata name="Application">VGA native FreeCAD export</metadata>\n'
    yield '<metadata name="Description">Geometry-only resin-candidate layout for a 200 x 125 x 235 mm build envelope. Five-millimetre lateral support reserves and six-millimetre elevation are planning allowances only. Select the exact Form Studio 1 resin profile and generate/review supports in PreForm. No supports, exposure settings or printer job included.</metadata>\n'
    yield '<resources>\n'
    for i, item in enumerate(plate['parts'], 1):
        row = item['row']; mesh = Mesh.Mesh(str(root / row['print_stl']))
        points, facets = mesh.Topology
        yield f'<object id="{i}" type="model" name={quoteattr(row["name"])}><mesh><vertices>\n'
        for v in points:
            yield f'<vertex x="{n(v.x)}" y="{n(v.y)}" z="{n(v.z)}"/>\n'
        yield '</vertices><triangles>\n'
        for a, b, c in facets:
            yield f'<triangle v1="{a}" v2="{b}" v3="{c}"/>\n'
        yield '</triangles></mesh></object>\n'
    yield '</resources><build>\n'
    for i, item in enumerate(plate['parts'], 1):
        x, y, z = item['translation']
        # 3MF transform order: 3x3 row-major rotation followed by XYZ translation.
        yield f'<item objectid="{i}" transform="1 0 0 0 1 0 0 0 1 {n(x)} {n(y)} {n(z)}"/>\n'
    yield '</build></model>\n'


def write_3mf(path, plate, root):
    types = '<?xml version="1.0" encoding="UTF-8"?><Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types"><Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/><Default Extension="model" ContentType="application/vnd.ms-package.3dmanufacturing-3dmodel+xml"/></Types>'
    rels = '<?xml version="1.0" encoding="UTF-8"?><Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships"><Relationship Target="/3D/3dmodel.model" Id="rel0" Type="http://schemas.microsoft.com/3dmanufacturing/2013/01/3dmodel"/></Relationships>'
    with zipfile.ZipFile(path, 'w', compression=zipfile.ZIP_DEFLATED, compresslevel=6) as z:
        z.writestr('[Content_Types].xml', types); z.writestr('_rels/.rels', rels)
        with z.open('3D/3dmodel.model', 'w') as stream:
            for text in model_xml(plate, root):
                stream.write(text.encode('utf-8'))


def read_3mf_check(path, plate, root):
    """Read the actual ZIP/XML and reconstruct every mesh; do not trust writer counts."""
    with zipfile.ZipFile(path) as z:
        data = ET.fromstring(z.read('3D/3dmodel.model'))
        contents = z.namelist()
    resources = data.findall('m:resources/m:object', NS)
    build = data.findall('m:build/m:item', NS)
    result = {'file': str(path.relative_to(root)), 'sha256': sha(path),
        'unit': data.get('unit'), 'package_members': contents,
        'object_count': len(resources), 'build_count': len(build), 'parts': [],
        'geometry_only': not any('gcode' in s.lower() for s in contents)}
    by_id = {r.get('id'): r for r in resources}
    for index, item in enumerate(build):
        src = plate['parts'][index]; row = src['row']; obj = by_id[item.get('objectid')]
        vv = obj.findall('m:mesh/m:vertices/m:vertex', NS)
        ff = obj.findall('m:mesh/m:triangles/m:triangle', NS)
        points = [V(float(v.get('x')), float(v.get('y')), float(v.get('z'))) for v in vv]
        faces = [(int(f.get('v1')), int(f.get('v2')), int(f.get('v3'))) for f in ff]
        m = Mesh.Mesh((points, faces)); metrics = mesh_metrics(m)
        stl = Mesh.Mesh(str(root / row['print_stl'])); sv, sf = stl.Topology
        exact_coords = len(sv) == len(points) and all(a.x == b.x and a.y == b.y and a.z == b.z for a,b in zip(sv, points))
        exact_faces = list(sf) == faces
        transform = [float(v) for v in item.get('transform', '').split()]
        translation = transform[9:12] if len(transform) == 12 else None
        identity_rotation = len(transform) == 12 and transform[:9] == [1.,0.,0.,0.,1.,0.,0.,0.,1.]
        matches_placement = translation == list(src['translation'])
        box = bounds(m)
        placed = [[v+t for v,t in zip(end, translation)] for end in box] if translation else None
        bedfit = bool(placed and all(v-SUPPORT_RESERVE_MM >= EDGE_MM-1e-5 for v in placed[0][:2])
            and placed[1][0]+SUPPORT_RESERVE_MM <= BUILD_X_MM-EDGE_MM+1e-5
            and placed[1][1]+SUPPORT_RESERVE_MM <= BUILD_Y_MM-EDGE_MM+1e-5
            and abs(placed[0][2]-MODEL_ELEVATION_MM) < .00003
            and placed[1][2]+TOP_MARGIN_MM <= BUILD_Z_MM)
        result['parts'].append({'name': row['name'], 'stl_sha256': row['print_sha256'],
            'vertex_count': len(points), 'triangle_count': len(faces),
            'coordinates_exactly_equal_to_delivered_stl': exact_coords,
            'triangle_indices_exactly_equal_to_delivered_stl': exact_faces,
            'reconstructed_mesh': metrics, 'identity_build_rotation': identity_rotation,
            'build_translation_mm': translation, 'translation_matches_layout': matches_placement,
            'placed_bounds_mm': placed, 'within_reserved_form_studio_1_envelope': bedfit,
            'pass': bool(exact_coords and exact_faces and identity_rotation and matches_placement and bedfit and mesh_ok(metrics, row['expected_solids']))})
    reserve_pairs = []
    for i, first in enumerate(result['parts']):
        for second in result['parts'][i+1:]:
            a, b = first['placed_bounds_mm'], second['placed_bounds_mm']
            # Expanded AABBs reserve lateral space for supports. This check
            # independently reads the 3MF placements; it does not generate or
            # certify any support footprint.
            xgap = max(b[0][0]-a[1][0], a[0][0]-b[1][0])-2*SUPPORT_RESERVE_MM
            ygap = max(b[0][1]-a[1][1], a[0][1]-b[1][1])-2*SUPPORT_RESERVE_MM
            reserve_pairs.append({'parts': [first['name'], second['name']],
                'separating_axis_gap_mm': max(xgap, ygap),
                'pass': max(xgap, ygap) >= SEPARATION_MM-1e-5})
    result['support_reserve_pair_checks'] = reserve_pairs
    result['pass'] = bool(data.get('unit') == 'millimeter' and len(resources) == len(plate['parts'])
        and len(build) == len(plate['parts']) and result['geometry_only'] and all(p['pass'] for p in result['parts'])
        and all(p['pass'] for p in reserve_pairs))
    result['scope'] = 'Actual package ZIP/XML read and mesh reconstruction. Confirm actual application import separately; this does not claim PreForm import or Form Studio 1 process qualification.'
    return result


def document_core_hash(path):
    """Hash native data excluding GUI appearance/thumbnail members."""
    if not path or not Path(path).is_file():
        return None
    with zipfile.ZipFile(path) as z:
        gui_files = set()
        if 'GuiDocument.xml' in z.namelist():
            g = ET.fromstring(z.read('GuiDocument.xml'))
            gui_files = {o.get('file') for o in g.iter() if o.get('file')}
        names = sorted(n for n in z.namelist() if n != 'GuiDocument.xml' and n not in gui_files and not n.startswith('thumbnails/'))
        h = hashlib.sha256()
        for name in names:
            data = z.read(name)
            h.update(name.encode() + b'\0' + len(data).to_bytes(8, 'little') + data)
    return {'sha256': h.hexdigest(), 'members': len(names), 'definition': 'Sorted native ZIP member names + NUL + little-endian uint64 length + bytes, excluding GUI/thumbnail payloads.'}


def export_model(doc, parts, coupons, root, print_rotations=None):
    root = Path(root).resolve()
    for sub in ['CAD', 'exports/assembly', 'exports/print', 'exports/step', 'exports/plates', 'validation']:
        (root/sub).mkdir(parents=True, exist_ok=True)
    if not isinstance(parts, dict) or not isinstance(coupons, dict):
        raise TypeError('parts and coupons must map export name to native object')
    names = [clean_name(n) for n in list(parts) + list(coupons)]
    if len(set(names)) != len(names):
        raise ValueError('Export names collide after filename sanitisation')
    doc.recompute()
    errors = [{'name': o.Name, 'state': list(o.State)} for o in doc.Objects if any(s in ('Error', 'Invalid') for s in o.State)]
    if errors:
        write_json(root/'validation/export_failure.json', {'document_errors': errors})
        raise RuntimeError('Native document errors; exports stopped')
    original_file = str(doc.FileName) if doc.FileName else None
    original_sha = sha(original_file) if original_file and Path(original_file).is_file() else None
    rows=[]; coupon_rows=[]; shapes=[]
    for name, obj in parts.items():
        print('EXPORT',name,flush=True)
        row, shape = export_component(name, obj, root, print_rotations, True)
        rows.append(row); shapes.append(shape)
    for name, obj in coupons.items():
        print('EXPORT COUPON',name,flush=True)
        row, unused = export_component(name, obj, root, print_rotations, False)
        coupon_rows.append(row)
    assembled_step=root/'CAD/VGA_R03_Assembly.step'
    compound=Part.Compound(shapes); compound.exportStep(str(assembled_step))
    back=Part.read(str(assembled_step))
    totals=[shape_metrics(compound),shape_metrics(back)]
    astep={'file':str(assembled_step.relative_to(root)),'sha256':sha(assembled_step),
        'source':totals[0],'reimported':totals[1],
        'volume_difference_mm3':abs(totals[0]['volume_mm3']-totals[1]['volume_mm3']),
        'maximum_bounds_difference_mm':max_bound_difference(totals[0]['bounds_mm'],totals[1]['bounds_mm']),
        'expected_solids':sum(r['expected_solids'] for r in rows),
        'references_and_coupons_excluded':True}
    astep['pass']=bool(totals[1]['valid'] and totals[1]['solid_count']==astep['expected_solids']
        and astep['maximum_bounds_difference_mm']<=.005
        and astep['volume_difference_mm3']<=max(.005,abs(totals[0]['volume_mm3'])*1e-6))
    plate_checks=[]
    for index,plate in enumerate(pack_plates(rows+coupon_rows),1):
        p=root/'exports/plates'/f'VGA_R03_Plate_{index:02d}_Geometry_Only.3mf'
        write_3mf(p,plate,root);plate_checks.append(read_3mf_check(p,plate,root))
    manifest={'revision':'VGA R03','units':'millimetres','scale':76.2,
        'datum':'X longitudinal, Y transverse; Z=0 railhead for assembly. Individual print STLs use documented candidate rotations and minimum XYZ=0. Geometry-only layouts elevate models by 6 mm for provisional supports; supports are not generated.',
        'native_source_file':original_file,'native_source_sha256':original_sha,
        'native_core_hash':document_core_hash(original_file),
        'freecad_version':list(App.Version()),'occt_version':Part.OCC_VERSION,
        'parts':rows,'fit_coupons':coupon_rows,'assembled_step':astep,'plates':plate_checks,
        'settings':{'standard_absolute_linear_mm':STANDARD_LINEAR_MM,'standard_angular_degrees':STANDARD_ANGULAR_DEG,
            'fine_absolute_linear_mm':FINE_LINEAR_MM,'fine_angular_degrees':FINE_ANGULAR_DEG,
            'relative_surface_deviation':False,'angular_conversion':'math.radians(degrees)',
            'meshing_tolerance_status':'Requested values; no maximum deviation measurement is claimed.',
            'uniform_fine_export_for_all_parts':False,
            'component_policy':'Standard for panels, roof, ends, structural parts and panel/comparison coupons; fine for buffers, suspension and the bearing/buffer bore coupon. Actual row settings govern.',
            'resource_adjustment_evidence':'validation/meshing_policy.json'},
        'resin_layout':{'printer_target':'Form Studio 1','build_volume_mm':[BUILD_X_MM,BUILD_Y_MM,BUILD_Z_MM],
            'lateral_support_reserve_mm':SUPPORT_RESERVE_MM,'bed_edge_margin_mm':EDGE_MM,
            'model_elevation_mm':MODEL_ELEVATION_MM,'top_margin_mm':TOP_MARGIN_MM,'reserved_component_separation_mm':SEPARATION_MM,
            'supports_generated':False,'preform_job_generated':False,
            'scope':'Envelope planning only. Actual support footprints, orientation, cupping/drainage and resin-profile settings require PreForm review.'},
        'scope':'Exports from selected reconstructed native components only; reference wheels/buffers/meshes are excluded unless explicitly in PrintedComponents.',
        'all_export_checks_passed':all(r['export_checks_passed'] for r in rows+coupon_rows) and astep['pass'] and all(p['pass'] for p in plate_checks)}
    write_json(root/'parts_manifest.json',manifest)
    write_json(root/'validation/export_roundtrip.json',{
        'native_source_sha256':original_sha,'input_fcstd_unchanged':original_sha==sha(original_file) if original_sha else None,
        'parts':[{'name':r['name'],'stl':r['reimport_checks']['stl'],'step':r['reimport_checks']['step'],'pass':r['export_checks_passed']} for r in rows+coupon_rows],
        'assembled_step':astep,'plates':plate_checks,'pass':manifest['all_export_checks_passed']})
    print(json.dumps({'assembly_parts':len(rows),'fit_coupons':len(coupon_rows),'plates':len(plate_checks),
        'triangles':sum(r['facets'] for r in rows+coupon_rows),'export_checks_passed':manifest['all_export_checks_passed']},indent=2),flush=True)
    if not manifest['all_export_checks_passed']:
        raise RuntimeError('One or more export/reimport checks failed; inspect validation/export_roundtrip.json')
    return manifest


def group_parts(doc, name):
    group=doc.getObject(name)
    if group is None:
        return {}
    return {str(getattr(o,'PrintPartID',getattr(o,'ExportName',o.Name))):o for o in group.Group}


def main():
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument('--model',type=Path,required=True)
    ap.add_argument('--root',type=Path,required=True)
    ap.add_argument('--parts-group',default='PrintedComponents')
    ap.add_argument('--coupons-group',default='FitCoupons')
    args=ap.parse_args()
    doc=App.openDocument(str(args.model.resolve()))
    try:
        parts=group_parts(doc,args.parts_group);coupons=group_parts(doc,args.coupons_group)
        if not parts:raise ValueError('No components found in '+args.parts_group)
        export_model(doc,parts,coupons,args.root)
    finally:
        App.closeDocument(doc.Name)


if __name__=='__main__':
    main()
