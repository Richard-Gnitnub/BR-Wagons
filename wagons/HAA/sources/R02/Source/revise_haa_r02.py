"""HAA R02: apply photograph-led visible-detail corrections to the R01 master.

Ordinary editing uses only the saved FCStd. This script is provenance/rebuild
support. It preserves the accepted shell, chassis, locators and suspension.
No custom feature proxies or frozen manufacturing Part::Feature objects.
"""
from pathlib import Path
import sys,os,json,math
sys.path.extend(['/usr/lib/freecad-python3/lib',str(Path(__file__).resolve().parent)])
import FreeCAD as App,Part,Sketcher
from FreeCAD import Vector as V
print('Native runtime loaded',flush=True)

ROOT=Path(__file__).resolve().parent.parent
BASE=Path(os.environ.get('HAA_R01_BASE',str(ROOT/'output/HAA_Hopper_R01/HAA_Hopper_R01.FCStd')))
if not BASE.exists():BASE=ROOT/'baseline'/'HAA_Hopper_R01.FCStd'
OUT=Path(os.environ.get('HAA_OUTPUT_DIR',str(ROOT/'output/HAA_Hopper_R02')))
OUT.mkdir(parents=True,exist_ok=True)
doc=App.openDocument(str(BASE.resolve()));doc.Label='HAA Hopper R02 — photo detail revision'
print('R01 master opened',flush=True)
P=doc.Parameters
manifest_path=BASE.parent/'components.json'
manifest=json.loads(manifest_path.read_text())

def log(t):print(t,flush=True)
def val(e):
    if isinstance(e,(float,int)):return float(e)
    q=P.evalExpression(e);return float(q.Value if hasattr(q,'Value') else q)
def ex(o,k,e):
    if isinstance(e,(int,float)):setattr(o,k,e)
    else:o.setExpression(k,str(e))
def group(name):
    g=doc.addObject('App::DocumentObjectGroup',name);doc.Native_Construction.addObject(g);return g
G=group('R02_Photo_Detail_Features')
def add(typ,name):
    o=doc.addObject(typ,name);G.addObject(o);return o
def place(o,x=0,y=0,z=0):
    b=o.Placement.Base
    for a,e in zip('xyz',(x,y,z)):
        if isinstance(e,(int,float)):setattr(b,a,float(e))
    o.Placement=App.Placement(b,o.Placement.Rotation)
    for a,e in zip('xyz',(x,y,z)):
        if isinstance(e,str):o.setExpression('Placement.Base.'+a,e)
def box(n,L,W,H,x=0,y=0,z=0):
    o=add('Part::Box',n)
    for k,e in [('Length',L),('Width',W),('Height',H)]:ex(o,k,e)
    place(o,x,y,z);return o
def cyl(n,r,h,x,y,z,axis=(0,0,1)):
    o=add('Part::Cylinder',n);ex(o,'Radius',r);ex(o,'Height',h)
    o.Placement.Rotation=App.Rotation(V(0,0,1),V(*axis));place(o,x,y,z);return o
def fuse(n,parts):
    o=add('Part::MultiFuse',n);o.Shapes=parts;o.Refine=True;return o
def cut(n,a,b):
    o=add('Part::Cut',n);o.Base=a;o.Tool=b;o.Refine=True;return o
def poly(n,pts,z=0,plane='XY',offset=0):
    o=add('Sketcher::SketchObject',n)
    for i,p in enumerate(pts):
        q=pts[(i+1)%len(pts)];o.addGeometry(Part.LineSegment(V(val(p[0]),val(p[1]),0),V(val(q[0]),val(q[1]),0)),False)
    for i in range(len(pts)):
        o.addConstraint(Sketcher.Constraint('Coincident',i,2,(i+1)%len(pts),1))
        for j,(kind,axis) in enumerate([('DistanceX','U'),('DistanceY','V')]):
            e=pts[i][j];c=o.addConstraint(Sketcher.Constraint(kind,i,1,val(e)));o.renameConstraint(c,axis+str(i))
            if isinstance(e,str):o.setExpression('Constraints.'+axis+str(i),e)
    if plane=='XZ':o.Placement.Rotation=App.Rotation(V(1,0,0),90);place(o,0,offset,0)
    else:place(o,0,0,z)
    return o
