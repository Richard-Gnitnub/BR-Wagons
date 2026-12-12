"""Reproduce VBA R01 in FreeCAD's Python environment.

Tested: QT_QPA_PLATFORM=offscreen /usr/bin/python3 source/build_vba.py
The resulting native document has no custom proxy or builder dependency.
"""
import os,sys,math,json,time,hashlib
from pathlib import Path
sys.path.insert(0,'/usr/lib/freecad-python3/lib')
import FreeCAD as App
for sub in ('Ext','Mod/Part','Mod/MeshPart'):
    sys.path.append(str(Path(App.getResourceDir())/sub))
import Part,Mesh,MeshPart,FreeCADGui as Gui
from native import Builder,sheet,note,hide
import vba_body
ROOT=Path(__file__).resolve().parents[1]
CORE_ROWS=[
    ('Scale','76.2','JOB','OO; model millimetres. Converted nominal values stored explicitly'),
    ('FrameLength',10211/76.2,'D - BR VB003F','Over headstocks; VBA sourced independently'),
    ('Wheelbase',6325/76.2,'D - BR VB003F','Between axle centres'),
    ('FloorHeight',1194/76.2,'D - BR VB003F','Top of floor above rail'),
    ('FloorThickness',1.5,'MANUFACTURING','Hidden removable FDM floor;1.3-1.8mm trialrange'),
    ('BufferHeight',1054/76.2,'D - BR VB003F','Above rail, independently fixed despite selected model wheels'),
    ('BufferSpacing',1714/76.2,'D - BR VB003F','Between buffer centres'),
    ('BufferProjection',520/76.2,'D - BR VB003F','Headstock face to front of convex buffer head'),
    ('BufferHeadDia',457/76.2,'D - BR VB003F','Hydraulic buffer head diameter'),
    ('WheelDiameter',12.5,'M - NOMINAL CANDIDATE','952/76.2=12.4934 mm; 12.5 mm nominal model envelope, not measured hardware'),
    ('AxleLength',26,'M - NOMINAL INTERFACE','Retained VBB26 mm candidate; wheelset supplier and actual points must be checked'),
    ('AxleDiameter',2.0,'BOUGHT CANDIDATE','Nominal shaft; actual point cone not measured'),
    ('BearingDiameter',2.15,'TRIAL','Retained bore method; actual Gibson4M63 dimensions not published'),
    ('BearingDepth',2.8,'TRIAL','Blind cup depth; coupon and actual bearing measurement required'),
    ('BearingFlangeDia',3.2,'TRIAL','Bought bearing flange recess'),
    ('BearingFlangeDepth',0.4,'TRIAL','Flange seat depth'),
    ('BearingMouthSpacing',22,'M - RETAINED TRIAL','VBB26mm axle / cup convention; actual seating and endplay UNPROVEN'),
    ('JointClearance',0.15,'MANUFACTURING','PER SIDE; not diametral; no global shrink scale applied'),
    ('WireDiameter',0.35,'MANUFACTURING','Nominal wire alternative forfine handles'),
    ('BodyMountX',54,'REUSED INTERFACE','Four M1.6 removable-floor fixings, X+/-54'),
    ('BodyMountY',12.6,'REUSED INTERFACE','Four M1.6 removable-floor fixings, Y+/-12.6'),
    ('BodyMountClearance',1.8,'REUSED TRIAL','Throughhole forM1.6; actualhardware fit not tested'),
    ('BodyMountHeadDiameter',3.4,'REUSED TRIAL','Underfloor counterbore; screwhead protrusion allowed'),
    ('BodyMountBossHeight',3.0,'REUSED METHOD','Internal resin nutfeet above floor'),
    ('BodyMountNutAF',3.2,'BOUGHT NOMINAL','M1.6DIN934 nutAF; plus2xJointClearance for pocket'),
    ('Explode','1','PRESENTATION','Dimensionless linked exploded view multiplier'),
]


def mesh_write(shape,path,linear,angle):
    m=MeshPart.meshFromShape(Shape=shape,LinearDeflection=linear,AngularDeflection=math.radians(angle),Relative=False)
    m.write(str(path))
    return m


def mesh_settings(part_id):
    """R01 standard mesh; finer option only on roof and convex buffer heads.

    Tiny supported fixing heads do not justify a whole-body two-degree mesh.
    Both settings preserve the analytic native geometry; this is export only.
    """
    fine=part_id.startswith(('02_','92_')) or 'buffer' in part_id.lower()
    return (.005,2) if fine else (.01,5)


