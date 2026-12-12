#!/usr/bin/env python3
"""Summarise existing R03 evidence; no construction, repair or remeshing."""
from pathlib import Path
import collections
import hashlib
import json

ROOT = Path(__file__).resolve().parents[1]


def read(name):
    return json.loads((ROOT / name).read_text())


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def main():
    manifest = read('parts_manifest.json')
    release = read('validation/release_integrity.json')
    native = read('validation/independent_native_final.json')
    build = read('validation/build_report.json')
    detail = read('validation/resin_detail_controls.json')
    sections = read('validation/resin_geometry/resin_geometry_summary.json')
    preservation = read('validation/source_preservation.json')
    measured = read('validation/dimensional_measurements.json')
    settings = collections.Counter(
        (p['mesh_settings']['linear_deflection_mm'], p['mesh_settings']['angular_deflection_degrees'])
        for p in manifest['parts'] + manifest['fit_coupons'])
    master = ROOT / 'CAD/VGA_Native_R03.FCStd'
    native_sha = digest(master)
    assert native_sha == manifest['native_source_sha256'] == release['native_sha256']
    assert native_sha == measured['model_sha256'] == detail['snapshot_sha256']
    assert release['all_pass'] and native['pass'] and detail['pass']
    assert sections['all_geometric_checks_passed'] and preservation['all_pass']
    guide = ROOT / 'guide/VGA_R03_Resin_Candidate_Guide.pdf'
    guide_inputs = read('guide/r03/R03_resin_guide_inputs.json')
    assert guide.exists() and guide_inputs['release_ready']
    result = {
        'revision': 'R03',
        'release_class': 'Digital resin design candidate for Form Studio 1',
        'date': '2026-11-23',
        'units': 'millimetres', 'scale': 76.2,
        'identity': 'Unnumbered production VG001C clasp-braked VGA; late-1980s presentation choice. No VKA conversion or specific wagon identity claimed.',
        'native_fcstd': 'CAD/VGA_Native_R03.FCStd',
        'native_fcstd_sha256': native_sha,
        'parts_manifest_sha256': digest(ROOT / 'parts_manifest.json'),
        'freecad_version': '1.0.0', 'occt_version': '7.8.1',
        'native_objects': build['objects'],
        'native_expressions': build['expressions'],
        'feature_python_count': build['native_feature_python_count'],
        'master_profile_fully_constrained': build['profile_fully_constrained'],
        'assembly_parts': len(manifest['parts']),
        'fit_and_detail_coupons': len(manifest['fit_coupons']),
        'bought_wheelset_references': 2, 'metal_wire_references': 8,
        'geometry_only_3mf_layouts': len(manifest['plates']),
        'triangles_one_copy_of_each_printable': sum(p['facets'] for p in manifest['parts'] + manifest['fit_coupons']),
        'display': {'view_deviation_percent': .01, 'angular_deflection_degrees': 5.},
        'mesh_tiers': [{'linear_deflection_mm': a, 'angular_deflection_degrees': b,
                        'component_count': n, 'relative': False}
                       for (a, b), n in sorted(settings.items())],
        'deflection_scope': 'Requested meshing tolerances; maximum actual surface deviation has not been measured.',
        'candidate_process': {'printer': 'Form Studio 1', 'resin': 'Alpha Model Resin V1',
                              'first_trial_layer_um': 50, 'comparison_layer_um': 30,
                              'global_shrink_factor_applied': False,
                              'support_orientations': 'Reviewable candidates; no support trees or FORM job supplied.'},
        'principal_measured_dimensions_mm': {key: measured['measurements_mm'][key] for key in
            ['overall_length', 'overall_width', 'crown_height', 'wheelbase', 'floor_top',
             'buffer_centre_height', 'buffer_spacing', 'buffer_projection']},
        'validation': {
            'native_validity_edit_restore_reopen': native['pass'],
            'whole_wagon_parameter_families': [r['name'] for r in native['parameter_experiments']['experiments']],
            'linked_instance_checks': len(native['link_checks']['rows']),
            'fine_body_and_coupon_control_checks': detail['pass'],
            'stl_step_3mf_roundtrips': manifest['all_export_checks_passed'],
            'geometric_sections': sections['total_section_count'],
            'geometric_detail_windows': len(sections['targets']),
            'exact_current_release_checks': len(release['checks']),
            'exact_current_release_pass': release['all_pass'],
            'preserved_original_and_baseline_files': len(preservation['checks']),
            'preform_preparation': False, 'formlabs_job': False, 'supports_generated': False,
            'physical_print': False, 'physical_fit': False, 'running_trial': False},
        'limitations': [
            'Fine head, groove, bead, channel and suspension sections are provisional resin manufacturing allowances, not newly dimensioned prototype features.',
            'Roof cross-section, hidden pneumatic equipment and opposite-side operating details retain the documented R02 uncertainties.',
            'Actual purchased bearing dimensions, coupling clip/head envelope and wheelset flange/back-to-back values require measurement and fit trials.',
            'Broad-panel cure stability, supports, wash access, paint survival and long-term load retention have not been physically qualified.',
            'The 571.5 mm curve assessment and coupling sweeps are CAD checks, not proven running performance.',
            'Independent mesh sections and the PrusaSlicer 3MF import do not constitute PreForm preparation or Formlabs process qualification.'],
        'guide': {'file': str(guide.relative_to(ROOT)), 'sha256': digest(guide)},
        'key_evidence': [
            'guide/dimensional_audit.csv', 'guide/r03/body_resin_changes.csv',
            'guide/r03/underframe_resin_changes.csv', 'guide/parts_list.csv',
            'validation/independent_native_final.json', 'validation/resin_detail_controls.json',
            'validation/r03_underframe/underframe_validation.json',
            'validation/native_viewport/native_viewport_capture.json',
            'validation/delivered_native_reopen.json', 'validation/export_roundtrip.json',
            'validation/meshing_policy.json', 'validation/mesh_visual_review.json',
            'validation/resin_geometry/resin_geometry_summary.json',
            'validation/3mf_slicer_import.json', 'validation/release_integrity.json']}
    (ROOT / 'release_summary.json').write_text(json.dumps(result, indent=2) + '\n')
    print(json.dumps({key: result[key] for key in ['revision', 'release_class', 'native_fcstd_sha256',
        'assembly_parts', 'fit_and_detail_coupons', 'geometry_only_3mf_layouts',
        'triangles_one_copy_of_each_printable']}, indent=2))


if __name__ == '__main__':
    main()
