#!/usr/bin/env python3
"""Read-only exact-file release checks for the native VGA project.

The check never rebuilds, saves, remeshes, repairs or substitutes geometry.
It prevents reports for earlier exports being presented as current evidence.
"""
import argparse
import hashlib
import json
from pathlib import Path


def digest(path):
    with Path(path).open('rb') as stream:
        return hashlib.file_digest(stream, 'sha256').hexdigest()


def read(path):
    return json.loads(Path(path).read_text())


def check(root, require_slices=True):
    root = Path(root).resolve()
    manifest = read(root / 'parts_manifest.json')
    checks = []

    def record(label, passed, **evidence):
        checks.append({'check': label, 'pass': bool(passed), **evidence})

    native = root / 'CAD/VGA_Native_R02.FCStd'
    native_sha = digest(native)
    record('Delivered native file matches export source', native_sha == manifest['native_source_sha256'], actual_sha256=native_sha, recorded_sha256=manifest['native_source_sha256'])
    reopen = read(root / 'validation/delivered_native_reopen.json')
    record('Delivered native file matches fresh-process reopen', native_sha == reopen['source_sha256'], actual_sha256=native_sha, recorded_sha256=reopen['source_sha256'])
    record('Fresh-process reopen and snapshot comparison pass', reopen.get('pass', False) and reopen.get('comparison_to_verified_snapshot', {}).get('pass', False))
    display = read(root / 'validation/native_display.json')
    display_save = read(root / 'validation/native_display_save.json')
    record('Delivered native file matches saved GUI appearance', native_sha == display_save.get('saved_sha256'))
    record('Saved display settings and default groups verified', display.get('all_requested_values_saved', False)
           and display.get('assembled_visible', False) and display.get('exploded_hidden', False)
           and display.get('reference_mesh_hidden', False) and display.get('metal_details_visible', False)
           and display.get('geometry_volume_change_max_mm3', float('inf')) <= .001)
    viewport = read(root / 'validation/native_viewport/native_viewport_capture.json')
    record('Native assembled/exploded viewport evidence matches delivered file',
           viewport.get('status') == 'PASS' and viewport.get('source_sha256') == native_sha
           and viewport.get('final_source_sha256') == native_sha
           and viewport.get('native_pixels_visually_reviewed', False)
           and viewport.get('all_requested_display_settings_read_from_saved_copy', False)
           and viewport.get('same_component_definitions_verified', False)
           and not viewport.get('geometry_changed', True) and not viewport.get('document_saved', True))
    for capture in viewport['captures']:
        for kind in ['viewport', 'gui']:
            record('Native '+capture['arrangement']+' '+kind+' capture matches reviewed evidence',
                   digest(root / capture[kind+'_file']) == capture[kind+'_sha256'])
    native_tests = read(root / 'validation/independent_native_final.json')
    record('Final independent native checks passed', native_tests.get('pass', False))
    interfaces = read(root / 'validation/r01_interface_preservation.json')
    record('Accepted principal and mechanical interfaces preserved', interfaces.get('status') == 'PASS' and interfaces.get('R02_sha256') == native_sha)
    record('Export roundtrip checks passed', manifest['all_export_checks_passed'])

    rows = manifest['parts'] + manifest['fit_coupons']
    summary = read(root / 'validation/slicing/slicing_summary.json') if require_slices else None
    summary_rows = {r['name']: r for r in summary['parts']} if summary else {}
    final_profile_sha = digest(root / 'source/VGA_X1C_02_PLA_diagnostic.ini') if require_slices else None
    for row in rows:
        for key, hash_key in [('assembly_stl', 'assembly_sha256'), ('print_stl', 'print_sha256'), ('step', 'step_sha256')]:
            file = root / row[key]
            actual = digest(file)
            record(row['name'] + ' ' + key + ' matches manifest', actual == row[hash_key], file=row[key], actual_sha256=actual, recorded_sha256=row[hash_key])
        if require_slices:
            folder = root / 'validation/slicing' / row['name']
            report = read(folder / 'slice_report.json')
            actual = digest(root / row['print_stl'])
            recorded = report['input']['sha256']
            record(row['name'] + ' actual slice uses delivered STL', actual == recorded == row['print_sha256'], actual_sha256=actual, recorded_sha256=recorded)
            record(row['name'] + ' summary uses delivered STL', summary_rows.get(row['name'], {}).get('input_sha256') == actual)
            profile_sha = digest(folder / 'diagnostic_profile.ini')
            record(row['name'] + ' actual profile matches slice report', profile_sha == report['profile_sha256'], actual_sha256=profile_sha)
            record(row['name'] + ' uses the delivered final profile', profile_sha == final_profile_sha and report.get('profile_application_check', {}).get('pass', False))
            record(row['name'] + ' bounded slice checks pass', report.get('bounded_slice_checks_passed', False))
    step = manifest['assembled_step']
    record('Assembled STEP matches manifest', digest(root / step['file']) == step['sha256'])
    for plate in manifest['plates']:
        record('Geometry-only plate matches manifest', digest(root / plate['file']) == plate['sha256'], file=plate['file'])
    if require_slices:
        record('All current slices represented', len(summary_rows) == len(rows) and summary.get('all_bounded_checks_passed', False))
        imports = read(root / 'validation/3mf_slicer_import.json')
        import_rows = imports.get('plates', [imports])
        by_file = {r['file']: r for r in import_rows}
        for plate in manifest['plates']:
            actual = digest(root / plate['file'])
            imp = by_file.get(plate['file'], {})
            record('Actual slicer import uses current plate', imp.get('sha256') == actual and imp.get('pass', False), file=plate['file'])
    return {'status': 'PASS' if all(c['pass'] for c in checks) else 'FAIL',
            'scope': 'Exact current native/export/slice identity checks only; no physical test or maximum surface-deviation claim.',
            'native_sha256': native_sha, 'assembly_parts': len(manifest['parts']),
            'fit_coupons': len(manifest['fit_coupons']), 'checks': checks,
            'all_pass': all(c['pass'] for c in checks)}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--root', type=Path, default=Path(__file__).resolve().parents[1])
    parser.add_argument('--without-slices', action='store_true', help='Intermediate native/export identity check only')
    args = parser.parse_args()
    report = check(args.root, not args.without_slices)
    out = args.root / 'validation/release_integrity.json'
    out.write_text(json.dumps(report, indent=2) + '\n')
    print(json.dumps({k: v for k, v in report.items() if k != 'checks'}, indent=2))
    if not report['all_pass']:
        raise RuntimeError('Release evidence mismatch; inspect ' + str(out))


if __name__ == '__main__':
    main()
