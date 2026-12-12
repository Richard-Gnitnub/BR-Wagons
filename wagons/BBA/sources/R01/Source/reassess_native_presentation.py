#!/usr/bin/env python3
"""Reassess a preserved presentation checkpoint using its actual phase baseline.

This performs no CAD edit and reruns no measured trial. It authenticates the
unaltered failed checkpoint, genuinely executed checker and independent native
coil Boolean diagnostic, then derives a separate, transparent assessment.
"""
import argparse
import copy
import hashlib
import json
from pathlib import Path
import zipfile


ARCHIVE = Path('records/verification_attempts/presentation_volume_diagnostic')
ASSESSMENT = Path('records/native_presentation_trial_reassessment.json')
CHECKPOINT = Path('records/native_presentation_trial_checks.json')


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def encoded(data):
    return (json.dumps(data, indent=2) + '\n').encode('utf-8')


def require(condition, message):
    if not condition:
        raise ValueError(message)


def derive(root):
    root = Path(root).resolve()
    archive = root / ARCHIVE
    preservation_path = archive / 'preservation.json'
    preservation = json.loads(preservation_path.read_text())
    trial_archive = archive / 'edited_trial_native.FCStd'
    def evidence_native(name):
        candidate = root / name
        if candidate.is_file():
            return candidate
        if name == preservation['saved_trial']['file']:
            return trial_archive
        return candidate
    raw_path = archive / 'native_presentation_trial_checks_raw.json'
    raw = json.loads(raw_path.read_text())
    for item in preservation['files']:
        require(sha(root / item['archive']) == item['sha256'], 'Preserved evidence changed: ' + item['archive'])
    require(sha(root / preservation['master']['file']) == preservation['master']['sha256'], 'Original master changed.')
    require(sha(evidence_native(preservation['saved_trial']['file'])) == preservation['saved_trial']['sha256'], 'Saved edited native changed.')
    require(sha(trial_archive) == preservation['saved_trial']['sha256'], 'Archived edited native differs.')
    require(raw['status'] == preservation['checkpoint_status'] == 'FAIL', 'Raw failure must remain preserved.')
    require(raw['source_sha256'] == raw['source_sha256_after'] == preservation['master']['sha256'], 'Raw master binding differs.')
    require(raw['saved_trial_sha256'] == preservation['saved_trial']['sha256'], 'Raw trial binding differs.')
    manifest_path = root / 'records/component_manifest.json'
    manifest = json.loads(manifest_path.read_text())
    require(raw['component_manifest_sha256'] == sha(manifest_path), 'Manifest changed.')
    executed_path = archive / 'verify_native_stages_executed.py'
    require(raw['executed_checker_sha256'] == sha(executed_path), 'Archived executed checker differs.')
    p = raw['presentation_trial']
    before = p['source_signatures_before']
    during = p['source_signatures_during']
    ids = {row['id'] for row in manifest}
    require(len(ids) == len(manifest) == 108 and set(before) == set(during) == ids, 'Incomplete source signature inventory.')
    require(before == during, 'Presentation changed a recorded source signature.')
    require(not p['changed_source_breps'], 'Presentation BREP invariance did not pass.')
    require(len(p['measurements']) == 4 and all(row['status'] == 'PASS' and
            abs(row['measured'] - row['expected']) < .0001 for row in p['measurements']), 'Presentation measurements incomplete or failed.')
    require(set(p['trial']) == {'BogieYawB', 'CouplingYawB', 'ExplodeDistance', 'DeckExplode'}, 'Presentation controls differ.')
    geometric = raw['linked_geometric_trial']
    require(geometric['status'] == 'PASS' and not geometric['invalid_changed_definitions'] and
            len(geometric['measurements']) == 4 and all(row['status'] == row['restore_status'] == 'PASS'
            and abs(row['changed'] - row['baseline'] - row['expected_delta']) < .0001
            and abs(row['restored_value'] - row['baseline']) < .0001
            for row in geometric['measurements']), 'Geometry trial/restoration did not pass.')
    require({row['role'] for row in geometric['measurements']} ==
            {'source buffer', 'assembled buffer link', 'exploded buffer link', 'coupling cavity'}, 'Missing linked geometry measurement.')
    diagnostic_path = archive / 'coil_geometry_comparison.json'
    diagnostic = json.loads(diagnostic_path.read_text())
    diagnostic_code = archive / 'diagnose_coils.py'
    require(diagnostic['status'] == 'PASS' and diagnostic['raw_checkpoint_sha256'] == sha(raw_path)
            and diagnostic['executed_diagnostic_sha256'] == sha(diagnostic_code), 'Diagnostic provenance differs.')
    for item in diagnostic['native_inputs']:
        require(item['preserved'] and sha(evidence_native(item['file'])) == item['sha256'], 'Diagnostic native input changed.')
    expected_drifts = {'FBT6_LA_AxleboxAndCoils', 'FBT6_LB_AxleboxAndCoils'}
    observed_drifts = {key for key in ids if abs(before[key]['volume_mm3'] - raw['source_volumes_before'][key]) > 1e-5}
    require(observed_drifts == set(p['changed_source_volumes']) == expected_drifts,
            'Failure contains differences outside the diagnosed baseline drift.')
    require({row['id'] for row in diagnostic['comparisons']} == expected_drifts, 'Diagnostic inventory differs.')
    details = []
    for row in diagnostic['comparisons']:
        key = row['id']
        for label, native_name in [('original', preservation['master']['file']), ('trial', preservation['saved_trial']['file'])]:
            item = row[label]
            require(item['valid'] and item['solids'] == 1, 'Diagnostic shape is invalid or not one solid.')
            require(sha(root / item['file']) == item['raw_brep_sha256'], 'Diagnostic BREP extract changed.')
            with zipfile.ZipFile(evidence_native(native_name)) as native:
                require(hashlib.sha256(native.read(item['archive_member'])).hexdigest() == item['raw_brep_sha256'], 'BREP is not from recorded native.')
        require(row['topology_counts_equal'] and row['maximum_optimal_bound_difference_mm'] < 1e-10,
                'Native comparison does not establish matching bounds/topology.')
        for operation in ('original_minus_trial', 'trial_minus_original', 'symmetric_difference'):
            value = row[operation]
            require(value['empty'] and value['solids'] == value['faces'] == value['vertices'] == 0
                    and value['volume_mm3'] == 0, 'Native Boolean found a material difference.')
        require(not row['material_difference_detected'], 'Diagnostic detected a material difference.')
        require(row['checkpoint_volumes']['initial_mm3'] == raw['source_volumes_before'][key]
                and row['checkpoint_volumes']['after_geometric_restore_mm3'] == before[key]['volume_mm3']
                and row['checkpoint_volumes']['during_presentation_mm3'] == during[key]['volume_mm3'], 'Diagnostic measurements do not match the checkpoint.')
        details.append({'id': key, **row['checkpoint_volumes'],
                        'maximum_optimal_bound_difference_mm': row['maximum_optimal_bound_difference_mm'],
                        'native_symmetric_difference_volume_mm3': 0.0,
                        'native_symmetric_difference_solids': 0})
    corrected = copy.deepcopy(raw)
    corrected['raw_status'] = raw['status']
    corrected['raw_checkpoint_file'] = str(raw_path.relative_to(root))
    corrected['raw_checkpoint_sha256'] = sha(raw_path)
    corrected['executed_checker_archive_file'] = str(executed_path.relative_to(root))
    corrected['reassessment_file'] = str(ASSESSMENT)
    corrected['presentation_trial']['raw_changed_source_volumes'] = p['changed_source_volumes']
    corrected['presentation_trial']['changed_source_volumes'] = []
    corrected['presentation_trial']['volume_comparison_baseline'] = 'source_signatures_before: after geometric restoration, immediately before presentation changes'
    corrected['presentation_trial']['status'] = 'PASS'
    corrected['status'] = 'PASS'
    corrected['assessment_scope'] = 'Derived acceptance of the already measured trial using its correct immediate presentation baseline; no trial rerun and no master edit. The original failed checkpoint and genuine executed checker remain preserved.'
    assessment = {
        'schema': 'BR-BBA-R01-presentation-baseline-reassessment-1', 'status': 'PASS',
        'scope': corrected['assessment_scope'],
        'source_sha256': raw['source_sha256'], 'saved_trial_sha256': raw['saved_trial_sha256'],
        'saved_trial_archive_file': str(trial_archive.relative_to(root)),
        'component_manifest_sha256': raw['component_manifest_sha256'],
        'raw_checkpoint_file': str(raw_path.relative_to(root)), 'raw_checkpoint_sha256': sha(raw_path),
        'raw_status': 'FAIL', 'original_executed_checker_file': str(executed_path.relative_to(root)),
        'original_executed_checker_sha256': raw['executed_checker_sha256'],
        'preservation_file': str(preservation_path.relative_to(root)), 'preservation_sha256': sha(preservation_path),
        'diagnostic_file': str(diagnostic_path.relative_to(root)), 'diagnostic_sha256': sha(diagnostic_path),
        'diagnostic_checker_file': str(diagnostic_code.relative_to(root)), 'diagnostic_checker_sha256': sha(diagnostic_code),
        'assessment_checker_file': 'source/reassess_native_presentation.py', 'assessment_checker_sha256': sha(Path(__file__)),
        'restoration_checker_file': 'source/verify_native_stages.py', 'restoration_checker_sha256': sha(root / 'source/verify_native_stages.py'),
        'corrected_checkpoint_file': str(CHECKPOINT), 'corrected_checkpoint_sha256': hashlib.sha256(encoded(corrected)).hexdigest(),
        'method': 'The old checker compared presentation volumes to initial master volumes before an earlier geometry edit. All 108 immediate before/during presentation signatures are identical. The two earlier coil volume drifts are assessed independently through valid native shapes, matching topology and optimal bounds, and empty native cuts/symmetric differences.',
        'native_tolerance_limit': 'No material difference was resolved by the native kernel. This does not claim symbolic or mathematically exact equivalence of the differently serialised original and regenerated coils.',
        'identical_source_signatures': len(ids), 'presentation_only_volume_changes': [],
        'geometry_restoration_diagnostic': details, 'presentation_trial_rerun': False,
        'physical_tests': 'NOT RUN'}
    return corrected, assessment


