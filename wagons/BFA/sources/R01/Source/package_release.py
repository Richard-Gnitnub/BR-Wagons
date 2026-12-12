"""Gate the saved BFA delivery, create a ZIP and read back every archived byte."""
import argparse
import csv
import hashlib
import json
from pathlib import Path
from xml.etree import ElementTree
from zipfile import ZIP_DEFLATED, ZipFile


ROOT = Path(__file__).resolve().parents[1]
MODEL = 'native/BR_BFA_R01.FCStd'
MANIFEST = 'records/native-manifest.json'
GUIDE = 'docs/BR_BFA_R01_Assembly_Guide.pdf'
GATE = 'records/release-gate.json'
SUMS = 'SHA256SUMS.txt'


def sha(path):
    with path.open('rb') as stream:
        return hashlib.file_digest(stream, 'sha256').hexdigest()


def geometry_digest(path):
    with ZipFile(path) as archive:
        view = ElementTree.fromstring(archive.read('GuiDocument.xml'))
        gui_members = {'GuiDocument.xml'} | {node.attrib['file'] for node in view.iter() if 'file' in node.attrib}
        data_members = sorted(set(archive.namelist()) - gui_members)
        digest = hashlib.sha256()
        for name in data_members:
            digest.update(name.encode('utf-8'))
            digest.update(b'\0')
            digest.update(hashlib.sha256(archive.read(name)).digest())
        return digest.hexdigest(), len(data_members)


def run_gate(root):
    def record(name):
        return json.loads((root / name).read_text())

    def verify_file(directory, name, digest):
        path = root / directory / name
        return path.is_file() and sha(path) == digest

    native_hash = sha(root / MODEL)
    manifest_hash = sha(root / MANIFEST)
    materials = record('records/presentation-equivalence.json')
    old_native = materials['verified_geometry_native_sha256']
    data_fingerprint, data_count = geometry_digest(root / MODEL)
    manifest = record(MANIFEST)
    fit = record('records/native-fit.json')
    edits = record('records/native-verification.json')
    regeneration = record('records/regeneration-verification.json')
    presentation = record('records/native-presentation.json')
    audit = record('records/donor_audit.json')
    swing = record('records/native-swing.json')
    planar = record('records/running_geometry.json')
    exported = record('records/export-verification.json')
    sliced = record('records/independent_slicer_verification.json')
    rendered = record('views/render_manifest.json')
    guide = record('records/guide-verification.json')

    def exact_pass(data, field='native_sha256', reference=old_native):
        return data['status'] == 'PASS' and data[field] == reference

    counts = {fmt: len(list((root / 'exports').rglob('*.' + fmt.lower())))
              for fmt in ('STEP', 'STL', '3MF')}
    exchange_bytes = []
    for row in exported['components']:
        for key, directory in [('step', 'step'), ('stl', 'stl'), ('geometry_3mf', '3mf/parts')]:
            if key in row:
                item = row[key]
                exchange_bytes.append(verify_file('exports/' + directory, item['file'], item['sha256']))
    for item in exported['geometry_3MF_plates']:
        exchange_bytes.append(verify_file('exports/3mf', item['file'], item['sha256']))
    for item in exported.values():
        if isinstance(item, dict) and item.get('file', '').endswith('.step'):
            exchange_bytes.append(verify_file('exports', item['file'], item['sha256']))

    image_hashes = {item['view'] + '.png': item['png_sha256'] for item in rendered['views']}
    sheet = rendered['orthographic_sheet']
    image_hashes[sheet['file']] = sheet['sha256']
    with (root / 'records/physical-running-trials.csv').open(newline='') as handle:
        trial_rows = list(csv.DictReader(handle))
    expected_running = {'single_vehicle_placements', 'paired_scenarios', 'paired_placements'}
    checks = {
        'view_only_equivalence': materials['status'] == 'PASS'
        and materials['released_native_sha256'] == native_hash
        and materials['before_non_gui_data_sha256'] == materials['after_non_gui_data_sha256'] == data_fingerprint
        and materials['non_gui_members_exact'] == data_count and materials['native_edit_dependencies_preserved'],
        'reopen_and_live_edits': exact_pass(edits, reference=native_hash) and edits['manifest_sha256'] == manifest_hash,
        'independent_regeneration': exact_pass(regeneration, reference=native_hash) and regeneration['exact_manifest_match'],
        'native_presentation_properties': exact_pass(presentation, reference=native_hash),
        'nominal_fixed_fits_and_load_removal': exact_pass(fit, reference=native_hash) and fit['ordered_vertical_removal']['status'] == 'PASS',
        'donor_audit_and_drawing': audit['status'] == 'PASS'
        and audit['conversion_comparison']['bfa_native_sha256'] == old_native
        and (root / 'records/bf002a-drawing-comparison.csv').is_file(),
        'native_swing_and_service_access': exact_pass(swing, 'native_master_sha256'),
        'planar_assessment_coverage': planar['native_master']['sha256'] == old_native
        and planar['saved_solid_sweep_sha256'] == sha(root / 'records/native-swing.json')
        and set(planar['counts']) == expected_running and planar['counts']['paired_scenarios'] >= 420,
        'exchange_format_readback': exact_pass(exported) and exported['native_manifest_sha256'] == manifest_hash
        and counts == exported['counts'] and all(exchange_bytes) and len(exchange_bytes) == sum(counts.values()),
        'slicer_import_and_fdm_diagnostic': exact_pass(sliced) and bool(sliced['fdm_slices'])
        and all(verify_file('exports/3mf', item['file'], item['sha256']) for item in sliced['imports']),
        'verified_cad_renders': rendered['status'] == 'PASS' and rendered['native']['native_sha256'] == old_native
        and rendered['native']['native_manifest_sha256'] == manifest_hash
        and all(verify_file('views', filename, digest) for filename, digest in image_hashes.items()),
        'illustrated_guide_readback': guide['status'] == 'PASS' and guide['native_sha256'] == old_native
        and sha(root / GUIDE) == guide['assembly_guide_sha256']
        and guide['render_manifest_sha256'] == sha(root / 'views/render_manifest.json'),
        'prototype_uncertainties_recorded': (root / 'records/prototype-research.md').is_file()
        and (root / 'reference/BR_BF002A_Issue_2_source.md').is_file()
        and 'provisional' in manifest['identity']['description'],
        'physical_trials_open': bool(trial_rows) and fit['physical'] == 'NOT RUN'
        and all(all(row[k] == 'NOT RUN' for k in ('empty_push', 'empty_pull', 'loaded_push', 'loaded_pull'))
                for row in trial_rows)
        and swing['physical_running'] == planar['physical_trials'] == sliced['physical_print'] == 'NOT RUN',
    }
    passed = all(checks.values())
    result = dict(
        status='PASS' if passed else 'FAIL', passed=passed, native_sha256=native_hash,
        geometry_tests_native_sha256=old_native, native_data_sha256=data_fingerprint,
        native_manifest_sha256=manifest_hash, checks={key: 'PASS' if value else 'FAIL' for key, value in checks.items()},
        scope='Exact-file digital delivery. Planar assessment records running limits. Individual 1987–89 appearance and physical trials remain open.',
        exports=counts, configurations={'empty': len(manifest['arrangements']['assembled']),
                                       'loaded': len(manifest['arrangements']['loaded'])},
        physical_trials='NOT RUN',
    )
    (root / GATE).write_text(json.dumps(result, indent=2) + '\n')
    if not passed:
        raise ValueError(f'Exact release gate failures: {[key for key, ok in checks.items() if not ok]}')
    return result


