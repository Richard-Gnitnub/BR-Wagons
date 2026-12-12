"""Read-only stock-FreeCAD validation of the native file extracted from delivery."""
import argparse
import hashlib
import json
from pathlib import Path
import sys
import time

try:
    import FreeCAD as App
except ImportError:
    sys.path.insert(0, '/usr/lib/freecad/lib')
    import FreeCAD as App


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def check(root):
    start = time.time()
    master = root / 'BR_BBA_R01.FCStd'
    before = sha(master)
    manifest = json.loads((root / 'records/component_manifest.json').read_text())
    build = json.loads((root / 'records/build_record.json').read_text())
    export = json.loads((root / 'records/export_manifest.json').read_text())
    failures = []
    d = App.openDocument(str(master))
    recompute_result = d.recompute()
    defs, links = [], []
    for c in manifest:
        obj = d.getObject(c['object_name'])
        valid = bool(obj and not obj.Shape.isNull() and obj.Shape.isValid())
        solid_count = len(obj.Shape.Solids) if obj else 0
        row = {'id': c['id'], 'valid': valid, 'solids': solid_count}
        defs.append(row)
        if not valid or solid_count != 1:
            failures.append(c['id'] + ' invalid or disconnected source definition')
        for inst in c['instances']:
            item = d.getObject(inst['name'])
            good = bool(item and item.TypeId == 'App::Link' and item.LinkedObject == obj)
            links.append({'name': inst['name'], 'source_correct': good})
            if not good:
                failures.append(inst['name'] + ' source link mismatch')
    sketches = [{'name': o.Name, 'fully_constrained': bool(o.FullyConstrained)}
                for o in d.Objects if o.TypeId == 'Sketcher::SketchObject']
    if any(not s['fully_constrained'] for s in sketches):
        failures.append('An expected fully constrained sketch is underconstrained.')
    errors = [{'name': o.Name, 'state': list(o.State)} for o in d.Objects
              if 'Invalid' in o.State or 'Error' in o.State]
    if errors:
        failures.append('Native feature errors after ordinary recompute.')
    proxies = [o.Name for o in d.Objects if hasattr(o, 'Proxy') and o.Proxy is not None]
    if proxies:
        failures.append('Unexpected custom proxy dependency.')
    if len(d.Objects) != build['objects']:
        failures.append('Native object count mismatch.')
    if before != export['native_sha256_before']:
        failures.append('Extracted native differs from export source.')
    count = len(d.Objects)
    App.closeDocument(d.Name)
    after = sha(master)
    if before != after:
        failures.append('Read-only native check changed file bytes.')
    return {'status': 'PASS' if not failures else 'FAIL', 'native_sha256': before,
            'file_unchanged': before == after, 'FreeCAD_version': App.Version(),
            'ordinary_recompute_return': recompute_result,
            'objects': count, 'definitions': defs, 'source_links': links,
            'sketches': sketches, 'errors': errors, 'custom_proxies': proxies,
            'physical_tests': 'NOT RUN', 'failures': failures, 'seconds': time.time() - start}


if __name__ == '__main__':
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--root', type=Path, required=True)
    p.add_argument('--output', type=Path, required=True)
    a = p.parse_args()
    r = check(a.root.resolve())
    a.output.write_text(json.dumps(r, indent=2) + '\n')
    print(json.dumps({'status': r['status'], 'failures': r['failures'], 'seconds': r['seconds']}, indent=2))
    if r['status'] != 'PASS':
        raise SystemExit(2)
