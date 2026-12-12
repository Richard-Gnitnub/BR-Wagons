#!/usr/bin/env python3
"""Actually import each delivered geometry-only 3MF with PrusaSlicer --info."""
import argparse
import hashlib
import json
from pathlib import Path
import subprocess
import sys


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--root', type=Path, default=Path(__file__).resolve().parents[1])
    parser.add_argument('--slicer', type=Path, required=True)
    args = parser.parse_args()
    root = args.root.resolve()
    manifest = json.loads((root / 'parts_manifest.json').read_text())
    runner = [sys.executable, str(args.slicer)] if args.slicer.suffix == '.py' else [str(args.slicer)]
    help_result = subprocess.run(runner + ['--help'], capture_output=True, text=True, timeout=30)
    version_header = (help_result.stdout or help_result.stderr).splitlines()[:3]
    results = []
    for index, plate in enumerate(manifest['plates'], 1):
        file = root / plate['file']
        sha = hashlib.sha256(file.read_bytes()).hexdigest()
        assert sha == plate['sha256'], 'Plate does not match current export manifest'
        command = runner + ['--info', str(file)]
        process = subprocess.run(command, capture_output=True, text=True, timeout=300)
        log = process.stdout + '\n' + process.stderr
        log_name = f'3mf_slicer_import_{index:02d}.log'
        (root / 'validation' / log_name).write_text(log)
        objects = []
        obj = {}
        for line in log.splitlines():
            if '=' not in line:
                continue
            key, value = (text.strip() for text in line.split('=', 1))
            if key == 'size_x' and obj:
                objects.append(obj)
                obj = {}
            if key in ['size_x', 'size_y', 'size_z', 'min_x', 'min_y', 'min_z', 'max_x', 'max_y', 'max_z', 'number_of_facets', 'manifold', 'number_of_parts', 'volume']:
                obj[key] = value
        if obj:
            objects.append(obj)
        objects = [o for o in objects if 'number_of_facets' in o]
        expected = sum(p['triangle_count'] for p in plate['parts'])
        facets = sum(int(o['number_of_facets']) for o in objects)
        result = {'tool': 'PrusaSlicer --info', 'version_header': version_header,
                  'file': plate['file'], 'sha256': sha,
                  'command': command, 'log': log_name, 'returncode': process.returncode,
                  'log_sha256': hashlib.sha256(log.encode()).hexdigest(),
                  'input_file_unchanged': hashlib.sha256(file.read_bytes()).hexdigest() == sha,
                  'object_count': len(objects), 'all_objects_manifold': all(o['manifold'] == 'yes' for o in objects),
                  'facet_total': facets, 'expected_total': expected, 'each_imported_object': objects}
        result['pass'] = process.returncode == 0 and len(objects) == plate['object_count'] and facets == expected and result['all_objects_manifold'] and result['input_file_unchanged']
        results.append(result)
    report = {'scope': 'Actual current-file slicer import only. Build-item placement is checked by the separate 3MF XML roundtrip. No slicing, PreForm import, Formlabs material/exposure profile, supports or Form Studio 1 process qualification claimed.',
              'plates': results, 'pass': all(r['pass'] for r in results)}
    (root / 'validation/3mf_slicer_import.json').write_text(json.dumps(report, indent=2) + '\n')
    print(json.dumps({'plate_count': len(results), 'pass': report['pass'], 'facet_total': sum(r['facet_total'] for r in results)}, indent=2))
    if not report['pass']:
        raise RuntimeError('Actual 3MF slicer import failed')


if __name__ == '__main__':
    main()