def main(body_only=False,native_only=False):
    t=time.time();print('HEADLESS_NATIVE_BUILD',flush=True)
    for folder in ('records','exports/resin','exports/fdm','exports/3mf','views'):
        (ROOT/folder).mkdir(parents=True,exist_ok=True)
    name='VBA_R01_body_test' if body_only else 'VBA_R01'
    if name in App.listDocuments():App.closeDocument(name)
    d=App.newDocument(name)
    rows=list(CORE_ROWS)+vba_body.parameter_rows()
    if not body_only:
        import vba_chassis
        for row in vba_chassis.parameter_rows():
            if row[0] not in {r[0] for r in rows}:rows.append(row)
    # Body requires the headstock datum for one contact check even in isolation.
    if body_only:rows.append(('HeadstockBottom',10.6,'INFERRED','Headstock underside'))
    params=sheet(d,'Parameters',rows,'VBA R01 | source dimensions and manufacturing trials')
    construction=d.addObject('App::DocumentObjectGroup','Construction');construction.Label='01 Native feature history'
    B=Builder(d,construction,params)
    print('BEGIN_BODY',flush=True)
    components=vba_body.build_body(B)
    if not body_only:
        print('BEGIN_CHASSIS',flush=True);components+=vba_chassis.build_chassis(B)
    components.append(vba_body.build_resin_coupon(B))
    if not body_only:
        floor=next(c['object'] for c in components if c['id']=='Structural_Floor')
        section=B.box('CarrierCouponSection',16,'$BodyWidth+2 mm',8,
            '-$Wheelbase/2-8 mm','-$BodyWidth/2-1 mm','$FloorHeight-7 mm')
        fixture=B.common('CarrierFloorCoupon',floor,section)
        note(fixture,'Trial','Actual first-axle floor slice. Pair with actual Bearing_Block_AL/AR and bought wheelset; confirms mounting faces/screws/endplay only after measured physical trial.')
        components.append(dict(id='93_CarrierFloor_Coupon',object=fixture,process='fdm',
            description='Actual floor slice for carrier screw and wheelset trial',coupon=True,explode=[0,0,0]))

    print('RECOMPUTE',len(d.Objects),flush=True);d.recompute()
    definitions=d.addObject('App::DocumentObjectGroup','ComponentDefinitions');definitions.Label='02 Printable component definitions'
    assembly=d.addObject('App::DocumentObjectGroup','Assembled');assembly.Label='03 Assembled | linked definitions'
    exploded=d.addObject('App::DocumentObjectGroup','Exploded');exploded.Label='04 Exploded | linked definitions'
    hardware=d.addObject('App::DocumentObjectGroup','BoughtComponents');hardware.Label='05 Bought hardware references | do not print'
    coupons=d.addObject('App::DocumentObjectGroup','TrialCoupons');coupons.Label='06 Fit and detail trials | separate prints'
    envB=Builder(d,hardware,params);env=[]
    if not body_only:
        for a in (-1,1):
            x='(%d)*$Wheelbase/2'%a
            env.append(envB.cyl('BoughtAxle'+str(a),'$AxleDiameter/2','$AxleLength',x,'-$AxleLength/2','$WheelDiameter/2',(0,1,0)))
            for side in (-1,1):
                y=7.25 if side>0 else -9.75
                env.append(envB.cyl('BoughtWheel%d_%d'%(a,side),'$WheelDiameter/2',2.5,x,y,'$WheelDiameter/2',(0,1,0)))
                fy=7.25 if side>0 else -7.85
                env.append(envB.cyl('BoughtFlange%d_%d'%(a,side),'$WheelDiameter/2+0.6 mm',0.6,x,fy,'$WheelDiameter/2',(0,1,0)))
        for o in env:note(o,'Scope','Reference envelope, not exactcandidate wheelset flange/point geometry. No print/export as a working wheel.')
    for c in components:
        o=c['object'];(coupons if c.get('coupon') else hardware if c.get('reference') else definitions).addObject(o)
        o.Label=c['id']+' | '+c['description'];note(o,'PartID',c['id']);note(o,'Manufacture',c['process'])
        if c.get('coupon'):continue
        for group,prefix,off in ((assembly,'Assembled_', [0,0,0]),(exploded,'Exploded_',c.get('explode',[0,0,0]))):
            q=d.addObject('App::Link',prefix+c['id']);q.setLink(o);q.LinkTransform=True;group.addObject(q)
            for ax,v in zip('xyz',off):q.setExpression('LinkPlacement.Base.'+ax,'%g mm * Parameters.Explode'%v)
            note(q,'SourcePart',c['id'])
    return finalise(d,components,env,rows,name,t,body_only,native_only)


