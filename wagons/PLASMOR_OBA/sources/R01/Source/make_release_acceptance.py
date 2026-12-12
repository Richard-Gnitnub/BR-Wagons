#!/usr/bin/env python3
"""Collate reported evidence without converting unrun or failed checks to passes.

Run after the final independent reports and visual review are complete. This is
an evidence index, not another geometric verifier. Original raw reports remain
authoritative and accepted deviations remain individually identified.
"""
import argparse
import datetime
import hashlib
import json
from pathlib import Path


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument('--root', type=Path, default=Path(__file__).resolve().parents[1])
    args = ap.parse_args()
    root = args.root.resolve()
    model = root / 'BR_Plasmor_OBA_R01.FCStd'
    native_hash = sha(model)
    specifications = [
        ('Native solids, expressions, links and configurations', 'records/independent_native_final.json', 'Digital geometry; explicit tested-snapshot adoption.'),
        ('Ten parameter edits, recompute and persistence', 'records/independent_edits_final.json', 'Four adopted trials and six direct-final trials; individual scope in report.'),
        ('Donor compatibility and component classification', 'records/independent_donor_final.json', 'BRep identity/difference; does not itself establish prototype compatibility.'),
        ('Conversion interfaces and selected sections', 'records/independent_interfaces_final.json', 'Includes accepted digital deviation PLAS-ENG-001; original four nominal wall failures remain FAIL.'),
        ('Complete sampled removal routes and coupling yaw', 'records/independent_service_final.json', '27 named paths; continuous sweeps and physical operation NOT RUN.'),
        ('Actual STEP and STL independent readback', 'records/independent_exports_final.json', 'Actual saved files; geometry, units/convention, topology and sampled native agreement.'),
        ('Actual geometry-only 3MF strict readback', 'records/independent_3mf_final.json', 'Nine saved layouts; no slicer settings or supports.'),
        ('Independent clean source regeneration comparison', 'records/independent_regeneration_final.json', '112 actual component BReps; no byte-identical FCStd claim.'),
        ('Actual CAD visual review', 'records/visual_review_final.json', 'CPU renders of actual meshes; no interactive OpenGL inspection.'),
        ('Illustrated guide visual review', 'reports/guide_visual_review.json', 'All 18 final pages rendered and inspected; current PDF/native/source hashes recorded.'),
        ('Original donor and input preservation', 'records/donor_preservation_final.json', '391 captured original files; no writes to original donor or other projects.'),
        ('Package content and portability audit', 'reports/package_content_audit.json', 'Content review; actual archive integrity is checked separately after packaging.'),
    ]
    rows = []
    for label, name, scope in specifications:
        path = root / name
        if not path.is_file():
            rows.append(dict(label=label, path=name, status='NOT RUN', scope=scope, missing=True))
            continue
        report = json.loads(path.read_text())
        status = report.get('status', report.get('overall_status', report.get('overall', 'NOT RUN')))
        bound = report.get('delivered_native_sha256', report.get('delivered_sha256', report.get('native_sha256')))
        if bound is None:
            for key, value in report.get('input_hashes', {}).items():
                if key.endswith('/BR_Plasmor_OBA_R01.FCStd'):
                    bound = value
                    break
        identity = 'NOT APPLICABLE' if bound is None else 'PASS' if bound == native_hash else 'FAIL'
        rows.append(dict(label=label, path=name, report_sha256=sha(path), status=status,
                         native_identity_check=identity, report_native_sha256=bound, scope=scope))
    unrun = [
        'Physical resin printing and actual slicer supports',
        'Cleaning, drainage and curing trials',
        'Bought hardware metrology and assembly fits',
        'Thin-section strength and handling durability',
        'Painting, weathering and transfer application',
        'Running on 505, 600, 900 or 1200 mm track curves',
        'Interactive FreeCAD OpenGL viewport inspection in this runtime',
        'Continuous swept-volume certificate for removal paths',
        'Exhaustive triangle self-intersection search',
        'Actual Rolling Stock Recognition 2 drawing inspection',
        'Referenced works GA F-S-16931 inspection',
    ]
    disposition_path = root / 'records/load_shell_section_disposition.json'
    disposition = json.loads(disposition_path.read_text())
    release = {
        'project': 'BR_Plasmor_OBA_R01', 'delivered_native_sha256': native_hash,
        'generated_utc': datetime.datetime.now(datetime.timezone.utc).isoformat(),
        'release_description': 'Editable digital modelling release with qualified historical interpretation and unrun physical qualification.',
        'evidence_index_status': 'PASS' if all(r['status'] == 'PASS' and r.get('native_identity_check') != 'FAIL' for r in rows) else 'NOT RUN' if any(r['status'] == 'NOT RUN' for r in rows) else 'FAIL',
        'scope': 'Evidence collation only. No blanket historical, physical or every-feature acceptance.',
        'checks': rows,
        'accepted_digital_deviations': [{'id': disposition['id'], 'path': 'records/load_shell_section_disposition.json',
                                       'sha256': sha(disposition_path), 'original_expectation_status': disposition['original_expectation_status'],
                                       'decision': disposition['decision'], 'physical_validation': 'NOT RUN'}],
        'retained_failed_diagnostics': [
            {'description': 'Deck-first removal with inner stanchions still fitted', 'status': 'FAIL', 'disposition': 'Rejected assembly/service order; corrected order passes sampled path.'},
            {'description': 'Four equal 0.725 mm load side-wall expectations', 'status': 'FAIL', 'disposition': 'PLAS-ENG-001 accepts measured 0.705/0.725 mm sides; local roof seam 0.700 mm. No physical acceptance.'}
        ],
        'not_run': [{'check': item, 'status': 'NOT RUN'} for item in unrun],
        'not_applicable': [
            {'check': 'Manufacturing exports for bought metal/wire references', 'status': 'NOT APPLICABLE'},
            {'check': 'Acceptance as a working miniature door/stanchion mechanism', 'status': 'NOT APPLICABLE', 'reason': 'Static supported configurations only.'}
        ],
        'historical_limits': [
            '110535 at Cricklewood, 15 April 1989: exhibition evidence only; 1988 appearance and ordinary revenue load not established.',
            'Extended-end rise/width traced from photograph with about +/-1 to 1.5 mm OO uncertainty; internal construction inferred.',
            'Original six turnover bolsters and eight floor-loop stations provisional and independently replaceable.',
            'Exact block dimensions, packs, supports, wrapping, restraints and unloading scene are not established for 110535.',
            'OBA-M metadata conflicts with OBA-N on the inspected OB001E design sheet; suffix remains unresolved.',
            'Unreadable markings, reverse-side appearance, fine suspension sections and hidden brake routes remain qualified.'
        ]
    }
    (root / 'records/release_acceptance.json').write_text(json.dumps(release, indent=2) + '\n')
    lines = ['BR PLASMOR OBA R01 — RELEASE ACCEPTANCE INDEX', '', release['release_description'],
             'Native SHA-256: ' + native_hash, '', 'DIGITAL EVIDENCE']
    for row in rows:
        lines.extend([f"{row['status']}: {row['label']}", '  ' + row['path'], '  ' + row['scope']])
    lines.extend(['', 'RETAINED FAILED DIAGNOSTICS'])
    for row in release['retained_failed_diagnostics']:
        lines.extend(['FAIL: ' + row['description'], '  ' + row['disposition']])
    lines.extend(['', 'NOT RUN'] + ['- ' + item for item in unrun])
    lines.extend(['', 'HISTORICAL QUALIFICATIONS'] + ['- ' + item for item in release['historical_limits']])
    (root / 'reports/RELEASE_ACCEPTANCE.txt').write_text('\n'.join(lines) + '\n')
    print(json.dumps({'evidence_index_status': release['evidence_index_status'], 'checks': len(rows),
                      'native_sha256': native_hash, 'not_run_categories': len(unrun)}))


if __name__ == '__main__':
    main()
