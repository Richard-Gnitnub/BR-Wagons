"""Summarise completed digital checks without merging historical/physical gates."""
import argparse
import csv
import hashlib
import json
from pathlib import Path


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def verify_source_scope(root):
    root = root.resolve()
    records = root / 'records'
    def read(name):
        return json.loads((records / name).read_text())
    regeneration = read('regeneration_verification.json')
    geometry_sources = ['build_bba.py', 'native.py', 'bba_parameters.py', 'bba_frame.py',
                        'bba_ends.py', 'bba_deck.py', 'bba_equipment.py', 'fbt6a.py',
                        'bogie_coupons.py']
    source_rows = []
    for name in geometry_sources:
        rel = 'source/' + name
        actual = sha(root / rel)
        expected = regeneration['source_script_hashes'].get(rel)
        source_rows.append({'file': rel, 'executed_regeneration_sha256': expected,
                            'delivered_sha256': actual, 'status': 'PASS' if actual == expected else 'FAIL'})
    source_scope = {
        'status': 'PASS' if all(r['status'] == 'PASS' for r in source_rows) else 'FAIL',
        'scope': 'The builder and all local modules it imports to generate native geometry. Ancillary report/render/export-check/replay code can change without changing native construction.',
        'executed_regeneration_record_sha256': sha(records / 'regeneration_verification.json'),
        'geometry_sources': source_rows,
        'historical_full_script_hash_list': 'Preserved in regeneration_verification.json as the exact execution snapshot; it is not represented as a hash inventory of all subsequently revised delivery utilities.',
    }
    (records / 'regeneration_source_scope.json').write_text(json.dumps(source_scope, indent=2) + '\n')
    return source_scope