def extrude(n,s,d):
    o=add('Part::Extrusion',n);o.Base=s;o.DirMode='Normal';o.Solid=True;ex(o,'LengthFwd',d);return o
def beam(n,pts,y,w):return extrude(n,poly(n+'_Profile',pts,plane='XZ',offset=y),w)
def loft(n,a,b):
    o=add('Part::Loft',n);o.Sections=[a,b];o.Solid=True;o.Ruled=True;o.Closed=False;return o
def rect(n,c,L,y,W,z):
    return poly(n,[(f'{c}-({L})/2',f'{y}-({W})/2'),(f'{c}+({L})/2',f'{y}-({W})/2'),(f'{c}+({L})/2',f'{y}+({W})/2'),(f'{c}-({L})/2',f'{y}+({W})/2')],z)
def round_profile(n,base,radius,lowest_only=False):
    doc.recompute();edges=[];zmin=base.Shape.optimalBoundingBox().ZMin
    for i,e in enumerate(base.Shape.Edges,1):
        vs=e.Vertexes
        if len(vs)!=2:continue
        a,b=(v.Point for v in vs)
        if abs(a.x-b.x)<1e-7 and abs(a.z-b.z)<1e-7 and abs(a.y-b.y)>0.1:
            if not lowest_only or abs(a.z-zmin)<1e-6:edges.append((i,radius,radius))
    o=add('Part::Fillet',n);o.Base=base;o.Edges=edges;return o
def remove_objects(objects,keep=()):
    for o in reversed(list(objects)):
        if o.Name not in keep and doc.getObject(o.Name):doc.removeObject(o.Name)

rows=[
 ('BrakePivotX','13.5 mm','Scaled three-photo estimate; working X uncertainty about +/-1.5 mm'),
 ('BrakePivotZ','6.0 mm','Offset V-hanger fulcrum; photo estimate +/-0.8 mm'),
 ('BrakeKneeX','21.5 mm','End of low dogleg, calibrated photograph estimate'),
 ('BrakeKneeZ','5.5 mm','Low bend; photograph estimate'),
 ('BrakeRiseX','47.8 mm','End of rising lever run at rack'),
 ('BrakeHandleX','51.5 mm','Handbrake handle tip; photograph estimate'),
 ('BrakeHandleZ','13.0 mm','Nearly horizontal handle; photograph estimate'),
 ('BrakeRackX','48.0 mm','Perforated guide location'),
 ('BrakeBladeWidth','1.0 mm','Visible lever width; photo-led, resin allowance'),
 ('BodyPanelPitch','=BodyLength*0.134','Four laps at +/-0.5 and1.5pitch from photographic rectification'),
 ('LowerRibX','23.0 mm','Three lower ribs at -23,0,+23; photo estimate +/-2 mm'),
 ('DetailRodDiameter','0.4 mm','Fine rod diameter; manufacturing allowance'),
 ('NearGuardX','11.5 mm','Original350380/1991 smaller shield pivot'),
 ('FarGuardX','39.2 mm','Original350380/1991 wider shield pivot'),
 ('GuardPivotZ','17.2 mm','Photo-inferred height; approximately +/-1 mm'),
]
r=2
while P.getContents('A'+str(r)):r+=1
for alias,value,note in rows:
    P.set('A'+str(r),alias);P.set('B'+str(r),value);P.setAlias('B'+str(r),alias);P.set('C'+str(r),note);r+=1
P.set(P.getCellFromAlias('BrakeLeverThickness'),'0.55 mm')
log('New parameter controls installed; recomputing baseline')
doc.recompute()

