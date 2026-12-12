"""Read-only self-intersection check of the 32 delivered printable STL files.

Use stock FreeCAD's Python environment, for example:
  QT_QPA_PLATFORM=offscreen /usr/bin/python3 source/check_mesh_self_intersections.py \
    --project . --output records/mesh_self_intersection_check.json

The file list and expected hashes come from records/independent_exports.json.
This supplements that export report; it does not repeat its manifold, normals,
component, volume or bounds checks and never repairs or rewrites meshes.
Each mesh runs in a separate, time-bounded worker to contain native API failures.
"""
import argparse
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys
import time
from datetime import datetime, timezone


def utc():
    return datetime.now(timezone.utc).isoformat(timespec='seconds').replace('+00:00', 'Z')


def digest(path):
    h = hashlib.sha256()
    with Path(path).open('rb') as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b''):
            h.update(block)
    return h.hexdigest()


def freecad():
    sys.path.insert(0, '/usr/lib/freecad-python3/lib')
    # Initialise FreeCAD before importing Mesh; Mesh alone is unsafe in this build.
    import FreeCAD
    import Mesh
    return FreeCAD, Mesh


def worker(path):
    started = time.monotonic()
    App, Mesh = freecad()
    mesh = Mesh.Mesh(str(path))
    if not hasattr(mesh, 'hasSelfIntersections'):
        return {'status': 'NOT RUN', 'reason': 'Stock Mesh.hasSelfIntersections API unavailable.'}
    load_seconds = time.monotonic() - started
    test_start = time.monotonic()
    found = bool(mesh.hasSelfIntersections())
    result = {
        'triangles': mesh.CountFacets,
        'load_seconds': round(load_seconds, 6),
        'check_seconds': round(time.monotonic() - test_start, 6),
        'has_self_intersections': found,
        'status': 'FAIL' if found else 'PASS',
    }
    if found:
        result['reason'] = 'Stock FreeCAD Mesh reports a self-intersection; no repair attempted.'
    return result


