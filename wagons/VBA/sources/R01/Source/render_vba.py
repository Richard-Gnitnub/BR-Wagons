"""Render the actual delivered VBA meshes with a CPU z-buffer.
No generated detail or smoothing. Paint and provisional lettering are flat
visualisation only, distinct from printable geometry and preparation.
"""
from pathlib import Path
import json,hashlib,argparse
import numpy as np
import mesh_renderer as R
ROOT=Path(__file__).resolve().parents[1]

def configure_roof_paint(manifest):
    """Add a flat eaves colour mask; exported vertices remain untouched.

    Photo 24 shows a narrow warm-coloured lip between the dark roof and
    upper runner. Body red and 0.9 +/- 0.4 mm visible depth are inferences.
    The native viewport keeps its schematic solid roof colour.
    """
    p={r[0]:r[1] for r in manifest['rows'] if isinstance(r[1],(int,float))}
    upper=p['RoofCrown']-p['RoofRise']
    depth=.9
    lower=upper-depth
    halfwidth=p['RoofWidth']/2
    mask=f'''   }} else if(material==4) {{
    // Flat paint on the existing vertical eaves hem, not new geometry.
    double Y=u*wa[1]+v*wb[1]+t*wc[1],Z=u*wa[2]+v*wb[2]+t*wc[2];
    if(std::abs(Y)>={halfwidth-.03:.10f} && Z>={lower:.10f} && Z<={upper+.0001:.10f}) {{
      const double red[3]={{.68,.29,.23}};
      for(int j=0;j<3;++j)col[j]=red[j]*shades[k];
    }}
'''
    R.KERNEL=R.KERNEL.replace('   } else if(material==2) {',mask+'   } else if(material==2) {')
    return {'feature':'Narrow warm-coloured eaves separation above dark runner',
            'paint':'Body-red inference; exact shade not calibrated',
            'depth_mm':depth,'estimated_uncertainty_mm':.4,
            'z_lower_ARL_mm':lower,'z_upper_ARL_mm':upper,
            'surface':'Outer vertical roof hem; broad curved roof and lower runner remain dark',
            'opposite_eaves':'Inferred continuation; not independently photographed',
            'native_viewport':'Schematic solid dark roof colour; this flat paint mask exists only in external renders',
            'source':'https://www.ltsv.com/rd/photo_view.php?id=24'}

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
        elif name.startswith('02_'):col=(.30,.32,.32);material=4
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
    m,items,coupons,params=load();roof_paint=configure_roof_paint(m);out=ROOT/'views';out.mkdir(exist_ok=True)
    studies=[
      ('assembled',(1.15,-3,1.35),None,False,'VBA 200586 | Stewarts Lane, April 1988','Native R01 geometry. Current photo catalogue: 10 April; original caption: 12 April. Print and fit tests NOT RUN.'),
      ('exploded',(1.15,-3,1.35),None,True,'VBA R01 | multipart construction','25 printable assembly parts: removable roof/body/floor, long-link running gear, buffers and serviceable bearing carriers.'),
      ('photo_matched',(1.0,-4.8,.42),None,False,'VBA 200586 | comparison view','Observed Side L and End B. Approximate photographic angle; no perspective calibration of the 3D camera is claimed.'),
      ('side_l',(0,-1,0),None,False,'Side L | photographed side','Seven horizontal ribs; three recessed operating handles and a narrow pull. Lettering size and positions are photo estimates.'),
      ('side_r',(0,1,0),None,False,'Side R | inferred counterpart','Native two-leaf body geometry follows the family arrangement. Reverse-side markings remain unverified and are omitted.'),
      ('end_a',(-1,0,0),None,False,'End A | inferred condition','Non-ventilated plain end, curved fascia and corner restraints. Hidden fittings and exact fastening schedule remain open.'),
      ('end_b',(1,0,0),None,False,'End B | partly photographed end','Plain red end and dark curved roof; lower right region is obscured in the selected photograph.'),
      ('roof',(0,0,1),None,False,'Roof | orthographic plan','Analytic circular roof and removable concealed ribs. Selected-wagon seam and fastening details remain unresolved.'),
      ('underframe',(0,0,-1),None,False,'Underframe | underside plan','Air-disc brake interpretation; no through vacuum pipe. Assumed bought wheelsets and metal fittings appear as references.'),
      ('underside',(1.1,-3,-1.9),None,False,'Underframe | service access','Removable floor and bearing carriers; slotted cosmetic disc packs detach before wheelset servicing.'),
      ('door_detail',(0,-1,.025),(-64,-18.5,19,-6,-16,42),False,'Recessed handles | detail inspection','Photo-traced well positions and 3.55 x 5.6 mm trial recesses. Cranks are supported resin relief; doors do not operate.'),
      ('end_detail',(1,-.22,.15),(62,-18,9,74,18,49.8),False,'End and headstock | detail inspection','Separate hydraulic buffers and roof with hidden locating ribs. Exact small end-fittings dimensions remain inferred.'),
      ('suspension_detail',(.12,-1,.16),(26,-19,0,58,-9,17),False,'Running gear | long-link suspension','BR VB003F specifies long links and air-disc brakes; spring-leaf count and concealed rigging remain inferred.'),
    ]
    if args.quick:studies=studies[:1]
    sizes={'assembled':(2200,1100),'exploded':(2200,1200),'photo_matched':(2200,900),'side_l':(2200,820),'side_r':(2200,820),'end_a':(1200,1100),'end_b':(1200,1100),'roof':(2200,760),'underframe':(2200,760),'underside':(2200,1050),'door_detail':(1800,1000),'end_detail':(1400,1100),'suspension_detail':(1700,1100)}
    for name,cam,crop,exp,title,caption in studies:
        im=R.render(items,cam,params,*sizes[name],crop,exp,inspection=name in ('underframe','underside','suspension_detail'))
        R.labelled(im,title,caption,out/(name+'.png'));print(name,flush=True)
    if not args.quick:
        for name,ids,cam,title,caption in [
            ('disc_brake_component', ['Disc_Brakes_A'], (-1,-2,1.3), 'Cosmetic disc pack | service slots', 'Stationary resin interpretation of wheel-mounted prototype discs; floor mounting pads require a removable fixing method.'),
            ('bearing_carrier_interface', ['Bearing_Block_AL','Bearing_Block_AR','93_CarrierFloor_Coupon'], (-1,-2,-1.6), 'Bearing carriers | trial interface', 'Actual carrier pair and axle-bay floor coupon in shared coordinates. Use the bought wheelset and measured cups for the physical trial.')]:
            selected=[i for i in items+coupons if i['id'] in ids]
            im=R.render(selected,cam,params,1600,1050,paint=False,inspection=True)
            R.labelled(im,title,caption,out/(name+'.png'))
        R.contact_sheet([out/(s+'.png') for s in ['side_l','side_r','end_a','end_b','roof','underframe']],out/'orthographic_views.png','VBA R01 | all-round inspection',2,(1100,650))
        R.contact_sheet([out/'assembled.png',out/'exploded.png'],out/'VBA_R01_Preview.png','VBA 200586 | finescale OO, 1:76.2',1,(2200,1220))
        ims=[]
        for entry in coupons:
            path=out/(entry['id']+'.png')
            im=R.render([entry],(-1,-2,1.8),params,1200,720,paint=False)
            R.labelled(im,entry['id'].replace('_',' '),'Actual exported coupon geometry. Print, wash/cure and measure before approving the interface.',path)
            ims.append(path)
        R.contact_sheet(ims,out/'trial_coupons.png','VBA R01 | fit and detail trials',2,(1000,670))
    record={'method':'CPU z-buffer of delivered STL vertices; no generated geometry, smoothing, physical print or GUI screenshot.', 'model':m['name'],'source_manifest':'records/build_manifest.json','renderer_sha256':hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),'kernel_sha256':hashlib.sha256((ROOT/'source/mesh_renderer.py').read_bytes()).hexdigest(),'geometry':[{'path':i['path'],'sha256':i['sha256']} for i in items+coupons],'livery':'Selected-wagon 900px photograph and newer 1200px copy; observed side only. Nimbus Sans approximation; no calibrated paint colour or exact font claim. Unreadable lettering omitted.','views':[{'name':s[0],'camera':s[1],'crop':s[2],'exploded':s[3],'pixels':sizes[s[0]]} for s in studies]}
    record['eaves_paint']=roof_paint
    record['active_raster_kernel_sha256']=hashlib.sha256(R.KERNEL.encode()).hexdigest()
    if not args.quick:record['additional_isolated_views']=['disc_brake_component','bearing_carrier_interface']
    (out/'render_provenance.json').write_text(json.dumps(record,indent=2))

if __name__=='__main__':main()