# Keep the geometric shell/cradle and replace only the photo-misread ribs.
log('R02 hopper detail revision')
primary=doc.Primary_Hopper_Fusion
old_ribs=[o for o in doc.Objects if o.Name.startswith(('Lower_Strapping_','Lower_Strap_'))]
primary_parts=[o for o in primary.Shapes if not o.Name.startswith('Lower_Strapping_')]
for sy in (-1,1):
    for i in (-1,0,1):
        cx=f'{i}*Parameters.LowerRibX'
        lo=f'{sy}*(Parameters.ChuteWidth/2+(Parameters.BodyWidth-Parameters.ChuteWidth)/2*(Parameters.FrameTop-Parameters.ChuteBottomZ)/(Parameters.BeltZ+0.05 mm-Parameters.ChuteBottomZ)+0.20 mm)'
        hi=f'{sy}*(Parameters.BodyWidth/2+0.20 mm)'
        a=rect(f'R02_Rib_{sy}_{i}_Low',cx,'1.0 mm',lo,'1.0 mm','Parameters.FrameTop')
        b=rect(f'R02_Rib_{sy}_{i}_High',cx,'1.0 mm',hi,'1.1 mm','Parameters.BeltZ')
        primary_parts.append(loft(f'R02_Lower_Rib_{sy}_{i}',a,b))
        # Short lower flanges follow each chute wall. Hidden penetration unites them.
        profiles=[]
        for k,dz in enumerate((0,.8)):
            z=f'Parameters.FrameTop+{dz} mm'
            q=f'(({z})-Parameters.ChuteBottomZ)/(Parameters.BeltZ+0.05 mm-Parameters.ChuteBottomZ)'
            c=f'{i}*(Parameters.BeltLength/3-4 mm)+{i}*4 mm*({q})'
            length=f'Parameters.ChuteLength+(Parameters.BeltLength/3+0.12 mm-Parameters.ChuteLength)*({q})'
            yy=f'{sy}*(Parameters.ChuteWidth/2+(Parameters.BodyWidth-Parameters.ChuteWidth)/2*({q})+0.20 mm)'
            profiles.append(rect(f'R02_Lower_Flange_{sy}_{i}_{k}',c,length,yy,'0.8 mm',z))
        primary_parts.append(loft(f'R02_Lower_Flange_{sy}_{i}',*profiles))
primary.Shapes=primary_parts
old_fine=[o for o in doc.Objects if o.Name.startswith(('Side_Rivet_','Sheet_Lap_'))]
fine=[o for o in doc.Hopper_and_Cradle.Shapes if o==primary or o.Name.startswith('Rim_Fixing_')]
for sy in (-1,1):
    for j,k in enumerate((-3,-1,1,3)):
        xx=f'{k}*Parameters.BodyPanelPitch/2'
        fine.append(box(f'R02_Sheet_Lap_{sy}_{j}','0.18 mm','0.13 mm','Parameters.TopZ-Parameters.BeltZ-0.8 mm',xx+'-0.09 mm',f'{sy}*Parameters.BodyWidth/2'+('-0.03 mm' if sy>0 else '-0.10 mm'),'Parameters.BeltZ+0.2 mm'))
        for q in range(12):
            zz=f'Parameters.BeltZ+0.2 mm+({q}+0.5)*(Parameters.TopZ-Parameters.BeltZ-1.2 mm)/12'
            fine.append(cyl(f'R02_Lap_Rivet_{sy}_{j}_{q}','Parameters.RivetDiameter/2','Parameters.RivetRelief+0.10 mm',xx,f'{sy}*(Parameters.BodyWidth/2-0.10 mm)',zz,(0,sy,0)))
    for q in range(47):
        xx=f'(-0.42+{q}*0.84/46)*Parameters.BodyLength'
        fine.append(cyl(f'R02_Upper_Row_Rivet_{sy}_{q}','Parameters.RivetDiameter/2','Parameters.RivetRelief+0.10 mm',xx,f'{sy}*(Parameters.BodyWidth/2-0.10 mm)','Parameters.TopZ-4.0 mm',(0,sy,0)))
    for q in range(33):
        xx=f'({q}-16)*(Parameters.BeltLength-2*Parameters.CornerFold)/32'
        fine.append(cyl(f'R02_Belt_Rivet_{sy}_{q}','Parameters.RivetDiameter/2','Parameters.RivetRelief+0.10 mm',xx,f'{sy}*(Parameters.BodyWidth/2-0.10 mm)','Parameters.BeltZ+0.60 mm',(0,sy,0)))
