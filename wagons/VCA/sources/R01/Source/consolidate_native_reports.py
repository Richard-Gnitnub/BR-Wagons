"""Consolidate independently executed VCA native checks without weakening gates.

The baseline and seven parameter trials must all have completed successfully,
must bind to the current delivered master, and must use the same geometry
manifest and validator revision. Full individual reports remain in records/.
"""
import hashlib
import json
from pathlib import Path
import time

ROOT = Path(__file__).resolve().parents[1]
TRIALS = ['WallThickness', 'CentralOpening', 'LatchWellWidth', 'RoofRise',
          'JointClearance', 'HandbrakeLengthL', 'Explode']


def digest(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def main():
    paths = [('baseline', ROOT/'records/native_baseline.json')]
    paths += [(trial, ROOT/'records/native_trials'/(trial+'.json')) for trial in TRIALS]
    reports = [(name, path, json.loads(path.read_text())) for name, path in paths]
    current_master = digest(ROOT/'VCA_R01.FCStd')
    current_validator = digest(ROOT/'source/validate_vca.py')
    manifest = json.loads((ROOT/'records/build_manifest.json').read_text())
    geometry_payload = {'rows': manifest['rows'], 'components': [
        {key: row[key] for key in ('id', 'object_name', 'volume_mm3', 'bbox')}
        for row in manifest['parts']+manifest.get('references', [])]}
    current_geometry = hashlib.sha256(json.dumps(geometry_payload, sort_keys=True).encode()).hexdigest()
    failures = []
    for name, path, report in reports:
        if report.get('status') != 'PASS' or not report.get('finished_utc'):
            failures.append(name+': not a completed PASS report')
        if report.get('master_sha256') != current_master:
            failures.append(name+': master hash differs from delivered file')
        if report.get('manifest_geometry_sha256') != current_geometry:
            failures.append(name+': geometry manifest differs')
        if report.get('validator_sha256') != current_validator:
            failures.append(name+': validator revision differs')
        if name == 'baseline':
            checks = {row['name']: row['status'] for row in report.get('checks', [])}
            for required in ['Saved master single valid solids', 'Self-contained native construction',
                             'Save close reopen preserves geometry', 'Principal dimensions from actual geometry',
                             'Critical sections and interface spot checks', 'Physical component pairs do not overlap',
                             'Assumed wheel axle and flange envelopes are clear',
                             'Brake-pack-only nominal axle entry paths are clear',
                             'Continuous nominal wheelset and carrier removal paths',
                             'Eight nominal bought cap heads clear physical components',
                             'Nominal straight screwdriver access to eight fixings',
                             'Delivered master remains byte-for-byte unchanged']:
                if checks.get(required) != 'PASS':
                    failures.append(name+': required gate absent or failed: '+required)
        if name != 'baseline':
            edits = report.get('details', {}).get('parameter_edits', [])
            if len(edits) != 1 or edits[0].get('parameter') != name:
                failures.append(name+': expected exactly the named parameter trial')
            checks = {row['name']: row['status'] for row in report.get('checks', [])}
            for required in ['Meaningful geometry response to '+name,
                             'Same edited document restores baseline after '+name,
                             'All restored parameters survive save close reopen',
                             'Delivered master remains byte-for-byte unchanged']:
                if checks.get(required) != 'PASS':
                    failures.append(name+': required gate absent or failed: '+required)
    if failures:
        raise SystemExit('Cannot consolidate incomplete or mismatched reports:\n'+'\n'.join(failures))
    base = reports[0][2]
    result = {
        'schema': 'VCA-independent-verification-consolidated-1',
        'status': 'PASS',
        'phase': 'baseline plus seven independent parameter trials',
        'started_utc': min(report['started_utc'] for _, _, report in reports),
        'finished_utc': time.strftime('%Y-%m-%dT%H:%M:%SZ', time.gmtime()),
        'master': str(ROOT/'VCA_R01.FCStd'),
        'master_sha256': current_master,
        'manifest_geometry_sha256': current_geometry,
        'validator_sha256': current_validator,
        'consolidator_sha256': digest(__file__),
        'runtime': base['runtime'],
        'occ': base['occ'],
        'method': 'Independent stock-FreeCAD processes read the same frozen master. Each parameter trial edits and restores its own working document, checks all source solids and both linked arrangements, and saves/closes/reopens the restored document. Reports are combined only after matching file, geometry and validator hashes.',
        'checks': [dict(check, source_report=str(path.relative_to(ROOT)))
                   for _, path, report in reports for check in report['checks']],
        'details': dict(base.get('details', {})),
        'gui_inspection': base['gui_inspection'],
        'physical_trials': base['physical_trials'],
        'source_reports': [dict(name=name, file=str(path.relative_to(ROOT)), sha256=digest(path),
                                started_utc=report['started_utc'], finished_utc=report['finished_utc'],
                                status=report['status']) for name, path, report in reports],
        'diagnostic_history': 'pre_correction_native_diagnostic.json records the detected lower-runner/headstock interference. That older diagnostic is superseded by these corrected-master results.'}
    result['details']['parameter_edits'] = [report['details']['parameter_edits'][0]
                                           for name, _, report in reports if name != 'baseline']
    result['checks'].append({'name': 'All eight completed phase reports bind to the delivered master and validator',
                             'status': 'PASS', 'report_count': len(reports),
                             'parameter_trials': TRIALS})
    target = ROOT/'records/independent_verification.json'
    target.write_text(json.dumps(result, indent=2)+'\n')
    print('PASS consolidated native verification:', len(result['checks']), 'checks,', len(TRIALS), 'parameter trials')


if __name__ == '__main__':
    main()
