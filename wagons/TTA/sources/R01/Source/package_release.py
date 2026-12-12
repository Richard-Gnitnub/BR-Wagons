#!/usr/bin/env python3
"""Package the frozen TTA release, excluding generated backups and scratch logs.

This checks the release identity and writes checksums; it does not rerun CAD tests.
Run from any working directory: python3 source/package_release.py
"""
from pathlib import Path
import hashlib
import json
import shutil
import zipfile

ROOT = Path(__file__).resolve().parents[1]
EXPECTED_NATIVE_SHA256 = '61ee508e918d963ba4feb0bdf1551ab6369c497c5fa22427dbd491fd37586568'


def sha256(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def include(path):
    rel = path.relative_to(ROOT)
    if not path.is_file() or '__pycache__' in rel.parts:
        return False
    if path.suffix.lower() in {'.pyc', '.fcbak', '.blend1'}:
        return False
    if rel.parts[0] == 'evidence' and path.suffix == '.txt':
        return path.name in {'BR_3D_Modelling_Standard_R01.txt', 'source_audit.txt'}
    return path.name != 'SHA256SUMS.txt'


native = ROOT / 'CAD/TTA_TT077A_R01.FCStd'
assert sha256(native) == EXPECTED_NATIVE_SHA256, 'Master changed; review and revalidate before packaging.'
report = json.loads((ROOT / 'evidence/native_verification.json').read_text())
assert report['model_sha256'] == EXPECTED_NATIVE_SHA256 and report['pass'], 'Native verification mismatch.'
assert (ROOT / 'guide/TTA_TT077A_R01_Guide.pdf').is_file(), 'Final illustrated guide is missing.'
shutil.copyfile(ROOT / 'guide/README.txt', ROOT / 'README.txt')
paths = sorted((p for p in ROOT.rglob('*') if include(p)), key=lambda p: p.relative_to(ROOT).as_posix())
checksums = ROOT / 'SHA256SUMS.txt'
checksums.write_text(''.join(f'{sha256(p)}  {p.relative_to(ROOT).as_posix()}\n' for p in paths))
output = ROOT.parent / 'TTA_TT077A_R01_Complete_Pack.zip'
with zipfile.ZipFile(output, 'w', compression=zipfile.ZIP_DEFLATED, compresslevel=6) as archive:
    for path in paths + [checksums]:
        archive.write(path, (Path(ROOT.name) / path.relative_to(ROOT)).as_posix())
with zipfile.ZipFile(output) as archive:
    assert archive.testzip() is None, 'Archive CRC error.'
    assert len(archive.namelist()) == len(paths) + 1
print(json.dumps({'file': str(output), 'files': len(paths) + 1, 'bytes': output.stat().st_size,
                  'sha256': sha256(output), 'native_sha256': EXPECTED_NATIVE_SHA256,
                  'archive_crc': 'PASS'}, indent=2))
