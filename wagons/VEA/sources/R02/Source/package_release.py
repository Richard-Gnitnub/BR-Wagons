"""Package the completed R02 release with a SHA-256 inventory.

Run from any directory: python3 source/package_release.py --root PACK_DIRECTORY
The default root is the parent of this source directory. No CAD is modified.
"""
from pathlib import Path
import argparse
import hashlib
import json
import zipfile


def sha256(path):
    digest = hashlib.sha256()
    with path.open('rb') as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b''):
            digest.update(chunk)
    return digest.hexdigest()


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--root', type=Path, default=Path(__file__).resolve().parents[1])
    args = parser.parse_args()
    root = args.root.resolve()
    validation = json.loads((root / 'evidence/final_validation.json').read_text())
    assert validation.get('complete') is True, 'Native/export verification is incomplete'
    assert not any(t['status'] == 'FAIL' for t in validation['tests']), 'Validation contains a failure'
    assert len(validation['parameter_checks']) == 12
    assert len(list((root / 'STL').glob('*.stl'))) == 7
    assert len(list((root / 'STEP').glob('*.step'))) == 2
    assert len(list((root / 'previews').glob('*.blend'))) == 1
    for relative in ['CAD/VEA_Vanwide_R02.FCStd',
                     'guide/VEA_Vanwide_R02_Comparison.pdf',
                     'previews/VEA_Vanwide_R02_comparison.png',
                     'evidence/completed_job_brief.json', 'README_FIRST.txt']:
        assert (root / relative).is_file(), relative

    manifest = root / 'MANIFEST_SHA256.json'
    files = []
    for path in sorted(root.rglob('*')):
        if not path.is_file() or path == manifest:
            continue
        relative = path.relative_to(root)
        if 'render_meshes' in relative.parts or '__pycache__' in relative.parts:
            continue
        if path.suffix.lower() in ['.fcbak', '.blend1', '.pyc'] or path.name.startswith('_reopen_check'):
            continue
        files.append(path)
    records = [{'path': p.relative_to(root).as_posix(),
                'bytes': p.stat().st_size, 'sha256': sha256(p)} for p in files]
    manifest.write_text(json.dumps({
        'release': 'VEA Vanwide R02',
        'scope': 'Every packaged file except this manifest. Reproducible render caches and application backup files are omitted.',
        'files': records
    }, indent=2) + '\n')

    archive = root.parent / 'VEA_Vanwide_R02_Complete.zip'
    with zipfile.ZipFile(archive, 'w', compression=zipfile.ZIP_DEFLATED, compresslevel=6) as package:
        for path in files + [manifest]:
            package.write(path, (Path(root.name) / path.relative_to(root)).as_posix())
    with zipfile.ZipFile(archive) as package:
        assert package.testzip() is None, 'ZIP integrity check failed'
        for record in records:
            name = (Path(root.name) / record['path']).as_posix()
            assert hashlib.sha256(package.read(name)).hexdigest() == record['sha256'], name
    print(json.dumps({'archive': str(archive), 'bytes': archive.stat().st_size,
                      'sha256': sha256(archive), 'packaged_files': len(files) + 1,
                      'stl_files': 7, 'step_files': 2,
                      'zip_integrity': 'PASS', 'all_file_hashes': 'PASS'}, indent=2))


if __name__ == '__main__':
    main()
