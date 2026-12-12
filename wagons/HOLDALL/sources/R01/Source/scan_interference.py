"""Exact BRep overlap audit of current saved components, with bbox broad phase."""
import os,sys,json,time
from pathlib import Path
sys.path.insert(0,'/usr/lib/freecad-python3/lib')
import FreeCAD as App,Part
ROOT=Path(__file__).resolve().parents[1]

def scan(root=None):
    global ROOT
    if root:ROOT=Path(root).resolve()
    m=json.loads((ROOT/'records/build_manifest.json').read_text());d=App.openDocument(str(ROOT/m['native_file']));d.recompute()
    rows=[r for r in m['parts'] if not r.get('coupon')];sh={r['id']:Part.getShape(d.getObject(r['object_name'])) for r in rows}
    bb={k:s.optimalBoundingBox(False,False) for k,s in sh.items()};overlaps=[];t=time.time();tested=0
    for i,a in enumerate(rows):
        A=bb[a['id']]
        for b in rows[i+1:]:
            B=bb[b['id']]
            if A.XMax<B.XMin-1e-7 or A.XMin>B.XMax+1e-7 or A.YMax<B.YMin-1e-7 or A.YMin>B.YMax+1e-7 or A.ZMax<B.ZMin-1e-7 or A.ZMin>B.ZMax+1e-7:continue
            common=sh[a['id']].common(sh[b['id']]);tested+=1;vol=common.Volume
            if vol>1e-6:
                item={'a':a['id'],'b':b['id'],'volume_mm3':vol,'a_reference':bool(a.get('reference')),'b_reference':bool(b.get('reference'))}
                overlaps.append(item);print('OVERLAP',item,flush=True)
    r={'tested_bbox_candidate_pairs':tested,'components':len(rows),'overlaps':overlaps,'seconds':time.time()-t,'status':'PASS' if not overlaps else 'FAIL','scope':'Positive-volume intersections only; zero-volume touching is not proof of practical fit.'}
    (ROOT/'records/interference_scan.json').write_text(json.dumps(r,indent=2));App.closeDocument(d.Name);print('SCAN_DONE',len(overlaps),flush=True);return r

if __name__=='__main__':
    scan();sys.stdout.flush();sys.stderr.flush();os._exit(0)
