#!/usr/bin/env python3
"""Verify native geometry in bounded, fresh FreeCAD processes.

The baseline/dimensional stage, presentation-and-reopen stage and interference
stage share an exact input-master SHA-256. The orchestrator never imports
FreeCAD itself. Use a Python interpreter compatible with the installed FreeCAD.
"""
import argparse
import copy
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys
import time
import shutil


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def assert_baseline(data, expected, require_parameters, manifest):
    if data.get('source_sha256') != expected:
        raise ValueError('Native stage input hash differs from current master.')
    expected_ids = {row['id'] for row in manifest}
    actual_ids = [row['id'] for row in data['components']]
    if len(actual_ids) != len(expected_ids) or set(actual_ids) != expected_ids:
        raise ValueError('Native checkpoint component inventory differs from the complete manifest.')
    required_checks = {'open_and_ordinary_recompute', 'feature_errors', 'native_no_custom_proxies',
                       'sketch_constraints', 'source_linked_presentations', 'principal_dimensions'}
    if not required_checks.issubset(data['checks']):
        raise ValueError('Native checkpoint is missing a required baseline check.')
    statuses = [r['status'] for r in data['components']]
    statuses.extend(r['status'] for r in data['checks'].values())
    if require_parameters:
        changes = data.get('parameter_changes', [])
        expected_parameters = {'FrameLength', 'BogieWheelbase', 'WheelDiameter', 'SolebarWeb',
                               'EndWall', 'BufferProjection and FrameLength', 'JointAllowance', 'CouplingFit'}
        if len(changes) != 8 or {row['parameter'] for row in changes} != expected_parameters:
            raise ValueError('Incomplete dimensional challenge record.')
        statuses.extend(r['status'] for r in changes)
        statuses.extend(r['restore_status'] for r in changes)
        statuses.append(data['parameter_trial_shapes']['status'])
    if not statuses or any(x != 'PASS' for x in statuses):
        raise ValueError('A required native/dimensional check did not pass.')