def controls():
    App, Mesh = freecad()
    a, b, c, d = (0, 0, 0), (1, 0, 0), (0, 1, 0), (0, 0, 1)
    cases = [
        ('closed_tetrahedron_shared_edges', [(a, c, b), (a, b, d), (a, d, c), (b, c, d)], False),
        ('separated_triangles', [[(0, 0, 0), (2, 0, 0), (0, 2, 0)],
                                 [(0, 0, 3), (2, 0, 3), (0, 2, 3)]], False),
        ('crossing_triangles', [[(0, 0, 0), (2, 0, 0), (0, 2, 0)],
                                [(0.5, 0.5, -1), (0.5, 0.5, 1), (1.5, 0.5, 0)]], True),
    ]
    out = []
    for name, triangles, expected in cases:
        m = Mesh.Mesh(triangles)
        if not hasattr(m, 'hasSelfIntersections'):
            return list(App.Version()), [{'name': 'api', 'status': 'NOT RUN', 'reason': 'API unavailable.'}]
        observed = bool(m.hasSelfIntersections())
        out.append({'name': name, 'expected': expected, 'observed': observed,
                    'status': 'PASS' if observed == expected else 'FAIL'})
    return list(App.Version()), out


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--project', default='.')
    parser.add_argument('--output', default='records/mesh_self_intersection_check.json')
    parser.add_argument('--per-file-seconds', type=float, default=300)
    parser.add_argument('--total-seconds', type=float, default=600)
    parser.add_argument('--reuse-unchanged', action='store_true',
                        help='Rebind previous results only where the delivered STL SHA-256 is identical.')
    parser.add_argument('--worker')
    args = parser.parse_args()
    if args.worker:
        result = worker(args.worker)
        print('RESULT_JSON:' + json.dumps(result), flush=True)
        # Avoid interpreter shutdown issues in stock extension modules.
        os._exit(0)

    project = Path(args.project).resolve()
    output = Path(args.output)
    if not output.is_absolute():
        output = project / output
    input_report = project / 'records' / 'independent_exports.json'
    exports = json.loads(input_report.read_text())
    previous = json.loads(output.read_text()) if args.reuse_unchanged and output.exists() else {}
    previous_files = {row['file']: row for row in previous.get('files', [])}
    version, fixtures = controls()
    started = time.monotonic()
    report = {
        'schema': 'VAA-mesh-self-intersection-check-1',
        'scope': 'Only self-intersection detection of frozen printable STL files; no repair or repeated export checks.',
        'started_utc': utc(),
        'input_report': str(input_report.relative_to(project)),
        'input_report_sha256': digest(input_report),
        'master_sha256_from_export_report': exports['master_sha256'],
        'checker_sha256': digest(__file__),
        'reader': 'Stock FreeCAD Mesh',
        'runtime': version,
        'method': 'Mesh.Mesh(path).hasSelfIntersections()',
        'method_docstring': 'Check if the mesh intersects itself',
        'api_sanity_controls': fixtures,
        'expected_printable_files': len(exports['stls']),
        'per_file_runtime_limit_seconds': args.per_file_seconds,
        'total_runtime_limit_seconds': args.total_seconds,
        'limitations': [
            'Result is the stock FreeCAD Mesh implementation at its native internal tolerances.',
            'No claim of a formal exact-arithmetic intersection proof or successful slicing/printing.',
        ],
        'files': [],
    }
    ready = all(x['status'] == 'PASS' for x in fixtures)
    # Smaller files first; the dense body therefore cannot prevent the other results.
    files = sorted(exports['stls'], key=lambda x: x['triangles'])
    for index, item in enumerate(files, 1):
        path = project / item['file']
        before = digest(path)
        row = {'file': item['file'], 'sha256': before, 'expected_sha256': item['sha256']}
        print(f"[{index}/{len(files)}] {item['file']} ({item['triangles']} triangles)", flush=True)
        remaining = args.total_seconds - (time.monotonic() - started)
        if before != item['sha256']:
            row.update(status='FAIL', reason='Input changed relative to frozen export verification report.')
        elif (item['file'] in previous_files and previous_files[item['file']].get('sha256') == before
              and 'has_self_intersections' in previous_files[item['file']]):
            row.update(previous_files[item['file']])
            row.setdefault('original_check_source_sha256', previous.get('checker_sha256'))
            row['reused_unchanged_sha256'] = True
            row['reused_from_report_started_utc'] = previous.get('started_utc')
        elif not ready:
            row.update(status='NOT RUN', reason='Self-intersection API failed its sanity controls or is unavailable.')
        elif remaining <= 0:
            row.update(status='NOT RUN', reason='Total runtime limit reached before this file.')
        else:
            limit = min(args.per_file_seconds, remaining)
            row['worker_runtime_limit_seconds'] = round(limit, 3)
            test_start = time.monotonic()
            try:
                completed = subprocess.run(
                    [sys.executable, str(Path(__file__).resolve()), '--worker', str(path)],
                    capture_output=True, text=True, timeout=limit,
                    env=dict(os.environ, QT_QPA_PLATFORM='offscreen'),
                )
                messages = [line.removeprefix('RESULT_JSON:') for line in completed.stdout.splitlines()
                            if line.startswith('RESULT_JSON:')]
                if completed.returncode == 0 and messages:
                    row.update(json.loads(messages[-1]))
                    row['raw_api_status'] = row['status']
                    row['original_check_source_sha256'] = digest(__file__)
                else:
                    row.update(status='NOT RUN', reason='Native API worker failed without a complete result.',
                               worker_exit_code=completed.returncode,
                               worker_diagnostic=(completed.stderr or completed.stdout)[-3000:])
            except subprocess.TimeoutExpired:
                row.update(status='NOT RUN', reason='Native API worker exceeded the recorded runtime limit.')
            row['worker_seconds'] = round(time.monotonic() - test_start, 6)
        row['input_unchanged'] = digest(path) == before
        if not row['input_unchanged']:
            row.update(status='FAIL', reason='Input hash changed during read-only check.')
        report['files'].append(row)
        output.parent.mkdir(parents=True, exist_ok=True)
        output.write_text(json.dumps(report, indent=2) + '\n')
        print(f"  {row['status']} ({row.get('worker_seconds', 0):.3f} s)", flush=True)
    report['finished_utc'] = utc()
    report['elapsed_seconds'] = round(time.monotonic() - started, 6)
    report['summary'] = {status: sum(x['status'] == status for x in report['files'])
                         for status in ('PASS', 'FAIL', 'NOT RUN')}
    report['raw_api_summary'] = {status: sum(x.get('raw_api_status', x['status']) == status for x in report['files'])
                                 for status in ('PASS', 'FAIL', 'NOT RUN')}
    report['all_inputs_unchanged'] = all(x['input_unchanged'] for x in report['files'])
    report['status'] = ('PASS' if len(report['files']) == len(exports['stls']) and report['summary']['PASS'] == len(exports['stls'])
                        and report['all_inputs_unchanged'] else
                        'FAIL' if report['summary']['FAIL'] else 'INCOMPLETE')
    output.write_text(json.dumps(report, indent=2) + '\n')
    print(json.dumps({'status': report['status'], 'summary': report['summary'],
                      'elapsed_seconds': report['elapsed_seconds']}), flush=True)
    os._exit(0 if report['status'] == 'PASS' else 1)


if __name__ == '__main__':
    main()
