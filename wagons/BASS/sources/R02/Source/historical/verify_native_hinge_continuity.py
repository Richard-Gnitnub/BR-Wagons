#!/usr/bin/env python3
"""Final bounded native verification after the isolated hidden-bore correction.

The prior 20 native checks and parameter trials remain evidence for their exact
pre-correction snapshot. This bridge checks the corrected door geometry, source
correspondence, current links, correction record and independent side audit.
It never saves either native input.
"""
import hashlib,json,sys,time
from pathlib import Path
ROOT=Path(__file__).resolve().parent
sys.path.extend(['/usr/lib/freecad/lib','/usr/lib/freecad/Mod'])
import FreeCAD as A,Part
sha=lambda p:hashlib.sha256(p.read_bytes()).hexdigest()
mf=json.loads((ROOT/'build_manifest.json').read_text())
prior_path=ROOT/'evidence/Native_PreHingeFix_R02.json';prior=json.loads(prior_path.read_text())
patch_path=ROOT/'native_hinge_correction.json';patch=json.loads(patch_path.read_text())
side_path=ROOT/'evidence/Side_Geometry_Check_R02.json';side=json.loads(side_path.read_text())
master=ROOT/mf['native_file'];source=ROOT/mf['source_file'];mh,sh=sha(master),sha(source)
report={'model':mf['model'],'scope':'Bounded final native bridge after six hinge-bore expression changes; prior parameter edit trials were not repeated.',
        'prior_native_report':{'file':str(prior_path.relative_to(ROOT)),'sha256':sha(prior_path),'pass_count':prior['pass_count'],'snapshot_sha256':prior['master_sha256_after']},
        'native_hinge_correction_sha256':sha(patch_path),'independent_side_audit_sha256':sha(side_path),
        'master_sha256_before':mh,'source_sha256_before':sh,'checks':[]}
out=ROOT/'verification_native_correction_continuity.json'
def check(name,passed,**data):
    report['checks'].append({'check':name,'status':'PASS' if passed else 'FAIL',**data})
    out.write_text(json.dumps(report,indent=2)+'\n');print('PASS' if passed else 'FAIL',name,flush=True)
def bounds(s):
    b=s.optimalBoundingBox(False,False);return [b.XMin,b.XMax,b.YMin,b.YMax,b.ZMin,b.ZMax]
files={x['file']:x for x in patch['files']}
check('Prior native tests and explicit correction form a matching hash chain',
      prior['overall_status']=='PASS' and patch['status']=='PASS' and
      files[mf['native_file']]['before_sha256']==prior['master_sha256_after'] and
      files[mf['native_file']]['after_sha256']==mh and files[mf['source_file']]['after_sha256']==sh and mf['source_sha256']==sh,
      prior_passes=prior['pass_count'],correction_files=files)
d=A.openDocument(str(master));d.recompute();s=A.openDocument(str(source));s.recompute()
doors=[n for n in mf['printed_parts'] if n.startswith('BodyDoor')];results=[]
for n in doors:
    a,b=s.getObject(n).Shape,d.getObject(n).Shape
    diff=[a.cut(b).Volume,b.cut(a).Volume]
    r={'name':n,'valid':b.isValid(),'solids':len(b.Solids),'shells':len(b.Shells),'volume_mm3':b.Volume,
       'source_master_symmetric_difference_mm3':diff,'bounds_mm':bounds(b)}
    r['status']='PASS' if r['valid'] and r['solids']==1 and r['shells']==1 and max(abs(v) for v in diff)<1e-7 else 'FAIL'
    results.append(r);print('FINAL_DOOR',n,r['status'],flush=True)
check('Corrected doors reopen as single-shell solids and match corrected source',all(x['status']=='PASS' for x in results),doors=results)
errors=[]
for n in mf['printed_parts']+mf['reference_parts']:
    o=d.getObject(n)
    for prefix in ['Assembled_','Exploded_']:
        link=d.getObject(prefix+n);v=link.LinkPlacement.Base;expected=[x+v[i//2] for i,x in enumerate(bounds(o.Shape))]
        actual=bounds(link.Shape)
        if link.LinkedObject!=o or abs(link.Shape.Volume-o.Shape.Volume)>1e-6 or max(abs(a-b) for a,b in zip(expected,actual))>1e-6:
            errors.append(prefix+n)
check('All assembled and exploded links follow the final native source parts',not errors,link_count=2*(len(mf['printed_parts'])+len(mf['reference_parts'])),failures=errors)
states=[{'name':o.Name,'state':list(o.State)} for o in d.Objects if 'Invalid' in o.State or 'Error' in o.State]
check('Final recompute has no native errors',not states,errors=states)
A.closeDocument(s.Name);A.closeDocument(d.Name)
side_status=side.get('status',side.get('overall_status'))
check('Independent final side section, overlap and clearance audit passed',side_status=='PASS',file=str(side_path.relative_to(ROOT)),status=side_status)
report['master_sha256_after']=sha(master);report['source_sha256_after']=sha(source)
check('Final native inputs unchanged during read-only verification',report['master_sha256_after']==mh and report['source_sha256_after']==sh)
report['overall_status']='PASS' if all(x['status']=='PASS' for x in report['checks']) else 'FAIL'
report['pass_count']=sum(x['status']=='PASS' for x in report['checks']);report['fail_count']=sum(x['status']=='FAIL' for x in report['checks'])
out.write_text(json.dumps(report,indent=2)+'\n');print('FINAL_NATIVE_CORRECTION_BRIDGE',report['overall_status'],flush=True)
if report['overall_status']!='PASS':raise SystemExit(1)
