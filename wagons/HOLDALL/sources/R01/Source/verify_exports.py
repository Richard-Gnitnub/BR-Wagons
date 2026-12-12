"""Read back the delivered R01 STEP, STL and 3MF files without repairing them.

Run after export_holdall.py. Geometry layouts are inspected as separated meshes
and printer-envelope arrangements; they are not qualified slicer jobs.
FreeCAD must be imported before Mesh in this runtime.
"""
from pathlib import Path
import os, sys, json, math, hashlib, zipfile, time, itertools
from collections import Counter
import xml.etree.ElementTree as ET

os.environ.setdefault('UCX_VFS_ENABLE', 'n')
sys.path.insert(0, '/usr/lib/freecad-python3/lib')
import FreeCAD as App
import Part, Mesh

ROOT = Path(__file__).resolve().parents[1]
NS = {'m': 'http://schemas.microsoft.com/3dmanufacturing/core/2015/02'}
BOUND_KEYS = ('XMin', 'YMin', 'ZMin', 'XMax', 'YMax', 'ZMax')


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def bounds(item, analytic=False):
    b = item.optimalBoundingBox(False, False) if analytic else item.BoundBox
    return [getattr(b, k) for k in BOUND_KEYS]


def max_delta(a, b):
    return max(abs(x-y) for x, y in zip(a, b))


def topology_checks(vertices, facets):
    """Independent indexed-face checks; no welding or mesh mutation."""
    edges = {}
    parent = list(range(len(facets)))
    duplicate = Counter()
    bad_indices = degenerate = nonfinite = 0
    def find(i):
        while parent[i] != i:
            parent[i] = parent[parent[i]]
            i = parent[i]
        return i
    def join(a, b):
        a, b = find(a), find(b)
        if a != b:
            parent[a] = b
    for v in vertices:
        if not all(math.isfinite(float(x)) for x in v):
            nonfinite += 1
    for fi, face in enumerate(facets):
        if len(face) != 3 or any(i < 0 or i >= len(vertices) for i in face):
            bad_indices += 1
            continue
        duplicate[tuple(sorted(face))] += 1
        a, b, c = [vertices[i] for i in face]
        u = [b[k]-a[k] for k in range(3)]
        v = [c[k]-a[k] for k in range(3)]
        cross = (u[1]*v[2]-u[2]*v[1], u[2]*v[0]-u[0]*v[2], u[0]*v[1]-u[1]*v[0])
        if len(set(face)) < 3 or sum(x*x for x in cross) <= 1e-28:
            degenerate += 1
        for a, b in ((face[0], face[1]), (face[1], face[2]), (face[2], face[0])):
            key = (min(a, b), max(a, b))
            direction = 1 if a < b else -1
            if key in edges:
                row = edges[key]
                join(fi, row[2])
                row[0] += 1
                row[1] += direction
            else:
                edges[key] = [1, direction, fi]
    boundary = sum(v[0] == 1 for v in edges.values())
    nonmanifold = sum(v[0] > 2 for v in edges.values())
    orientation = sum(v[0] == 2 and v[1] != 0 for v in edges.values())
    duplicates = sum(n-1 for n in duplicate.values() if n > 1)
    components = len({find(i) for i in range(len(facets))}) if facets else 0
    passed = bool(facets) and not any((bad_indices, nonfinite, degenerate, duplicates, boundary, nonmanifold, orientation))
    return {'vertices':len(vertices), 'triangles':len(facets), 'edge_connected_components':components,
            'invalid_indices':bad_indices, 'nonfinite_vertices':nonfinite, 'degenerate_faces':degenerate,
            'duplicate_faces':duplicates, 'boundary_edges':boundary, 'nonmanifold_edges':nonmanifold,
            'inconsistently_oriented_edges':orientation, 'status':'PASS' if passed else 'FAIL'}


def stable_mesh_volume(vertices, facets):
    # Centre coordinates before summation. Mesh.Volume accumulates cancellation
    # error for tiny fittings far from the datum; decoded vertices are unchanged.
    origin=[sum(float(v[k]) for v in vertices)/len(vertices) for k in range(3)]
    terms=[]
    for face in facets:
        a,b,c=[[float(vertices[i][k])-origin[k] for k in range(3)] for i in face]
        terms.append((a[0]*(b[1]*c[2]-b[2]*c[1])+a[1]*(b[2]*c[0]-b[0]*c[2])+a[2]*(b[0]*c[1]-b[1]*c[0]))/6)
    return math.fsum(terms)


