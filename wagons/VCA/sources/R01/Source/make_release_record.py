"""Consolidate completed, hash-bound VCA checks without promoting missing work.

Run only after the independent native reports are complete. The file reports
digital scope separately from prototype uncertainty and unperformed trials.
"""
from pathlib import Path
import hashlib,json,time

ROOT=Path(__file__).resolve().parents[1]
def digest(path):return hashlib.sha256(path.read_bytes()).hexdigest()
def read(name):return json.loads((ROOT/'records'/name).read_text())


def main():
    master=digest(ROOT/'VCA_R01.FCStd')
    native=read('independent_verification.json');exports=read('independent_exports.json')
    reuse=read('chassis_interfaces.json');mesh=read('mesh_self_intersection_check.json')
    preservation=read('donor_input_preservation.json');views=read('view_configuration.json')
    reference=read('independent_reference_review.json');features=read('defining_feature_inventory.json')
    gui=read('gui_inspection.json')
    assert native['status']=='PASS' and native.get('finished_utc'), 'Native verification not finished/passing'
    assert native['master_sha256']==master, 'Native report belongs to another master'
    assert exports['status']=='PASS' and exports['master_sha256']==master and exports.get('finished_utc')
    assert reuse['status']=='PASS' and master in reuse['input_sha256'].values(), 'Reuse audit not bound/passing'
    assert mesh['status']=='PASS' and mesh['master_sha256_from_export_report']==master
    assert preservation['final_check']['status']=='PASS'
    assert views['status']=='PASS' and views['geometry_unchanged']
    assert reference['status']=='PASS' and reference['native_master_sha256']==master
    assert gui['status']=='COMPLETED WITH RECORDED SCOPE' and gui['master_unchanged']
    assert gui['master_sha256_before']==master and gui['master_sha256_after']==master
    edits=native['details'].get('parameter_edits',[])
    expected={'WallThickness','CentralOpening','LatchWellWidth','RoofRise','JointClearance','HandbrakeLengthL','Explode'}
    assert {x['parameter'] for x in edits}==expected, 'Seven completed native controls required'
    assert all(c['status']=='PASS' for c in native['checks'])
    assert len(exports['stls'])==29 and len(exports['three_mf'])==3 and exports['step']['solids']==25
    checks=[
      ['Native solids / feature history','PASS','32 single valid component/reference solids; 52 constrained sketches; no custom proxy or external model link.'],
      ['Native save, close, reopen / recompute','PASS','Corrected master reopens and recomputes. Earlier full forced recompute remains in the labelled diagnostic history.'],
      ['Seven measured native controls','PASS','Each edited working document restores baseline geometry; assembled/exploded links follow the changes.'],
      ['Dimensions and component fits','PASS','Original principal datums; no final physical-part overlap; 0.150 mm roof/body minimum gap.'],
      ['Hardware envelopes / service paths','PASS - nominal','Assumed wheels, axles, heads and driver access; continuous wheelset/carrier and brake-pack paths. Actual bought hardware remains unmeasured.'],
      ['Actual STEP / STL / 3MF reopening','PASS','25 STEP solids; 29 printable STLs; 3 geometry-only 3MF layouts. Closed/manifold meshes, orientation, volume and bounds checked.'],
      ['Mesh intersection candidates','PASS','All flagged triangle pairs classify exactly disjoint. Raw FreeCAD flags and exact predicate controls are retained.'],
      ['Donor preservation / reuse','PASS','360 recovered input files unchanged; nine native shapes and 21 retained interfaces match.'],
      ['Reference / visual comparison','QUALIFIED','13 actual-mesh views and 23 defining features. Inferred side/end detail, fixing schedules and incomplete hidden routing remain explicit.'],
      ['Actual native desktop inspection','PASS - stated scope','FreeCAD 1.0.0 opened the saved model without the builder; all-round, detail and exploded arrangements inspected. Master unchanged. GUI captures are logged as session-only; packaged views are mesh renders.'],
      ['Slicing / physical / running trials','NOT RUN','No PreForm/Bambu slice approval, physical print, cured fit, actual bearing fit, bench assembly or layout running.']
    ]
    evidence_names=['independent_verification.json','independent_exports.json','chassis_interfaces.json',
        'mesh_self_intersection_check.json','donor_input_preservation.json','view_configuration.json',
        'independent_reference_review.json','defining_feature_inventory.json','runner_fit_correction.json',
        'source_record.json','livery_record.json','standard_application.json','build_manifest.json','gui_inspection.json']
    result={'schema':'VCA-release-verification-1','finished_utc':time.strftime('%Y-%m-%dT%H:%M:%SZ',time.gmtime()),
        'status':'DIGITAL CHECKS PASS; PROTOTYPE AND MANUFACTURING QUALIFICATIONS REMAIN',
        'master':'VCA_R01.FCStd','master_sha256':master,
        'release_scope':'Digitally checked standard-production VCA reconstruction to BR VC010D, with a qualified Railfreight paint study informed by ADC 200480 in 2010. Exact earlier revenue identity/markings and literal Speedlink treatment are unresolved. Actual native desktop inspection is complete; slicing, physical fit and running remain NOT RUN.',
        'counts':{'vehicle_parts':25,'resin_vehicle_parts':20,'fdm_vehicle_parts':5,'coupons':4,'printable_stls':29,'step_solids':25,'geometry_only_3mf_files':3,'native_links':56,'native_sketches':52,'measured_parameter_controls':7,'defining_features':23},
        'guide_checks':checks,'native_check_count':len(native['checks']),'parameter_edits':edits,
        'export_metrics':{'total_printable_triangles':sum(q['triangles'] for q in exports['stls']),
            'max_relative_stl_volume_error':max(q['relative_volume_error'] for q in exports['stls']),
            'max_stl_bbox_error_mm':max(q['max_bbox_error_mm'] for q in exports['stls'])},
        'evidence':[{'path':'records/'+name,'sha256':digest(ROOT/'records'/name)} for name in evidence_names],
        'non_acceptance_claims':['No exact dated revenue-service livery certification','No literal Speedlink marking substantiation','No complete hidden brake-plumbing reconstruction','No demonstrated printer/material minimum feature size','No actual hardware dimensions or cured-fit approval','No slicer, printing or running trial'],
        'gui_inspection':gui,
        'scope_of_mesh_diagnosis':'Candidate enumeration uses FreeCAD; each reported candidate is classified using exact arithmetic. This is not a separate exhaustive broad-phase mesh search.',
        'performance_note':'Dense native fixing fields make body-affecting edits relatively slow. The 0.03 mm lower-runner correction recomputed in about 197 seconds in this environment.'}
    path=ROOT/'records/release_verification.json';path.write_text(json.dumps(result,indent=2))
    print(result['status'],master,len(native['checks']),flush=True)


if __name__=='__main__':main()
