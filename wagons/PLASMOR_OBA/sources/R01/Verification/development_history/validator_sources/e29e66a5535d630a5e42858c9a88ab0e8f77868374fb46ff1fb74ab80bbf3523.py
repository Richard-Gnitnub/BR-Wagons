#!/usr/bin/env python3
"""Prove final presentation-only save matches an independently tested snapshot.
This is geometry/equation adoption, not evidence of a clean source regeneration.
"""
import argparse,hashlib,json,os,sys,time,traceback
from pathlib import Path
sys.path[:0]=['/usr/lib/freecad-python3/lib','/usr/share/freecad/Mod']
import FreeCAD as App, Part
ROOT=Path(__file__).resolve().parents[1]
def sha(p):return hashlib.sha256(Path(p).read_bytes()).hexdigest()
def bbox(s):
 b=s.optimalBoundingBox(False);return [b.XMin,b.YMin,b.ZMin,b.XMax,b.YMax,b.ZMax]
def signature(d):
 result={}
 for o in d.Objects:
  row={'type':o.TypeId,'expressions':sorted([list(p) for p in getattr(o,'ExpressionEngine',[])])}
  if o.TypeId=='App::Link':row['target']=o.LinkedObject.Name if o.LinkedObject else None
  if o.TypeId=='Spreadsheet::Sheet':row['cells']={c:o.getContents(c) for c in o.getNonEmptyCells()}
  result[o.Name]=row
 return result
def main(a):
 start=time.time();h0=sha(a.final);h1=sha(a.snapshot);d=App.openDocument(str(a.final));d.recompute();e=App.openDocument(str(a.snapshot));e.recompute()
 m=json.loads(a.manifest.read_text());checks=[]
 for r in m['parts']:
  x=d.getObject(r['object_name']).Shape;y=e.getObject(r['object_name']).Shape
  bd=max(abs(i-j) for i,j in zip(bbox(x),bbox(y)));vd=abs(x.Volume-y.Volume);ad=abs(x.Area-y.Area);sd=x.cut(y).Volume+y.cut(x).Volume
  checks.append({'id':r['id'],'bounds_delta_mm':bd,'volume_delta_mm3':vd,'area_delta_mm2':ad,'symmetric_difference_mm3':sd,'status':'PASS' if max(bd,vd,ad,sd)<1e-5 and x.isValid() and y.isValid() else 'FAIL'})
 s0=signature(d);s1=signature(e);differences=[k for k in sorted(set(s0)|set(s1)) if s0.get(k)!=s1.get(k)]
 errors={label:[{'name':o.Name,'state':list(o.State),'status':o.getStatusString()} for o in doc.Objects if 'Error' in o.State or 'Invalid' in o.State] for label,doc in [('final',d),('snapshot',e)]}
 App.closeDocument(d.Name);App.closeDocument(e.Name)
 result={'status':'PASS' if not differences and not any(errors.values()) and all(r['status']=='PASS' for r in checks) and sha(a.final)==h0 and sha(a.snapshot)==h1 else 'FAIL','method':'Actual final and previously tested saved native documents opened and recomputed independently. Exact final solid BRep symmetric difference plus placed bounds, volumes, areas and native type/expression/link/spreadsheet signatures. This is not a source-regeneration claim.','final_file':str(a.final),'final_sha256':h0,'tested_snapshot':str(a.snapshot),'tested_snapshot_sha256':h1,'parts':checks,'changed_native_signatures':differences,'native_errors':errors,'files_preserved':sha(a.final)==h0 and sha(a.snapshot)==h1,'verifier_sha256':sha(__file__),'runtime':App.Version(),'seconds':time.time()-start,'physical_acceptance':'NOT RUN'}
 a.report.parent.mkdir(parents=True,exist_ok=True);a.report.write_text(json.dumps(result,indent=2)+'\n');print('ADOPTION',result['status'],len(checks),result['seconds'],flush=True);return 0 if result['status']=='PASS' else 1
if __name__=='__main__':
 ap=argparse.ArgumentParser(description=__doc__);ap.add_argument('--final',type=Path,default=ROOT/'BR_Plasmor_OBA_R01.FCStd');ap.add_argument('--snapshot',type=Path,required=True);ap.add_argument('--manifest',type=Path,default=ROOT/'records/build_manifest.json');ap.add_argument('--report',type=Path,default=ROOT/'records/independent_snapshot_adoption.json');a=ap.parse_args()
 try:code=main(a)
 except Exception as exc:
  result={'status':'FAIL','error':repr(exc),'traceback':traceback.format_exc()};a.report.parent.mkdir(parents=True,exist_ok=True);a.report.write_text(json.dumps(result,indent=2)+'\n');print(json.dumps(result),flush=True);code=1
 sys.stdout.flush();sys.stderr.flush();os._exit(code)
