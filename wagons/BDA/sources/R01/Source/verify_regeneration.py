"""Compare a freshly authored BDA master with the exact delivered file."""
import argparse
import json
from pathlib import Path

import FreeCAD as App
from verify_native import compare_shapes, sha


def reopen(path):
    doc=App.openDocument(str(path))
    doc.recompute()
    return doc


def verify(release, rebuilt):
    first=release/'native/BR_BDA_R01.FCStd'
    second=rebuilt/'native/BR_BDA_R01.FCStd'
    manifest='records/native-manifest.json'
    expected=json.loads((release/manifest).read_text())
    if expected!=json.loads((rebuilt/manifest).read_text()):
        raise ValueError('Regeneration changed the component/occurrence manifest')
    doc=reopen(first)
    independent=reopen(second)
    source_counts=0
    occurrence_counts=0
    for row in expected['components']:
        name=row['name']
        compare_shapes(doc.getObject(name).Shape,independent.getObject(name).Shape)
        source_counts+=1
    unique={r['name'] for group in expected['arrangements'].values() for r in group}
    for name in sorted(unique):
        compare_shapes(doc.getObject(name).Shape,independent.getObject(name).Shape)
        occurrence_counts+=1
    App.closeDocument(independent.Name)
    App.closeDocument(doc.Name)
    return dict(status='PASS',native_sha256=sha(first),regenerated_sha256=sha(second),
                freecad_version='.'.join(App.Version()[:3]),components=source_counts,
                linked_occurrences=occurrence_counts,
                scope='Compared count, volume, bounding datums and native manifest. Geometry tolerance 0.00001 mm or mm³.')


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('release',type=Path)
    parser.add_argument('rebuilt',type=Path)
    opts=parser.parse_args()
    result=verify(opts.release.resolve(),opts.rebuilt.resolve())
    (opts.release/'records/regeneration-verification.json').write_text(json.dumps(result,indent=2)+'\n')
