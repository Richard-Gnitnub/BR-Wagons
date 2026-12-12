"""Reproduce the VBB R02 native FreeCAD document and explicitly meshed exports.

Build-time only: FreeCAD with Part, Sketcher and MeshPart. Ordinary saved-document
edits require stock FreeCAD, not this script or any custom Python feature proxy.
Run: QT_QPA_PLATFORM=offscreen /usr/bin/python3 source/build_vbb.py
"""
import os,sys,math,json,time,hashlib
from pathlib import Path
sys.path.insert(0,'/usr/lib/freecad-python3/lib')
import FreeCAD as App
for p in ('Ext','Mod/Part','Mod/MeshPart'):
    sys.path.append(str(Path(App.getResourceDir())/p))
import Part,Mesh,MeshPart
import FreeCADGui as Gui
import native
from native import Builder,sheet,note,hide
import vbb_body
ROOT=Path(__file__).resolve().parents[1]
CORE_ROWS=[
    ('Scale','76.2','job','OO ratio, descriptive. Nominal source values already converted to model mm'),
    ('FrameLength',10211/76.2,'BR VB003K','Over headstocks; 133-135 mm useful test range'),
    ('Wheelbase',6325/76.2,'BR VB003K','Axle centres; 82-84 mm useful test range'),
    ('FloorHeight',1194/76.2,'BR VB003K','Top of floor above rail'),
    ('FloorThickness',1.5,'manufacturing','FDM floor 1.3-2.0 mm; controls underside only'),
    ('BufferHeight',1054/76.2,'BR VB003K','Above rail'),
    ('BufferSpacing',1714/76.2,'BR VB003K','Between centres'),
    ('BufferProjection',520/76.2,'BR VB003K','Headstock face to buffer face'),
    ('BufferHeadDia',457/76.2,'BR VB003K','Hydraulic buffer head diameter'),
    ('WheelDiameter',12.5,'nominal bought item','952/76.2=12.493 mm; chosen nominal 12.5 mm tread'),
    ('AxleLength',26,'retained interface assumption','Bought pinpoint axle; must measure before printing'),
    ('AxleDiameter',2,'retained interface assumption','Axle envelope only'),
    ('BearingDiameter',2.15,'retained trial allowance','Cup-bearing cylindrical pocket diameter'),
    ('BearingDepth',2.8,'retained trial allowance','Pocket depth; check actual bearing'),
    ('BearingFlangeDia',3.2,'retained trial allowance','Bought bearing flange recess diameter'),
    ('BearingFlangeDepth',0.4,'retained trial allowance','Bought bearing flange recess depth'),
    ('BearingMouthSpacing',22,'retained trial allowance','Derived original 26 mm axle / cup convention; verify bought items'),
    ('JointClearance',0.15,'manufacturing','PER SIDE allowance; no global resin shrinkage correction'),
    ('WireDiameter',0.35,'manufacturing','Fine formed metal handrail/pipe detail nominal'),
    ('BodyMountX',54,'manufacturing','Four removable floor fixings at +/-X and +/-Y'),
    ('BodyMountY',12.6,'manufacturing','Screw heads stay inboard of channel flanges'),
    ('BodyMountClearance',1.8,'trial hardware','M1.6 screw through hole; verify bought screws'),
    ('BodyMountHeadDiameter',3.4,'trial hardware','Floor underside screw-head counterbore'),
    ('BodyMountBossHeight',3.0,'manufacturing','Internal resin fixing feet above floor'),
    ('BodyMountNutAF',3.2,'trial hardware','M1.6 nut across flats plus twice JointClearance for pocket'),
    ('Explode','1','presentation','Dimensionless multiplier for the linked exploded arrangement'),
]

