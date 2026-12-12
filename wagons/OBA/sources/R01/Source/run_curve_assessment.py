#!/usr/bin/env python3
"""Read the delivered native model and run a qualified planar curve assessment."""
import os,sys,json,hashlib
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
os.environ.setdefault('QT_QPA_PLATFORM','offscreen')
for p in ('/usr/lib/freecad-python3/lib','/usr/lib/freecad/lib'):
    if Path(p).exists():sys.path.insert(0,p)
import FreeCAD as App
from curve_geometry import assess

def main():
    path=ROOT/'BR_OBA_R01.FCStd';d=App.openDocument(str(path));d.recompute();p=d.getObject('Parameters')
    manifest=json.loads((ROOT/'records/build_manifest.json').read_text())
    rows=[r for r in manifest['parts'] if r['id'].startswith(('End_','Door_','Headstock_','Solebar_','Post_')) and not r.get('reference')]
    boxes=[d.getObject(r['object_name']).Shape.optimalBoundingBox(False) for r in rows]
    body_length=max(b.XMax for b in boxes)-min(b.XMin for b in boxes)
    vals=dict(wheelbase=float(p.Wheelbase),body_length=body_length,body_width=float(p.OverallWidth),
        buffer_length=float(p.FrameLength)+2*float(p.BufferProjection),buffer_centres=float(p.BufferSpacing),
        buffer_radius=float(p.BufferHeadDiameter)/2,coupling_pivot_x=float(p.FrameLength)/2-float(p.NEMPivotSetback),
        coupler_reach=float(p.NEMPivotSetback)-float(p.NEMPocketFrontSetback)+float(p.CouplerPullingFaceReach))
    data={'project':'BR OBA R01','input_file':'BR_OBA_R01.FCStd','native_sha256':hashlib.sha256(path.read_bytes()).hexdigest(),
        'input_status':'Actual native datums plus explicitly provisional bought-coupler reach and idealised planar motion.',
        'body_length_basis':'Actual fixed body/end/headstock extrema, including model end-panel thickness adjustment; separate from published headstock length.',
        'width_basis':'Conservative published maximum width,2674/76.2 mm. Does not constitute a surveyed real vehicle outline.',
        'inputs_mm':vals,'radii_mm':[505,600,900,1200],
        'equations':{'h':'sqrt(R^2-(WB/2)^2)','beta':'atan2(p,h)+asin(l/sqrt(h^2+p^2))',
            'inner_buffer_edge_gap':'2*((p-Lbuffer/2)*cos(beta)+l-(buffer_half_spacing+head_radius)*sin(beta))'},
        'results':[assess(r,**vals) for r in (505,600,900,1200)],
        'geometric_calculation':'PASS','physical_running':'NOT RUN','assumptions':['Two identical rigid wagons on constant-radius level track.',
            'Axle centres lie on the track centreline; no flange, rail or tyre contact model.',
            'Freely pivoting straight coupler envelopes meet at a common point; bought head shape, centring, spring and knuckle motion unverified.',
            'Buffer-edge clearance uses a conservative planar envelope; actual buffer compression and mixed stock excluded.',
            'Transitions, reverse curves, turnouts, cant, vertical curvature and track errors not assessed.']}
    out=ROOT/'records/curve_assessment.json';out.write_text(json.dumps(data,indent=2)+'\n')
    App.closeDocument(d.Name);print(out)
    for x in data['results']:print(x['radius_mm'],round(x['coupler_yaw_each_deg'],3),round(x['conservative_inner_buffer_edge_gap_mm'],3))

if __name__=='__main__':main()
