#!/usr/bin/env python3
"""Read-only identity gate for the VGA R03 digital resin candidate.

No rebuilding, saving, remeshing, repair, support generation or geometry
substitution occurs here. Geometric diagnostics and Prusa --info import do
not qualify a Formlabs process. No actual PreForm job is supplied.
"""
import argparse
import hashlib
import json
import math
from pathlib import Path


def digest(path):
    with Path(path).open('rb') as stream:
        return hashlib.file_digest(stream, 'sha256').hexdigest()


def read(path):
    return json.loads(Path(path).read_text())


def check(root, require_slices=True):
    # The legacy argument remains for the package_release API. In R03 it
    # requires geometric sections and actual application import, never an FDM
    # slice or a claimed Formlabs printer job.
    require_diagnostics = require_slices
    root = Path(root).resolve()
    manifest = read(root/'parts_manifest.json')
    checks = []

    def record(label, passed, **evidence):
        checks.append({'check':label,'pass':bool(passed),**evidence})

    native = root/'CAD/VGA_Native_R03.FCStd'; native_sha = digest(native)
    record('Delivered native matches export source',native_sha==manifest['native_source_sha256'])
    reopen = read(root/'validation/delivered_native_reopen.json')
    record('Delivered native matches fresh-process reopen',native_sha==reopen['source_sha256'])
    record('Fresh-process reopen and verified-snapshot comparison pass',
           reopen.get('pass',False) and reopen.get('comparison_to_verified_snapshot',{}).get('pass',False))
    display = read(root/'validation/native_display.json')
    saved = read(root/'validation/native_display_save.json')
    record('Delivered native matches saved GUI appearance',native_sha==saved.get('saved_sha256'))
    record('Saved display settings and default groups verified',display.get('all_requested_values_saved',False)
           and display.get('assembled_visible',False) and display.get('exploded_hidden',False)
           and display.get('reference_mesh_hidden',False) and display.get('metal_details_visible',False)
           and display.get('geometry_volume_change_max_mm3',float('inf'))<=.001)
    viewport = read(root/'validation/native_viewport/native_viewport_capture.json')
    record('Native assembled/exploded viewport evidence matches delivered file',
           viewport.get('status')=='PASS' and viewport.get('source_sha256')==native_sha
           and viewport.get('final_source_sha256')==native_sha
           and viewport.get('native_pixels_visually_reviewed',False)
           and viewport.get('all_requested_display_settings_read_from_saved_copy',False)
           and viewport.get('same_component_definitions_verified',False)
           and not viewport.get('geometry_changed',True) and not viewport.get('document_saved',True))
    for capture in viewport['captures']:
        for kind in ['viewport','gui']:
            record('Native '+capture['arrangement']+' '+kind+' reviewed capture identity',
                   digest(root/capture[kind+'_file'])==capture[kind+'_sha256'])
    native_tests = read(root/'validation/independent_native_final.json')
    record('Final independent native checks passed',native_tests.get('pass',False))
    resin_details=read(root/'validation/resin_detail_controls.json')
    record('Finer body details and new coupon controls verified on final native',
           resin_details.get('pass',False) and resin_details.get('snapshot_sha256')==native_sha
           and not resin_details.get('master_written_by_check',True))
    required = {'body_width','panel_split_negative','panel_wall','wheelbase',
                'detail_fastener_diameter','detail_spring_seam'}
    trials = native_tests.get('parameter_experiments',{}).get('experiments',[])
    present = {r['name'] for r in trials if r.get('pass') and r.get('restoration_pass')}
    record('Six relevant parameter families recomputed and restored',required<=present,
           required=sorted(required),passing_families=sorted(present))
    interfaces = read(root/'validation/r02_interface_preservation.json')
    record('R02 principal and mechanical interfaces preserved',
           interfaces.get('status')=='PASS' and interfaces.get('R03_sha256')==native_sha
           and len(interfaces.get('controls',[]))==37 and len(interfaces.get('actual_interface_geometry',[]))==33)
    record('Export roundtrip checks passed',manifest['all_export_checks_passed'])
    policy=read(root/'validation/meshing_policy.json')
    record('Meshing resource decision refers to current native and real probe',
           policy['native_sha256']==native_sha and policy['bounded_standard_probe']['closed_solid']
           and not policy['bounded_standard_probe']['has_nonmanifolds'])
    for trial in ['optional_uniform_fine_attempt','bounded_standard_probe']:
        record('Recorded '+trial+' log identity',digest(root/policy[trial]['log'])==policy[trial]['log_sha256'])
    layout = manifest['resin_layout']
    record('Resin layout uses agreed envelope and planning reserves',
           layout['build_volume_mm']==[200.,125.,235.] and layout['lateral_support_reserve_mm']==5.
           and layout['bed_edge_margin_mm']==2. and layout['model_elevation_mm']==6.
           and layout['top_margin_mm']==2. and layout['reserved_component_separation_mm']==2.
           and not layout['supports_generated'] and not layout['preform_job_generated'])
    rows = manifest['parts']+manifest['fit_coupons']
    if require_diagnostics:
        visual=read(root/'validation/mesh_visual_review.json')
        record('Actual mesh visual review references current native and exports',
               visual.get('pass',False) and visual['native_sha256']==native_sha
               and visual['parts_manifest_sha256']==digest(root/'parts_manifest.json')
               and visual.get('all_render_identities_pass',False)
               and not visual['smooth_shading'] and not visual['mesh_subdivision'])
        for entry in [visual['render_manifest'],visual['render_inputs']]+visual['reviewed_contact_sheets']:
            record('Reviewed render manifest/contact identity',digest(root/entry['file'])==entry['sha256'],file=entry['file'])
        for entry in visual['render_identity_checks']:
            record('Reviewed '+entry['name']+' image identity',digest(root/entry['file'])==entry['sha256'])
        geometric = read(root/'validation/resin_geometry/resin_geometry_summary.json')
        by_name = {r['name']:r for r in geometric['parts']}
        record('Geometric diagnostics reference final native and manifest',
               geometric['native_sha256']==native_sha and geometric['manifest_sha256']==digest(root/'parts_manifest.json'))
        record('Visual review uses completed current geometric diagnostics',
               visual['geometric_review']['summary_sha256']==digest(root/'validation/resin_geometry/resin_geometry_summary.json'))
        record('Geometric diagnostic grid and scope verified',
               geometric['method']['z_spacing_mm']==.05 and geometric['method']['xy_grid_mm']==.035
               and not geometric['method']['preform_used'] and not geometric['method']['formlabs_profile_used']
               and not geometric['method']['supports_generated'])
        selfcheck=read(root/'validation/resin_geometry_algorithm_selfcheck.json')
        record('Section algorithm analytical checks passed',selfcheck.get('pass',False)
               and digest(root/selfcheck['algorithm_script'])==selfcheck['algorithm_script_sha256'])
    else:
        geometric=None;by_name={}
    for row in rows:
        for key,hash_key in [('assembly_stl','assembly_sha256'),('print_stl','print_sha256'),('step','step_sha256')]:
            record(row['name']+' '+key+' matches manifest',digest(root/row[key])==row[hash_key],file=row[key])
        settings=row['mesh_settings']
        record(row['name']+' uses a requested absolute standard/fine mesh',
               (settings['linear_deflection_mm'],settings['angular_deflection_degrees']) in [(.01,5.),(.005,2.)]
               and abs(settings['angular_deflection_radians']-math.radians(settings['angular_deflection_degrees']))<1e-15
               and settings['relative'] is False and row['fits_form_studio_1_reserved_envelope'])
        if require_diagnostics:
            part=by_name.get(row['name'],{})
            record(row['name']+' geometric checks use delivered STL',part.get('input_sha256')==row['print_sha256']
                   and part.get('facets_read')==row['facets'] and part.get('pass',False))
            for key in ['section_csv','preview']:
                record(row['name']+' '+key+' matches diagnostic evidence',
                       key in part and digest(root/part[key])==part[key+'_sha256'])
    record('Assembled STEP matches manifest',digest(root/manifest['assembled_step']['file'])==manifest['assembled_step']['sha256'])
    for plate in manifest['plates']:
        record('Geometry-only plate matches manifest',digest(root/plate['file'])==plate['sha256'],file=plate['file'])
    if require_diagnostics:
        record('All current printables and diagnostic windows represented',
               len(by_name)==len(rows) and geometric.get('all_parts_represented',False)
               and geometric.get('all_requested_targets_represented',False)
               and geometric.get('all_geometric_checks_passed',False))
        row_by_name={row['name']:row for row in rows}
        for target in geometric['targets']:
            record(target['title']+' current mesh/window identity',target['print_stl_sha256']==row_by_name[target['name']]['print_sha256']
                   and digest(root/target['image'])==target['image_sha256'] and target['pass'])
            if 'wide_image' in target:
                record(target['title']+' guide figure identity',digest(root/target['wide_image'])==target['wide_image_sha256'])
        imports=read(root/'validation/3mf_slicer_import.json')
        by_file={r['file']:r for r in imports.get('plates',[])}
        for plate in manifest['plates']:
            imp=by_file.get(plate['file'],{})
            record('Actual Prusa application import uses current plate',
                   imp.get('sha256')==plate['sha256'] and imp.get('pass',False),file=plate['file'])
            record('Actual Prusa application import log identity',
                   'log' in imp and digest(root/'validation'/imp['log'])==imp['log_sha256'])
    passed=all(c['pass'] for c in checks)
    return {'status':'PASS' if passed else 'FAIL','release_class':'Digital resin candidate',
            'scope':'Exact current native/export/geometric-section/application-import evidence only. No PreForm job, Formlabs support/exposure/material qualification, physical print, fit or running result.',
            'process_validation':{'preform_job':False,'formlabs_profile_run':False,'supports_generated':False,
                                  'physical_print':False,'physical_fit':False,'running_test':False},
            'native_sha256':native_sha,'assembly_parts':len(manifest['parts']),
            'fit_coupons':len(manifest['fit_coupons']),'diagnostics_required':require_diagnostics,
            'checks':checks,'all_pass':passed}


def main():
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument('--root',type=Path,default=Path(__file__).resolve().parents[1])
    ap.add_argument('--without-diagnostics','--without-slices',dest='without_diagnostics',action='store_true',
                    help='Intermediate native/export identity check only; not a complete digital-candidate gate')
    args=ap.parse_args();report=check(args.root,not args.without_diagnostics)
    out=args.root/'validation/release_integrity.json';out.write_text(json.dumps(report,indent=2)+'\n')
    print(json.dumps({k:v for k,v in report.items() if k!='checks'},indent=2))
    if not report['all_pass']:raise RuntimeError('Release evidence mismatch; inspect '+str(out))


if __name__=='__main__':main()