def finalise(d,components,env,rows,name,t,body_only=False,native_only=False):
    construction=d.Construction;definitions=d.ComponentDefinitions;assembly=d.Assembled
    exploded=d.Exploded;hardware=d.BoughtComponents;coupons=d.TrialCoupons
    d.recompute();errors=[]
    for c in components:
        s=c['object'].Shape
        if s.isNull() or not s.isValid() or len(s.Solids)!=1:
            errors.append({'id':c['id'],'valid':False if s.isNull() else s.isValid(),'solids':len(s.Solids),'volume':0 if s.isNull() else s.Volume})
    for ob in d.Objects:
        if 'Invalid' in ob.State or 'Error' in ob.State:errors.append({'object':ob.Name,'state':list(ob.State),'status':ob.getStatusString()})
    if errors:
        (ROOT/'records/build_errors.json').write_text(json.dumps(errors,indent=2));d.saveAs(str(ROOT/(name+'_debug.FCStd')))
        print('BUILD_ERRORS',json.dumps(errors),flush=True);return 2
    meta=d.getObject('ModelNotes') or d.addObject('App::DocumentObjectGroup','ModelNotes');meta.Label='00 Read first | subject, controls and limits'
    notes={
        'Subject':'British Rail VBA 200586, Lot 3840, original diagram 1/286, design VB003F. Tom Young photograph: Stewarts Lane, 10 April 1988 (newer LTSV record; original article says 12 April). Railfreight red and grey; no literal Speedlink lettering evidenced.',
        'Standard':'BR 3D Modelling Reference Pack R01, core and Fine-Detail Railway Models profile. Current resin/FDM brief overrides the older FDM-only defaults.',
        'Construction':'Native Part features, constrained sketches and expressions; no custom Python proxy. Two full-length closed leaves per side with seven horizontal ribs; three recessed operating wells on LH leaf and RH pull. Exact fastener counts and unseen-side condition remain unresolved.',
        'Reuse':'Inspected VBB R02 primary donor: body/roof construction and hidden mechanical interfaces. Long-link/disc architecture adapted from VCA, with VAA service-clearance improvements. All donor files preserved.',
        'Manufacture':'Form Studio 1 target, Alpha Model Resin V1 / 50 micrometres proposed trial; actual installed resin not confirmed. Bambu X1C unfilled PLA / 0.4 mm nozzle / 0.12 mm layers proposed for hidden functional parts. Actual bought hardware and cured fit need measurement.',
        'Coordinates':'Millimetres. X longitudinal, Y transverse, Z above rail. X0 at vehicle centre. Side L is Y negative; End A is X negative, End B is X positive. Observed photograph shows Side L and End B. STL minimum Z0; STEP retains rail datums.',
        'Editing':'Yellow Parameters values drive native recompute. Assembled and Exploded use links to one component definition; useful ranges and measured edit tests are in the guide. Fixed count of seven ribs and three operating wells.',
        'Display':'View Deviation 0.01 percent; Angular Deflection 5 degrees. Meshing 0.01 mm / 5 degrees, with roof and rounded buffers 0.005 mm / 2 degrees; relative disabled. Display metadata and visual checks recorded separately.',
        'OpenChecks':'Slicing/supports, printing, washing/curing, physical fit and running NOT RUN. Reverse condition, hidden pipework, exact fixing schedule and unreadable maintenance lettering remain open. Cosmetic stationary brake discs replace wheel-mounted working discs.'}
    for key,val in notes.items():note(meta,key,val)
    manifest={'name':name,'runtime':App.Version(),'occ':Part.OCC_VERSION,'parts':[],'references':[], 'rows':rows,'body_only':body_only,'exports_pending':native_only,'build_seconds':time.time()-t,'meshing':{'standard':{'linear_mm':.01,'angular_degrees':5,'relative':False},'selective_roof_buffers':{'linear_mm':.005,'angular_degrees':2,'relative':False}}}
    for c in components:
        ob=c['object'];sh=ob.Shape.copy();bb=sh.optimalBoundingBox()
        lin,ang=mesh_settings(c['id'])
        a_path=ROOT/'exports'/(c['id']+'_assembly.stl')
        if not native_only:mesh_write(sh,a_path,lin,ang)
        item={k:v for k,v in c.items() if k!='object'}|{'object_name':ob.Name,'volume_mm3':sh.Volume,'bbox':[bb.XMin,bb.YMin,bb.ZMin,bb.XMax,bb.YMax,bb.ZMax],'valid':sh.isValid(),'solids':len(sh.Solids),'assembly_stl':str(a_path.relative_to(ROOT))}
        if c.get('reference'):
            manifest['references'].append(item);continue
        local=sh.copy();rotation=None
        if c['id'].startswith('Bearing_Block_'):rotation=[1,0,0,90 if c['id'].endswith('L') else -90]
        if c['id']=='Structural_Floor':rotation=[1,0,0,180]
        if rotation:local.rotate(App.Vector(),App.Vector(*rotation[:3]),rotation[3])
        box=local.optimalBoundingBox();offset=[-box.Center.x,-box.Center.y,-box.ZMin];local.translate(App.Vector(*offset))
        folder=ROOT/'exports'/c['process'].lower();folder.mkdir(exist_ok=True)
        path=folder/(c['id']+'.stl');facets=0
        if not native_only:facets=mesh_write(local,path,lin,ang).CountFacets
        item|={'stl':str(path.relative_to(ROOT)),'triangles':facets,'meshing':{'linear_mm':lin,'angular_degrees':ang,'relative':False},'print_rotation_axis_angle':rotation,'print_translation':offset}
        manifest['parts'].append(item)
    if not native_only:
        for i,ob in enumerate(env):mesh_write(ob.Shape,ROOT/'exports'/('bought_envelope_%02d.stl'%i),.01,5)
        Part.export([c['object'] for c in components if not c.get('coupon') and not c.get('reference')],str(ROOT/'exports/VBA_R01_Assembly.step'))
    # Save explicit view metadata; headless mesh renderer verifies the geometry.
    for ob in d.Objects:
        vo=getattr(ob,'ViewObject',None)
        if vo:
            vo.Visibility=False
            if hasattr(vo,'Deviation'):vo.Deviation=.01
            if hasattr(vo,'AngularDeflection'):vo.AngularDeflection=5
    for c in components:
        ob=c['object'];colour=(.55,.57,.54) if c['id'].startswith('01_') else ((.34,.35,.34) if c['id'].startswith('02_') else (.16,.17,.17))
        if not ob.ViewObject:continue
        ob.ViewObject.ShapeColor=colour;ob.ViewObject.LineColor=(.08,.08,.08)
        if c.get('coupon'):continue
        for pre in ('Assembled_','Exploded_'):d.getObject(pre+c['id']).ViewObject.Visibility=pre=='Assembled_'
    for ob in env:
        if ob.ViewObject:ob.ViewObject.ShapeColor=(.19,.19,.18);ob.ViewObject.Visibility=True
    for grp in (construction,definitions,exploded,coupons):
        if grp.ViewObject:grp.ViewObject.Visibility=False
    for grp in (assembly,hardware):
        if grp.ViewObject:grp.ViewObject.Visibility=True
    try:Gui.activeDocument().activeView().viewAxonometric()
    except Exception:pass
    d.recompute();d.saveAs(str(ROOT/(name+'.FCStd')))
    (ROOT/'records'/('body_manifest.json' if body_only else 'build_manifest.json')).write_text(json.dumps(manifest,indent=2))
    print('DONE',len(components),'components',round(time.time()-t,2),'seconds',flush=True)
    return 0



if __name__=='__main__':
    import argparse
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output-dir',type=Path,help='Write a fresh build to this directory instead of the delivered pack')
    parser.add_argument('--body-only',action='store_true',help='Development build without the chassis')
    parser.add_argument('--native-only',action='store_true',help='Save native geometry and manifest without export tessellation')
    args=parser.parse_args()
    if args.output_dir:ROOT=args.output_dir.resolve()
    rc=main(args.body_only,args.native_only)
    sys.stdout.flush();sys.stderr.flush();os._exit(rc)