def package(root, out):
    gate = run_gate(root)
    name = 'BR_BFA_R01_Complete_Project.zip'
    paths = sorted(p.relative_to(root) for p in root.rglob('*') if p.is_file()
                   and p.name not in {SUMS, name}
                   and not any(part.startswith('.') or part == '__pycache__' for part in p.relative_to(root).parts)
                   and p.suffix.lower() not in {'.fcbak', '.pyc'})
    sums = {p.as_posix(): sha(root / p) for p in paths}
    (root / SUMS).write_text(''.join(f'{h}  {p}\n' for p, h in sums.items()))
    out.mkdir(parents=True, exist_ok=True)
    archive_path = out / name
    with ZipFile(archive_path, 'w', ZIP_DEFLATED, compresslevel=6) as archive:
        for p in paths + [Path(SUMS)]:
            archive.write(root / p, 'BR_BFA_R01/' + p.as_posix())
    with ZipFile(archive_path) as archive:
        if archive.testzip() or len(archive.namelist()) != len(sums) + 1:
            raise ValueError('ZIP readback or inventory failed')
        for p, h in sums.items():
            with archive.open('BR_BFA_R01/' + p) as stream:
                if hashlib.file_digest(stream, 'sha256').hexdigest() != h:
                    raise ValueError(f'Archive readback changed {p}')
    archive_hash = sha(archive_path)
    (out / (name + '.sha256')).write_text(f'{archive_hash}  {name}\n')
    print(json.dumps({'archive_sha256': archive_hash, 'members': len(sums) + 1,
                      'bytes': archive_path.stat().st_size, 'gate': gate}, indent=2))


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--root', type=Path, default=ROOT)
    parser.add_argument('--output', type=Path, required=True)
    args = parser.parse_args()
    package(args.root.resolve(), args.output.resolve())
