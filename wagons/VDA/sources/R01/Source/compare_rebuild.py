"""Compare a fresh source build with a delivered VDA native master.

The comparison reads native saved solids; it does not import any builder.
It checks every final component's validity, volume, bounds and face/edge count.
It is a reproducibility check of recorded geometry, not binary FCStd identity.
"""
import argparse
import hashlib
import json
import os
from pathlib import Path
import sys
sys.path.insert(0, '/usr/lib/freecad-python3/lib')
import FreeCAD as App


def shape_record(o):
    s=o.Shape;b=s.optimalBoundingBox(False, False)
    return {'valid':s.isValid(),'solids':len(s.Solids),'volume':s.Volume,
            'faces':len(s.Faces),'edges':len(s.Edges),
            'bounds':[b.XMin,b.YMin,b.ZMin,b.XMax,b.YMax,b.ZMax]}


def main():
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument('master',type=Path);ap.add_argument('rebuilt',type=Path)
    ap.add_argument('--report',type=Path,required=True)
    ap.add_argument('--source-hashes',type=Path)
    a=ap.parse_args();paths=[a.master.resolve(),a.rebuilt.resolve()]
    hashes=[hashlib.sha256(p.read_bytes()).hexdigest() for p in paths]
    docs=[App.openDocument(str(p)) for p in paths]
    groups=[{o.PartID:o for o in d.Objects if 'PartID' in o.PropertiesList} for d in docs]
    report={'schema':'VDA-source-reproduction-1','master':str(paths[0]),'rebuilt':str(paths[1]),
            'master_sha256':hashes[0],'rebuilt_sha256':hashes[1],
            'method':'Fresh complete native build from source; saved component solids compared without builder imports. Native display/material metadata is a separate pass.',
            'matching_part_ids':set(groups[0])==set(groups[1]),'components':[]}
    if a.source_hashes:
        expected=json.loads(a.source_hashes.read_text())
        folder=Path(__file__).resolve().parent
        actual={n:hashlib.sha256((folder/n).read_bytes()).hexdigest() for n in expected}
        report['source_hashes_at_build_start']=expected
        report['source_unchanged_during_build']=actual==expected
    for key in sorted(set(groups[0]) & set(groups[1])):
        x,y=[shape_record(g[key]) for g in groups]
        dv=abs(x['volume']-y['volume']);db=max(abs(p-q) for p,q in zip(x['bounds'],y['bounds']))
        passed=x['valid'] and y['valid'] and x['solids']==y['solids']==1 and dv<max(1e-5,x['volume']*1e-8) and db<1e-5 and x['faces']==y['faces'] and x['edges']==y['edges']
        report['components'].append({'id':key,'master':x,'rebuilt':y,'volume_delta_mm3':dv,'max_bound_delta_mm':db,'status':'PASS' if passed else 'FAIL'})
    report['files_unchanged']=all(hashlib.sha256(p.read_bytes()).hexdigest()==h for p,h in zip(paths,hashes))
    report['status']='PASS' if report['matching_part_ids'] and report['files_unchanged'] and report.get('source_unchanged_during_build',True) and all(r['status']=='PASS' for r in report['components']) else 'FAIL'
    a.report.parent.mkdir(parents=True,exist_ok=True);a.report.write_text(json.dumps(report,indent=2))
    print(report['status'],len(report['components']),'component definitions',flush=True)
    return 0 if report['status']=='PASS' else 1


if __name__=='__main__':
    rc=main();sys.stdout.flush();sys.stderr.flush();os._exit(rc)
