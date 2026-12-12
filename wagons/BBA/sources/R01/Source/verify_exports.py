#!/usr/bin/env python3
"""Memory-bounded verification of actual BBA exports.

The unchanged verify_exports_core.py retains the exact parts-check algorithm.
Read the actual assembled STEP once, extract each unmodified solid as BREP,
exit, then check every solid in its own process. No healing or repair occurs.
"""
import argparse,gc,json,os,resource,subprocess,sys,time
from pathlib import Path
import verify_exports_core as core
ROOT=Path(__file__).resolve().parents[1]
METHOD='Actual assembled STEP read once; each readback solid exported without healing to BREP and checked in a fresh process; compound contains only verified solids'

def extension():
    return {'file':'source/verify_exports.py','sha256':core.sha(__file__),
      'core_file':'source/verify_exports_core.py','core_sha256':core.sha(core.__file__),
      'method':METHOD,'planar_validity_reuse_in_assembly':False}

def extraction_path(root):return root/'records/export_checkpoints/assembly_solids/extraction.json'
def check_path(root,index):return root/'records/export_checkpoints/assembly_solids'/f'solid_{index:04d}_check.json'
def metrics(s):
    return {'bounds_mm':core.bbox(s),'volume_mm3':s.Volume,'faces':len(s.Faces),
      'edges':len(s.Edges),'vertices':len(s.Vertexes),'solids':len(s.Solids),
      'shells':len(s.Shells),'shape_type':s.ShapeType}

def compound_structure(s):
    if s.ShapeType=='Solid':return {'status':'PASS','solid_leaves':1,'compound_nodes':0}
    if s.ShapeType!='Compound':return {'status':'FAIL','solid_leaves':0,'compound_nodes':0,'unexpected_type':s.ShapeType}
    children=s.childShapes();rows=[compound_structure(c) for c in children]
    return {'status':'PASS' if children and all(r['status']=='PASS' for r in rows) else 'FAIL',
      'solid_leaves':sum(r['solid_leaves'] for r in rows),
      'compound_nodes':1+sum(r['compound_nodes'] for r in rows),
      'unexpected_children':[r for r in rows if r['status']!='PASS']}

def valid_extraction(root,data,signature):
    if not data or data.get('signature')!=signature or data.get('extension')!=extension() or not data.get('complete'):return False
    if core.sha(root/data['source_step']['file'])!=data['source_step']['sha256']:return False
    return all((root/r['file']).exists() and core.sha(root/r['file'])==r['sha256'] for r in data['solids'])

def extract_assembly(root,resume=True):
    root,m,master,sig=core.environment(root);start=time.time();core.require_parts(root,m,sig)
    path=extraction_path(root)
    if resume and path.exists():
        old=json.loads(path.read_text())
        if valid_extraction(root,old,sig):
            print('RESUMED_ACTUAL_STEP_EXTRACTION',len(old['solids']),flush=True);return old
    a=m['assembly'];step=root/a['file']
    if core.sha(step)!=a['sha256']:raise ValueError('Assembly STEP differs from generation record')
    flat=[r for c in m['parts'] for r in c.get('assembled_occurrences',[])]
    if flat!=a['occurrences']:raise ValueError('Assembly occurrence targets differ from native-validated part targets')
    if abs(sum(r['volume_mm3'] for r in flat)-a['expected_volume_mm3'])>1e-6 or sum(r['solids'] for r in flat)!=a['expected_solids']:
        raise ValueError('Assembly total targets are inconsistent')
    boxes=[r['bounds_mm'] for r in flat]
    expected_bounds=[min(b[i] for b in boxes) for i in range(3)]+[max(b[i] for b in boxes) for i in range(3,6)]
    data={'schema':'BBA-R01-actual-STEP-solid-extraction-1','signature':sig,'extension':extension(),
      'status':'NOT RUN','complete':False,'source_step':{'file':a['file'],'sha256':a['sha256']},
      'expected_volume_mm3':a['expected_volume_mm3'],'expected_solids':a['expected_solids'],
      'expected_bounds_mm':expected_bounds,'solids':[],'method':METHOD,'geometry_changed_or_healed':False}
    core.atomic_json(path,data);print('READING_ACTUAL_ASSEMBLY_STEP',flush=True)
    shape=core.Part.read(str(step));actual=metrics(shape);structure=compound_structure(shape)
    data['actual_assembly']=actual;data['compound_structure']=structure;data['null_shape']=shape.isNull()
    core.atomic_json(path,data)
    for index,solid in enumerate(shape.Solids,1):
        file=path.parent/f'solid_{index:04d}.brep';temporary=file.with_suffix('.brep.tmp')
        solid.exportBrep(str(temporary));os.replace(temporary,file)
        data['solids'].append({'index':index,'file':str(file.relative_to(root)),'sha256':core.sha(file),
          'source_step_sha256':a['sha256'],'source_readback_metrics':metrics(solid)})
        core.atomic_json(path,data)
        if index%10==0:print('EXTRACTED_ACTUAL_STEP_SOLIDS',index,flush=True)
    del solid,shape;gc.collect()
    data['source_step_preserved']=core.sha(step)==a['sha256']
    data['native_preserved']=core.sha(master)==sig['native_sha256']
    data['complete']=len(data['solids'])==a['expected_solids']
    data['status']='PASS' if data['complete'] and data['source_step_preserved'] and data['native_preserved'] and not data['null_shape'] and structure['status']=='PASS' and structure['solid_leaves']==a['expected_solids'] else 'FAIL'
    data['seconds']=time.time()-start;data['peak_process_rss_kib']=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
    core.atomic_json(path,data);print('ACTUAL_STEP_EXTRACTION',data['status'],len(data['solids']),flush=True)
    return data

