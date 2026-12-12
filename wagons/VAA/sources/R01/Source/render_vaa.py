"""Render the actual delivered VAA meshes with a CPU z-buffer.
No generated detail or smoothing. Paint and provisional lettering are flat
visualisation only, distinct from printable geometry and preparation.
"""
from pathlib import Path
import json,hashlib,argparse
import numpy as np
import mesh_renderer as R
ROOT=Path(__file__).resolve().parents[1]

def load():
    m=json.loads((ROOT/'records/build_manifest.json').read_text())
    if m.get('exports_pending'):raise RuntimeError('Export actual files first')
    p={r[0]:r[1] for r in m['rows'] if isinstance(r[1],(int,float))}
    params=[p['FrameLength'],p['BodyWidth'],p['RailfreightBandBottom'],p['FloorHeight'],p['DoorSpan'],p['FloorHeight']+p['DoorHeight'],0.,p['Wheelbase'],p['WheelDiameter']/2,
      p['BearingMouthSpacing']/2+p['BearingDepth']+p['BearingBackWall']+p['SuspensionClearance']+1.78,p['AxleboxDomeRise']]
    items=[];coupons=[]
    for row in m['parts']+m.get('references',[]):
        name=row['id'];material=0
        if name.startswith('01_'):col=R.GREY;material=1
        elif name.startswith('02_'):col=(.62,.63,.62)
        elif name.startswith('03_'):col=R.RED
        elif name.startswith('Handbrake_'):col=(.22,.24,.23);material=2
        elif name.startswith('Suspension_'):col=(.23,.25,.25);material=3
        elif 'buffer' in name.lower():col=(.29,.31,.30)
        elif row.get('coupon'):col=(.30,.49,.61)
        elif row.get('process','').lower()=='fdm':col=(.26,.29,.30)
        else:col=(.23,.25,.25)
        path=ROOT/row['assembly_stl'];blob=path.read_bytes()
        entry=dict(id=name,v=R.stl(path,blob),sha256=hashlib.sha256(blob).hexdigest(),col=col,material=material,offset=np.array(row.get('explode',[0,0,0]),float),path=str(path.relative_to(ROOT)))
        (coupons if row.get('coupon') else items).append(entry)
    for path in sorted((ROOT/'exports').glob('bought_envelope_*.stl')):
        blob=path.read_bytes();items.append(dict(id=path.stem,v=R.stl(path,blob),sha256=hashlib.sha256(blob).hexdigest(),col=(.25,.27,.27),material=0,offset=np.zeros(3),path=str(path.relative_to(ROOT))))
    return m,items,coupons,params

