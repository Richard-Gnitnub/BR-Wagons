"""Classify every FreeCAD-reported STL triangle pair without changing any input.

Run after check_mesh_self_intersections.py:
  QT_QPA_PLATFORM=offscreen /usr/bin/python3 source/diagnose_mesh_self_intersections.py --project .

Binary STL coordinates are finite float32 values. Each pair is lifted to exact
dyadic integers. Plane signs, line intervals and coplanar polygon clipping use
integer/Fraction arithmetic, so the classification has no geometric epsilon.
Floating point is used only for reporting lengths/areas and comparison with the
local float32 coordinate spacing. This is a diagnosis of FreeCAD candidates,
not a new independent broad-phase search over all possible triangle pairs.
"""
import argparse
import gzip
from collections import Counter, defaultdict
from fractions import Fraction as Q
import hashlib
import json
import math
import os
from pathlib import Path
import struct
import subprocess
import sys
import time

from check_mesh_self_intersections import digest, utc, freecad


def sub(a, b): return tuple(x-y for x, y in zip(a, b))
def add(a, b): return tuple(x+y for x, y in zip(a, b))
def mul(a, k): return tuple(x*k for x in a)
def dot(a, b): return sum(x*y for x, y in zip(a, b))
def cross(a, b): return (a[1]*b[2]-a[2]*b[1], a[2]*b[0]-a[0]*b[2], a[0]*b[1]-a[1]*b[0])
def norm(a): return math.sqrt(float(dot(a, a)))