def check_solid(root,index,resume=True):
    root,m,master,sig=core.environment(root);start=time.time();ep=extraction_path(root);data=json.loads(ep.read_text())
    if data.get('signature')!=sig or data.get('extension')!=extension() or data.get('status')!='PASS':
        raise ValueError('Extraction is incomplete or has a different checker/input scope')
    row=next(r for r in data['solids'] if r['index']==index);path=root/row['file'];cp=check_path(root,index)
    if core.sha(path)!=row['sha256']:raise ValueError('Extracted actual-readback BREP changed')
    binding={'signature':sig,'extension':extension(),'source_step_sha256':data['source_step']['sha256'],
      'brep_sha256':row['sha256'],'extraction_manifest_sha256':core.sha(ep)}
    if resume and cp.exists():
        old=json.loads(cp.read_text())
        if old.get('binding')==binding and old.get('status')=='PASS':
            print('RESUMED_ACTUAL_SOLID',index,flush=True);return old
    shape=core.Part.read(str(path));actual=metrics(shape);expected=row['source_readback_metrics']
    vd=abs(actual['volume_mm3']-expected['volume_mm3'])
    bd=max(abs(a-b) for a,b in zip(actual['bounds_mm'],expected['bounds_mm']))
    topology=all(actual[k]==expected[k] for k in ['faces','edges','vertices','solids','shells','shape_type'])
    valid=bool(shape.isValid());non_null=not shape.isNull()
    same=topology and vd<=max(1e-6,abs(expected['volume_mm3'])*1e-10) and bd<=1e-7
    result={'index':index,'status':'PASS' if valid and non_null and same and actual['solids']==1 else 'FAIL',
      'binding':binding,'file':row['file'],'valid':valid,'non_null':non_null,'metrics':actual,
      'source_readback_topology_counts_equal':topology,'volume_difference_mm3':vd,'maximum_bound_difference_mm':bd,
      'method':'OpenCascade isValid on this exact extracted STEP readback solid; fresh process; no validity reuse, healing or repair',
      'seconds':time.time()-start,'peak_process_rss_kib':resource.getrusage(resource.RUSAGE_SELF).ru_maxrss}
    core.atomic_json(cp,result);print('ACTUAL_ASSEMBLY_SOLID',index,result['status'],flush=True)
    return result

def finish_assembly(root):
    root,m,master,sig=core.environment(root);start=time.time();data=json.loads(extraction_path(root).read_text())
    if not valid_extraction(root,data,sig) or data['status']!='PASS':raise ValueError('Extraction changed or failed')
    validity=[];checks=[];extraction_hash=core.sha(extraction_path(root))
    for row in data['solids']:
        p=check_path(root,row['index']);check=json.loads(p.read_text())
        binding={'signature':sig,'extension':extension(),'source_step_sha256':data['source_step']['sha256'],
          'brep_sha256':row['sha256'],'extraction_manifest_sha256':extraction_hash}
        if check.get('binding')!=binding:raise ValueError('Solid checker binding changed: '+str(row['index']))
        checks.append(check)
        validity.append({'valid':check['valid'] and check['status']=='PASS','method':check['method'],
          'actual_readback_solid_index':row['index'],'extracted_brep':row['file'],'extracted_brep_sha256':row['sha256'],
          'check_file':str(p.relative_to(root)),'check_sha256':core.sha(p)})
    a=m['assembly'];actual=data['actual_assembly'];vd=abs(actual['volume_mm3']-a['expected_volume_mm3'])
    bd=max(abs(x-y) for x,y in zip(actual['bounds_mm'],data['expected_bounds_mm']));vt=max(1e-4,abs(a['expected_volume_mm3'])*1e-6)
    good=all(v['valid'] for v in validity) and actual['solids']==a['expected_solids'] and vd<=vt and bd<=.001
    sc={'file':a['file'],'status':'PASS' if good else 'FAIL','sha256':core.sha(root/a['file']),
      'solids':actual['solids'],'expected_solids':a['expected_solids'],'volume_mm3':actual['volume_mm3'],
      'volume_delta_mm3':vd,'volume_tolerance_mm3':vt,'bounds_mm':actual['bounds_mm'],
      'maximum_bound_delta_mm':bd,'bound_tolerance_mm':.001,'solid_validity':validity,
      'generation_hash_matches':core.sha(root/a['file'])==a['sha256'],'compound_structure':data['compound_structure'],
      'readback_method':METHOD,'extraction_manifest':str(extraction_path(root).relative_to(root)),
      'extraction_manifest_sha256':extraction_hash}
    native_unchanged=core.sha(master)==sig['native_sha256']
    if not native_unchanged or not sc['generation_hash_matches']:sc['status']='FAIL'
    cp={'stage':'assembly','signature':sig,'extension':extension(),'status':sc['status'],'complete':True,
      'results':{'assembly':sc},'native_unchanged':native_unchanged,
      'seconds':data['seconds']+sum(r['seconds'] for r in checks)+time.time()-start,
      'peak_process_rss_kib':max([data['peak_process_rss_kib']]+[r['peak_process_rss_kib'] for r in checks]),
      'actual_readback_solid_count':len(checks),'source_geometry_repaired':False,
      'scope':'All actual assembly STEP solids checked separately; source hash, extraction identity, topology counts and metrics retained'}
    core.atomic_json(core.checkpoint_path(root,'assembly'),cp)
    return cp

