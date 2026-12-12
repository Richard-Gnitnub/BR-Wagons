"""Measure all nominal fixed-part intersections in the exact saved BDA assembly."""
import argparse
from itertools import combinations
import json
from pathlib import Path

import FreeCAD as App
from verify_native import sha


KNOWN={
    frozenset(('brake_rods','handbrake_lever')):(
        .05,'Wire runs into the lever boss. Trim the physical wire end to its seat.'),
    frozenset(('brake_rods','handbrake_lever_opposite')):(
        .05,'Wire runs into the opposite lever boss. Trim the physical wire end to its seat.'),
    frozenset(('buffer','headstock')):(
        .013,'Small decorative headstock fastener and buffer foot share a local seating zone. Trial-fit and clear any high point.'),
}


def verify(root):
    path=root/'native/BR_BDA_R01.FCStd'
    manifest=json.loads((root/'records/native-manifest.json').read_text())
    doc=App.openDocument(str(path))
    doc.recompute()
    candidates=[(row,doc.getObject(row['name']).Shape)
                for row in manifest['arrangements']['assembled'] if row['group']=='fixed']
    solid_compares=0
    exceptions=[]
    violations=[]
    for (left,a),(right,b) in combinations(candidates,2):
        if not a.BoundBox.intersect(b.BoundBox):
            continue
        solid_compares+=1
        volume=a.common(b).Volume
        if volume<=1e-6:
            continue
        pair=frozenset((left['id'],right['id']))
        entry={'parts':[left['name'],right['name']],'volume_mm3':volume}
        allowed=KNOWN.get(pair)
        if allowed and volume<=allowed[0]:
            exceptions.append(entry | dict(limit_mm3=allowed[0],reason=allowed[1]))
        else:
            violations.append(entry)
    App.closeDocument(doc.Name)
    result=dict(status='FAIL' if violations else 'PASS',native_sha256=sha(path),
                fixed_instances=len(candidates),candidate_pairs=len(candidates)*(len(candidates)-1)//2,
                exact_solid_comparisons=solid_compares,small_local_connections=exceptions,
                unexpected_interference=violations,physical_fit='NOT RUN')
    (root/'records/fixed-fit-verification.json').write_text(json.dumps(result,indent=2)+'\n')
    print(json.dumps({k:v for k,v in result.items() if k!='small_local_connections'}),flush=True)
    return not violations


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('root',type=Path)
    opts=parser.parse_args()
    raise SystemExit(0 if verify(opts.root.resolve()) else 1)
