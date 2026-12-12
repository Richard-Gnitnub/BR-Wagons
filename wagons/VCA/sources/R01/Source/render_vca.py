"""Render actual exported component meshes for the VCA evidence pack.

Python3, NumPy, Pillow and a C++17 compiler. CPU z-buffer, no generated imagery
or invented geometry. Lettering is a flat paint study, not raised detail.
"""
from pathlib import Path
import json, argparse, hashlib
import numpy as np
import mesh_renderer as R
ROOT=Path(__file__).resolve().parents[1]


def load():
    m=json.loads((ROOT/'records/build_manifest.json').read_text())
    if m.get('exports_pending'):raise RuntimeError('Exports pending')
    p={r[0]:r[1] for r in m['rows'] if isinstance(r[1],(int,float))}
    span=p['CentralOpening']+2*p['DoorOverlap']
    params=[p['FrameLength'],p['BodyWidth'],p['RailfreightBandBottom'],p['FloorHeight'],span,p['FloorHeight']+p['DoorHeight'],0.,p['Wheelbase'],p['WheelDiameter']/2,
        p['BearingMouthSpacing']/2+p['BearingDepth']+p['BearingBackWall']+p['SuspensionClearance']+1.78,p['AxleboxDomeRise']]
    items=[]
    for part in m['parts']+m.get('references',[]):
        if part.get('coupon'):continue
        name=part['id'];material=0
        if name.startswith('01_'):col=R.GREY;material=1
        elif name.startswith('02_'):col=(.39,.41,.41)
        elif name.startswith('Handbrake_'):col=(.22,.24,.23);material=2
        elif name.startswith('Suspension_'):col=(.23,.25,.25);material=3
        elif name.startswith('Headstock_'):col=R.RED
        elif 'buffer' in name.lower():col=(.29,.31,.30)
        elif part.get('process','').lower()=='fdm':col=(.26,.29,.30)
        else:col=(.23,.25,.25)
        path=ROOT/part['assembly_stl'];blob=path.read_bytes()
        items.append(dict(id=name,v=R.stl(path,blob),sha256=hashlib.sha256(blob).hexdigest(),col=col,material=material,
            offset=np.array(part.get('explode',[0,0,0]),float),path=str(path.relative_to(ROOT))))
    for path in sorted((ROOT/'exports').glob('bought_envelope_*.stl')):
        blob=path.read_bytes()
        items.append(dict(id=path.stem,v=R.stl(path,blob),sha256=hashlib.sha256(blob).hexdigest(),col=(.25,.27,.27),material=0,offset=np.zeros(3),path=str(path.relative_to(ROOT))))
    return m,items,params