doc.Hopper_and_Cradle.Shapes=fine
remove_objects(old_fine);remove_objects(old_ribs)
doc.recompute()
log('Hopper: '+str(len(doc.Hopper_and_Cradle.Shape.Solids))+' solids')

# Preserve the structural chassis. The thin outer sheet and its tapered slots
# represent the photographed rod recesses without weakening the accepted web.
old_operating=list(doc.Door_Operating_Gear.Group)
operating_names=['Operating_Gear__1','Operating_Gear_1']
for sy in (-1,1):
    sx=-sy;parts=[]
    outer_y=f'{sy}*Parameters.FrameHalfWidth'+('+0.38 mm' if sy>0 else '')
    panel=box(f'R02_Solebar_Facing_{sy}','Parameters.HeadstockLength','0.38 mm','Parameters.FrameDepth','-Parameters.HeadstockLength/2','Parameters.FrameHalfWidth' if sy>0 else '-Parameters.FrameHalfWidth-0.38 mm','Parameters.FrameTop-Parameters.FrameDepth')
    slots=[]
    for side in (-1,1):
        pts=[(f'{side}*45.5 mm','Parameters.FrameTop-1.5 mm'),(f'{side}*44.5 mm','Parameters.FrameTop-0.85 mm'),(f'{side}*5 mm','Parameters.FrameTop-0.85 mm'),(f'{side}*3.5 mm','Parameters.FrameTop-1.5 mm'),(f'{side}*5 mm','Parameters.FrameTop-2.15 mm'),(f'{side}*44.5 mm','Parameters.FrameTop-2.15 mm')]
        slots.append(beam(f'R02_Rod_Recess_Tool_{sy}_{side}',pts,'Parameters.FrameHalfWidth+0.60 mm' if sy>0 else '-Parameters.FrameHalfWidth+0.20 mm','0.8 mm'))
    parts.append(cut(f'R02_Slotted_Solebar_Facing_{sy}',panel,fuse(f'R02_Slot_Tools_{sy}',slots)))
    yy=f'{sy}*(Parameters.FrameHalfWidth+0.60 mm)'
    parts.append(cyl(f'R02_Upper_Rod_{sy}','Parameters.DetailRodDiameter/2','Parameters.HeadstockLength-12 mm','-Parameters.HeadstockLength/2+6 mm',yy,'Parameters.FrameTop-0.5 mm',(1,0,0)))
    for side in (-1,1):
        parts.append(cyl(f'R02_Recess_Rod_{sy}_{side}','Parameters.DetailRodDiameter/2','38.5 mm','-44 mm' if side<0 else '5.5 mm',yy,'Parameters.FrameTop-1.8 mm',(1,0,0)))
        for xx in (-44,-5.5) if side<0 else (5.5,44):
            parts.append(box(f'R02_Rod_Join_{sy}_{side}_{xx}','0.50 mm','0.65 mm','1.50 mm',xx-.25,'Parameters.FrameHalfWidth+0.15 mm' if sy>0 else '-Parameters.FrameHalfWidth-0.80 mm','Parameters.FrameTop-1.95 mm'))
    for j,xx in enumerate((-43,-11,17,43)):
        parts.append(box(f'R02_Rod_Mount_{sy}_{j}','0.9 mm','0.75 mm','1.5 mm',xx-.45,'Parameters.FrameHalfWidth' if sy>0 else '-Parameters.FrameHalfWidth-0.75 mm','Parameters.FrameTop-1.7 mm'))
    # Two principal V-hangers, with a crossbrace and separate central strip.
    hanger_y='Parameters.FrameHalfWidth+0.65 mm' if sy>0 else '-Parameters.FrameHalfWidth-0.10 mm'
    for side in (-1,1):
        centre=f'{side}*Parameters.BrakePivotX'
        for arm in (-1,1):
            pts=[(centre+f'+{arm}*3.25 mm-0.38 mm','Parameters.FrameTop-2.65 mm'),(centre+f'+{arm}*3.25 mm+0.38 mm','Parameters.FrameTop-2.65 mm'),(centre+'+0.38 mm','Parameters.BrakePivotZ-0.35 mm'),(centre+'-0.38 mm','Parameters.BrakePivotZ-0.35 mm')]
            parts.append(beam(f'R02_VHanger_{sy}_{side}_{arm}',pts,hanger_y,'0.55 mm'))
        parts.append(box(f'R02_VHanger_Crossbrace_{sy}_{side}','4.0 mm','0.55 mm','0.55 mm',centre+'-2 mm','Parameters.FrameHalfWidth+0.10 mm' if sy>0 else '-Parameters.FrameHalfWidth-0.65 mm','Parameters.BrakePivotZ+3.5 mm'))
        parts.append(cyl(f'R02_VHanger_Pin_{sy}_{side}','0.55 mm','0.65 mm',centre,f'{sy}*(Parameters.FrameHalfWidth+0.60 mm)','Parameters.BrakePivotZ',(0,sy,0)))
    # This distinct visible member's exact mechanism/depth is not asserted.
    a=f'{sx}*(-Parameters.BrakePivotX+0.5 mm)';b=f'{sx}*(Parameters.BrakePivotX-2 mm)'
    strip=beam(f'R02_Central_Rigging_Strip_{sy}',[(a,'3.1 mm'),(b,'7.5 mm'),(b,'8.6 mm'),(a,'4.2 mm')],hanger_y,'0.55 mm')
    parts.append(strip)
    parts.append(box(f'R02_Central_Strip_Short_Link_{sy}','0.85 mm','0.55 mm','2.5 mm',a+'-0.425 mm','Parameters.FrameHalfWidth+0.10 mm' if sy>0 else '-Parameters.FrameHalfWidth-0.65 mm','3.5 mm'))
    # Asymmetric original350380 shield arrangement: inboard smaller, outer broad.
    for j,(alias,width,height,inboard) in enumerate([('NearGuardX',7.8,4.7,1.03),('FarGuardX',8.6,4.5,1.23)]):
        pivot=f'{sx}*Parameters.{alias}';cx=f'{pivot}-{sx*inboard} mm'
        gy='Parameters.FrameHalfWidth+1.50 mm' if sy>0 else '-Parameters.FrameHalfWidth-1.05 mm'
        if j==0:
            pts=[(cx+'-3.2 mm','Parameters.GuardPivotZ+2.3 mm'),(cx+'+3.2 mm','Parameters.GuardPivotZ+2.3 mm'),(cx+'+3.9 mm','Parameters.GuardPivotZ-0.3 mm'),(cx+'+1.7 mm','Parameters.GuardPivotZ-2.4 mm'),(cx+'-2.1 mm','Parameters.GuardPivotZ-2.4 mm'),(cx+'-3.9 mm','Parameters.GuardPivotZ-0.4 mm')]
            raw=beam(f'R02_Inner_Shield_Blank_{sy}',pts,gy,'0.45 mm');shield=round_profile(f'R02_Inner_Shield_{sy}',raw,.35)
        else:
            raw=box(f'R02_Outer_Shield_Blank_{sy}',width,'0.45 mm',height,cx+f'-{width/2} mm','Parameters.FrameHalfWidth+1.05 mm' if sy>0 else '-Parameters.FrameHalfWidth-1.50 mm','Parameters.GuardPivotZ-2.3 mm')
            shield=round_profile(f'R02_Outer_Shield_{sy}',raw,.80,True)
        parts.append(shield)
        parts.append(box(f'R02_Shield_Standoff_{sy}_{j}','1.3 mm','1.25 mm','2.25 mm',pivot+'-0.65 mm','Parameters.FrameHalfWidth+0.25 mm' if sy>0 else '-Parameters.FrameHalfWidth-1.50 mm','Parameters.FrameTop-0.7 mm'))
        parts.append(cyl(f'R02_Shield_Pivot_{sy}_{j}','0.34 mm','1.35 mm',pivot,f'{sy}*(Parameters.FrameHalfWidth+0.35 mm)','Parameters.GuardPivotZ',(0,sy,0)))
    # Plain number-plate blank; no invented vehicle identity or lettering.
    badge=beam(f'R02_Number_Plate_{sy}',[('-2.2 mm','Parameters.FrameTop-0.55 mm'),('2.2 mm','Parameters.FrameTop-0.55 mm'),('2.2 mm','Parameters.FrameTop-1.65 mm'),('1.3 mm','Parameters.FrameTop-2.6 mm'),('-1.3 mm','Parameters.FrameTop-2.6 mm'),('-2.2 mm','Parameters.FrameTop-1.65 mm')],'Parameters.FrameHalfWidth+0.60 mm' if sy>0 else '-Parameters.FrameHalfWidth-0.35 mm','0.25 mm')
    parts.append(badge)
    source=doc.getObject('Operating_Gear__1' if sy<0 else 'Operating_Gear_1');source.Shapes=parts;source.Label='Side rods, two V-hangers and original-pattern shields '+str(sy)