def invoke(root,stage,resume=True,index=None):
    command=[sys.executable,str(Path(__file__).resolve()),'--root',str(Path(root).resolve()),'--stage',stage]
    if not resume:command.append('--no-resume')
    if index is not None:command+=['--solid-index',str(index)]
    subprocess.run(command,check=True)

def verify_assembly(root,resume=True):
    root,m,master,sig=core.environment(root);core.require_parts(root,m,sig);oldpath=core.checkpoint_path(root,'assembly')
    if oldpath.exists():
        old=json.loads(oldpath.read_text())
        if resume and old.get('signature')==sig and old.get('extension')==extension() and old.get('complete') and old.get('status')=='PASS' and core.file_matches(root,old['results'].get('assembly')):
            print('RESUMED_COMPLETE_ISOLATED_ASSEMBLY_CHECK',flush=True);return old
        if 'extension' not in old:core.atomic_json(oldpath.with_name('assembly_pre_isolation_incomplete.json'),old)
    invoke(root,'assembly-extract',resume);data=json.loads(extraction_path(root).read_text())
    for row in data['solids']:invoke(root,'assembly-solid',resume,row['index'])
    return finish_assembly(root)

def verify_parts(root,resume=True):
    if resume:
        r,m,master,sig=core.environment(root)
        try:
            saved=core.require_parts(r,m,sig)
            print('RESUMED_COMPLETE_PARTS_CHECKPOINT_EXACT_CORE_HASH',sig['verifier_sha256'],flush=True)
            return saved
        except (ValueError,FileNotFoundError):pass
    return core.verify_parts(root,resume=resume)

def combine(root):
    root=Path(root).resolve();assembly=json.loads(core.checkpoint_path(root,'assembly').read_text())
    if assembly.get('extension')!=extension():raise ValueError('Assembly extension changed since saved check')
    report=core.combine(root);report['assembly_verification_extension']=extension()
    report['parts_checker_preservation']={'method':'Exact original checker bytes preserved as verify_exports_core.py; checkpoint matches unchanged file. No stdout-only check reused.',
      'core_sha256':core.sha(core.__file__),'parts_signature_core_sha256':json.loads(core.checkpoint_path(root,'parts').read_text())['signature']['verifier_sha256']}
    report['memory_control']=METHOD+'. Component and streaming 3MF stages use the unchanged separately hash-bound checker core.'
    core.atomic_json(root/'records/export_verification.json',report)
    return report

def verify_project(root,resume=True):
    for stage in ['parts','assembly','3mf']:invoke(root,stage,resume)
    return combine(root)

def main():
    ap=argparse.ArgumentParser(description=__doc__);ap.add_argument('--root',type=Path,default=ROOT)
    ap.add_argument('--stage',choices=['all','parts','assembly','assembly-extract','assembly-solid','assembly-finish','3mf','combine'],default='all')
    ap.add_argument('--no-resume',action='store_true');ap.add_argument('--solid-index',type=int)
    a=ap.parse_args();resume=not a.no_resume
    if a.stage=='parts':r=verify_parts(a.root,resume)
    elif a.stage=='assembly':r=verify_assembly(a.root,resume)
    elif a.stage=='assembly-extract':r=extract_assembly(a.root,resume)
    elif a.stage=='assembly-solid':
        if a.solid_index is None:ap.error('--solid-index is required')
        r=check_solid(a.root,a.solid_index,resume)
    elif a.stage=='assembly-finish':r=finish_assembly(a.root)
    elif a.stage=='3mf':r=core.verify_3mf(a.root,resume)
    elif a.stage=='combine':r=combine(a.root)
    else:r=verify_project(a.root,resume)
    print(json.dumps({'stage':a.stage,'status':r['status'],'failures':r.get('failures',[]),'seconds':r.get('seconds')},indent=2))
    if r['status']!='PASS':raise SystemExit(2)

if __name__=='__main__':main()

