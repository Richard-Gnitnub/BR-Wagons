#!/usr/bin/env python3
"""Rebuild BR_Plasmor_OBA_R01 from stock native FreeCAD features.

Tested invocation: QT_QPA_PLATFORM=offscreen /usr/bin/python3 source/build_plasmor.py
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
import conversion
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
    name='BR_Plasmor_OBA_R01'
    if name in App.listDocuments():App.closeDocument(name)
    d=App.newDocument(name)
    rows=[r for r in CORE_ROWS+body.parameter_rows()+details.parameter_rows()+configurations.parameter_rows() if r[0] not in ('Scale','OverallWidth')]+conversion.parameter_rows()
    import runninggear
    existing={r[0] for r in rows}
    for row in runninggear.parameter_rows():
        if row[0] in existing:raise RuntimeError('Duplicate driving alias: '+row[0])
        rows.append(row);existing.add(row[0])
    p=sheet(d,'Parameters',rows,'Plasmor OBA R01 | driving and derived controls')
    metadata=sheet(d,'Metadata', [('Scale','76.2','USER','Informational; model dimensions in millimetres drive geometry.'),('Prototype','110535','PHOTO','Cricklewood,15 April1989, exhibition'),('OriginalDesign','OB001C','BATCH','Shildon lot3930'),('ConversionDesign','OB001E','PHOTO / BR SHEET','Photo metadataOBA-M; sheetOBA-N, suffix unresolved.'),('PublishedOverallWidth',2674/76.2,'BR OB001E','Includes fittings; not flat body-face width.'),('LoadBandHeight',0.70,'APPEARANCE','Pale load top treatment in render; not a native geometry control.')], 'Metadata | identity and non-driving reference values')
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
    print('BUILD_PLASMOR_CONVERSION',flush=True);parts=conversion.apply_conversion(B,parts)
    parts=conversion.build_loads(B,parts)
    parts+=conversion.build_new_coupons(B)
    parts+=conversion.build_display_support(B)
    print('RECOMPUTE',len(d.Objects),flush=True);d.recompute()
    defs=d.addObject('App::DocumentObjectGroup','ComponentDefinitions');defs.Label='02 Authoritative component definitions'
    asm=d.addObject('App::DocumentObjectGroup','Assembled');asm.Label='03 Empty wagon | assembled links'
    exp=d.addObject('App::DocumentObjectGroup','Exploded');exp.Label='04 Exploded | same component definitions'
    hardware=d.addObject('App::DocumentObjectGroup','BoughtHardware');hardware.Label='05 Bought metal and wire references | do not print'
    coupons=d.addObject('App::DocumentObjectGroup','Coupons');coupons.Label='06 Fit and fine-detail coupons | print first'
    options=d.addObject('App::DocumentObjectGroup','OptionalParts');options.Label='09 Optional component definitions | alternatives, not extra fitted parts'
    loads=d.addObject('App::DocumentObjectGroup','RemovableLoads');loads.Label='10 Removable block load definitions | provisional packing'
    errors=[];seen=set();manifest=[]
    for c in parts:
        ident=c['id'];o=c['object'];s=o.Shape
        if ident in seen:raise RuntimeError('Duplicate part identity: '+ident)
        seen.add(ident)
        o.Label=ident.replace('_',' ')+' | '+c['description'];note(o,'PartID',ident);note(o,'Manufacture',c['process'])
        group=coupons if c.get('coupon') else loads if c.get('load') else options if c.get('optional') or c.get('option') else hardware if c.get('reference') else defs
        group.addObject(o)
        if s.isNull() or not s.isValid() or len(s.Solids)!=1:
            errors.append(dict(part=ident,valid=not s.isNull() and s.isValid(),solids=len(s.Solids),volume=0 if s.isNull() else s.Volume))
        if not c.get('coupon') and not c.get('optional') and not c.get('option'):
            for target,prefix,offset in [(asm,'A_',(0,0,0)),(exp,'E_',c['explode'])]:
                q=d.addObject('App::Link',prefix+ident);q.setLink(o);q.LinkTransform=True;target.addObject(q)
                for axis,val in zip('xyz',offset):q.setExpression('LinkPlacement.Base.'+axis,str(val)+' mm * Parameters.Explode')
                note(q,'SourcePart',ident)
        item={k:v for k,v in c.items() if k!='object'}
        item.update(object_name=o.Name,bbox=bbox(s.optimalBoundingBox(False)),volume_mm3=s.Volume,solids=len(s.Solids),valid=s.isValid())
        manifest.append(item)
    organise(d,parts)
    config_records=configurations.make_presentations(d,parts)
    conversion.add_trestle_presentation(d,parts,config_records)
    config_records+=conversion.make_load_presentations(d,parts)
    d.recompute()
    for o in d.Objects:
        if 'Error' in o.State or 'Invalid' in o.State:errors.append(dict(object=o.Name,state=list(o.State),status=o.getStatusString()))
    notes=d.addObject('App::DocumentObjectGroup','ReadFirst');notes.Label='00 Read first | evidence, editing and open trials'
    for key,value in {
       'Prototype':'OBA110535, BR Shildon lot3930, originalOB001C; selected Tom Young photograph at Cricklewood Railfreight89 exhibition,15 April1989. Does not establish1988 or ordinary revenue-load state.',
       'Conversion':'OB001E in photograph metadata; metadata suffixOBA-M conflicts with sheetOBA-N. Use plain OBA. Original rounded ends retained under narrower flat-topped four-channel extensions.',
       'PrimaryDimensions':'Inspected BR OB001C and OB001E sheets:10450mm headstocks,11490mm buffers,6320mm wheelbase,1288mm floor,2616mm ORIGINAL top,2674mm max width,2284mm between stanchions. Extension height and width inferred from photo, not dimensioned by BR.',
       'Datum':'Millimetres. Xlongitudinal,Ytransverse,Zabove rail. Origin vehicle centre at rail top. EndAnegativeX,EndBpositiveX;SideLnegativeY assigned photographed side. Scale and identity metadata separate.',
       'NativeEditing':'Edit yellow Parameters values and ordinary recompute. Stock primitives, constrained sketch, booleans, same-document links. No customProxy or externalbuilder dependency. Fixed topology:four doors each side,six stowed bolsters,fourupperchannels each end.',
       'EvidenceLimits':'End trace about+/-1.5mm OO uncertainty. Inner faces, local steel sections, unobserved side, hidden brake routes and exact markings unresolved. Donor110678 door fitting offsets remain continuity inference. Actual Rolling Stock Recognition2 drawing and worksGA not inspected.',
       'Floor':'Empty interior is independent and removable. Six stowed donor turnover bolsters retained provisionally; retention not evidenced on110535. OB001E specifies Spanset floor securing loops, but8loop count/stations chosen provisionally. All independently replaceable.',
       'Loads':'ExhibitionLoad reproduces two raised groups visible in photograph; exact packs, orientations, supports and restraints provisional. RepresentativeLowLoad is not a dated consignment. Open-bottom resin shells carry their weight through deck feet, not doors.',
       'StaticStudy':'StaticLoading is a non-working lowered-door geometry study, not an observed110535 unloading scene. Separate trestle and soft packing required; do not run with this arrangement.',
       'Hardware':'Inherited catalogue12mm Gibson4013 wheels,26mm axles,2mm shaft; prototype952mm wouldscale12.493mm. Bought bearings, coupling and flange/point geometry remain unmeasured. Coupling height independent of wheel diameter.',
       'Manufacture':'Recorded intended FormlabsFormStudio1, AlphaModelResinV1,50micron trial and30micron coupon comparison. Resin200x125x235mm envelope. Hidden frame/carriersX1C. No global shrinkage correction. All fit allowances provisional; every clearance convention stated.',
       'State':'Historical conformity qualified. Digital results separately reported. PreForm supports/slicing,printing,wash/cure,fit,durability,painting,transfers andrunning NOT RUN.',
       'Donor':'BR OBA R01 native SHA256 d13443a8dd6d81a6fe823f239d66f4c17fd3a43451b8c7c8d2d24461322eef77. Preserved baseline/source included. Reuse classifications are measured independently; new conversion not accepted by donor checks.'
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
            if c.get('paint')=='plasmor_door_split':
                threshold=float(p.DeckHeight)+float(p.JointClearance)+float(p.DoorHeight)*.6
                o.ViewObject.DiffuseColor=[conversion.ORANGE if f.CenterOfMass.z>threshold else tuple(color) for f in o.Shape.Faces]
        if not c.get('coupon') and not c.get('optional') and not c.get('option'):
            for prefix,vis in [('A_',True),('E_',False)]:
                vo=d.getObject(prefix+c['id']).ViewObject
                if vo:vo.Visibility=vis
    if asm.ViewObject:asm.ViewObject.Visibility=True
    for group in (g,defs,exp,hardware,coupons,options,d.getObject('RaisedStanchions'),d.getObject('StaticLoading'),loads,d.getObject('ExhibitionLoad'),d.getObject('RepresentativeLowLoad')):
        if group.ViewObject:group.ViewObject.Visibility=False
    try:Gui.activeDocument().activeView().viewAxonometric()
    except Exception:pass
    d.recompute()
    path=root/('BR_Plasmor_OBA_R01_body_debug.FCStd' if errors or body_only else 'BR_Plasmor_OBA_R01.FCStd')
    d.saveAs(str(path))
    result=dict(project='BR_Plasmor_OBA_R01',native_file=path.name,units='mm',runtime=App.Version(),occ=Part.OCC_VERSION,
                source_dimensions='BR OB001C and OB001E; extension by photograph trace',body_only=body_only,parts=manifest,parameters=rows,
                build_seconds=time.time()-t,errors=errors,configurations=config_records,sketches=[dict(name=o.Name,fully_constrained=o.FullyConstrained) for o in d.Objects if o.TypeId=='Sketcher::SketchObject'])
    (root/'records/build_manifest.json').write_text(json.dumps(result,indent=2)+'\n')
    with (root/'records/parameter_inventory.csv').open('w',newline='') as f:
        w=csv.writer(f);w.writerow(['Alias','Initial_value_or_expression','Evidence','Meaning']);w.writerows(rows)
    print('BUILD_RESULT',json.dumps(dict(file=str(path),parts=len(parts),objects=len(d.Objects),errors=errors,seconds=round(time.time()-t,2))),flush=True)
    return 0 if not errors else 2

if __name__=='__main__':
    ap=argparse.ArgumentParser(description=__doc__);ap.add_argument('--output-dir',type=Path,default=ROOT);ap.add_argument('--body-only',action='store_true');args=ap.parse_args()
    rc=main(args.output_dir,args.body_only);sys.stdout.flush();sys.stderr.flush();os._exit(rc)