def main():
    ap=argparse.ArgumentParser();ap.add_argument('--quick',action='store_true');ap.add_argument('--mode');args=ap.parse_args()
    m,items,params=load();out=ROOT/'views';out.mkdir(exist_ok=True)
    studies=[
      ('assembled',(-1.25,-3,1.4),None,False,'VCA R01 | production-form reconstruction','Railfreight colour study from 200480. Earlier revenue lettering and literal Speedlink markings remain unresolved.'),
      ('exploded',(-1.25,-3,1.4),None,True,'VCA R01 | multipart assembly','Same component meshes and native explosion offsets. Wheels, couplings and wire are reference envelopes.'),
      ('side_l',(0,-1,0),None,False,'Side L | observed layout, qualified finish','Two central sliding leaves; fixed outer panels; four operating wells; eight horizontal stiffeners.'),
      ('side_r',(0,1,0),None,False,'Side R | inferred counterpart','Reverse-side fittings and marking positions require same-wagon photographs. Separate handbrake controls retained.'),
      ('end_a',(-1,0,0),None,False,'End A | plain VCA end','Plain sheet, corner straps, door stop, lamp iron and hydraulic buffers. Exact dated end condition is unresolved.'),
      ('end_b',(1,0,0),None,False,'End B | plain VCA end','Original diagram envelope with same-design photographic detail; no VDA external end-post frame.'),
      ('roof',(0,0,1),None,False,'Roof | orthographic plan','Analytic circular roof with traced VCA section. Crown/width are documented; seams are not invented.'),
      ('underframe',(0,0,-1),None,False,'Underframe | underside plan','Neutral inspection colours reveal removable floor, bearing carriers and VCA-specific disc brake equipment.'),
      ('underside',(-1.1,-3,-1.9),None,False,'Underframe | oblique inspection','Representative cylinder, reservoir and main pipe. Complete valves, distribution pipework and linkage routing remain unresolved.'),
      ('door_detail',(0,-1,.025),(-34.0,-18.2,15.4,34.0,-15.8,42.7),False,'Central doors | four operating recesses','Two leaves. Each well lies left of its operating shaft in the shown side; repeated fixings remain estimates.'),
      ('panel_detail',(0,-1,.025),(-66.5,-18.2,15.4,-31.5,-15.8,42.7),False,'Fixed side panel | ribs and fixing rows','Fixed panel is distinct from the central moving leaf. Exact head counts and rivet/bolt types remain unresolved.'),
      ('end_detail',(-1,-.18,.15),(-68,-18,9,-62,18,49.8),False,'End and roof | enlarged inspection','Removable roof with concealed location. High corner fitting is a door stop; low offset bracket is a lamp iron.'),
      ('suspension_detail',(-.12,-1,.16),(27,-19,0,59,-9,17.0),False,'Running gear | long links and disc brake detail','12.5 mm nominal model wheel envelope. Actual bearings, axle endplay and running trials remain untested.'),
    ]
    if args.quick:studies=studies[:1]
    if args.mode:studies=[s for s in studies if s[0]==args.mode]
    sizes={'assembled':(2200,1050),'exploded':(2200,1100),'side_l':(2200,820),'side_r':(2200,820),
      'end_a':(1200,1100),'end_b':(1200,1100),'roof':(2200,760),'underframe':(2200,760),'underside':(2200,1000),
      'door_detail':(2000,1000),'panel_detail':(1400,1100),'end_detail':(1400,1100),'suspension_detail':(1700,1100)}
    for name,cam,crop,exp,title,caption in studies:
        w,h=sizes[name]
        im=R.render(items,cam,params,w,h,crop,exp,inspection=name in ('underframe','underside'))
        R.labelled(im,title,caption,out/(name+'.png'));print(name,flush=True)
    if not(args.quick or args.mode):
        R.contact_sheet([out/(s+'.png') for s in ['side_l','side_r','end_a','end_b','roof','underframe']],out/'orthographic_views.png','VCA R01 | all-round geometry inspection',2,(1100,650))
        R.contact_sheet([out/'assembled.png',out/'exploded.png'],out/'VCA_R01_Preview.png','VCA R01 | finescale OO, 1:76.2',1,(2200,1220))
    provenance={'model':m['name'],'method':'CPU orthographic z-buffer of delivered STL vertices; no new geometric detail or surface smoothing.',
      'source_manifest':'records/build_manifest.json','renderer_sha256':hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
      'mesh_renderer_sha256':hashlib.sha256((ROOT/'source/mesh_renderer.py').read_bytes()).hexdigest(),
      'livery_record_sha256':hashlib.sha256((ROOT/'records/livery_record.json').read_bytes()).hexdigest(),
      'geometry':[{'path':i['path'],'sha256':i['sha256']} for i in items],
      'paint':'Flat colour/lettering interpretation. Railfreight observed; literal Speedlink and exact revenue data unresolved. No raised lettering in CAD.',
      'photograph':'Hugh Llewelyn, ADC200480, York, 15 September 2010; departmental/preserved observation, not a verified revenue-service date.',
      'font':'Nimbus Sans approximation; no Rail Alphabet equivalence claimed.',
      'gui_status':'These are mesh renders, not FreeCAD OpenGL screenshots.',
      'views':[{'name':s[0],'camera':s[1],'crop':s[2],'exploded':s[3],'pixels':sizes[s[0]]} for s in studies]}
    (out/'render_provenance.json').write_text(json.dumps(provenance,indent=2))


if __name__=='__main__':main()