def lift(a, b):
    ratios = [x.as_integer_ratio() for t in (a, b) for p in t for x in p]
    scale = max(x[1] for x in ratios)
    v = [n*(scale//d) for n, d in ratios]
    return [tuple(v[k:k+3]) for k in range(0, 9, 3)], [tuple(v[k:k+3]) for k in range(9, 18, 3)], scale


def cuts(tri, distances):
    points = [tuple(map(Q, p)) for p, d in zip(tri, distances) if d == 0]
    for i in range(3):
        j = (i+1) % 3
        if distances[i]*distances[j] < 0:
            t = Q(distances[i], distances[i]-distances[j])
            points.append(add(tri[i], mul(sub(tri[j], tri[i]), t)))
    return points


def area2(poly):
    return sum(poly[i][0]*poly[(i+1) % len(poly)][1] - poly[(i+1) % len(poly)][0]*poly[i][1]
               for i in range(len(poly))) if len(poly) > 2 else Q(0)


def clip(poly, tri):
    orient = 1 if area2(tri) > 0 else -1
    for i in range(3):
        u, v = tri[i], tri[(i+1) % 3]
        def side(p): return orient*((v[0]-u[0])*(p[1]-u[1])-(v[1]-u[1])*(p[0]-u[0]))
        out = []
        if not poly: break
        for j, p in enumerate(poly):
            r = poly[(j+1) % len(poly)]
            sp, sr = side(p), side(r)
            if sp >= 0: out.append(p)
            if sp*sr < 0:
                t = sp/(sp-sr)
                out.append((p[0]+t*(r[0]-p[0]), p[1]+t*(r[1]-p[1])))
        poly = out
    return list(dict.fromkeys(poly))


def pair_classification(a, b):
    A, B, scale = lift(a, b)
    common = set(A) & set(B)
    na, nb = cross(sub(A[1], A[0]), sub(A[2], A[0])), cross(sub(B[1], B[0]), sub(B[2], B[0]))
    if dot(na, na) == 0 or dot(nb, nb) == 0:
        return {'classification': 'degenerate_triangle', 'shared_vertices': len(common)}
    sa, sb = [dot(nb, sub(p, B[0])) for p in A], [dot(na, sub(p, A[0])) for p in B]
    r = {'shared_vertices': len(common)}
    for ds, normal in ((sa, nb), (sb, na)):
        if min(ds) > 0 or max(ds) < 0:
            r.update(classification='disjoint', separation_kind='plane_separation_lower_bound',
                     separation_measure_mm=min(abs(x) for x in ds)/norm(normal)/scale)
            return r
    direction = cross(na, nb)
    if dot(direction, direction) == 0:
        k = max(range(3), key=lambda j: abs(na[j]))
        axes = [j for j in range(3) if j != k]
        aa, bb = [[tuple(Q(p[j]) for j in axes) for p in t] for t in (A, B)]
        poly = clip(aa, bb)
        ar = abs(area2(poly))/2
        if ar > 0:
            area = float(ar)/scale/scale*norm(na)/abs(na[k])
            # Centroid of clipped vertices lies inside the convex overlap polygon.
            centre2 = tuple(sum(p[j] for p in poly)/len(poly) for j in range(2))
            p3 = [Q(0), Q(0), Q(0)]
            for j, axis in enumerate(axes): p3[axis] = centre2[j]
            p3[k] = Q(dot(na, A[0])-sum(na[j]*p3[j] for j in axes), na[k])
            r.update(classification='coplanar_area_overlap', overlap_area_mm2=area,
                     intersection_sample_mm=[float(x)/scale for x in p3])
            margins = []
            for tri, normal in ((A, na), (B, nb)):
                for j in range(3):
                    edge = sub(tri[(j+1) % 3], tri[j])
                    margins.append(float(dot(cross(edge, sub(p3, tri[j])), normal))/norm(normal)/norm(edge)/scale)
            r['interior_clearance_mm'] = min(margins)
            return r
        if not poly:
            r.update(classification='disjoint', separation_kind='coplanar_empty_intersection')
        else:
            is_line = len(poly) > 1 and any(p != poly[0] for p in poly[1:])
            r['classification'] = ('shared_edge_contact' if is_line and len(common) >= 2 else
                                    'nonadjacent_edge_contact' if is_line else
                                    'shared_vertex_contact' if common else 'nonadjacent_point_contact')
        return r
    ca, cb = cuts(A, sa), cuts(B, sb)
    if not ca or not cb:
        r.update(classification='disjoint', separation_kind='empty_plane_section')
        return r
    axis = max(range(3), key=lambda j: abs(direction[j]))
    ca.sort(key=lambda p: p[axis]); cb.sort(key=lambda p: p[axis])
    lo, hi = max(ca[0][axis], cb[0][axis]), min(ca[-1][axis], cb[-1][axis])
    if hi < lo:
        r.update(classification='disjoint', separation_kind='disjoint_plane_section_intervals',
                 separation_measure_mm=float(lo-hi)/scale*norm(direction)/abs(direction[axis]))
        return r
    # A nonzero section exists on one triangle unless both touch at one point.
    base = ca if ca[-1][axis] != ca[0][axis] else cb
    def point(t):
        if base[-1][axis] == base[0][axis]: return base[0]
        return add(base[0], mul(sub(base[-1], base[0]), Q(t-base[0][axis], base[-1][axis]-base[0][axis])))
    p, q = point(lo), point(hi)
    r['intersection_segment_mm'] = [[float(x)/scale for x in v] for v in (p, q)]
    r['intersection_length_mm'] = float(hi-lo)/scale*norm(direction)/abs(direction[axis])
    if hi == lo:
        r['classification'] = 'shared_vertex_contact' if p in common else 'nonadjacent_point_contact'
        return r
    centre = mul(add(p, q), Q(1, 2))
    signs, margins = [], []
    for tri, normal in ((A, na), (B, nb)):
        for j in range(3):
            edge = sub(tri[(j+1) % 3], tri[j])
            sign = dot(cross(edge, sub(centre, tri[j])), normal)
            signs.append(sign)
            margins.append(float(sign)/norm(normal)/norm(edge)/scale)
    r['interior_clearance_mm'] = min(margins)
    r['classification'] = ('proper_noncoplanar_crossing' if min(signs) > 0 else
                            'shared_edge_contact' if len(common) >= 2 else 'nonadjacent_edge_contact')
    if min(signs) < 0:
        raise ArithmeticError('Exact interval intersection unexpectedly outside triangle.')
    return r


def stl_triangle(stream, index):
    stream.seek(84+50*index)
    data = struct.unpack('<12fH', stream.read(50))
    return [tuple(data[k:k+3]) for k in (3, 6, 9)]


def ulp32(x):
    x = abs(x)
    if x == 0: return 2.0**-149
    return 2.0**max(-149, math.frexp(x)[1]-24)


def exact_controls():
    a = [(0., 0., 0.), (2., 0., 0.), (0., 2., 0.)]
    cases = [
        ('separated_parallel_planes', 'disjoint', [(0., 0., 1.), (2., 0., 1.), (0., 2., 1.)]),
        ('separated_coplanar_triangles', 'disjoint', [(3., 0., 0.), (5., 0., 0.), (3., 2., 0.)]),
        ('proper_crossing', 'proper_noncoplanar_crossing', [(0.5, 0.5, -1.), (0.5, 0.5, 1.), (1.5, 0.5, 0.)]),
        ('coplanar_overlap', 'coplanar_area_overlap', [(0.5, 0.5, 0.), (2.5, 0.5, 0.), (0.5, 2.5, 0.)]),
        ('shared_edge', 'shared_edge_contact', [(2., 0., 0.), (0., 0., 0.), (0., -2., 0.)]),
        ('shared_vertex', 'shared_vertex_contact', [(0., 0., 0.), (-1., 0., 0.), (0., -1., 0.)]),
        ('nonadjacent_edge_contact', 'nonadjacent_edge_contact', [(0.5, 0., -1.), (0.5, 0., 1.), (1.5, 0., 0.)]),
        ('nonadjacent_point_contact', 'nonadjacent_point_contact', [(0.5, 0.5, 0.), (0.5, 0.5, 1.), (1.5, 0.5, 1.)]),
    ]
    results = []
    for name, expected, b in cases:
        observed = pair_classification(a, b)
        results.append({'name': name, 'triangle_a_mm': a, 'triangle_b_mm': b,
                        'expected': expected, 'observed': observed,
                        'status': 'PASS' if observed['classification'] == expected else 'FAIL'})
    return results


def run_worker(path, details_path=None):
    started = time.monotonic()
    App, Mesh = freecad()
    mesh = Mesh.Mesh(str(path))
    pairs = mesh.getSelfIntersections()
    raw_count = len(pairs)
    candidates = {}
    for i, j, p, q in pairs:
        candidates.setdefault(tuple(sorted((i, j))), [list(p), list(q)])
    print(f'Candidates: {len(pairs)} raw / {len(candidates)} unique', flush=True)
    del pairs
    counts = Counter()
    examples = defaultdict(list)
    maxima = defaultdict(float)
    cross_within_4ulp, cross_above_4ulp = Counter(), Counter()
    cache = {}
    source_matches = []
    details = gzip.open(details_path, 'wt', encoding='utf-8') if details_path else None
    with Path(path).open('rb') as stream:
        stream.seek(80)
        count = struct.unpack('<I', stream.read(4))[0]
        if Path(path).stat().st_size != 84+50*count:
            raise ValueError('Expected an unambiguous binary STL.')
        def tri(i):
            if i not in cache: cache[i] = stl_triangle(stream, i)
            return cache[i]
        sample_ids = sorted(set([0, count//2, count-1] + [v for pair in list(candidates)[:2]+list(candidates)[-2:] for v in pair]))
        for i in sample_ids:
            observed = mesh.meshFromSegment([i]).Facets[0].Points
            match = set(tuple(p) for p in observed) == set(tri(i))
            source_matches.append({'facet': i, 'same_vertex_coordinates': match})
        if not all(x['same_vertex_coordinates'] for x in source_matches):
            raise ValueError('FreeCAD facet indexing does not match binary STL records.')
        for index, ((i, j), api_segment) in enumerate(candidates.items(), 1):
            a, b = tri(i), tri(j)
            result = pair_classification(a, b)
            cl = result['classification']
            counts[cl] += 1
            for metric in ('separation_measure_mm', 'intersection_length_mm', 'interior_clearance_mm', 'overlap_area_mm2'):
                if metric in result: maxima[cl+'__max_'+metric] = max(maxima[cl+'__max_'+metric], result[metric])
            local_ulp = max(ulp32(x) for t in (a, b) for p in t for x in p)
            result['float32_max_coordinate_spacing_mm'] = local_ulp
            if cl in ('proper_noncoplanar_crossing', 'coplanar_area_overlap'):
                if result.get('interior_clearance_mm', float('inf')) <= 4*local_ulp:
                    cross_within_4ulp[cl] += 1
                else:
                    cross_above_4ulp[cl] += 1
            if details:
                details.write(json.dumps(dict(triangle_indices=[i,j], triangle_a_mm=a, triangle_b_mm=b, freecad_reported_segment_mm=api_segment, **result), separators=(',',':'))+'\n')
            if len(examples[cl]) < 4:
                examples[cl].append(dict(triangle_indices=[i, j], triangle_a_mm=a, triangle_b_mm=b,
                                         freecad_reported_segment_mm=api_segment, **result))
            if index % 25000 == 0: print(f'Classified {index}/{len(candidates)} in {time.monotonic()-started:.1f}s', flush=True)
    if details: details.close()
    significant = sum(cross_above_4ulp.values())
    overlaps = sum(counts[x] for x in ('proper_noncoplanar_crossing', 'coplanar_area_overlap'))
    other_contacts = sum(counts[x] for x in ('nonadjacent_point_contact', 'nonadjacent_edge_contact'))
    return {
        'raw_api_records': raw_count,
        'all_pair_details_file': str(details_path) if details_path else None,
        'all_pair_details_sha256': digest(details_path) if details_path else None,
        'unique_triangle_pairs': len(candidates),
        'classification_counts': dict(counts),
        'magnitude_summary': dict(maxima),
        'exact_crossings_with_midpoint_clearance_at_most_4_float32_ulps': dict(cross_within_4ulp),
        'exact_crossings_above_4_float32_ulps': dict(cross_above_4ulp),
        'facet_index_mapping_spot_checks': source_matches,
        'representatives': dict(examples),
        'elapsed_seconds': round(time.monotonic()-started, 6),
        'diagnosis_status': 'CROSSING_CONFIRMED' if significant else 'FLOAT32_SCALE_CROSSINGS' if overlaps else
                            'NONADJACENT_CONTACTS' if other_contacts else 'ONLY_DISJOINT_OR_SHARED_TOPOLOGY',
    }


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--project', default='.')
    p.add_argument('--worker')
    p.add_argument('--details', help='Worker-only complete pair evidence JSONL.gz path')
    p.add_argument('--per-file-seconds', type=float, default=600)
    p.add_argument('--reuse-unchanged', action='store_true',
                   help='Retain exact pair diagnoses already bound to identical input hashes.')
    args = p.parse_args()
    if args.worker:
        result = run_worker(Path(args.worker), args.details)
        print('RESULT_JSON:'+json.dumps(result), flush=True)
        os._exit(0)
    project = Path(args.project).resolve()
    report_path = project/'records'/'mesh_self_intersection_check.json'
    report = json.loads(report_path.read_text())
    earlier_diagnosis = report.get('pair_diagnosis', {})
    details_dir=project/'records'/'mesh_pair_details'
    details_dir.mkdir(parents=True,exist_ok=True)
    fixtures = exact_controls()
    if not all(x['status'] == 'PASS' for x in fixtures):
        raise ArithmeticError('Exact triangle-classifier sanity controls failed: '+json.dumps(fixtures))
    # Preserve the provenance of classifications made before the reuse option existed.
    for row in report['files']:
        if 'pair_diagnosis' in row:
            row['pair_diagnosis'].setdefault('input_sha256', row['sha256'])
            row['pair_diagnosis'].setdefault('classifier_sha256', earlier_diagnosis.get('source_sha256'))
    report['pair_diagnosis'] = {
        'started_utc': utc(), 'source_sha256': digest(__file__),
        'adapted_from': 'VCA R01 exact dyadic triangle-pair classifier; VAA file-count contract and complete pair-detail retention added',
        'adapted_from_source_sha256': '9a4913960efda010cf319739b8fced76e000a854d4bb6f666e12d607db9ba969',
        'method': 'Every unique FreeCAD candidate pair: exact dyadic integer plane signs, rational plane sections and rational coplanar polygon clipping.',
        'classification_epsilon_mm': 0,
        'exact_classifier_controls': fixtures,
        'float32_comparison': 'Four times the largest binary32 coordinate spacing in the six triangle vertices. Used only to label magnitude; exact crossings remain recorded.',
        'scope_limit': 'Uses FreeCAD candidate enumeration. It is not an independently proven complete broad-phase search.',
        'separation_metric_note': 'A reported separation measure is either a triangle-plane lower bound or a gap along the two plane-section intervals, as labelled in the representative pair. It is not claimed to be the shortest Euclidean distance between triangles.',
        'per_file_runtime_limit_seconds': args.per_file_seconds,
    }
    for row in report['files']:
        if row.get('has_self_intersections') is not True: continue
        path = project/row['file']
        if digest(path) != row['sha256']: raise RuntimeError('Frozen input changed: '+str(path))
        old_diagnosis = row.get('pair_diagnosis', {})
        if (args.reuse_unchanged and old_diagnosis.get('input_sha256') == row['sha256']
                and old_diagnosis.get('diagnosis_status') != 'NOT RUN'):
            row['pair_diagnosis']['reused_unchanged_sha256'] = True
            row['input_unchanged_after_diagnosis'] = True
            print('REBOUND UNCHANGED '+row['file'], flush=True)
            continue
        print('DIAGNOSING '+row['file'], flush=True)
        try:
            details_path=details_dir/(path.stem+'.jsonl.gz')
            proc = subprocess.run([sys.executable, str(Path(__file__).resolve()), '--worker', str(path), '--details', str(details_path)],
                                  text=True, capture_output=True, timeout=args.per_file_seconds,
                                  env=dict(os.environ, QT_QPA_PLATFORM='offscreen'))
            lines = proc.stdout.splitlines()
            result = next((x.removeprefix('RESULT_JSON:') for x in reversed(lines) if x.startswith('RESULT_JSON:')), None)
            if proc.returncode or result is None:
                row['pair_diagnosis'] = {'diagnosis_status': 'NOT RUN', 'reason': 'Worker failed',
                                         'exit_code': proc.returncode, 'diagnostic': (proc.stderr or proc.stdout)[-3000:]}
            else:
                row['pair_diagnosis'] = json.loads(result)
                row['pair_diagnosis']['input_sha256'] = row['sha256']
                row['pair_diagnosis']['classifier_sha256'] = digest(__file__)
                row['pair_diagnosis']['all_pair_details_file'] = str(details_path.relative_to(project))
                print(json.dumps({'file': row['file'], 'status': row['pair_diagnosis']['diagnosis_status'],
                                  'counts': row['pair_diagnosis']['classification_counts']}), flush=True)
        except subprocess.TimeoutExpired:
            row['pair_diagnosis'] = {'diagnosis_status': 'NOT RUN', 'reason': 'Worker runtime limit exceeded.'}
        row['input_unchanged_after_diagnosis'] = digest(path) == row['sha256']
        report_path.write_text(json.dumps(report, indent=2)+'\n')
    report['pair_diagnosis']['finished_utc'] = utc()
    report['pair_diagnosis']['file_diagnosis_counts'] = dict(Counter(x['pair_diagnosis']['diagnosis_status'] for x in report['files'] if 'pair_diagnosis' in x))
    for row in report['files']:
        row.setdefault('raw_api_status', row['status'])
        if row.get('has_self_intersections') is True:
            diagnosis = row.get('pair_diagnosis', {})
            if (diagnosis.get('diagnosis_status') == 'ONLY_DISJOINT_OR_SHARED_TOPOLOGY'
                    and row.get('input_unchanged_after_diagnosis')):
                row['status'] = 'PASS'
                if 'reason' in row: row['raw_api_reason'] = row.pop('reason')
                row['status_basis'] = 'Raw FreeCAD candidates were all exactly disjoint or ordinary shared topology.'
            else:
                row['status'] = 'NOT RUN' if diagnosis.get('diagnosis_status') == 'NOT RUN' else 'FAIL'
    report['raw_api_summary'] = {status: sum(x['raw_api_status'] == status for x in report['files'])
                                 for status in ('PASS', 'FAIL', 'NOT RUN')}
    report['summary'] = {status: sum(x['status'] == status for x in report['files'])
                         for status in ('PASS', 'FAIL', 'NOT RUN')}
    report['all_inputs_unchanged_after_diagnosis'] = all(digest(project/r['file']) == r['sha256'] for r in report['files'])
    expected = report.get('expected_printable_files', len(report['files']))
    report['status'] = ('PASS' if len(report['files']) == expected and report['summary']['PASS'] == expected and report['all_inputs_unchanged_after_diagnosis'] else
                        'FAIL' if report['summary']['FAIL'] else 'INCOMPLETE')
    report['status_basis'] = 'Stock FreeCAD candidate enumeration, followed by exact classification of every returned pair in flagged files. Raw API results remain recorded separately.'
    report_path.write_text(json.dumps(report, indent=2)+'\n')
    print(json.dumps(report['pair_diagnosis']['file_diagnosis_counts']), flush=True)


if __name__ == '__main__': main()