remove_objects(old_operating,operating_names)
doc.recompute();log('Side detail assemblies recomputed')

# Handbrakes: corrected offset pivot, low dogleg, rising run and short handle.
old_brakes=list(doc.Handbrake_Levers_and_Racks.Group)
brake_names=['Handbrake_Assembly__1','Handbrake_Assembly_1']
for sy in (-1,1):
    sx=-sy
    px=f'{sx}*Parameters.BrakePivotX';kx=f'{sx}*Parameters.BrakeKneeX';rx=f'{sx}*Parameters.BrakeRiseX';tx=f'{sx}*Parameters.BrakeHandleX'
    by='Parameters.FrameHalfWidth+1.80 mm+Parameters.BrakeLeverThickness' if sy>0 else '-Parameters.FrameHalfWidth-1.80 mm'
    half='Parameters.BrakeBladeWidth/2'
    pts=[(px,f'Parameters.BrakePivotZ-{half}'),(kx,f'Parameters.BrakeKneeZ-{half}'),(rx,f'Parameters.BrakeHandleZ-{half}'),(tx,'Parameters.BrakeHandleZ-0.34 mm'),(tx,'Parameters.BrakeHandleZ+0.34 mm'),(rx,f'Parameters.BrakeHandleZ+{half}'),(kx,f'Parameters.BrakeKneeZ+{half}'),(px,f'Parameters.BrakePivotZ+{half}')]
    blade=beam(f'R02_Handbrake_Blade_{sy}',pts,by,'Parameters.BrakeLeverThickness')
    # Fillet only the cross-section bend edges, never the thin thickness edges.
    blade=round_profile(f'R02_Handbrake_Blade_Rounded_{sy}',blade,.22)
    parts=[blade,cyl(f'R02_Handbrake_Pivot_{sy}','0.68 mm','0.55 mm+Parameters.BrakeLeverThickness',px,f'{sy}*(Parameters.FrameHalfWidth+1.25 mm)','Parameters.BrakePivotZ',(0,sy,0))]
    rackx=f'{sx}*Parameters.BrakeRackX'
    parts.append(box(f'R02_Handbrake_Rack_{sy}','0.85 mm','Parameters.BrakeLeverThickness','10.5 mm',rackx+'-0.425 mm','Parameters.FrameHalfWidth+1.80 mm' if sy>0 else '-Parameters.FrameHalfWidth-1.80 mm-Parameters.BrakeLeverThickness','4.0 mm'))
    parts.append(box(f'R02_Rack_Upper_Bend_{sy}','1.1 mm','Parameters.BrakeLeverThickness+1.42 mm','1.0 mm',rackx+'-0.55 mm','Parameters.FrameHalfWidth+0.38 mm' if sy>0 else '-Parameters.FrameHalfWidth-1.80 mm-Parameters.BrakeLeverThickness','Parameters.FrameTop-2.5 mm'))
    whole=fuse(f'R02_Handbrake_Whole_{sy}',parts);holes=[]
    for j in range(8):
        holes.append(cyl(f'R02_Rack_Hole_{sy}_{j}','0.16 mm','1.8 mm',rackx,'Parameters.FrameHalfWidth+1.4 mm' if sy>0 else '-Parameters.FrameHalfWidth-3.0 mm',f'{4.85+j*0.88} mm',(0,1,0)))
    source=doc.getObject('Handbrake_Assembly__1' if sy<0 else 'Handbrake_Assembly_1');source.Base=whole;source.Tool=fuse(f'R02_Rack_Holes_{sy}',holes);source.Label='Corrected dogleg handbrake '+str(sy)
