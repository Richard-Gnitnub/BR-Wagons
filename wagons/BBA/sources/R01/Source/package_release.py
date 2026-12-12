"""Build and independently extract/check the actual BBA delivery archive.

This standard-library stage checks every archived byte against SHA256SUMS,
then invokes stock FreeCAD to check the extracted native model. Exported files
must have the exact hashes already assessed by the independent export reader.
The final archive audit is a sidecar to avoid a self-referential archive hash.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import time
import zipfile


def sha(path):
    h = hashlib.sha256()
    with Path(path).open('rb') as f:
        for block in iter(lambda: f.read(1024 * 1024), b''):
            h.update(block)
    return h.hexdigest()


def content_files(root):
    return sorted(p for p in root.rglob('*') if p.is_file())


def make_archive(root, destination):
    root, destination = root.resolve(), destination.resolve()
    if root in destination.parents:
        raise ValueError('Place the ZIP outside its own input directory.')
    unwanted = [str(p.relative_to(root)) for p in content_files(root)
                if p.suffix.lower() in ('.fcbak', '.pyc') or '__pycache__' in p.parts]
    if unwanted:
        raise ValueError('Remove project-local transient files before packaging: ' + str(unwanted))
    manifest = root / 'SHA256SUMS.txt'
    paths = [p for p in content_files(root) if p != manifest]
    manifest.write_text(''.join(sha(p) + '  ' + p.relative_to(root).as_posix() + '\n'
                                for p in paths), encoding='utf-8')
    with zipfile.ZipFile(destination, 'w', zipfile.ZIP_DEFLATED, compresslevel=6,
                         allowZip64=True) as z:
        for p in content_files(root):
            z.write(p, (Path(root.name) / p.relative_to(root)).as_posix())
    checksum = destination.with_name(destination.name + '.sha256')
    checksum.write_text(sha(destination) + '  ' + destination.name + '\n', encoding='ascii')
    return {'archive': str(destination), 'sha256': sha(destination),
            'bytes': destination.stat().st_size, 'files': len(paths) + 1,
            'checksum_sidecar': str(checksum)}


def verify_archive(archive, output, work=None, freecad_python=None):
    started = time.time()
    archive, output = archive.resolve(), output.resolve()
    temporary = tempfile.TemporaryDirectory(prefix='bba_delivery_') if work is None else None
    extraction = Path(temporary.name) if temporary else Path(work).resolve()
    extraction.mkdir(parents=True, exist_ok=True)
    if any(extraction.iterdir()):
        raise ValueError('Verification extraction directory must be empty.')
    failures = []
    with zipfile.ZipFile(archive) as z:
        entries = [i for i in z.infolist() if not i.is_dir()]
        roots = {Path(i.filename).parts[0] for i in entries}
        if len(roots) != 1 or len({i.filename for i in entries}) != len(entries):
            raise ValueError('Archive must have one project root and no duplicate members.')
        for item in entries:
            q = Path(item.filename)
            if q.is_absolute() or '..' in q.parts:
                raise ValueError('Unsafe ZIP member: ' + item.filename)
        project_name = next(iter(roots))
        prefix = project_name + '/'
        expected = {}
        for line in z.read(prefix + 'SHA256SUMS.txt').decode('utf-8').splitlines():
            digest, relative = line.split('  ', 1)
            if relative in expected:
                raise ValueError('Duplicate checksum entry: ' + relative)
            expected[relative] = digest
        actual = {}
        for item in entries:
            relative = item.filename[len(prefix):]
            h = hashlib.sha256()
            # Reading each member to EOF checks its ZIP CRC and hashes its actual
            # uncompressed bytes, without retaining a second complete export set.
            with z.open(item) as stream:
                for block in iter(lambda: stream.read(1024 * 1024), b''):
                    h.update(block)
            if relative != 'SHA256SUMS.txt':
                actual[relative] = h.hexdigest()
        if actual != expected:
            failures.append('Archived file set or SHA-256 differs from internal manifest.')
        export = json.loads(z.read(prefix + 'records/export_manifest.json'))
        export_check = json.loads(z.read(prefix + 'records/export_verification.json'))
        if (export.get('native_sha256_before') != actual.get('BR_BBA_R01.FCStd')
            or export.get('native_sha256_after') != actual.get('BR_BBA_R01.FCStd')
            or export.get('source_component_manifest_sha256') != actual.get('records/component_manifest.json')):
            failures.append('Export manifest native/component inputs differ from delivered bytes.')
        if export_check.get('status') != 'PASS':
            failures.append('Export readback report is not PASS.')
        if export_check.get('export_manifest_sha256') != actual.get('records/export_manifest.json'):
            failures.append('Export readback report is bound to a different export manifest.')
        if export_check.get('native_sha256') != actual.get('BR_BBA_R01.FCStd'):
            failures.append('Export readback report is bound to a different native model.')
        if export_check.get('verifier_sha256') != actual.get('source/verify_exports_core.py'):
            failures.append('Executed export-checker core differs from delivered source.')
        extension = export_check.get('assembly_verification_extension', {})
        if (not extension or extension.get('sha256') != actual.get(extension.get('file'))
            or extension.get('core_sha256') != actual.get(extension.get('core_file'))):
            failures.append('Executed bounded assembly reader differs from delivered source.')
        if not export_check.get('stages'):
            failures.append('Export readback report has no completed stage records.')
        for stage, row in export_check.get('stages', {}).items():
            if row.get('status') != 'PASS' or actual.get(row.get('file')) != row.get('sha256'):
                failures.append('Export stage record changed or did not pass: ' + stage)
            else:
                stage_data = json.loads(z.read(prefix + row['file']))
                signature = stage_data.get('signature', {})
                if (signature.get('native_sha256') != actual.get('BR_BBA_R01.FCStd')
                    or signature.get('export_manifest_sha256') != actual.get('records/export_manifest.json')
                    or signature.get('verifier_sha256') != actual.get('source/verify_exports_core.py')):
                    failures.append('Export stage input binding differs: ' + stage)
        hash_checks = []
        def visit(value):
            if isinstance(value, dict):
                pairs = [('file', 'sha256')] + [(k, k + '_sha256') for k in
                         ('step', 'assembly_stl', 'stl', 'three_mf')]
                for name_key, digest_key in pairs:
                    if isinstance(value.get(name_key), str) and isinstance(value.get(digest_key), str):
                        good = actual.get(value[name_key]) == value[digest_key]
                        hash_checks.append({'file': value[name_key], 'status': 'PASS' if good else 'FAIL'})
                        if not good:
                            failures.append('Verified export bytes changed: ' + value[name_key])
                for value2 in value.values():
                    visit(value2)
            elif isinstance(value, list):
                for value2 in value:
                    visit(value2)
        visit(export)
        # Only these files are required by the actual native-reader process.
        # Every other member has already received a complete byte/CRC check.
        selected = ['BR_BBA_R01.FCStd', 'records/component_manifest.json',
                    'records/build_record.json', 'records/export_manifest.json',
                    'source/verify_delivery_native.py']
        for relative in selected:
            z.extract(prefix + relative, extraction)
    root = extraction / project_name
    extracted_before = {p.relative_to(root).as_posix(): sha(p) for p in content_files(root)}
    if any(extracted_before.get(name) != actual[name] for name in selected):
        failures.append('Extracted native-reader inputs differ from archived bytes.')
    native_result_path = extraction / 'native_delivery_readback.json'
    env = dict(os.environ, QT_QPA_PLATFORM='offscreen', PYTHONDONTWRITEBYTECODE='1')
    interpreter = freecad_python or sys.executable
    proc = subprocess.run([str(interpreter), str(root / 'source/verify_delivery_native.py'),
                           '--root', str(root), '--output', str(native_result_path)],
                          capture_output=True, text=True, env=env)
    if proc.returncode:
        failures.append('Extracted native model readback failed.')
    native = json.loads(native_result_path.read_text()) if native_result_path.exists() else {
        'status': 'FAIL', 'stdout': proc.stdout[-5000:], 'stderr': proc.stderr[-5000:]}
    if native.get('status') != 'PASS':
        failures.append('Extracted native readback report is not PASS.')
    extracted_after = {p.relative_to(root).as_posix(): sha(p) for p in content_files(root)}
    if extracted_after != extracted_before:
        failures.append('Readback changed extracted project files.')
    result = {
        'status': 'PASS' if not failures else 'FAIL',
        'archive_name': archive.name, 'archive_sha256': sha(archive),
        'archive_bytes': archive.stat().st_size, 'zip_crc': 'PASS',
        'archive_read_method': 'Stream every member completely through ZIP CRC and SHA-256; extract the native model and its four reader dependencies only. No second full export set is needed.',
        'archived_files': len(entries), 'sha256_checked_files': len(expected),
        'exact_file_inventory': actual == expected,
        'extracted_for_native_readback': selected,
        'readback_preserved_extracted_files': extracted_after == extracted_before,
        'export_validation': 'Actual archived byte hashes bind every export to the supplied independent readback report.',
        'export_file_hash_checks': hash_checks,
        'extracted_native_readback': native,
        'native_readback_python': str(interpreter),
        'historical_1987_89_identity': 'FAIL: requested individual dated condition remains unproved.',
        'physical_printing_assembly_painting_running': 'NOT RUN',
        'failures': failures, 'seconds': time.time() - started,
    }
    output.write_text(json.dumps(result, indent=2) + '\n')
    if temporary:
        temporary.cleanup()
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest='command', required=True)
    build = sub.add_parser('build')
    build.add_argument('--root', type=Path, required=True)
    build.add_argument('--archive', type=Path, required=True)
    verify = sub.add_parser('verify')
    verify.add_argument('--archive', type=Path, required=True)
    verify.add_argument('--output', type=Path, required=True)
    verify.add_argument('--work', type=Path)
    verify.add_argument('--freecad-python', type=Path,
                        help='Python interpreter that can import the installed FreeCAD modules; defaults to the current interpreter.')
    args = parser.parse_args()
    result = make_archive(args.root, args.archive) if args.command == 'build' else verify_archive(args.archive, args.output, args.work, args.freecad_python)
    print(json.dumps({k: v for k, v in result.items() if k not in ('export_file_hash_checks', 'extracted_native_readback')}, indent=2))
    if result.get('status') == 'FAIL':
        raise SystemExit(2)


if __name__ == '__main__':
    main()
