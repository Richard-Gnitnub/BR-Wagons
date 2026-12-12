#!/usr/bin/env python3
"""Rebuild BR_OBA_R01 from stock native FreeCAD features.

Tested invocation: QT_QPA_PLATFORM=offscreen /usr/bin/python3 source/build_oba.py
Use --output-dir /a/new/directory for a clean independent reconstruction.
Ordinary edits to the delivered FCStd do not need this script or Python proxies.
"""
import argparse,csv,hashlib,json,math,os,sys,time
from pathlib import Path
os.environ.setdefault('QT_QPA_PLATFORM','offscreen')
sys.path.insert(0,'/usr/lib/freecad-python3/lib')
import FreeCAD as App
import Part,Sketcher,FreeCADGui as Gui
from native import Builder,sheet,note,hide
import body
import details
import configurations
from organise_native import organise
ROOT=Path(__file__).resolve().parents[1]
CORE_ROWS=[
 ('Scale','76.2','USER','OO,1:76.2; all geometry in model millimetres. Scale is informational, converted dimensions drive geometry.'),
 ('FrameLength',10450/76.2,'BR OB001C','Published10450mm over outer headstock faces; nominal34ft3.75in is rounded.'),
 ('Wheelbase',6320/76.2,'BR OB001C','Published6320mm axle-centre spacing, not exact20ft9in.'),
 ('DeckHeight',1288/76.2,'BR OB001C','Published floor top1288mm above rail.'),
 ('DeckThickness',1.25,'MANUFACTURING','Resin floor web;0.40mm residual at0.85mm bolster recess before supported detailing.'),
 ('JointClearance',0.15,'MANUFACTURING','PER SIDE unless another parameter explicitly says radial,diametral or total.'),
 ('FrameTop','=DeckHeight-DeckThickness-JointClearance','DERIVED','Top of rigid FDM frame beneath detachable floor.'),
 ('FrameThickness',1.6,'MANUFACTURING','Main concealed FDM plate before underside stiffening ribs.'),
 ('HeadstockThickness',1.2,'MANUFACTURING','Resin beam web and mounting depth.'),
 ('WheelDiameter',12.0,'BOUGHT NOMINAL','AlanGibson4013 catalogue12mm. PrototypeBR952mm=12.4934mm; this is a deliberate hardware allowance, not measured sample.'),
 ('AxleHeight','=WheelDiameter/2','DERIVED','Model wheel axle height above rail. Body and buffer heights remain independently fixed.'),
 ('AxleDiameter',2.0,'BOUGHT NOMINAL','AlanGibson published2mm steel axle.'),
 ('AxleLength',26.0,'BOUGHT NOMINAL','26mm overall pinpoint axle; actual delivered points unmeasured.'),
 ('BufferHeight',1050/76.2,'BR OB001C','1050mm above rail independent of wheel diameter.'),
 ('BufferSpacing',1714/76.2,'BR OB001C','1714mm between centres.'),
 ('BufferProjection',520/76.2,'BR OB001C','520mm headstock face to buffer-front datum.'),
 ('BufferHeadDiameter',457/76.2,'BR OB001C','457mm self-contained buffer heads.'),
 ('WireDiameter',0.35,'MANUFACTURING','Brass lifting handles; wire holes have separately defined diametral relief.'),
]

def bbox(b):return [b.XMin,b.YMin,b.ZMin,b.XMax,b.YMax,b.ZMax]

