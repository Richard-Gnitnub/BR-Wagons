#!/usr/bin/env python3
"""Package the checked R03 files; never rebuild, save CAD or re-export meshes."""
from pathlib import Path
import argparse
import hashlib
import json
import zipfile
from check_release import check


def sha(path):
    with Path(path).open('rb') as stream:
        return hashlib.file_digest(stream, 'sha256').hexdigest()


def files(root):
    return sorted(p for p in root.rglob('*') if p.is_file()
                  and '__pycache__' not in p.parts
                  and p.suffix not in {'.pyc', '.FCBak', '.gcode'}
                  and not p.name.endswith('.FCStd1'))


def archive(path, items, prefix, root):
    with zipfile.ZipFile(path, 'w', compression=zipfile.ZIP_DEFLATED, compresslevel=6) as z:
        for p in items:
            z.write(p, str(Path(prefix) / p.relative_to(root)))
    with zipfile.ZipFile(path) as z:
        bad = z.testzip()
        if bad:
            raise RuntimeError('Archive CRC failed: ' + bad)
    return {'file': str(path.resolve()), 'bytes': path.stat().st_size,
            'sha256': sha(path), 'entries': len(items), 'crc_readback': 'PASS'}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--root', type=Path, default=Path(__file__).resolve().parents[1])
    parser.add_argument('--output', type=Path, required=True)
    args = parser.parse_args()
    root = args.root.resolve(); output = args.output.resolve()
    if output == root or root in output.parents:
        raise ValueError('Archive output must be outside the project tree')
    output.mkdir(parents=True, exist_ok=True)
    result = check(root, require_slices=True)
    if not result['all_pass']:
        raise RuntimeError('Exact-current release gate failed; do not package')
    summary = json.loads((root / 'release_summary.json').read_text())
    if summary.get('revision') != 'R03':
        raise RuntimeError('Current R03 release summary is missing')
    if summary.get('native_fcstd_sha256') != result['native_sha256']:
        raise RuntimeError('Release summary names a different native file')
    detail = json.loads((root / 'validation/resin_detail_controls.json').read_text())
    if not detail.get('pass') or detail.get('snapshot_sha256') != result['native_sha256']:
        raise RuntimeError('Current native body/coupon edit evidence is missing')
    preservation = json.loads((root / 'validation/source_preservation.json').read_text())
    for row in preservation['checks']:
        if sha(root / row['file']) != row['expected_sha256']:
            raise RuntimeError('Preserved input/baseline changed: ' + row['file'])
    guide_inputs = json.loads((root / 'guide/r03/R03_resin_guide_inputs.json').read_text())
    if not guide_inputs.get('release_ready'):
        raise RuntimeError('Illustrated guide is still a draft')
    renders = json.loads((root / 'previews/render_manifest.json').read_text())
    render_input_file = root / 'previews/render_inputs.json'
    render_inputs = json.loads(render_input_file.read_text())
    if render_inputs['native_fcstd_sha256'] != result['native_sha256']:
        raise RuntimeError('Inspection renders describe a different native file')
    if render_inputs['parts_manifest_sha256'] != sha(root / 'parts_manifest.json'):
        raise RuntimeError('Inspection renders describe an earlier mesh export')
    if renders['inputs_sha256'] != sha(render_input_file):
        raise RuntimeError('Render manifest/input snapshot mismatch')
    for row in renders['views']:
        if sha(root / row['path']) != row['sha256']:
            raise RuntimeError('Inspection image has changed: ' + row['path'])
        if row['input_snapshot_sha256'] != sha(render_input_file):
            raise RuntimeError('Inspection image uses an earlier snapshot: ' + row['path'])
    inventory = root / 'SHA256SUMS.txt'
    inventory.write_text(''.join(sha(p) + '  ' + str(p.relative_to(root)) + '\n'
                                 for p in files(root) if p != inventory))
    complete = files(root)
    print_files = [p for p in complete if (p.relative_to(root).parts[0] == 'exports'
                   and p.relative_to(root).parts[1] in {'print', 'step', 'plates'})
                   or str(p.relative_to(root)) in {
                       'PRINT_PACK_README.txt', 'parts_manifest.json', 'release_summary.json',
                       'CAD/VGA_R03_Assembly.step',
                       'guide/VGA_R03_Resin_Candidate_Guide.pdf',
                       'guide/parts_list.csv', 'guide/wire_details.csv',
                       'guide/dimensional_audit.csv', 'guide/r02/detail_dimensional_audit.csv',
                       'guide/r03/body_resin_changes.csv', 'guide/r03/underframe_resin_changes.csv',
                       'guide/r03/underframe_resin_notes.txt',
                       'source/RESIN_REPRODUCTION.txt',
                       'source/RESIN_DIAGNOSTICS_README.txt', 'reference/r03/form_studio_1_sources.json'}]
    records = [archive(output / 'VGA_R03_Complete_Project.zip', complete, 'VGA_R03', root),
               archive(output / 'VGA_R03_Resin_Trial_Pack.zip', print_files, 'VGA_R03_Resin_Trial_Pack', root)]
    (output / 'VGA_R03_delivery_receipt.json').write_text(json.dumps(records, indent=2) + '\n')
    print(json.dumps(records, indent=2))


if __name__ == '__main__':
    main()