def main():
    ap=argparse.ArgumentParser();ap.add_argument('--quick',action='store_true');args=ap.parse_args()
    m,items,coupons,params=load();out=ROOT/'views';out.mkdir(exist_ok=True)
    studies=[
      ('assembled',(-1.25,-3,1.4),None,False,'VAA 200116 | Tees Yard, 25 September 1988','Native model R01. Ventilator dimensions and small fittings remain provisional; paint positions follow the available thumbnail.'),
      ('exploded',(-1.25,-3,1.4),None,True,'VAA R01 | multipart construction','Shared component geometry: removable roof, body and floor; separate vents, running gear and serviceable bearing carriers.'),
      ('side_l',(0,-1,0),None,False,'Side L | selected-wagon coverage','Two full-length leaves, three recessed operating handles and seven horizontal ribs. Unreadable data panels omitted.'),
      ('side_r',(0,1,0),None,False,'Side R | inferred counterpart','Door arrangement is a design inference. Reverse lettering and exact reverse-side fittings remain unverified.'),
      ('end_a',(-1,0,0),None,False,'End A | photographed-end convention','One high hopper hood. Its 13 x 5 mm envelope is a coarse estimate; projection and opening section are inferred.'),
      ('end_b',(1,0,0),None,False,'End B | independently editable inference','Same initial hood shape as End A; this end has no direct selected-wagon photographic coverage.'),
      ('roof',(0,0,1),None,False,'Roof | orthographic plan','35.328 mm overall width; circular section fitted to BR diagram. Exact seam construction remains open.'),
      ('underframe',(0,0,-1),None,False,'Underframe | underside plan','No through vacuum pipe. Nominal wheel and axle envelopes; stationary cosmetic discs are a manufacturing substitution.'),
      ('underside',(-1.1,-3,-1.9),None,False,'Underframe | service access','Removable floor and bearing carriers. Disc packs detach for wheelset service; detailed air routing remains incomplete.'),
      ('door_detail',(0,-1,.025),(-64,-18.5,15,-2,-16,43),False,'Door mechanisms | enlarged inspection','Three recessed wells, shafts and supported folded cranks. Fine fixing counts and exact runner sections remain open.'),
      ('ventilator_detail',(-1,-.20,-.10),(-70.5,-9.5,38,-65,9.5,49.5),False,'Ventilator | downward-open hood','Native sloping hood with open mouth, thickened cheeks, closed backing and two hidden locating pegs; physical trial required.'),
      ('end_detail',(-1,-.22,.15),(-70,-18,9,-62,18,49.8),False,'End, roof and headstock | enlarged inspection','Separate hopper and hydraulic buffers; roof locates on concealed ribs. Small lamp/stop shapes use qualified family methods.'),
      ('suspension_detail',(-.12,-1,.16),(26,-19,0,58,-9,17),False,'Running gear | double-link interpretation','Ten spring bands use a same-lot BR analogue. Link dimensions, axlebox form and cosmetic brake details are inferred.'),
    ]
    if args.quick:studies=studies[:1]
    sizes={'assembled':(2200,1100),'exploded':(2200,1200),'side_l':(2200,820),'side_r':(2200,820),'end_a':(1200,1100),'end_b':(1200,1100),'roof':(2200,760),'underframe':(2200,760),'underside':(2200,1050),'door_detail':(1800,1000),'ventilator_detail':(1600,1100),'end_detail':(1400,1100),'suspension_detail':(1700,1100)}
    for name,cam,crop,exp,title,caption in studies:
        im=R.render(items,cam,params,*sizes[name],crop,exp,inspection=name in ('underframe','underside','suspension_detail'))
        R.labelled(im,title,caption,out/(name+'.png'));print(name,flush=True)
    if not args.quick:
        for name,ids,cam,title,caption in [
            ('ventilator_component', ['03_Ventilator_A'], (-1,-.7,-1.0), 'Ventilator | isolated underside', 'Actual separate hood: downward mouth, closed rear backing and two locating pegs. Inspection shading; dimensions remain provisional.'),
            ('disc_brake_component', ['Disc_Brakes_A'], (-1,-2,1.3), 'Cosmetic disc pack | service slots', 'Stationary resin interpretation of wheel-mounted prototype discs; floor mounting pads require a removable fixing method.'),
            ('bearing_carrier_interface', ['Bearing_Block_AL','Bearing_Block_AR','93_CarrierFloor_Coupon'], (-1,-2,-1.6), 'Bearing carriers | trial interface', 'Actual carrier pair and axle-bay floor coupon in shared coordinates. Use the bought wheelset and measured cups for the physical trial.')]:
            selected=[i for i in items+coupons if i['id'] in ids]
            im=R.render(selected,cam,params,1600,1050,paint=False,inspection=True)
            R.labelled(im,title,caption,out/(name+'.png'))
        R.contact_sheet([out/(s+'.png') for s in ['side_l','side_r','end_a','end_b','roof','underframe']],out/'orthographic_views.png','VAA R01 | all-round inspection',2,(1100,650))
        R.contact_sheet([out/'assembled.png',out/'exploded.png'],out/'VAA_R01_Preview.png','VAA 200116 | finescale OO, 1:76.2',1,(2200,1220))
        ims=[]
        for entry in coupons:
            path=out/(entry['id']+'.png')
            im=R.render([entry],(-1,-2,1.8),params,1200,720,paint=False)
            R.labelled(im,entry['id'].replace('_',' '),'Actual exported coupon geometry. Print, wash/cure and measure before approving the interface.',path)
            ims.append(path)
        R.contact_sheet(ims,out/'trial_coupons.png','VAA R01 | fit and detail trials',2,(1000,670))
    record={'method':'CPU z-buffer of delivered STL vertices; no generated geometry, smoothing, physical print or GUI screenshot.', 'model':m['name'],'source_manifest':'records/build_manifest.json','renderer_sha256':hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),'kernel_sha256':hashlib.sha256((ROOT/'source/mesh_renderer.py').read_bytes()).hexdigest(),'geometry':[{'path':i['path'],'sha256':i['sha256']} for i in items+coupons],'livery':'Coarse selected150px photograph; observed side only. Nimbus Sans approximation; no exact BR paint colour/font claim. Unreadable lettering omitted.','views':[{'name':s[0],'camera':s[1],'crop':s[2],'exploded':s[3],'pixels':sizes[s[0]]} for s in studies]}
    if not args.quick:record['additional_isolated_views']=['ventilator_component','disc_brake_component','bearing_carrier_interface']
    (out/'render_provenance.json').write_text(json.dumps(record,indent=2))

if __name__=='__main__':main()