def mesh_checks(path, expected_shape=None, expected_components=1, linear=.01):
    mesh = Mesh.Mesh(str(path))
    vertices, faces = mesh.Topology
    topology = topology_checks([tuple(v) for v in vertices], faces)
    stable_volume = stable_mesh_volume(vertices, faces)
    native = {'solid':bool(mesh.isSolid()), 'components':int(mesh.countComponents()),
              'invalid_points':bool(mesh.hasInvalidPoints()), 'invalid_neighbourhood':bool(mesh.hasInvalidNeighbourhood()),
              'nonmanifolds':bool(mesh.hasNonManifolds()), 'self_intersections':bool(mesh.hasSelfIntersections())}
    result = {'file':str(path.relative_to(ROOT)), 'sha256':sha(path), 'readback':'PASS',
              'bounds_mm':bounds(mesh), 'volume_mm3':stable_volume, 'freecad_reported_volume_mm3':mesh.Volume, 'volume_method':'Centred double-precision signed tetrahedron sum using actual decoded vertices; no mesh alteration.', 'topology':topology,
              'freecad_mesh_checks':native, 'expected_components':expected_components}
    passed = topology['status'] == 'PASS' and topology['edge_connected_components'] == expected_components
    passed &= native['solid'] and native['components'] == expected_components and stable_volume > 0
    passed &= not any(native[k] for k in ('invalid_points','invalid_neighbourhood','nonmanifolds','self_intersections'))
    if expected_shape is not None:
        target = bounds(expected_shape, True)
        delta = max_delta(result['bounds_mm'], target)
        volume_error = abs(stable_volume-expected_shape.Volume)
        relative = volume_error/max(abs(expected_shape.Volume), 1e-12)
        tolerance = linear + .00005  # native tessellation limit plus STL single-precision allowance
        result['source_comparison'] = {'source_bounds_mm':target, 'maximum_bound_delta_mm':delta,
            'bound_tolerance_mm':tolerance, 'absolute_volume_delta_mm3':volume_error,
            'relative_volume_delta':relative, 'relative_volume_tolerance':.005,
            'scope':'Rigidly oriented native source versus actual decoded mesh; bounds and volume, not exhaustive Hausdorff distance.'}
        passed &= delta <= tolerance and relative <= .005
    result['status'] = 'PASS' if passed else 'FAIL'
    return result


def step_checks(path, shapes):
    received = Part.read(str(path))
    solids = received.Solids
    text = path.read_text(errors='replace')
    mm_units = 'SI_UNIT(.MILLI.,.METRE.)' in ''.join(text.split())
    source_boxes = [bounds(s, True) for s in shapes]
    target_bounds = [min(b[k] for b in source_boxes) for k in range(3)] + [max(b[k] for b in source_boxes) for k in range(3,6)]
    target_volume = sum(s.Volume for s in shapes)
    volume_delta = abs(target_volume-sum(s.Volume for s in solids))
    tolerance = max(.0001, abs(target_volume)*1e-5)
    result = {'file':str(path.relative_to(ROOT)), 'sha256':sha(path), 'readback':'PASS',
        'valid':received.isValid(), 'solids':len(solids), 'expected_solids':len(shapes),
        'explicit_millimetre_unit':mm_units, 'maximum_bound_delta_mm':max_delta(bounds(received, True), target_bounds),
        'bound_tolerance_mm':1e-5, 'absolute_volume_delta_mm3':volume_delta, 'volume_tolerance_mm3':tolerance}
    unmatched = list(enumerate(solids))
    matching = []
    for i, s in enumerate(shapes):
        sb = bounds(s, True)
        candidates = []
        for j, t in unmatched:
            db = max_delta(sb, bounds(t, True))
            dv = abs(s.Volume-t.Volume)
            candidates.append((db + dv/max(s.Volume, 1e-9), j, t, db, dv))
        if not candidates:
            matching.append({'source_index':i, 'status':'FAIL', 'reason':'No STEP solid remains'})
            continue
        _, j, t, db, dv = min(candidates, key=lambda c:c[0])
        vt = max(.0001, abs(s.Volume)*1e-5)
        matching.append({'source_index':i, 'step_solid_index':j, 'maximum_bound_delta_mm':db,
                         'volume_delta_mm3':dv, 'status':'PASS' if db <= 1e-5 and dv <= vt and t.isValid() else 'FAIL'})
        unmatched = [(k, q) for k, q in unmatched if k != j]
    result['solid_mapping'] = matching
    result['status'] = 'PASS' if (result['valid'] and mm_units and len(solids) == len(shapes)
        and result['maximum_bound_delta_mm'] <= 1e-5 and volume_delta <= tolerance
        and all(x['status'] == 'PASS' for x in matching)) else 'FAIL'
    return result


