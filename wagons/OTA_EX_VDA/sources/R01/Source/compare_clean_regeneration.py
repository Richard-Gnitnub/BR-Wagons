#!/usr/bin/env python3
"""Compare a freshly regenerated native model with the delivered document.

Run after building a copied source tree in an empty directory:
  /usr/bin/python3 source/compare_clean_regeneration.py /path/to/clean/OTA_ExVDA_R01.FCStd
The comparator imports no builder and never saves either input document.
"""
import argparse, hashlib, json, os, sys, time
from pathlib import Path
os.environ.setdefault('UCX_VFS_ENABLE','n')
sys.path[:0]=['/usr/lib/freecad/lib','/usr/lib/freecad-python3/lib','/usr/share/freecad/Mod']
import FreeCAD as App, Part, Sketcher
ROOT=Path(__file__).resolve().parents[1]
def sha(p):return hashlib.sha256(Path(p).read_bytes()).hexdigest()
def bbox(s):
    b=s.optimalBoundingBox(False,False);return [b.XMin,b.YMin,b.ZMin,b.XMax,b.YMax,b.ZMax]
def shape(o):return o.Shape if hasattr(o,'Shape') else Part.getShape(o)
def main():
    ap=argparse.ArgumentParser();ap.add_argument('regenerated',type=Path);args=ap.parse_args()
    paths=[ROOT/'OTA_ExVDA_R01.FCStd',args.regenerated.resolve()];before=[sha(p) for p in paths]
    docs=[App.openDocument(str(p)) for p in paths]
    for d in docs:d.recompute()
    a,b=docs;mf=json.loads((ROOT/'verification/build_manifest.json').read_text());checks=[]
    for c in mf['parts']:
        sa,sb=(d.getObject(c['object_name']).Shape for d in docs)
        da=sa.cut(sb).Volume;db=sb.cut(sa).Volume
        err=max(abs(x-y) for x,y in zip(bbox(sa),bbox(sb)))
        checks.append({'id':c['id'],'valid':sa.isValid() and sb.isValid(),'solids':[len(sa.Solids),len(sb.Solids)],
            'master_minus_regenerated_mm3':da,'regenerated_minus_master_mm3':db,'bbox_max_error_mm':err,
            'status':'PASS' if sa.isValid() and sb.isValid() and len(sa.Solids)==len(sb.Solids)==1 and max(abs(da),abs(db))<1e-5 and err<1e-6 else 'FAIL'})
    refs=[]
    for o in a.Objects:
        if not o.Name.startswith(('BoughtAxle','BoughtWheel','BoughtFlange','TimberReference','Assembled_','Exploded_')):continue
        q=b.getObject(o.Name)
        sa,sb=shape(o),shape(q);err=max(abs(x-y) for x,y in zip(bbox(sa),bbox(sb)))
        refs.append({'object':o.Name,'volume_delta_mm3':sb.Volume-sa.Volume,'bbox_max_error_mm':err,
                     'status':'PASS' if abs(sb.Volume-sa.Volume)<1e-6 and err<1e-6 else 'FAIL'})
    errors=[{'document':d.Name,'object':o.Name,'state':list(o.State)} for d in docs for o in d.Objects if any(s in o.State for s in ['Error','Invalid'])]
    counts=[len(d.Objects) for d in docs]
    for d in docs:App.closeDocument(d.Name)
    after=[sha(p) for p in paths]
    result={'method':'Independent native shape comparison after clean source build; bidirectional solid subtraction for every manifest part. References and linked presentations compared by measured volumes and bounds.',
      'runtime':App.Version(),'occ':Part.OCC_VERSION,'master':str(paths[0]),'regenerated':str(paths[1]),'sha256_before':before,'sha256_after':after,
      'object_counts':counts,'component_checks':checks,'reference_and_link_checks':refs,'native_error_states':errors,
      'inputs_unchanged':before==after,'source_dependencies':'Copied source tree plus installed stock FreeCAD; no donor FCStd, images, external Python proxy or project helper outside source required.',
      'status':'PASS' if before==after and counts[0]==counts[1] and not errors and all(c['status']=='PASS' for c in checks+refs) else 'FAIL',
      'completed_utc':time.strftime('%Y-%m-%dT%H:%M:%SZ',time.gmtime())}
    (ROOT/'verification/clean_regeneration.json').write_text(json.dumps(result,indent=2))
    print(result['status'],len(checks),'parts',len(refs),'references/links',counts,flush=True)
    return 0 if result['status']=='PASS' else 1
if __name__=='__main__':
    rc=main();sys.stdout.flush();sys.stderr.flush();os._exit(rc)
