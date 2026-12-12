#!/usr/bin/env python3
"""Reproduce the packaged manual end-face homography without changing its points.

Run: python3 source/recompute_end_trace.py
Requires NumPy. Reads only research/end_trace.json and writes a separate numerical
reproduction report. PASS means that the published calculations reproduce from
the stated points; it does not establish camera calibration or historical truth.
"""
from pathlib import Path
import hashlib,json
import numpy as np
ROOT=Path(__file__).resolve().parents[1]
p=ROOT/'research/end_trace.json';raw=p.read_bytes();s=json.loads(raw)
a=[];b=[]
for (x,y),(u,v) in zip(s['source_corners_px'],s['target_corners_mm']):
 a.extend([[x,y,1,0,0,0,-u*x,-u*y],[0,0,0,x,y,1,-v*x,-v*y]])
 b.extend([u,v])
h=np.r_[np.linalg.solve(np.array(a,float),np.array(b,float)),1].reshape(3,3)
def project(pt):
 q=h@np.r_[np.array(pt,float),1.0];return q[:2]/q[2]
points={k:project(v).tolist() for k,v in s['points_px'].items()}
height=s['target_corners_mm'][0][1]
rise=float(np.mean([points['top_left'][1],points['top_right'][1]])-height)
width=points['top_right'][0]-points['top_left'][0]
checks={
 'homography_max_abs_difference':float(np.max(np.abs(h-np.array(s['homography'])))),
 'projected_points_max_abs_difference_mm':max(float(np.max(np.abs(np.array(v)-np.array(s['projected_points_mm'][k])))) for k,v in points.items()),
 'rise_abs_difference_mm':abs(rise-s['approx_extension_rise_mm']),
 'width_abs_difference_mm':abs(width-s['approx_extension_width_mm'])}
report={'status':'PASS' if max(checks.values())<=1e-9 else 'FAIL',
 'method':'Direct 8-unknown planar homography solve from four packaged source/target corners.',
 'source_file':'research/end_trace.json','source_sha256':hashlib.sha256(raw).hexdigest(),
 'script_sha256':hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
 'numerical_reproduction_threshold':1e-9,'checks':checks,'computed_homography':h.tolist(),
 'computed_projected_points_mm':points,'computed_extension_rise_mm':rise,'computed_extension_width_mm':width,
 'historical_acceptance':'NOT RUN by this numerical reproduction. Manual datums and photographic inference remain qualified.',
 'physical_acceptance':'NOT RUN','source_preserved':hashlib.sha256(p.read_bytes()).hexdigest()==hashlib.sha256(raw).hexdigest()}
out=ROOT/'reports/end_trace_reproduction.json';out.write_text(json.dumps(report,indent=2)+'\n')
print(json.dumps({k:report[k] for k in ['status','checks','source_preserved']}))