def build(root):
    root = root.resolve()
    records = root / 'records'
    def read(name):
        return json.loads((records / name).read_text())
    verify_source_scope(root)
    checks = [
        ('Native shapes, dimensions and ordinary recompute', 'native_verification.json'),
        ('Measured parameter changes and restoration', 'parameter_verification.json'),
        ('Driving and informational parameter inventory', 'parameter_usage_audit.json'),
        ('Direct native section measurements', 'section_measurements.json'),
        ('Independent source regeneration', 'regeneration_verification.json'),
        ('Delivered native-authoring source matches the regenerated snapshot', 'regeneration_source_scope.json'),
        ('STEP, STL and geometry-only 3MF readback', 'export_verification.json'),
        ('Individual assembled STEP occurrences match native targets', 'assembly_occurrence_readback.json'),
        ('Final curve clearance amendment', 'curve_scope_equivalence.json'),
        ('Manufacturing inventory completeness', 'manufacturing_record_qa.json'),
        ('Manufacturing/export consistency', 'manufacturing_export_consistency.json'),
        ('Accepted donor preservation', 'provenance/donor_preservation.json'),
        ('Rendered view provenance', 'render_provenance.json'),
        ('Actual rendered views visually reviewed', 'render_visual_review.json'),
        ('Orthographic geometry and evidence comparison', 'orthographic_fidelity_review.json'),
        ('Illustrated guide generation and text integrity', 'report_generation_qa.json'),
        ('Actual engineering PDF visual inspection', 'report_visual_review.json'),
    ]
    results = []
    for title, name in checks:
        d = read(name)
        status = d.get('status', 'NOT RUN')
        results.append({'check': title, 'status': status,
                        'evidence': 'records/' + name,
                        'evidence_sha256': sha(records / name)})
    bad = [r['check'] for r in results if r['status'] != 'PASS']
    if bad:
        raise RuntimeError('Digital inventory is not ready: ' + '; '.join(bad))
    native_hash = sha(root / 'BR_BBA_R01.FCStd')
    bindings = [
        ('native_verification.json', 'source_sha256'),
        ('parameter_verification.json', 'source_sha256'),
        ('parameter_usage_audit.json', 'source_sha256'),
        ('section_measurements.json', 'source_sha256'),
        ('regeneration_verification.json', 'source_master_sha256'),
        ('curve_scope_equivalence.json', 'final_master_sha256'),
        ('view_configuration.json', 'file_sha256_after'),
        ('render_visual_review.json', 'native_model_sha256'),
        ('orthographic_fidelity_review.json', 'native_sha256'),
        ('report_visual_review.json', 'native_sha256'),
        ('assembly_occurrence_readback.json', 'native_sha256'),
    ]
    for name, key in bindings:
        if read(name).get(key) != native_hash:
            raise RuntimeError('Stale final-master binding in ' + name)
    m = read('component_manifest.json')
    b = read('build_record.json')
    e = read('export_manifest.json')
    v = read('export_verification.json')
    renders = read('render_provenance.json')
    if native_hash != e['native_sha256_before'] or native_hash != renders['native_model_sha256']:
        raise RuntimeError('Export/render native hash differs from the delivered master.')
    expected_views = {'assembled', 'low_three_quarter', 'exploded', 'side_l', 'side_r',
                      'end_a', 'end_b', 'top', 'underframe', 'underframe_detail',
                      'frame_without_deck', 'bogie_detail', 'bogie_exploded', 'prototype_angle_1980'}
    if renders.get('partial_record') or {r['name'] for r in renders['views']} != expected_views:
        raise RuntimeError('The complete final-native view inventory is not ready.')
    for row in renders['views']:
        if row.get('native_model_sha256') != native_hash or sha(root / row['delivered_file']) != row['sha256']:
            raise RuntimeError('A delivered render differs from its final-native record: ' + row['name'])
    if read('render_visual_review.json').get('render_provenance_sha256') != sha(records / 'render_provenance.json'):
        raise RuntimeError('Visual review belongs to a different rendering record.')
    pdf_review = read('report_visual_review.json')
    if (pdf_review.get('pdf_sha256') != sha(root / pdf_review['pdf'])
        or pdf_review.get('generation_qa_sha256') != sha(records / 'report_generation_qa.json')
        or pdf_review.get('page_count') != 24
        or {r['page'] for r in pdf_review.get('pages', [])} != set(range(1, 25))
        or any(r.get('review_status') != 'PASS' for r in pdf_review.get('pages', []))):
        raise RuntimeError('The actual complete engineering guide has not passed visual review.')
    if (v.get('native_sha256') != native_hash
        or v.get('export_manifest_sha256') != sha(records / 'export_manifest.json')):
        raise RuntimeError('Export readback report is stale.')
    occurrence = read('assembly_occurrence_readback.json')
    if (occurrence.get('export_manifest_sha256') != sha(records / 'export_manifest.json')
        or occurrence.get('source_sha256') != sha(root / occurrence['source_file'])
        or occurrence.get('assembled_step_sha256') != sha(root / occurrence['assembled_step'])
        or occurrence.get('actual_solids') != 125
        or occurrence.get('expected_occurrences') != 125
        or occurrence.get('matched_occurrences') != 125
        or occurrence.get('unmatched_actual_indices') or occurrence.get('unmatched_expected_names')
        or not occurrence.get('input_files_preserved') or occurrence.get('geometry_modified_or_repaired')):
        raise RuntimeError('Final assembly occurrence matching is incomplete or stale.')
    for name, expected in occurrence['input_sha256'].items():
        if sha(root / name) != expected:
            raise RuntimeError('An assembly occurrence comparison input has changed: ' + name)
    values = {
        'native_objects': b['objects'], 'source_component_definitions': len(m),
        'assembled_occurrences': b['assembled_instances'],
        'printable_definitions_including_coupons': sum(not x['reference'] for x in m),
        'coupon_definitions': sum(bool(x['coupon']) for x in m),
        'model_printed_piece_quantity': sum(x['quantity'] for x in m if not x['reference'] and not x['coupon']),
        'printed_quantity_including_coupons': sum(x['quantity'] for x in m if not x['reference']),
        'individual_step_files': len(e['parts']),
        'individual_print_stl_files': len(v['mesh_checks']),
        'geometry_only_3mf_files': len(v['three_mf_checks']),
        'process_layouts': len(e['layouts']), 'model_views': len(renders['views']),
    }
    history = read('prototype_identity.json')
    coupler = read('kadee_17_gap_assessment.json')
    data = {
        'project': 'BR BBA R01', 'release_type': 'Detailed native engineering candidate',
        'native_file': 'BR_BBA_R01.FCStd', 'native_sha256': native_hash,
        'native_and_export_checks_status': 'PASS', 'requested_historical_completion_status': history['requested_epoch']['completion_gate'],
        'requested_historical_reason': history['requested_epoch']['reason'],
        'working_identity': history['working_identity']['wagon_number'],
        'examined_individual_photograph_date': history['actual_photographic_record']['date'],
        'physical_printing_curing_painting_assembly_running': 'NOT RUN',
        'slicer_project_preparation_and_interactive_OpenGL': 'NOT RUN',
        'counts': values, 'checks': results,
        'conditional_coupler_buffer_criterion': {
            'status': coupler['status'], 'evidence': 'records/kadee_17_gap_assessment.json',
            'evidence_sha256': sha(records / 'kadee_17_gap_assessment.json'),
            'meaning': 'At the assumed 14.22 mm buffer-plane gap, all six constant-curve cases pass. Eleven of eighteen immediate-reverse cases lose projected buffer overlap. There are no native solid intersections. This is an adverse envelope criterion, not an observed physical Kadee failure.',
        },
        'curve_scope': 'The measured 35-state bogie and 10-state coupling assessment is retained with its exact input. A targeted final-master amendment proves unchanged moving geometry, headstock material removal and fresh hose-envelope separation. Failed buffer scenarios remain, especially immediate reverse curves; this is not an all-routes running PASS.',
        'parameter_scope': 'The measured dimensional and presentation challenges ran against the corrected final native model, with baseline restoration and save/close/reopen. All nine delivered native-authoring modules match the independent regeneration snapshot. Later ancillary checking/report edits are separately recorded; no older-model acceptance chain is used.',
        'manufacturing_scope': 'Candidate orientations and provisional allowances. Geometry-only 3MF; no supports, exposure settings, printer profile or toolpaths.',
        'final_archive_verification': 'The external BR_BBA_R01_Delivery_Verification.json binds the finished ZIP hash, CRC, streamed file inventory, verified export bytes and extracted native readback. Keeping that hash outside the ZIP avoids self-reference.',
    }
    (records / 'release_summary.json').write_text(json.dumps(data, indent=2) + '\n')
    rows = ['BR BBA R01 — RELEASE STATUS', '', 'Detailed native engineering candidate | OO, 1:76.2', '',
            'Native construction, exports and recorded reproducibility checks: PASS.',
            'Some buffer scenarios, including conditional No.17 reverse curves: FAIL.',
            'Historical acceptance as one documented 1987–89 individual: FAIL.',
            'Physical printing, curing, painting, assembly and running: NOT RUN.', '',
            '910570 is the working identity. The examined individual photograph is',
            '9 September 1980, not the requested period. BB001B/BB001F chronology',
            'and dated detail remain unresolved. Read Outstanding_Checks.txt.', '',
            'NATIVE MASTER SHA-256', native_hash, '', 'COMPLETED DIGITAL CHECKS']
    for row in results:
        rows.append(row['status'] + ' | ' + row['check'] + ' | ' + row['evidence'])
    rows += ['', 'DELIVERED QUANTITIES']
    rows += [key.replace('_', ' ') + ': ' + str(value) for key, value in values.items()]
    rows += ['', 'SCOPE NOTES', data['curve_scope'], '', data['conditional_coupler_buffer_criterion']['meaning'], '', data['parameter_scope'], '',
             data['manufacturing_scope'], '', data['final_archive_verification'], '',
             'The 24-page illustrated guide interprets the checks and gives assembly',
             'instructions. Read the raw records for exact methods, values and limits.', '']
    (root / 'docs/Release_Status.txt').write_text('\n'.join(rows))
    # Map every requested deliverable to its real package location. These are
    # presence checks; the separate status columns retain historical limits.
    deliverables = [
        (1, 'Editable native FreeCAD model', ['BR_BBA_R01.FCStd'], 'PASS', 'Native construction, ordinary edits and reopening checked.'),
        (2, 'Complete reproducible build source', ['source/build_bba.py', 'source/native.py', 'source/bba_parameters.py'], 'PASS', 'All authoring modules are in source/; no custom proxy required for editing.'),
        (3, 'Regeneration instructions', ['docs/Regeneration_Instructions.txt'], 'PASS', 'Tested runtime, dependencies and execution order.'),
        (4, 'Assembled STEP export', [e['assembly']['file']] if 'assembly' in e and 'file' in e['assembly'] else ['exports/BR_BBA_R01_Assembly.step'], 'PASS', 'Actual exchange geometry read back independently.'),
        (5, 'Individual component STEP exports', ['exports/step_parts'], 'PASS', 'One file per source definition, including identified hardware references and coupons.'),
        (6, 'Separate print-oriented STL files', ['exports/resin', 'exports/fdm'], 'PASS', 'Use manifest quantities and process assignments; hardware references are not print instructions.'),
        (7, 'Geometry-only 3MF parts and layouts', ['exports/3mf_parts', 'exports/3mf_layouts'], 'PASS', 'Geometry and placement only; slicer preparation NOT RUN.'),
        (8, 'Assembled and exploded views', ['views/assembled.png', 'views/exploded.png'], 'PASS', 'Rendered from the final native definitions and linked placements.'),
        (9, 'Orthographic views', ['views/side_l.png', 'views/side_r.png', 'views/top.png', 'views/end_a.png', 'views/end_b.png'], 'PASS', 'Both sides, both ends and plan.'),
        (10, 'Bogie and underframe detail views', ['views/bogie_detail.png', 'views/bogie_exploded.png', 'views/underframe_detail.png'], 'PASS', 'Separate exploded bogie and exposed underframe.'),
        (11, 'Prototype identification and dated-condition record', ['records/prototype_identity.json', 'docs/Prototype_and_Evidence.txt'], 'FAIL', 'Record delivered; requested 1987–89 individual condition remains unproved.'),
        (12, 'Source photograph and drawing references', ['references/source_register.csv'], 'PASS', 'Links, examination scope and licensing recorded; third-party images not redistributed.'),
        (13, 'Dimension and parameter inventories', ['records/dimensions_evidence.csv', 'records/parameter_inventory.csv', 'records/parameter_usage.csv'], 'PASS', 'Source categories, inference and manufacturing adjustments distinguished.'),
        (14, 'Component provenance and compatibility record', ['records/component_provenance.csv', 'records/provenance/COMPATIBILITY_REVIEW.md'], 'PASS', 'Donor methods inspected; no physical donor component copied without compatibility.'),
        (15, 'Manufacturing and orientation brief', ['records/manufacturing_schedule.csv', 'docs/Manufacturing_and_Assembly.txt'], 'PASS', 'Candidate processes and provisional allowances; physical process qualification NOT RUN.'),
        (16, 'Illustrated assembly instructions', ['docs/BR_BBA_R01_Engineering_Guide.pdf'], 'PASS', 'Illustrated guide with complete accompanying editable text and HTML.'),
        (17, 'Materials list', ['records/materials_list.csv'], 'PASS', 'Published specifications distinguished from unmeasured hardware and process assumptions.'),
        (18, 'Lettering artwork and placement guide', ['artwork/Confirmed_Identity_Content.svg', 'artwork/Provisional_Livery_Sheet.svg', 'artwork/Lettering_Placement_Candidates.csv'], 'FAIL', 'Vector files delivered; exact late-1980s placement, font, panels and maintenance marks remain unaccepted.'),
        (19, 'Measured verification report', ['records/native_verification.json', 'records/export_verification.json', 'docs/Verification_Method_and_Limits.txt'], 'PASS', 'Individual measured checks and limits; adverse buffer scenarios retained.'),
        (20, 'Outstanding historical and physical checks', ['docs/Outstanding_Checks.txt'], 'PASS', 'Historical FAIL and physical NOT RUN states remain explicit.'),
        (21, 'SHA-256 checksums', [], '', 'Final status is in the external delivery audit; SHA256SUMS.txt covers package members and the ZIP sidecar binds the archive.'),
        (22, 'Complete ZIP archive', [], '', 'Final status is in the external delivery audit, which checks the finished archive and extracted native model.'),
    ]
    inventory = []
    for number, title, paths, status, scope in deliverables:
        missing = [p for p in paths if not (root / p).exists()]
        if missing:
            raise RuntimeError('Missing requested deliverable: ' + ', '.join(missing))
        inventory.append({'number': number, 'deliverable': title, 'paths': '; '.join(paths),
                          'delivery_or_acceptance_status': status, 'scope': scope})
    with (records / 'deliverable_inventory.csv').open('w', newline='') as stream:
        writer = csv.DictWriter(stream, fieldnames=list(inventory[0]))
        writer.writeheader(); writer.writerows(inventory)
    mapping = ['BR BBA R01 — REQUESTED DELIVERABLE MAP', '',
               'Presence and acceptance have different meanings. Items 11 and 18 are',
               'documented deliverables whose requested historical acceptance remains FAIL.',
               'Items 21 and 22 are completed by the later packaging stage; read the external',
               'BR_BBA_R01_Delivery_Verification.json for their actual final status.', '']
    for row in inventory:
        mapping += [str(row['number']) + '. ' + row['deliverable'],
                    row['paths'] or 'External packaging outputs',
                    (row['delivery_or_acceptance_status'] or 'Status reported externally') + ' | ' + row['scope'], '']
    (root / 'docs/Deliverable_Map.txt').write_text('\n'.join(mapping))
    return data


if __name__ == '__main__':
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument('--root', type=Path, default=Path(__file__).resolve().parents[1])
    ap.add_argument('--source-scope-only', action='store_true',
                    help='Check only the delivered native-authoring files against the completed independent rebuild.')
    args = ap.parse_args()
    result = verify_source_scope(args.root) if args.source_scope_only else build(args.root)
    print(json.dumps({'status': result['status'], 'geometry_sources': len(result['geometry_sources'])}
                    if args.source_scope_only else {'native_and_export_checks_status': result['native_and_export_checks_status'],
                      'requested_historical_completion_status': result['requested_historical_completion_status'],
                      'counts': result['counts']}, indent=2))
    if args.source_scope_only and result['status'] != 'PASS':
        raise SystemExit(2)