def run(root, parameters=False, intersections=False, resume_dimensional=None, reuse_completed_stages=False):
    start = time.time()
    root = root.resolve()
    records = root / 'records'
    master = root / 'BR_BBA_R01.FCStd'
    expected = sha(master)
    manifest_path = records / 'component_manifest.json'
    manifest = json.loads(manifest_path.read_text())
    env = dict(os.environ, QT_QPA_PLATFORM='offscreen', PYTHONDONTWRITEBYTECODE='1', MALLOC_ARENA_MAX='2')
    def call(name, *extra):
        subprocess.run([sys.executable, str(root / 'source' / name), '--root', str(root), *extra],
                       check=True, env=env)
    def run_stage(name):
        path = records / ('native_' + name + '_checks.json')
        if reuse_completed_stages and path.exists():
            saved = json.loads(path.read_text())
            trial_name = saved.get('trial_checkpoint_file')
            trial_good = (not trial_name or
                          ((root / trial_name).is_file()
                           and sha(root / trial_name) == saved.get('trial_checkpoint_sha256')))
            if (saved.get('status') == 'PASS' and saved.get('source_sha256') == expected
                and saved.get('source_sha256_after') == expected
                and saved.get('component_manifest_sha256') == sha(manifest_path)
                and saved.get('executed_checker_sha256') == sha(root / 'source/verify_native_stages.py')
                and trial_good):
                print('Reused exact completed stage', name, sha(path), flush=True)
                return
        call('verify_native_stages.py', '--stage', name)
    if resume_dimensional:
        checkpoint = Path(resume_dimensional).resolve()
        data = json.loads(checkpoint.read_text())
        provenance_path = checkpoint.parent / 'provenance.json'
        provenance = json.loads(provenance_path.read_text())
        if (provenance['native_sha256'] != expected
            or provenance['checkpoint_sha256'] != sha(checkpoint)
            or (root / provenance['checkpoint_file']).resolve() != checkpoint
            or provenance['executed_script_sha256'] != sha(root / provenance['executed_script_file'])
            or provenance['component_manifest_sha256_observed_at_recovery'] != sha(manifest_path)):
            raise ValueError('Recovered checkpoint or archived checker provenance differs.')
        assert_baseline(data, expected, parameters, manifest)
        data['status'] = 'PASS'
        data['stage_scope'] = 'Completed native baseline and eight restored dimensional challenges recovered from the exact checkpoint of an interrupted combined process. Remaining stages run afresh below.'
        data['recovered_checkpoint_sha256'] = sha(checkpoint)
        data['original_combined_process_exit_code'] = provenance['exit_code']
        data['original_combined_status'] = 'NOT COMPLETED; no aggregate acceptance taken from the interrupted process'
        data['original_executed_script_sha256'] = provenance['executed_script_sha256']
        data['recovery_provenance_file'] = str(provenance_path.relative_to(root))
        data['recovery_provenance_sha256'] = sha(provenance_path)
        data['component_manifest_sha256'] = sha(manifest_path)
        (records / 'native_dimensional_checks.json').write_text(json.dumps(data, indent=2) + '\n')
    elif reuse_completed_stages and (records / 'native_dimensional_checks.json').is_file():
        dimensional_path = records / 'native_dimensional_checks.json'
        data = json.loads(dimensional_path.read_text())
        exact = (data.get('status') == 'PASS'
                 and data.get('source_sha256') == expected
                 and data.get('component_manifest_sha256') == sha(manifest_path)
                 and data.get('executed_checker_sha256') == sha(root / 'source/verify_native_core.py')
                 and not data.get('recovered_checkpoint_sha256'))
        if exact:
            assert_baseline(data, expected, parameters, manifest)
            print('Reused exact completed dimensional stage', sha(dimensional_path), flush=True)
        else:
            call('verify_native_core.py', *(['--parameters'] if parameters else []))
            data = json.loads(dimensional_path.read_text())
            assert_baseline(data, expected, parameters, manifest)
    else:
        call('verify_native_core.py', *(['--parameters'] if parameters else []))
        data = json.loads((records / 'native_dimensional_checks.json').read_text())
        assert_baseline(data, expected, parameters, manifest)
    report = copy.deepcopy(data)
    report['status'] = 'IN PROGRESS'
    report['execution_method'] = 'Fresh-process native baseline/dimensions, presentation/restoration/reopening, then assembly intersections. Every stage is bound to the identical saved master; no healing or mesh repair.'
    report['executed_orchestrator_sha256'] = sha(Path(__file__))
    stage_records = [{'file': 'records/native_dimensional_checks.json',
                      'sha256': sha(records / 'native_dimensional_checks.json'), 'status': data['status']}]
    if parameters:
        run_stage('presentation')
        part = json.loads((records / 'native_presentation_checks.json').read_text())
        if part['source_sha256'] != expected or part['source_sha256_after'] != expected or part['status'] != 'PASS':
            raise ValueError('Presentation/restoration stage failed or changed its master.')
        report['presentation_trial'] = part['presentation_trial']
        report['linked_geometric_trial'] = part['linked_geometric_trial']
        report['presentation_trial_reassessment'] = part.get('trial_reassessment')
        report['checks']['save_close_reopen_after_restore'] = part['save_close_reopen_after_restore']
        stage_records.append({'file': 'records/native_presentation_checks.json',
                              'sha256': sha(records / 'native_presentation_checks.json'), 'status': part['status']})
    if intersections:
        run_stage('intersections')
        part = json.loads((records / 'native_intersections_checks.json').read_text())
        if part['source_sha256'] != expected or part['source_sha256_after'] != expected or part['status'] != 'PASS':
            raise ValueError('Interference stage failed or changed its master.')
        report['intersections'] = part['intersections']
        report['mesh_clearance'] = part['mesh_clearance']
        stage_records.append({'file': 'records/native_intersections_checks.json',
                              'sha256': sha(records / 'native_intersections_checks.json'), 'status': part['status']})
    if sha(master) != expected:
        raise ValueError('Verification altered the delivery master.')
    report['status'] = 'PASS'
    report['stage_records'] = stage_records
    report['source_sha256_after'] = expected
    report['bounded_orchestration_seconds'] = time.time() - start
    report['stage_scope'] = 'All explicitly requested stages completed. Physical tests remain NOT RUN; historical completion is separately reported.'
    (records / 'native_verification.json').write_text(json.dumps(report, indent=2) + '\n')
    if parameters:
        (records / 'parameter_verification.json').write_text(json.dumps(report, indent=2) + '\n')
    working = records / 'native_validation_work'
    if working.exists():
        shutil.rmtree(working)
    print(json.dumps({'status': report['status'], 'source_sha256': expected,
                      'stages': stage_records, 'seconds': time.time() - start}, indent=2))
    return report


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--root', type=Path, default=Path(__file__).resolve().parents[1])
    parser.add_argument('--parameters', action='store_true')
    parser.add_argument('--intersections', action='store_true')
    parser.add_argument('--resume-dimensional', type=Path,
                        help='Optional exact completed baseline/dimensional checkpoint; validates its input hash and every recorded result before continuing.')
    parser.add_argument('--reuse-completed-stages', action='store_true',
                        help='Reuse only complete PASS stage records bound to the identical native model, component manifest and executed stage checker.')
    args = parser.parse_args()
    run(args.root, args.parameters, args.intersections, args.resume_dimensional, args.reuse_completed_stages)