def verify_published(root, checkpoint_path):
    root = Path(root).resolve()
    corrected, assessment = derive(root)
    checkpoint_path = Path(checkpoint_path)
    require(checkpoint_path.resolve() == (root / CHECKPOINT).resolve(), 'Unexpected canonical checkpoint path.')
    require(checkpoint_path.read_bytes() == encoded(corrected), 'Published corrected checkpoint differs from evidence-derived assessment.')
    assessment_path = root / ASSESSMENT
    require(assessment_path.read_bytes() == encoded(assessment), 'Published reassessment differs from its evidence.')
    return {'file': str(ASSESSMENT), 'sha256': sha(assessment_path),
            'raw_checkpoint_file': assessment['raw_checkpoint_file'],
            'raw_checkpoint_sha256': assessment['raw_checkpoint_sha256'],
            'executed_phase_one_checker_sha256': assessment['original_executed_checker_sha256'],
            'geometry_restoration_diagnostic_file': assessment['diagnostic_file'],
            'geometry_restoration_diagnostic_sha256': assessment['diagnostic_sha256'],
            'status': 'PASS'}


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--root', type=Path, default=Path(__file__).resolve().parents[1])
    args = parser.parse_args()
    corrected, assessment = derive(args.root)
    (args.root / CHECKPOINT).write_bytes(encoded(corrected))
    (args.root / ASSESSMENT).write_bytes(encoded(assessment))
    print(json.dumps(verify_published(args.root, args.root / CHECKPOINT), indent=2))
