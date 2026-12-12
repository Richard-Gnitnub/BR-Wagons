#!/usr/bin/env python3
"""Match every actual assembled STEP solid to one native occurrence by metrics.

Uses only the completed, hash-bound STEP extraction and native-target records.
No FreeCAD document is opened and no geometry is repaired or re-exported. This
is a one-to-one volume/world-bound correspondence, not an exact surface-identity
proof. Native validity and each actual STEP-solid validity remain separate gates.
"""
import argparse,datetime,hashlib,json,math
from pathlib import Path

ROOT=Path(__file__).resolve().parents[1]

def sha(path):
    h=hashlib.sha256()
    with Path(path).open('rb') as stream:
        for block in iter(lambda:stream.read(1024*1024),b''):h.update(block)
    return h.hexdigest()

def read(root,name):return json.loads((root/name).read_text())
def require(condition,message):
    if not condition:raise ValueError(message)

def run(root):
    root=root.resolve()
    manifest_path='records/export_manifest.json';extraction_path='records/export_checkpoints/assembly_solids/extraction.json'
    parts_path='records/export_checkpoints/parts.json';report_path='records/export_verification.json'
    manifest=read(root,manifest_path);data=read(root,extraction_path);parts=read(root,parts_path);report=read(root,report_path)
    native_hash=sha(root/manifest['native_file']);manifest_hash=sha(root/manifest_path)
    inputs={name:sha(root/name) for name in [manifest_path,extraction_path,parts_path,report_path]}
    checker_hash=sha(__file__);assembly=manifest['assembly'];step_hash=sha(root/assembly['file'])
    require(native_hash==manifest['native_sha256_before']==manifest['native_sha256_after'],'Native generation binding changed')
    require(report.get('status')=='PASS' and report.get('native_sha256')==native_hash,'Completed actual-file export verification required')
    for name,record in [('parts',parts),('extraction',data)]:
        require(record.get('status')=='PASS' and record.get('complete'),name+' checkpoint is incomplete')
        require(record['signature']['native_sha256']==native_hash and record['signature']['export_manifest_sha256']==manifest_hash,name+' native/manifest binding changed')
    require(step_hash==assembly['sha256']==data['source_step']['sha256'],'Actual assembled STEP changed')
    require(data['extension']['sha256']==sha(root/'source/verify_exports.py'),'Assembly extension changed')
    require(data['signature']['verifier_sha256']==sha(root/'source/verify_exports_core.py'),'Core checker changed')
    expected=assembly['occurrences'];actual=data['solids']
    flattened=[o for p in manifest['parts'] for o in p.get('assembled_occurrences',[])]
    require(flattened==expected,'Native occurrence target list changed')
    require(len(actual)==len(expected)==assembly['expected_solids'],'Actual solid / native occurrence count differs')
    require(len({e['name'] for e in expected})==len(expected),'Duplicate expected native occurrence name')
    require(len({a['index'] for a in actual})==len(actual),'Duplicate actual extracted solid index')
    for component in manifest['parts']:
        checked=parts['results'][component['id']]
        require(checked.get('status')=='PASS' and checked['native_targets'].get('status')=='PASS','Native target was not verified: '+component['id'])
        require([r['name'] for r in checked['native_targets']['assembled_occurrences']]==[r['name'] for r in component.get('assembled_occurrences',[])],'Native occurrence target names differ')
        require(all(r.get('status')=='PASS' for r in checked['native_targets']['assembled_occurrences']),'Native occurrence target check failed')
    actual_bindings=[]
    for row in actual:
        require(sha(root/row['file'])==row['sha256'],'Actual extracted solid bytes changed')
        check_name=f"records/export_checkpoints/assembly_solids/solid_{row['index']:04d}_check.json"
        check=read(root,check_name);binding=check['binding']
        require(check.get('status')=='PASS' and check.get('valid') is True,'Actual STEP solid validity did not pass')
        require(binding['signature']==data['signature'] and binding['extension']==data['extension'],'Actual solid checker signature changed')
        require(binding['source_step_sha256']==step_hash and binding['brep_sha256']==row['sha256'] and binding['extraction_manifest_sha256']==inputs[extraction_path],'Actual solid extraction binding changed')
        actual_bindings.append({'index':row['index'],'brep_sha256':row['sha256'],'validity_record':check_name,'validity_record_sha256':sha(root/check_name)})
    candidates={};deltas={}
    for ai,row in enumerate(actual):
        m=row['source_readback_metrics'];candidates[ai]=[]
        require(m['solids']==1,'Each actual solid must contain exactly one solid')
        require(all(math.isfinite(v) for v in m['bounds_mm']+[m['volume_mm3']]),'Nonfinite actual solid metric')
        for ei,e in enumerate(expected):
            require(e['solids']==1,'Each expected occurrence must contain exactly one solid')
            vd=abs(m['volume_mm3']-e['volume_mm3']);bound_deltas=[abs(a-b) for a,b in zip(m['bounds_mm'],e['bounds_mm'])]
            vt=max(1e-4,abs(e['volume_mm3'])*1e-6)
            if vd<=vt and max(bound_deltas)<=.001:
                candidates[ai].append(ei);deltas[(ai,ei)]=(vd,vt,bound_deltas)
    assignments={}
    def augment(ai,seen):
        for ei in candidates[ai]:
            if ei in seen:continue
            seen.add(ei)
            if ei not in assignments or augment(assignments[ei],seen):
                assignments[ei]=ai;return True
        return False
    for ai in sorted(candidates,key=lambda x:len(candidates[x])):augment(ai,set())
    inverse={ai:ei for ei,ai in assignments.items()};matches=[]
    for ai,row in enumerate(actual):
        if ai not in inverse:continue
        ei=inverse[ai];e=expected[ei];vd,vt,bd=deltas[(ai,ei)]
        matches.append({'actual_solid_index':row['index'],'native_occurrence':e['name'],'source_definition':e['source_id'],
          'status':'PASS','volume_difference_mm3':vd,'volume_tolerance_mm3':vt,
          'world_bound_differences_mm':bd,'maximum_world_bound_difference_mm':max(bd),'bound_tolerance_mm':.001,
          'metric_candidate_count':len(candidates[ai]),'actual_binding':actual_bindings[ai]})
    missing_actual=[actual[i]['index'] for i in range(len(actual)) if i not in inverse]
    missing_expected=[e['name'] for i,e in enumerate(expected) if i not in assignments]
    stable=native_hash==sha(root/manifest['native_file']) and step_hash==sha(root/assembly['file']) and checker_hash==sha(__file__)
    stable=stable and all(sha(root/name)==value for name,value in inputs.items())
    status='PASS' if not missing_actual and not missing_expected and len(matches)==len(expected) and stable else 'FAIL'
    result={'status':status,'schema':'BBA-R01-assembled-STEP-occurrence-metrics-1',
      'scope':'Complete one-to-one assignment of every actual assembled STEP readback solid to an already native-validated occurrence, using volume and all six world bounds. This does not claim an independent exact surface-identity proof or re-execute native/STEP validity.',
      'native_sha256':native_hash,'export_manifest_sha256':manifest_hash,'assembled_step':assembly['file'],'assembled_step_sha256':step_hash,
      'input_sha256':inputs,'source_sha256':checker_hash,'source_file':'source/verify_assembly_occurrences.py',
      'checked_at_utc':datetime.datetime.now(datetime.timezone.utc).isoformat(),
      'actual_solids':len(actual),'expected_occurrences':len(expected),'matched_occurrences':len(matches),
      'unmatched_actual_indices':missing_actual,'unmatched_expected_names':missing_expected,
      'multiple_metric_candidate_solids':[actual[i]['index'] for i in candidates if len(candidates[i])>1],
      'tolerances':{'world_bounds_mm':.001,'volume_absolute_mm3':1e-4,'volume_relative':1e-6,'volume_rule':'greater of absolute or relative allowance'},
      'maximum_volume_difference_mm3':max((r['volume_difference_mm3'] for r in matches),default=None),
      'maximum_world_bound_difference_mm':max((r['maximum_world_bound_difference_mm'] for r in matches),default=None),
      'input_files_preserved':stable,'geometry_modified_or_repaired':False,'matches':matches}
    target=root/'records/assembly_occurrence_readback.json';temporary=target.with_suffix('.json.tmp')
    temporary.write_text(json.dumps(result,indent=2)+'\n');temporary.replace(target)
    print(json.dumps({k:result[k] for k in ['status','actual_solids','expected_occurrences','matched_occurrences','maximum_volume_difference_mm3','maximum_world_bound_difference_mm','multiple_metric_candidate_solids']},indent=2))
    return result

def main():
    ap=argparse.ArgumentParser(description=__doc__);ap.add_argument('--root',type=Path,default=ROOT);a=ap.parse_args()
    if run(a.root)['status']!='PASS':raise SystemExit(2)

if __name__=='__main__':main()
