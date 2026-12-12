"""Bind completed independent VBA native phases into one delivery report.

The phase reports are measured outputs from validate_vba.py. This script checks
that both passed against the current master and the same verifier before it
combines their actual checks; it never invents or reruns results.
"""
import argparse,hashlib,json
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
def sha(p):return hashlib.sha256(Path(p).read_bytes()).hexdigest()
def geometry_hash(m):
 p={'rows':m['rows'],'components':[{k:r[k] for k in ('id','object_name','volume_mm3','bbox')} for r in m['parts']+m.get('references',[])]}
 return hashlib.sha256(json.dumps(p,sort_keys=True).encode()).hexdigest()
def main():
 ap=argparse.ArgumentParser(description=__doc__)
 ap.add_argument('--baseline',type=Path,default=ROOT/'records/native_phases/baseline.json')
 ap.add_argument('--edits',type=Path,default=ROOT/'records/native_phases/edits.json')
 ap.add_argument('--output',type=Path,default=ROOT/'records/native_verification.json')
 a=ap.parse_args();paths=[a.baseline,a.edits];reports=[json.loads(p.read_text()) for p in paths]
 master=ROOT/'VBA_R01.FCStd';manifest=ROOT/'records/build_manifest.json';verifier=ROOT/'source/validate_vba.py'
 digest=sha(master);manifest_digest=geometry_hash(json.loads(manifest.read_text()));verifier_digest=sha(verifier)
 for p,r in zip(paths,reports):
  assert r['status']=='PASS' and r['requested_phase_completion']=='COMPLETED',(str(p),'incomplete/failed')
  assert r['master_sha256']==digest,(str(p),'different master')
  assert r['manifest_geometry_sha256']==manifest_digest,(str(p),'different manifest geometry')
  assert r['validator_sha256']==verifier_digest,(str(p),'different verifier')
 out={k:v for k,v in reports[0].items() if k not in ('checks','details','phase','started_utc','finished_utc')}
 out.update(schema='VBA-independent-verification-consolidated-1',phase='baseline and edits',master=str(master.resolve()),
    status='PASS',manifest_sha256=sha(manifest),started_utc=min(r['started_utc'] for r in reports),finished_utc=max(r['finished_utc'] for r in reports),
    checks=[c for r in reports for c in r['checks']],details={k:v for r in reports for k,v in r['details'].items()},
    source_reports=[{'path':str(p.resolve()),'sha256':sha(p),'phase':r['phase'],'checks':len(r['checks'])} for p,r in zip(paths,reports)],
    consolidator_sha256=sha(__file__),scope='Actual measured digital native checks only. Export readback, GUI appearance and physical trials have separate records.')
 out['check_count']=len(out['checks']);out['passed_check_count']=sum(c['status']=='PASS' for c in out['checks'])
 out['failed_check_count']=sum(c['status']=='FAIL' for c in out['checks'])
 a.output.parent.mkdir(exist_ok=True,parents=True);a.output.write_text(json.dumps(out,indent=2));print(out['status'],out['check_count'])
if __name__=='__main__':main()