def main(body_only=False,native_only=False):
    t=time.time()
    Gui.showMainWindow();Gui.getMainWindow().hide()
    try:App.closeDocument('VBB_R02')
    except Exception:pass
    d=App.newDocument('VBB_R02')
    rows=list(CORE_ROWS)+vbb_body.parameter_rows()
    chassis=None
    if not body_only:
        import vbb_chassis as chassis
        for r in chassis.parameter_rows():
            if r[0] not in {x[0] for x in rows}:rows.append(r)
    params=sheet(d,'Parameters',rows,'VBB R02 | dimensions and manufacturing controls')
    construction=d.addObject('App::DocumentObjectGroup','Construction');construction.Label='01 Native feature history'
    B=Builder(d,construction,params)
    print('BEGIN_BODY',flush=True)
    components=vbb_body.build_body(B)
    print('BEGIN_CHASSIS',flush=True)
    if chassis:components+=chassis.build_chassis(B)
    print('BEGIN_COUPON',flush=True)
    components.append(vbb_body.build_resin_coupon(B))
    d.recompute()
    print('BUILT',len(d.Objects),'objects',time.time()-t,flush=True)
    definitions=d.addObject('App::DocumentObjectGroup','ComponentDefinitions');definitions.Label='02 Authoritative printable components'
    assembly=d.addObject('App::DocumentObjectGroup','Assembled');assembly.Label='03 Assembled | shared component links'
    explosion=d.addObject('App::DocumentObjectGroup','Exploded');explosion.Label='04 Exploded | shared component links'
    envelopes=d.addObject('App::DocumentObjectGroup','BoughtComponents');envelopes.Label='05 Bought-part envelopes | do not print'
    coupons=d.addObject('App::DocumentObjectGroup','TrialCoupons');coupons.Label='06 Separate trial coupons | hidden from assembly'
    envB=Builder(d,envelopes,params)
    env=[]
    for axle in (-1,1):
        x='(%d)*$Wheelbase/2'%axle
        env.append(envB.cyl('BoughtAxle'+str(axle),'$AxleDiameter/2','$AxleLength',x,'-$AxleLength/2','$WheelDiameter/2',(0,1,0)))
        for s in (-1,1):
            y=7.25 if s==1 else -9.75
            env.append(envB.cyl('BoughtWheel%d_%d'%(axle,s),'$WheelDiameter/2',2.5,x,y,'$WheelDiameter/2',(0,1,0)))
            fy=7.25 if s==1 else -7.85
            env.append(envB.cyl('BoughtFlange%d_%d'%(axle,s),'$WheelDiameter/2+0.5 mm',0.6,x,fy,'$WheelDiameter/2',(0,1,0)))
    for o in env:note(o,'Status','SCHEMATIC BOUGHT COMPONENT ENVELOPE; not a printable part; axle tips shown conservatively cylindrical.')
    for c in components:
        o=c['object'];(coupons if c.get('coupon') else definitions).addObject(o);o.Label=c['id']+' | '+c['description']
        note(o,'Manufacture',c['process']);note(o,'PartID',c['id'])
        if c.get('coupon'):continue
        for group,prefix,off in ((assembly,'Assembled_', [0,0,0]),(explosion,'Exploded_',c.get('explode',[0,0,0]))):
            link=d.addObject('App::Link',prefix+c['id']);link.setLink(o);link.LinkTransform=True;group.addObject(link)
            for ax,v in zip('xyz',off):link.setExpression('LinkPlacement.Base.'+ax,'%g mm * Parameters.Explode'%v)
            note(link,'SourcePart',c['id'])
    d.recompute()
    errors=[]
    for c in components:
        sh=c['object'].Shape
        if sh.isNull() or not sh.isValid() or len(sh.Solids)!=1:
            errors.append({'id':c['id'],'valid':False if sh.isNull() else sh.isValid(),'solids':len(sh.Solids),'volume':0 if sh.isNull() else sh.Volume})
    if errors:
        (ROOT/'evidence'/'build_errors.json').write_text(json.dumps(errors,indent=2))
        d.saveAs(str(ROOT/'VBB_R02_debug.FCStd'))
        print('INVALID_COMPONENTS',json.dumps(errors),flush=True)
        for o in d.Objects:
            if 'Invalid' in o.State or 'Error' in o.State:print('ERROR_OBJECT',o.Name,o.State,o.getStatusString(),flush=True)
        return 2
    # Persist precise provenance and controls without Python feature objects.
    meta=d.addObject('App::DocumentObjectGroup','ModelNotes');meta.Label='00 Read me | scope and source limits'
    note(meta,'Subject','Representative unnumbered production VBB, lot 3726, original through vacuum-pipe condition. Later VBA photos establish the body; exact original pipe routing inferred.')
    note(meta,'Source','BR VB003K issue 1, Book320part4Issue.pdf p39; early BR1/257 p220 for body detail only, not experimental disc brakes.')
    note(meta,'Standard','BR 3D Modelling Reference Pack R01, core and OO profile; current user resin/FDM requirement overrides FDM-only defaults.')
    note(meta,'Manufacture','Form Studio 1 / Alpha Model Resin V1 / 50 micrometres proposed; X1C 0.4 mm nozzle / 0.12 mm PLA starting trial for hidden functional parts. Actual resin, fit and running trials NOT RUN.')
    note(meta,'Coordinates','Millimetres. X longitudinal, Y transverse, Z up from rail; vehicle mid-length at X0. Individual print files translated to minimum Z=0; assembly exchange retains rail datum.')
    note(meta,'Editing','Yellow sheet values drive ordinary native recompute. Components share App::Links. Closed doors and detail layout are not a universal wagon generator; see tested edits and limited ranges in guide.')
    manifest={'name':'VBB_R02','runtime':App.Version(),'occ':Part.OCC_VERSION,'parts':[],'references':[], 'rows':rows,'meshing':{'linear_mm':0.005,'angular_degrees':2,'relative':False},'body_only':body_only,'build_seconds':time.time()-t}
    out=ROOT/'exports';out.mkdir(exist_ok=True)
    for c in components:
        o=c['object'];sh=o.Shape.copy();bb=sh.optimalBoundingBox()
        assembled_path=out/(c['id']+'_assembly.stl')
        if not native_only:
            tri=MeshPart.meshFromShape(Shape=sh,LinearDeflection=0.005,AngularDeflection=math.radians(2),Relative=False)
            tri.write(str(assembled_path))
        if c.get('reference'):
            manifest['references'].append({k:v for k,v in c.items() if k!='object'}|{'object_name':o.Name,'assembly_stl':str(assembled_path.relative_to(ROOT))})
            continue
        local=sh.copy();rotation=None
        if c['id'].startswith('Bearing_Block_'):
            rotation=[1,0,0,90 if c['id'].endswith('L') else -90]
        if c['id']=='Structural_Floor':rotation=[1,0,0,180]
        if rotation:local.rotate(App.Vector(),App.Vector(*rotation[:3]),rotation[3])
        pb=local.optimalBoundingBox();local.translate(App.Vector(-pb.Center.x,-pb.Center.y,-pb.ZMin))
        folder=out/c['process'];folder.mkdir(exist_ok=True)
        path=folder/(c['id']+'.stl');facets=0
        if not native_only:
            mesh=MeshPart.meshFromShape(Shape=local,LinearDeflection=0.005,AngularDeflection=math.radians(2),Relative=False)
            mesh.write(str(path));facets=mesh.CountFacets
        manifest['parts'].append({k:v for k,v in c.items() if k!='object'}|{'object_name':o.Name,'volume_mm3':sh.Volume,'solids':len(sh.Solids),'valid':sh.isValid(),'bbox':[bb.XMin,bb.YMin,bb.ZMin,bb.XMax,bb.YMax,bb.ZMax],'triangles':facets,'print_rotation_axis_angle':rotation,'print_translation':[-pb.Center.x,-pb.Center.y,-pb.ZMin],'stl':str(path.relative_to(ROOT)),'assembly_stl':str(assembled_path.relative_to(ROOT))})
    if not native_only:
        for i,o in enumerate(env):
            mesh=MeshPart.meshFromShape(Shape=o.Shape,LinearDeflection=0.01,AngularDeflection=math.radians(5),Relative=False)
            mesh.write(str(out/('bought_envelope_%02d.stl'%i)))
        Part.export([c['object'] for c in components if not c.get('coupon') and not c.get('reference')],str(out/'VBB_R02_assembled.step'))
    manifest['exports_pending']=bool(native_only)
    # GUI metadata is saved offscreen. This is not a claim of OpenGL inspection.
    for o in d.Objects:
        if getattr(o,'ViewObject',None):
            o.ViewObject.Visibility=False
            if hasattr(o.ViewObject,'Deviation'):o.ViewObject.Deviation=0.01
            if hasattr(o.ViewObject,'AngularDeflection'):o.ViewObject.AngularDeflection=5.0
    for c in components:
        o=c['object'];colour=(0.60,0.47,0.36) if c['id'].startswith('01_') else ((0.61,0.63,0.63) if c['id'].startswith('02_') else (0.22,0.24,0.25))
        o.ViewObject.ShapeColor=colour;o.ViewObject.LineColor=(0.10,0.10,0.10)
        if c.get('coupon'):o.ViewObject.Visibility=False;continue
        for prefix in ('Assembled_','Exploded_'):
            q=d.getObject(prefix+c['id']);q.ViewObject.Visibility=prefix=='Assembled_'
    for o in env:o.ViewObject.ShapeColor=(0.17,0.18,0.19);o.ViewObject.Visibility=True
    construction.ViewObject.Visibility=False;definitions.ViewObject.Visibility=False;explosion.ViewObject.Visibility=False;coupons.ViewObject.Visibility=False
    assembly.ViewObject.Visibility=True;envelopes.ViewObject.Visibility=True
    try:Gui.activeDocument().activeView().viewAxonometric();Gui.activeDocument().activeView().fitAll()
    except Exception:pass
    d.recompute();d.saveAs(str(ROOT/('VBB_R02_body_test.FCStd' if body_only else 'VBB_R02.FCStd')))
    (ROOT/'evidence'/'build_manifest.json').write_text(json.dumps(manifest,indent=2))
    print('DONE',len(components),'parts',time.time()-t,flush=True)
    return 0

if __name__=='__main__':
    sys.exit(main('--body-only' in sys.argv,'--native-only' in sys.argv))