def read_3mf(path):
    with zipfile.ZipFile(path) as z:
        crc_error = z.testzip()
        model = ET.fromstring(z.read('3D/3dmodel.model'))
    objects = {}
    for obj in model.findall('m:resources/m:object', NS):
        vertices = [tuple(float(v.get(k)) for k in ('x','y','z')) for v in obj.findall('m:mesh/m:vertices/m:vertex', NS)]
        facets = [tuple(int(t.get(k)) for k in ('v1','v2','v3')) for t in obj.findall('m:mesh/m:triangles/m:triangle', NS)]
        objects[obj.get('id')] = {'name':obj.get('name'), 'vertices':vertices, 'facets':facets}
    items = []
    for item in model.findall('m:build/m:item', NS):
        transform = [float(v) for v in item.get('transform','1 0 0 0 1 0 0 0 1 0 0 0').split()]
        items.append({'object_id':item.get('objectid'), 'transform':transform})
    return {'unit':model.get('unit'), 'zip_crc_error':crc_error, 'objects':objects, 'items':items}


def topology_digest(obj):
    return hashlib.sha256(json.dumps([obj['vertices'], obj['facets']], separators=(',',':')).encode()).hexdigest()


def transformed_bounds(obj, transform):
    points = []
    for x, y, z in obj['vertices']:
        points.append((x*transform[0]+y*transform[3]+z*transform[6]+transform[9],
                       x*transform[1]+y*transform[4]+z*transform[7]+transform[10],
                       x*transform[2]+y*transform[5]+z*transform[8]+transform[11]))
    return [min(p[k] for p in points) for k in range(3)] + [max(p[k] for p in points) for k in range(3)]