def main(root,body_only=False):
    t=time.time();root=Path(root).resolve()
    for path in ('records','exports','views'): (root/path).mkdir(parents=True,exist_ok=True)
    name='BR_OBA_R01'
    if name in App.listDocuments():App.closeDocument(name)
    d=App.newDocument(name)
    rows=CORE_ROWS+body.parameter_rows()+details.parameter_rows()+configurations.parameter_rows()
    import runninggear
    existing={r[0] for r in rows}
    for row in runninggear.parameter_rows():
        if row[0] in existing:raise RuntimeError('Duplicate driving alias: '+row[0])
        rows.append(row);existing.add(row[0])
    p=sheet(d,'Parameters',rows,'OBA R01 | yellow values drive ordinary recompute')
    g=d.addObject('App::DocumentObjectGroup','Construction');g.Label='01 Native construction history'
    B=Builder(d,g,p)
    print('BUILD_BODY',flush=True);parts=body.build_body(B)
    parts+=configurations.build_options(B,parts)
    print('BUILD_COUPONS',flush=True);parts+=body.build_coupons(B)
    if not body_only:
        print('BUILD_RUNNING_GEAR',flush=True);parts+=runninggear.build_runninggear(B)
        print('BUILD_FINE_FITTINGS',flush=True);parts+=details.build_details(B)
        frame=next(c['object'] for c in parts if c['id']=='Primary_Chassis')
        section=B.box('ActualCarrierCouponSection',16,'$FrameWidth+2 mm',16,'-$Wheelbase/2-6 mm','-$FrameWidth/2-1 mm',0)
        coupon=B.common('ActualCarrierFrameCoupon',frame,section)
        parts.append(dict(id='Coupon_Actual_Carrier_Frame',object=coupon,process='fdm',description='Actual frame slice; use two delivered carriers, four bearing seats and the bought wheelset',explode=[0,0,0],color=[.32,.5,.6],coupon=True))
        coupling=next(c['object'] for c in parts if c['id']=='RG_NEM_A')
        q=B.link('ActualNEMCoupon',coupling)
        parts.append(dict(id='Coupon_Actual_NEM_Pocket',object=q,process='resin',description='Actual NEM cassette definition; insertion and pivot trial with selected head',explode=[0,0,0],color=[.32,.5,.6],coupon=True))
    print('RECOMPUTE',len(d.Objects),flush=True);d.recompute()
    defs=d.addObject('App::DocumentObjectGroup','ComponentDefinitions');defs.Label='02 Authoritative component definitions'
    asm=d.addObject('App::DocumentObjectGroup','Assembled');asm.Label='03 Empty wagon | assembled links'
    exp=d.addObject('App::DocumentObjectGroup','Exploded');exp.Label='04 Exploded | same component definitions'
    hardware=d.addObject('App::DocumentObjectGroup','BoughtHardware');hardware.Label='05 Bought metal and wire references | do not print'
    coupons=d.addObject('App::DocumentObjectGroup','Coupons');coupons.Label='06 Fit and fine-detail coupons | print first'
    options=d.addObject('App::DocumentObjectGroup','OptionalParts');options.Label='09 Optional component definitions | alternatives, not extra fitted parts'
    errors=[];seen=set();manifest=[]
    for c in parts:
        ident=c['id'];o=c['object'];s=o.Shape
        if ident in seen:raise RuntimeError('Duplicate part identity: '+ident)
        seen.add(ident)
        o.Label=ident.replace('_',' ')+' | '+c['description'];note(o,'PartID',ident);note(o,'Manufacture',c['process'])
        group=coupons if c.get('coupon') else options if c.get('optional') else hardware if c.get('reference') else defs
        group.addObject(o)
        if s.isNull() or not s.isValid() or len(s.Solids)!=1:
            errors.append(dict(part=ident,valid=not s.isNull() and s.isValid(),solids=len(s.Solids),volume=0 if s.isNull() else s.Volume))
        if not c.get('coupon') and not c.get('optional'):
            for target,prefix,offset in [(asm,'A_',(0,0,0)),(exp,'E_',c['explode'])]:
                q=d.addObject('App::Link',prefix+ident);q.setLink(o);q.LinkTransform=True;target.addObject(q)
                for axis,val in zip('xyz',offset):q.setExpression('LinkPlacement.Base.'+axis,str(val)+' mm * Parameters.Explode')
                note(q,'SourcePart',ident)
        item={k:v for k,v in c.items() if k!='object'}
        item.update(object_name=o.Name,bbox=bbox(s.optimalBoundingBox(False)),volume_mm3=s.Volume,solids=len(s.Solids),valid=s.isValid())
        manifest.append(item)
    organise(d,parts)
    config_records=configurations.make_presentations(d,parts)
    d.recompute()
    for o in d.Objects:
        if 'Error' in o.State or 'Invalid' in o.State:errors.append(dict(object=o.Name,state=list(o.State),status=o.getStatusString()))
    notes=d.addObject('App::DocumentObjectGroup','ReadFirst');notes.Label='00 Read first | evidence, editing and open trials'
    for key,value in {
       'Prototype':'OBA 110678, Shildon lot 3930, photographed at Taynuilt on 3 September 1988 by Gavin Judd (Martyn Read collection), in Railfreight red/grey. Two dated photographs show number, OBA, 31.0t and tare14850kg. Reverse-side lettering and hidden pipe routing remain unresolved.',
       'PrimaryDimensions':'OriginalBR OB001C issues1and2:10450mm headstocks,11490mm buffers,6320mm wheelbase,1288mm floor,2616mm total height,2674mm maximum width,2284mm between stanchions. Printed diagram aperture dimensions describe openings rather than equal panel widths.',
       'Datum':'Millimetres. Xlongitudinal,Ytransverse,Zabove rail. Origin vehicle centre at rail top. EndAnegativeX,EndBpositiveX;SideLnegativeY,SideRpositiveY. Reference photo assigned SideL; unobserved condition not mirrored as evidence.',
       'NativeEditing':'Edit yellow Parameters values then ordinary recompute. NativePart primitives, constrainedSketcher outlines,booleans and same-documentAppLinks. No customProxy or externalbuilder needed for ordinary edits. Fixed topology:four doors per side,sixposts,sixturnover timbers.',
       'EvidenceLimits':'Local door,end,suspension and brake sections are inferred from same-type photographs; worksGA not obtained. Prototype conformity is partial. Complete CAD does not establish exact historic replication of unseen faces.',
       'Wheels':'Gibson4013 catalogue12mm disc-braked wheels,26mm pinpoints,2mm axle. BR prototype952mm wouldscale12.493mm; retainedbodyheight and independentlypositioned carriers accommodate nominalhardwarechoice. Bearingconeandflangeenvelopes areprovisional.',
       'Manufacture':'Visibleparts resin FormlabsFormStudio1/AlphaModelResinV1 proposed50µm trial, optional30µm detail comparison. Concealedframe/carriersFDMX1C. Fitcouponsfirst. No unmeasuredglobalshrinkage correction.',
       'State':'Digital checks are recorded separately. Resin slicing/supports,printing,washing/curing,assemblyfit,detaildurability,transferapplication andrunning remainNOT RUN.',
       'Display':'View Deviation0.01percent,angular deflection5degrees;export0.01mm/5deg standardand0.005mm/2degselectivecurves,relativeoff. Displaysettings are notexporttoleranceorphysicalaccuracy.',
       'Donors':'Allsevennamedreleasepackagesinspectedandpreserved. BassR02containsOCA-derivedDC112006three-doorgeometry,notOBAfamilyauthority. OBAgeometrybuiltnew;nativeauthoring,carrier,clearanceandverificationmethodsadapted.'
    }.items():note(notes,key,value)
    # Hide construction and source definitions; display only assembled links.
    for o in d.Objects:
        vo=getattr(o,'ViewObject',None)
        if vo:
            vo.Visibility=False
            if hasattr(vo,'Deviation'):vo.Deviation=.01
            if hasattr(vo,'AngularDeflection'):vo.AngularDeflection=5.0
    for c in parts:
        o=c['object'];color=c.get('color',(.3,.3,.3))
        if o.ViewObject:
            o.ViewObject.ShapeColor=tuple(color);o.ViewObject.LineColor=(.10,.10,.10)
            if c.get('paint')=='top_two_planks_red':
                threshold=float(p.DeckHeight)+float(p.JointClearance)+float(p.DoorHeight)*.6
                o.ViewObject.DiffuseColor=[(.56,.08,.07) if f.CenterOfMass.z>threshold else tuple(color) for f in o.Shape.Faces]
        if not c.get('coupon') and not c.get('optional'):
            for prefix,vis in [('A_',True),('E_',False)]:
                vo=d.getObject(prefix+c['id']).ViewObject
                if vo:vo.Visibility=vis
    if asm.ViewObject:asm.ViewObject.Visibility=True
    for group in (g,defs,exp,hardware,coupons,options,d.getObject('RaisedStanchions'),d.getObject('StaticLoading')):
        if group.ViewObject:group.ViewObject.Visibility=False
    try:Gui.activeDocument().activeView().viewAxonometric()
    except Exception:pass
    d.recompute()
    path=root/('BR_OBA_R01_body_debug.FCStd' if errors or body_only else 'BR_OBA_R01.FCStd')
    d.saveAs(str(path))
    result=dict(project='BR_OBA_R01',native_file=path.name,units='mm',runtime=App.Version(),occ=Part.OCC_VERSION,
                source_dimensions='BR OB001C issues1/2',body_only=body_only,parts=manifest,parameters=rows,
                build_seconds=time.time()-t,errors=errors,configurations=config_records,sketches=[dict(name=o.Name,fully_constrained=o.FullyConstrained) for o in d.Objects if o.TypeId=='Sketcher::SketchObject'])
    (root/'records/build_manifest.json').write_text(json.dumps(result,indent=2)+'\n')
    with (root/'records/parameter_inventory.csv').open('w',newline='') as f:
        w=csv.writer(f);w.writerow(['Alias','Initial_value_or_expression','Evidence','Meaning']);w.writerows(rows)
    print('BUILD_RESULT',json.dumps(dict(file=str(path),parts=len(parts),objects=len(d.Objects),errors=errors,seconds=round(time.time()-t,2))),flush=True)
    return 0 if not errors else 2

if __name__=='__main__':
    ap=argparse.ArgumentParser(description=__doc__);ap.add_argument('--output-dir',type=Path,default=ROOT);ap.add_argument('--body-only',action='store_true');args=ap.parse_args()
    rc=main(args.output_dir,args.body_only);sys.stdout.flush();sys.stderr.flush();os._exit(rc)