remove_objects(old_brakes,brake_names)
doc.recompute();log('Corrected handbrakes recomputed')

# Source identities and existing App::Links are retained throughout.
for c in manifest['components']:
    o=doc.getObject(c['name']);c['label']=o.Label
    if o.Name=='Hopper_and_Cradle':c['color']=[.44,.47,.49]
    elif o.Name=='Chassis':c['color']=[.11,.13,.14]
    elif o.Name.startswith('Operating_Gear'):c['color']=[.25,.27,.28]
    elif o.Name.startswith('Handbrake'):c['color']=[.31,.33,.34]
    if 'Revision' not in o.PropertiesList:o.addProperty('App::PropertyString','Revision','HAA')
    o.Revision='R02; photo detail correction' if o.Name in ['Hopper_and_Cradle',*operating_names,*brake_names] else 'R01 geometry preserved in R02'
    for prefix in ('A_','E_'):doc.getObject(prefix+o.Name).Label=o.Label
    o.Visibility=False
for o in G.Group:o.Visibility=False
G.Visibility=False;doc.Native_Construction.Visibility=False;doc.Assembled_View.Visibility=True;doc.Exploded_View.Visibility=False
for c in manifest['components']:
    doc.getObject('A_'+c['name']).Visibility=True;doc.getObject('E_'+c['name']).Visibility=True