def main(root=None):
    global ROOT
    if root:
        ROOT = Path(root).resolve()
    start = time.time()
    manifest = json.loads((ROOT/'records/build_manifest.json').read_text())
    native_path = ROOT/manifest['native_file']
    native_hash = sha(native_path)
    doc = App.openDocument(str(native_path))
    doc.recompute()
    result = {'scope':'Actual delivered STEP/STL/3MF readback. No mesh repair performed. Physical and slicer-process checks NOT RUN.',
              'runtime':App.Version(), 'native_sha256':native_hash, 'mesh_checks':[], 'step_checks':[], 'three_mf_structure':[], 'layout_checks':[],
              'export_warnings_console':'records/export_verification_console.txt; inspect retained console separately.'}
    shapes = {}; local_shapes = {}; all_parts = []; printed_parts = []; part3mf = {}; seen = set()
    for c in manifest['parts']:
        s = Part.getShape(doc.getObject(c['object_name']))
        shapes[c['id']] = s
        if not c.get('coupon'):
            all_parts.append(s)
            if not c.get('reference'):
                printed_parts.append(s)
        path = ROOT/c['assembly_stl']; seen.add(path.resolve())
        result['mesh_checks'].append(mesh_checks(path, s, linear=c['meshing']['linear_mm']))
        if c.get('reference'):
            continue
        local = s.copy()
        rot = c.get('print_rotation_axis_angle')
        if rot:
            local.rotate(App.Vector(), App.Vector(*rot[:3]), rot[3])
        local.translate(App.Vector(*c['print_translation']))
        local_shapes[c['id']] = local
        for key in ('stl','three_mf'):
            path = ROOT/c[key]; seen.add(path.resolve())
            result['mesh_checks'].append(mesh_checks(path, local, linear=c['meshing']['linear_mm']))
        path = ROOT/c['step']; seen.add(path.resolve())
        result['step_checks'].append(step_checks(path, [s]))
        decoded = read_3mf(ROOT/c['three_mf'])
        objects = list(decoded['objects'].values())
        valid = decoded['unit'] == 'millimeter' and decoded['zip_crc_error'] is None and len(objects) == len(decoded['items']) == 1
        valid &= bool(objects) and objects[0]['name'] == c['id']
        if objects:
            part3mf[c['id']] = topology_digest(objects[0])
        result['three_mf_structure'].append({'file':c['three_mf'], 'unit':decoded['unit'], 'object_count':len(objects),
            'build_items':len(decoded['items']), 'object_names':[o['name'] for o in objects], 'status':'PASS' if valid else 'FAIL'})
        print('VERIFIED_PART', c['id'], flush=True)
    for name, expected in [('Norsk_Hydro_Holdall_R01_Assembly.step', all_parts), ('Norsk_Hydro_Holdall_R01_Print_Parts.step', printed_parts)]:
        path = ROOT/'exports'/name; seen.add(path.resolve())
        result['step_checks'].append(step_checks(path, expected))
    layouts = json.loads((ROOT/'records/geometry_layouts.json').read_text())
    for layout in layouts:
        path = ROOT/layout['file']; seen.add(path.resolve());decoded = read_3mf(path)
        readback = mesh_checks(path, expected_components=len(layout['parts']))
        result['mesh_checks'].append(readback)
        checks=[]; boxes=[]
        for i, item in enumerate(decoded['items']):
            obj = decoded['objects'].get(item['object_id'])
            if obj is None:
                checks.append({'status':'FAIL','reason':'Build item references missing object'});continue
            name = obj['name'];t = item['transform'];box = transformed_bounds(obj,t);boxes.append((name,box))
            topology = topology_checks(obj['vertices'], obj['facets'])
            expected_t = [1,0,0,0,1,0,0,0,1]+list(layout['translations_mm'][i]) if i<len(layout['translations_mm']) else []
            inside = all(box[k] >= layout['reserved_margin_mm']-1e-5 and box[k+3] <= layout['envelope_mm'][k]-layout['reserved_margin_mm']+1e-5 for k in (0,1))
            inside &= box[2] >= -1e-5 and box[5] <= layout['envelope_mm'][2]+1e-5
            digest_ok = topology_digest(obj) == part3mf.get(name)
            order_ok = i<len(layout['parts']) and name == layout['parts'][i]
            trans_ok = len(t)==len(expected_t)==12 and max_delta(t,expected_t)<1e-7
            checks.append({'part':name,'bounds_mm':box,'same_vertices_and_facets_as_part_3mf':digest_ok,
                'ordered_part_match':order_ok,'transform_matches_record':trans_ok,'inside_reserved_xy_envelope':inside,
                'topology':topology,'status':'PASS' if digest_ok and order_ok and trans_ok and inside and topology['status']=='PASS' else 'FAIL'})
        overlaps=[]
        for (a,aa),(b,bb) in itertools.combinations(boxes,2):
            if all(min(aa[k+3],bb[k+3])-max(aa[k],bb[k])>1e-6 for k in range(3)):
                overlaps.append([a,b])
        ok = decoded['unit']=='millimeter' and decoded['zip_crc_error'] is None and len(decoded['objects'])==len(decoded['items'])==len(layout['parts'])
        ok &= readback['status']=='PASS' and not overlaps and all(x['status']=='PASS' for x in checks)
        result['layout_checks'].append({'file':layout['file'],'unit':decoded['unit'],'objects':len(decoded['objects']),
            'expected_objects':len(layout['parts']),'build_items':len(decoded['items']),'item_checks':checks,
            'positive_bbox_overlaps':overlaps,'status':'PASS' if ok else 'FAIL',
            'scope':'Separated geometry only. Printer envelope is a candidate dimensional constraint; supports, exposure and layer inspection NOT RUN.'})
        print('VERIFIED_LAYOUT',layout['file'],flush=True)
    exported = {p.resolve() for p in (ROOT/'exports').rglob('*') if p.suffix.lower() in ('.step','.stp','.stl','.3mf')}
    result['unverified_export_files'] = sorted(str(p.relative_to(ROOT)) for p in exported-seen)
    result['verified_export_files'] = len(seen)
    App.closeDocument(doc.Name)
    result['native_unchanged'] = sha(native_path)==native_hash
    failed=[]
    for category in ('mesh_checks','step_checks','three_mf_structure','layout_checks'):
        failed += [{'category':category,'file':x['file']} for x in result[category] if x['status']!='PASS']
    result['failures'] = failed
    result['status'] = 'PASS' if not failed and not result['unverified_export_files'] and result['native_unchanged'] else 'FAIL'
    result['seconds'] = time.time()-start
    (ROOT/'records/export_verification.json').write_text(json.dumps(result,indent=2)+'\n')
    print('EXPORT_READBACK',result['status'],'FILES',len(seen),'FAILURES',len(failed),'SECONDS',round(result['seconds'],2),flush=True)
    return 0 if result['status']=='PASS' else 1


if __name__=='__main__':
    import argparse
    parser=argparse.ArgumentParser();parser.add_argument('--root',type=Path);args=parser.parse_args()
    rc=main(args.root);sys.stdout.flush();sys.stderr.flush();os._exit(rc)
