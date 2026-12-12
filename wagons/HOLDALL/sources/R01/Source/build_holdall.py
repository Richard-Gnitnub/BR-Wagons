"""Build Norsk Hydro Holdall R01 from native FreeCAD features.

Test invocation: QT_QPA_PLATFORM=offscreen /usr/bin/python3 source/build_holdall.py
Normal edits/recompute do NOT need this source or any custom Python proxy.
"""
import os,sys,json,math,time
from pathlib import Path
sys.path.insert(0,'/usr/lib/freecad-python3/lib')
import FreeCAD as App
for sub in ('Ext','Mod/Part','Mod/MeshPart'):
    sys.path.append(str(Path(App.getResourceDir())/sub))
import Part
from native import Builder,sheet,note,hide
import holdall_body
import holdall_details

ROOT=Path(__file__).resolve().parents[1]
CORE_ROWS=[
 ('LengthOverBuffers',20760/76.2,'PUBLISHED FAMILY','Touax Sfins 2 later operator sheet. Applicability to 012 in 1988 inferred, not ILE690 inspection.'),
 ('BufferProjection',620/76.2,'ENGINEERING INFERENCE','Headstock to buffer face. Manufacturing layout assumption; exact production drawing absent.'),
 ('FrameLength','=LengthOverBuffers-2*BufferProjection','DERIVED','Structural end/headstock reference length; changes with length over buffers and buffer projection.'),
 ('BodyWidth',2740/76.2,'PUBLISHED FAMILY','Maximum outer transverse envelope, including hood ribs.'),
 ('OverallHeight',3940/76.2,'PUBLISHED FAMILY','Maximum crown above railhead.'),
 ('FloorHeight',1330/76.2,'PUBLISHED FAMILY','Nominal top of floor above rail; printed wheels are reference envelopes only.'),
 ('FloorThickness',1.5,'MANUFACTURING','Hidden FDM deck; 1.4-1.9 mm useful trial range.'),
 ('FloorWidth','=BodyWidth-2*(RibRelief+HoodWall+JointClearance)','DERIVED','Inward hood wall and 0.15 mm clearance PER SIDE determine deck width.'),
 ('BufferHeight',1040/76.2,'INFERENCE','Centre above rail, provisional standard-height interpretation; not directly dimensioned E690.'),
 ('BufferSpacing',1750/76.2,'INFERENCE','Transverse centres; provisional interface, original E690 not inspected.'),
 ('BogieCentres',14820/76.2,'PHOTO INFERENCE','Comparative 010 lower-side stencil appears 14.82 m; reading uncertain. Operator sketch scaling gives about14.65 m and is not metrically consistent.'),
 ('BogieWheelbase',1800/76.2,'ENGINEERING INFERENCE','Inspected DB665 leaf-sprung family drawing gives1.8m; visible family arrangement resembles production photographs. Exact Holdall subtype unresolved. Inconsistent operator sketch scales about1.9m.'),
 ('WheelDiameter',12.0,'BOUGHT CANDIDATE','Alan Gibson4009 nominal12mm plain disc. Prototype920mm plausible family inference, not confirmed012 wheel size.'),
 ('AxleLength',26.0,'SUPPLIER NOMINAL','Alan Gibson4009 nominal26mm pinpoint axle; actual points and seating unmeasured.'),
 ('AxleDiameter',2.0,'SUPPLIER NOMINAL','Alan Gibson catalogue nominal axle shaft diameter.'),
 ('JointClearance',.15,'MANUFACTURING','Clearance PER SIDE unless an individual parameter explicitly states otherwise.'),
 ('PivotHeight',13.2,'MANUFACTURING','Body support contact datum above rail; chosen bogie/carrier architecture.'),
 ('PivotDia',3.0,'MANUFACTURING','Body shoulder outside diameter.'),
 ('PivotClearance',.20,'MANUFACTURING','DIAMETRAL clearance:3.0mm shoulder in3.2mm bogie bore.'),
 ('Explode','1','PRESENTATION','Dimensionless exploded-view offset multiplier; physical geometry unchanged.'),
]