doc.recompute()
manifest['model']='HAA_Hopper_R02';manifest['baseline']='HAA_Hopper_R01';manifest['revision']='R02'
manifest['changed_sources']=['Hopper_and_Cradle',*operating_names,*brake_names]
(OUT/'components.json').write_text(json.dumps(manifest,indent=2)+'\n')
params=[]
for row in range(2,r):
    alias=P.getAlias('B'+str(row))
    if alias:params.append({'alias':alias,'value':str(getattr(P,alias)),'basis':P.getContents('C'+str(row)).removeprefix("'")})
(OUT/'parameter_inventory.json').write_text(json.dumps(params,indent=2)+'\n')
metrics={}
for item in manifest['components']:
    o=doc.getObject(item['name']);s=o.Shape
    metrics[o.Name]={'valid':not s.isNull() and s.isValid(),'solids':len(s.Solids),'volume_mm3':s.Volume if not s.isNull() else 0,'bbox_mm':[s.optimalBoundingBox().XLength,s.optimalBoundingBox().YLength,s.optimalBoundingBox().ZLength] if not s.isNull() else None}
(OUT/'build_geometry.json').write_text(json.dumps(metrics,indent=2)+'\n')
errors=[{'name':o.Name,'state':list(o.State),'status':o.getStatusString()} for o in doc.Objects if any(x in o.State for x in ('Invalid','Error'))]
(OUT/'build_errors.json').write_text(json.dumps(errors,indent=2)+'\n')
doc.saveAs(str(OUT/'HAA_Hopper_R02.FCStd'))
log(json.dumps({'components':metrics,'feature_errors':errors,'saved':str(OUT/'HAA_Hopper_R02.FCStd')}))
