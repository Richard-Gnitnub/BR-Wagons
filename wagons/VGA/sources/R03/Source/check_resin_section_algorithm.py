#!/usr/bin/env python3
"""Analytical diagnostic checks; these do not calibrate or qualify a printer."""
import argparse
import hashlib
import json
from pathlib import Path
import numpy as np
import review_resin_geometry as diagnostic


def cube(low,high):
    vertices=np.asarray([[low,low,0],[high,low,0],[high,high,0],[low,high,0],
                         [low,low,1],[high,low,1],[high,high,1],[low,high,1]],float)
    quads=[[0,3,2,1],[4,5,6,7],[0,1,5,4],[1,2,6,5],[2,3,7,6],[3,0,4,7]]
    return np.asarray([vertices[ix] for a,b,c,d in quads for ix in [[a,b,c],[a,c,d]]])


def main():
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument('--root',type=Path,default=Path(__file__).resolve().parents[1])
    root=ap.parse_args().root.resolve(); checks=[]
    samples=[('unit_box',cube(0,1),1.),
             ('square_ring_section',np.concatenate([cube(0,2),cube(.5,1.5)[:,::-1]]),3.)]
    for title,triangles,area in samples:
        sectioner=diagnostic.Sectioner(triangles)
        for z in [.0250001,.5250001,.9750001]:
            segments,metrics=sectioner.section(z)
            unused_mask,unused_extent,odd=diagnostic.raster(segments,[-.1,2.1],[-.1,2.1],(0,0))
            checks.append({'case':title,'z_mm':z,'expected_area_mm2':area,
                'metrics':metrics,'odd_scanlines':odd,
                'pass':metrics['closed'] and abs(metrics['area_mm2']-area)<1e-10 and odd==0})
    script=root/'source/review_resin_geometry.py'
    report={'scope':'Analytical square and square-ring section checks; not printer calibration.',
        'algorithm_script':str(script.relative_to(root)),
        'algorithm_script_sha256':hashlib.sha256(script.read_bytes()).hexdigest(),
        'endpoint_comparison_decimal_places_mm':diagnostic.ENDPOINT_DECIMALS,
        'checks':checks,'pass':all(r['pass'] for r in checks)}
    (root/'validation/resin_geometry_algorithm_selfcheck.json').write_text(json.dumps(report,indent=2)+'\n')
    print(json.dumps({'pass':report['pass'],'cases':len(checks)},indent=2))
    if not report['pass']:raise RuntimeError('Section algorithm analytical check failed')


if __name__=='__main__':main()