def shape(o):
    return Part.getShape(o)

def main(root=None,body_only=False):
    global ROOT
    if root:ROOT=Path(root).resolve()
    for f in ['records','exports','views','artwork']:(ROOT/f).mkdir(parents=True,exist_ok=True)
    start=time.time()
    name='Norsk_Hydro_Holdall_R01'+('_Body_Test' if body_only else '')
    d=App.newDocument(name)
    rows=list(CORE_ROWS)+holdall_body.parameter_rows()+holdall_details.parameter_rows()
    modules=[]
    if not body_only:
        import holdall_bogies,holdall_chassis
        modules=[holdall_chassis,holdall_bogies]
        for m in modules:
            for row in m.parameter_rows():
                if row[0] not in {r[0] for r in rows}:rows.append(row)
    p=sheet(d,'Parameters',rows,'Driving dimensions and explicitly provisional fits')
    g=d.addObject('App::DocumentObjectGroup','Construction');g.Label='01 Native feature history'
    B=Builder(d,g,p)
    print('BUILD_BODY',flush=True);parts=holdall_body.build(B)
    for m in modules:
        print('BUILD_MODULE',m.__name__,flush=True);parts+=m.build(B)
    if not body_only:
        print('BUILD_DETAILS',flush=True);parts=holdall_details.build(B,parts)
    parts+=holdall_body.coupons(B,parts)
    print('RECOMPUTE',len(d.Objects),flush=True);d.recompute()
    defs=d.addObject('App::DocumentObjectGroup','ComponentDefinitions');defs.Label='02 Physical component definitions'
    ass=d.addObject('App::DocumentObjectGroup','Assembled');ass.Label='03 Assembled | linked definitions'
    exp=d.addObject('App::DocumentObjectGroup','Exploded');exp.Label='04 Exploded | linked definitions'
    hw=d.addObject('App::DocumentObjectGroup','HardwareReferences');hw.Label='05 Bought hardware | reference only'
    coupons=d.addObject('App::DocumentObjectGroup','Coupons');coupons.Label='06 Fit and process trials'
    metadata=d.addObject('App::DocumentObjectGroup','ModelNotes');metadata.Label='00 Read first | evidence and outstanding checks'
    notes={
     'IntendedSubject':'Norsk Hydro-Isis production Holdall. Preferred identity83 80 4741 012-4P, Tyne Yard12 April1988. Caption leads: Waggon Union1987, ILE690. Exact dated wagon fidelity remains incomplete.',
     'ResearchStatus':'CANDIDATE: original ILE690/manufacturer drawing not located; selected1988 photograph pixels inaccessible. Later family dimensions and comparative production photos used with explicit uncertainty. No claim of fully verified1988 classification, works number, tare, load grid or hidden equipment.',
     'Classification':'Holdall/E690 provisional family name. Neither IPA nor IWA is painted on this candidate. Exact Sfins suffix unresolved. Later IWA date1990 is not backdated to1988.',
     'Standard':'BR3D Modelling Reference PackR01 core + Fine-Detail Railway Models profile read. Explicit resin/FDM brief overrides old profile FDM defaults.',
     'UnitsAndDatums':'OO1:76.2; all model dimensions millimetres. X longitudinal; Y transverse; Z0 railhead; X0 vehicle midpoint. EndA negativeX; EndB positiveX. SideL negativeY.',
     'Construction':'Native Part/Sketcher/Spreadsheet/App::Link features; no Python proxy dependency. No donor vehicle geometry reused unchanged. Methods adapted from inspected VBBR02/VBAR01/VGAR03/FerryR01.',
     'HoodMechanism':'Closed running presentation. Two removable hood halves, native shared profiles and eight recessed side bays per half. Model centre joint is separate from prototype lifting/nesting mechanism; working miniature opening not provided.',
     'Manufacturing':'Formlabs Form Studio1 target200x125x235mm. Alpha Model ResinV1/50um is a proposed trial, not installed-resin confirmation. X1C PLA0.4mm nozzle/0.12mm layers proposed for hidden functional parts. No global shrink correction.',
     'Hardware':'Bought metal wheels and bearings represented by candidate envelopes. Verify actual wheelset points, cup dimensions, screws and couplers before manufacture. Printed resin wheels are not supplied as functional running wheels.',
     'PhysicalTests':'PreForm supports/layers, printing, washing, curing, fit, transfers and track running NOT RUN.',
     'DisplayAndMesh':'Final display target 0.01 percent / 5 degrees. Meshes 0.01 mm absolute / 5 degrees, buffers 0.005 mm / 5 degrees; Relative=False. The profile selective 2-degree starting point produced crossing facets on these clipped spherical buffers, so 5 degrees is the documented tested exception. Native surfaces, display metadata and actual exports are checked separately.',
     'Editing':'Yellow spreadsheet cells are driving controls unless marked DERIVED. Geometry responds to ordinary recompute. Fixed feature count; meaningful ranges verified separately. Explode affects linked presentation placements only.'}
    for k,v in notes.items():note(metadata,k,v)
    errors=[];manifest=[]
    for c in parts:
        o=c['object'];s=shape(o)
        if s.isNull() or not s.isValid() or len(s.Solids)!=1:
            errors.append({'id':c['id'],'null':s.isNull(),'valid':False if s.isNull() else s.isValid(),'solids':len(s.Solids),'volume':s.Volume})
        o.Label=c['id']+' | '+c.get('description','')
        for k,v in [('PartID',c['id']),('Manufacture',c['process']),('Provenance',c.get('provenance','new'))]:note(o,k,v)
        (coupons if c.get('coupon') else hw if c.get('reference') else defs).addObject(o)
        if not c.get('coupon'):
            for group,prefix,off in [(ass,'Assembled_', [0,0,0]),(exp,'Exploded_',c.get('explode',[0,0,0]))]:
                q=d.addObject('App::Link',prefix+c['id']);q.setLink(o);q.LinkTransform=True;group.addObject(q)
                for axis,v in zip('xyz',off):q.setExpression('LinkPlacement.Base.'+axis,f'{v} mm * Parameters.Explode')
                note(q,'SourcePart',c['id'])
        bb=s.BoundBox
        manifest.append({k:v for k,v in c.items() if k!='object'}|{'object_name':o.Name,'volume_mm3':s.Volume,'bbox':[bb.XMin,bb.YMin,bb.ZMin,bb.XMax,bb.YMax,bb.ZMax],'solids':len(s.Solids),'valid':not s.isNull() and s.isValid()})
    d.recompute()
    for o in d.Objects:
        if 'Invalid' in o.State or 'Error' in o.State:errors.append({'name':o.Name,'state':list(o.State),'status':o.getStatusString()})
    path=ROOT/(name+'.FCStd');d.saveAs(str(path))
    record={'project':'Norsk_Hydro_Holdall_R01','native_file':path.name,'parts':manifest,'parameter_rows':rows,'runtime':App.Version(),'occ':Part.OCC_VERSION,'body_only':body_only,'objects':len(d.Objects),'elapsed_seconds':time.time()-start,'build_errors':errors,'verification_scope':'Shape creation only. Verification and export readback recorded separately.'}
    (ROOT/'records'/('body_manifest.json' if body_only else 'build_manifest.json')).write_text(json.dumps(record,indent=2))
    print('SAVED',path,'PARTS',len(parts),'ERRORS',len(errors),'SECONDS',round(time.time()-start,2),flush=True)
    if errors:print(json.dumps(errors,indent=2),flush=True)
    App.closeDocument(d.Name)
    return bool(errors)

if __name__=='__main__':
    import argparse
    ap=argparse.ArgumentParser();ap.add_argument('--output-dir',type=Path);ap.add_argument('--body-only',action='store_true');args=ap.parse_args()
    rc=main(args.output_dir,args.body_only);sys.stdout.flush();sys.stderr.flush();os._exit(rc)
