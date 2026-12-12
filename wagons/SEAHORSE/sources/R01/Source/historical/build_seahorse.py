#!/usr/bin/env python3
"""Build the Seahorse conversion from the preserved native OCA T05 definitions.

Ordinary editing needs only the delivered FCStd and standard FreeCAD workbenches.
This builder needs source/OCA_T05_Retained_Native_Source.FCStd beside it.
Tested command: /usr/bin/python3 build_seahorse.py
"""
import os, sys, json, math, hashlib, csv
from pathlib import Path
ROOT = Path(__file__).resolve().parent
for p in ['/usr/lib/freecad/lib', '/usr/lib/freecad/Mod', '/usr/lib/freecad-python3/lib']:
    if os.path.isdir(p) and p not in sys.path: sys.path.append(p)
import FreeCAD as A
import Part, Sketcher, MeshPart
SOURCE = ROOT/'source/OCA_T05_Retained_Native_Source.FCStd'
NAME = 'Seahorse_DC112040_R01'
doc = A.openDocument(str(SOURCE))
doc.Label = 'ZCA Seahorse DC112040 | R01 | OO 1:76.2'
old = doc.getObject('Parameters')
old.Label = '01 OCA controls - accepted T05 running gear and high ends'
sheet = doc.addObject('Spreadsheet::Sheet','Seahorse')
sheet.Label = '02 Seahorse controls - photo geometry and resin allowances'
sheet.setColumnWidth('A',215); sheet.setColumnWidth('B',120); sheet.setColumnWidth('C',510)
for cell,value in [('A1','SEAHORSE DC112040 - MODEL mm'),('B1','VALUE'),('C1','EVIDENCE / EDITING RANGE')]: sheet.set(cell,value)
sheet.setStyle('A1:C1','bold','add'); sheet.setBackground('A1:C1',(0.12,0.22,0.26));sheet.setForeground('A1:C1',(1.,1.,1.))
rows={}
def param(alias,value,note):
    row=len(rows)+2;rows[alias]=row
    entered=str(value)
    # FreeCAD spreadsheets need an expression prefix for negative quantities.
    if entered.startswith('-'): entered='='+entered
    for c,v in [('A',alias),('B',entered),('C',note)]:sheet.set(c+str(row),v)
    sheet.setAlias('B'+str(row),alias)
    sheet.setBackground('B'+str(row),(0.83,0.93,0.87) if str(value).startswith('=') else (1.,0.94,0.72))

param('LowSideHeight','6.5 mm','Photo estimate above finished floor; uncertainty about +/-0.8 mm. Useful range 5.8-7.2.')
param('LowSideTop','=Parameters.FloorTop + LowSideHeight','Derived top of fixed side; original high ends retained.')
param('SideWall','0.5 mm','Resin manufacturing thickness; useful range 0.45-0.65. Thickens inward, outside fixed.')
param('SideOuterY','=Parameters.BodySkinOuterY','Preserve accepted external sheet plane; no inherited dimension change.')
param('SideInnerY','=SideOuterY - SideWall','Inward skin face; floor width follows it.')
param('SideEndGap','0.15 mm','Clearance at EACH end of each side, to retained end inside faces.')
param('SideLength','=Parameters.BodyInsideLength - 2 * SideEndGap','Fixed-side sheet length, excluding deliberate end joint gap.')
param('SideBottom','=Parameters.StructuralDeckTop','Side rests on retained structural deck support surface.')
param('TopRailHeight','0.55 mm','Photographic estimate, not surveyed section.')
param('BottomRailHeight','0.8 mm','Photographic estimate; outside lower edge of fixed sheet.')
param('RibFaceWidth','1.0 mm','Photo estimate about +/-25%; useful range 0.8-1.2.')
param('RibWebWidth','0.28 mm','Resin manufacturing web; channel/I-like photographed section.')
param('RibFaceThickness','0.22 mm','Short supported outer flange; confirm in resin coupon.')
param('RibDrop','2.1 mm','Photo estimate of tail below floor; outside inherited solebar flange.')
param('RibTailInnerY','16.65 mm','Clearance adaptation: 0.05 mm beyond inherited 16.60 mm solebar edge.')
stations=[-60.1,-47.4,-31.7,-17.0,-3.6,10.1,22.6,36.0,49.6,61.1]
for i,x in enumerate(stations,1):param('Rib%02dX'%i,f'{x} mm','Photo-derived station; longitudinal uncertainty +/-1.5 mm; edit individually.')
param('FloorThickness','0.6 mm','Removable smooth load-floor insert; practical resin choice, underside fixed to deck.')
param('FloorEdgeGap','0.10 mm','Clearance PER edge, inward from each side/end face; not total.')
param('FloorLength','=Parameters.BodyInsideLength - 2 * FloorEdgeGap','Smooth floor outline; no unverified plank or sheet seams.')
param('FloorWidth','=2 * SideInnerY - 2 * FloorEdgeGap','Follows side wall edit while keeping per-edge clearance.')
param('BufferProjection','=520 mm / Parameters.Scale','BR OC001A: 520 mm from headstock face to head front.')
param('BufferMountX','=Parameters.BodyInsideLength / 2 + Parameters.EndWallThickness','Retained T05 outer end/apron face; buffer base seats here without cutting the accepted end.')
param('BufferAvailableProjection','=Parameters.FrameLength / 2 + BufferProjection - BufferMountX','Shorten concealed barrel mounting length to preserve diagram head front and T05 end thickness.')
param('BufferHeadDiameter','=457 mm / Parameters.Scale','BR OC001A hydraulic buffer head diameter.')
param('BufferHeadThickness','0.45 mm','Model thickness; rear shoulder and barrel dimensions photographically inferred.')
param('BufferBarrelDiameter','2.8 mm','Photographic estimate; native turned geometry.')
param('BufferRodDiameter','1.75 mm','Photographic estimate; nominal solid display buffer, not sprung.')
param('BufferPinDiameter','0.8 mm','0.2 mm diametral clearance in inherited 1.0 mm pilot; physical fit untested.')
param('BufferPinLength','0.8 mm','Locating pin; adhesive fit. Source headstock unchanged.')
param('HandbrakeX','12.2 mm','Near-side photo station +/-1.5 mm; far side placed diagonally by inference.')
param('HandbrakeLow','8.5 mm','Photo estimate, assembly extent below solebar.')
param('HandbrakeHeight','7.0 mm','Photo estimate about +/-25%; hand lever/guide, not a ladder.')
param('HandbrakeWidth','3.5 mm','Photo estimate of lever and guide envelope.')
param('HandbrakeStock','0.38 mm','Resin grip/guide stock; wire/etched replacement remains possible.')
param('HandbrakeOuterY','17.25 mm','Model bracket projection beyond wagon body.')
param('DetailRelief','0.15 mm','Short supported embossed bolt relief; model manufacturing choice.')
param('DetailBoltDiameter','0.42 mm','Small bolt head appearance estimate, not surveyed.')
param('DrawhookStock','0.6 mm','Dummy resin drawhook; fit bought metal screw/3-link couplings for operation.')
param('DrawhookProjection','3.2 mm','Photo-led dummy outline; no coupling standard or strength claim.')
param('AirReservoirRadius','1.45 mm','Inferred visible central reservoir envelope; not complete plumbing.')
param('AirReservoirLength','8.0 mm','Inferred from centre close-up; model envelope.')
param('AirReservoirX','-6.0 mm','Concealed geometry inference; keep clear of accepted cassettes.')
param('AirReservoirZ','10.5 mm','Inferred; bracket mounts to underside of structural deck.')
param('ExplodeBody','24 mm','Presentation only; moves sides/end fittings without changing physical parts.')
param('ExplodeFloor','38 mm','Presentation only; lift-out floor offset.')
doc.recompute()
P=lambda n:'Parameters.'+n
S=lambda n:'Seahorse.'+n
def expr(o,k,v):o.setExpression(k,str(v))
def hide(o):
    try:o.Visibility=False
    except Exception:pass
def box(n,l,w,h,x,y,z):
    o=doc.addObject('Part::Box',n)
    for k,v in [('Length',l),('Width',w),('Height',h),('Placement.Base.x',x),('Placement.Base.y',y),('Placement.Base.z',z)]:expr(o,k,v)
    hide(o);return o
def cylinder(n,r,h,x,y,z,axis='z'):
    o=doc.addObject('Part::Cylinder',n)
    vectors={'x':(1,0,0),'-x':(-1,0,0),'y':(0,1,0),'-y':(0,-1,0),'z':(0,0,1)}
    o.Placement.Rotation=A.Rotation(A.Vector(0,0,1),A.Vector(*vectors[axis]))
    for k,v in [('Radius',r),('Height',h),('Placement.Base.x',x),('Placement.Base.y',y),('Placement.Base.z',z)]:expr(o,k,v)
    hide(o);return o
def cone(n,r1,r2,h,x,y,z,axis='x'):
    o=doc.addObject('Part::Cone',n);o.Placement.Rotation=A.Rotation(A.Vector(0,0,1),A.Vector(1,0,0) if axis=='x' else A.Vector(0,0,1))
    for k,v in [('Radius1',r1),('Radius2',r2),('Height',h),('Placement.Base.x',x),('Placement.Base.y',y),('Placement.Base.z',z)]:expr(o,k,v)
    hide(o);return o
def fuse(n,parts):
    o=doc.addObject('Part::MultiFuse',n);o.Shapes=parts;o.Refine=True
    for p in parts:hide(p)
    hide(o);return o
def cut(n,base,tools):
    t=tools[0] if len(tools)==1 else fuse(n+'Tools',tools)
    o=doc.addObject('Part::Cut',n);o.Base=base;o.Tool=t;o.Refine=True
    hide(base);hide(t);hide(o);return o
def mirror(n,src,axis):
    o=doc.addObject('Part::Mirroring',n);o.Source=src;o.Normal=A.Vector(*axis);o.Base=A.Vector();hide(o);return o
def profile(n,points,position,rotation,thickness):
    """Fully constrained polygon; each coordinate is driven by an expression."""
    b=doc.addObject('PartDesign::Body',n+'Body')
    sk=doc.addObject('Sketcher::SketchObject',n+'Sketch');b.addObject(sk)
    N=len(points)
    initial=[A.Vector(100+10*math.cos(i*2*math.pi/N),50+5*math.sin(i*2*math.pi/N),0) for i in range(N)]
    for i in range(N):sk.addGeometry(Part.LineSegment(initial[i],initial[(i+1)%N]),False)
    for i in range(N):sk.addConstraint(Sketcher.Constraint('Coincident',i,2,(i+1)%N,1))
    for i,pt in enumerate(points):
        for j,axis in enumerate(['X','Y']):
            ci=sk.addConstraint(Sketcher.Constraint('Distance'+axis,i,1,initial[i].x if j==0 else initial[i].y))
            alias=f'P{i}{axis}';sk.renameConstraint(ci,alias);expr(sk,'Constraints.'+alias,pt[j])
    sk.Placement.Rotation=rotation
    for k,v in zip(['Placement.Base.x','Placement.Base.y','Placement.Base.z'],position):expr(sk,k,v)
    pad=b.newObject('PartDesign::Pad',n+'Pad');pad.Profile=sk;expr(pad,'Length',thickness)
    doc.recompute();hide(sk);hide(b);return b
yz=A.Rotation(A.Vector(0,1,0),A.Vector(0,0,1),A.Vector(1,0,0),'ZXY')
xz=A.Rotation(A.Vector(1,0,0),90)
def note(o,text):
    o.addProperty('App::PropertyString','EvidenceNote','Evidence');o.EvidenceNote=text

# Coherent folded fixed-side profile, extruded between the original high ends.
inner,outer,maximum=S('SideInnerY'),S('SideOuterY'),P('BodyOverallWidth')+'/2'
bottom,top=S('SideBottom'),S('LowSideTop')
def yzpt(y,z):return ('100 mm + ('+y+')',z)
cross=[yzpt(inner,bottom),yzpt(maximum,bottom),yzpt(maximum,bottom+' + '+S('BottomRailHeight')),
       yzpt(outer,bottom+' + '+S('BottomRailHeight')),yzpt(outer,top+' - '+S('TopRailHeight')),
       yzpt(maximum,top+' - '+S('TopRailHeight')),yzpt(maximum,top),yzpt(inner,top)]
skin=profile('FixedSideFoldedSection',cross,['-'+S('SideLength')+'/2','-100 mm','0 mm'],yz,S('SideLength'))
sideparts=[skin]
for i in range(1,11):
    x=S('Rib%02dX'%i);tag=f'FixedSideRib{i:02d}'
    # Front flange: a narrow face, ending with a small bevel on its lower tail.
    z0=P('FloorTop')+' - '+S('RibDrop');z1=top+' - '+S('TopRailHeight')+' + 0.03 mm'
    xp=x+' - '+S('RibFaceWidth')+'/2'
    tail=profile(tag+'Face',[(f'100 mm + ({xp})',z0+' + 0.15 mm'),
       (f'100 mm + ({xp}) + 0.15 mm',z0),
       (f'100 mm + ({xp}) + '+S('RibFaceWidth'),z0),
       (f'100 mm + ({xp}) + '+S('RibFaceWidth'),z1),
       (f'100 mm + ({xp})',z1)],['-100 mm',maximum,'0 mm'],xz,S('RibFaceThickness'))
    # Web set back from the outer flange; lower tail clears retained solebar.
    web=box(tag+'Web',S('RibWebWidth'),maximum+' - '+S('RibFaceThickness')+' - '+outer+' + 0.05 mm',
       z1+' - '+bottom,x+' - '+S('RibWebWidth')+'/2',outer+' - 0.04 mm',bottom)
    sideparts.extend([tail,web])
    # Short bridge attaches lower outer tail to folded bottom rail.
    sideparts.append(box(tag+'ToeBridge',S('RibWebWidth'),maximum+' - '+S('RibTailInnerY'),
       bottom+' + 0.1 mm - ('+z0+')',x+' - '+S('RibWebWidth')+'/2',S('RibTailInnerY'),z0))
sideR=fuse('FixedSideRight',sideparts);sideR.Label='Fixed low side - ten ribs - near photographic side'
note(sideR,'DC112040 photograph trace. Ten uneven rib stations and side height estimated; no drop-door hinges or catches. 0.5 mm wall thickened inward for resin.')
sideL=mirror('FixedSideLeft',sideR,(0,1,0));sideL.Label='Fixed low side - opposite side (symmetry assumption)'
note(sideL,'Opposite side is a mirrored construction assumption; no equally detailed reverse-side photograph was obtained.')
floor=box('SmoothFloorInsert',S('FloorLength'),S('FloorWidth'),S('FloorThickness'),'-'+S('FloorLength')+'/2','-'+S('FloorWidth')+'/2',P('StructuralDeckTop'))
floor.Label='Smooth lift-out floor - retain access to running-gear screws'
note(floor,'Plain floor finish assumed; exact prototype material and seams unverified. Leave loose; 0.1 mm clearance at each edge. Do not glue over screw access.')
doc.recompute()
print('FIXED_BODY_BUILT',flush=True)

# Four hydraulic buffers: source diagram endpoints, photographic turned detail.
bx=S('BufferMountX');by=P('BufferSpacing')+'/2';bz=P('BufferHeight')
bp=S('BufferAvailableProjection');bt=S('BufferHeadThickness')
bufferparts=[
    cylinder('BufferSpigot',S('BufferPinDiameter')+'/2',S('BufferPinLength')+' + 0.02 mm',bx+' - '+S('BufferPinLength'),by,bz,'x'),
    cylinder('BufferBaseFlange','2.1 mm','0.45 mm',bx,by,bz,'x'),
    cylinder('BufferBarrel',S('BufferBarrelDiameter')+'/2','3.5 mm',bx+' + 0.30 mm',by,bz,'x'),
    cone('BufferBarrelShoulder',S('BufferBarrelDiameter')+'/2','1.12 mm','0.55 mm',bx+' + 3.7 mm',by,bz),
    cylinder('BufferRod',S('BufferRodDiameter')+'/2',bp+' - '+bt+' - 3.95 mm',bx+' + 3.95 mm',by,bz,'x'),
    cylinder('BufferHead',S('BufferHeadDiameter')+'/2',bt,bx+' + '+bp+' - '+bt,by,bz,'x')]
for j,(dy,dz) in enumerate([(1.35,1.2),(-1.35,1.2),(1.35,-1.2),(-1.35,-1.2)]):
    bufferparts.append(cylinder('BufferBaseBolt'+str(j),S('DetailBoltDiameter')+'/2',S('DetailRelief'),bx+' + 0.42 mm',by+f' + ({dy} mm)',bz+f' + ({dz} mm)','x'))
bufBR=fuse('HydraulicBufferBR',bufferparts);bufBR.Label='Hydraulic buffer B right - 457 mm head'
bufBL=mirror('HydraulicBufferBL',bufBR,(0,1,0));bufAR=mirror('HydraulicBufferAR',bufBR,(1,0,0));bufAL=mirror('HydraulicBufferAL',bufBL,(1,0,0))
for o in [bufBR,bufBL,bufAR,bufAL]:note(o,'BR OC001A 520 mm projection and 457 mm head. Barrel/shoulder/bolts inferred from photo. Solid dummy buffer; 0.8 mm locating pin in existing 1.0 mm hole.')

# White lever/guide appearance is a handbrake, never an access ladder.
# The concealed L bracket attaches below the accepted frame without cutting it.
hx=S('HandbrakeX');hy=S('HandbrakeOuterY');hz=S('HandbrakeLow');hs=S('HandbrakeStock');hh=S('HandbrakeHeight');hw=S('HandbrakeWidth')
brparts=[box('HandbrakeMountPad','4.0 mm','2.0 mm','0.7 mm',hx+' - 2 mm','11.7 mm',P('DeckUnderside')+' - 0.7 mm'),
    box('HandbrakeInnerDrop','0.65 mm','1.2 mm',P('DeckUnderside')+' - 10.5 mm',hx+' - 0.325 mm','12.1 mm','10.5 mm'),
    box('HandbrakeUnderSolebarBrace','0.65 mm',hy+' - 12.1 mm','0.6 mm',hx+' - 0.325 mm','12.1 mm','10.5 mm')]
gx=hx+' - '+hw+'/2'
guide=profile('HandbrakeGuide',[(f'100 mm + ({gx})',hz),
       (f'100 mm + ({gx}) + 0.7 mm',hz),
       (f'100 mm + ({gx}) + 1.0 mm',hz+' + '+hh+' - 0.4 mm'),
       (f'100 mm + ({gx}) + 0.3 mm',hz+' + '+hh)],['-100 mm',hy,'0 mm'],xz,'0.45 mm')
holes=[]
for j in range(6):
    holes.append(cylinder('HandbrakeGuideHole'+str(j),'0.12 mm','0.9 mm',gx+f' + {0.38+j*0.035} mm',hy+' + 0.2 mm',hz+f' + {0.8+j*0.9} mm','-y'))
guide=cut('PerforatedHandbrakeGuide',guide,holes);brparts.append(guide)
# Native flat lever with cross-grips; small material stays connected.
gripx=hx+' - '+hw+'/2 + 0.8 mm'
brparts += [box('HandbrakeLeverVertical',hs,'0.45 mm',hh,gripx,hy+' - 0.45 mm',hz),
    box('HandbrakeLeverTop',hw+' - 0.4 mm','0.45 mm',hs,gripx,hy+' - 0.45 mm',hz+' + '+hh+' - '+hs),
    box('HandbrakeLeverFoot',hw+' - 1.0 mm','0.45 mm',hs,gripx,hy+' - 0.45 mm',hz),
    box('HandbrakeLeverMiddle',hw+' - 1.0 mm','0.45 mm',hs,gripx,hy+' - 0.45 mm',hz+' + 2.0 mm'),
    box('HandbrakeLeverSecondRail',hs,'0.45 mm',hh+' - 0.3 mm',gripx+' + '+hw+' - 1.0 mm - '+hs,hy+' - 0.45 mm',hz),
    box('HandbrakeGuideJoin','1.1 mm','0.45 mm','0.5 mm',gx+' + 0.1 mm',hy+' - 0.45 mm','10.55 mm')]
brR=fuse('HandbrakeAssemblyRight',brparts);brR.Label='Handbrake lever and guide - near side'
# Diagonally opposite installation is declared inference, not photo-proved.
brOppY=mirror('HandbrakeMirrorY',brR,(0,1,0));brL=mirror('HandbrakeAssemblyLeft',brOppY,(1,0,0));brL.Label='Handbrake lever and guide - opposite side (inferred)'
for o in [brR,brL]:note(o,'Photo-led lever/guide silhouette, 3.5 x 7 mm. Small guide holes and concealed glue bracket are modelling adaptations. Opposite installation is inferred diagonally. Non-working.')

# Two practical resin dummy drawhooks, native constrained outline and pad.
hookx=bx+' + 0.02 mm'; hookz=bz
hp=[('100 mm',hookz+' + 0.45 mm'),
 ('100 mm + '+S('DrawhookProjection'),hookz+' + 0.45 mm'),
 ('100 mm + '+S('DrawhookProjection'),hookz+' - 0.8 mm'),
 ('100 mm + '+S('DrawhookProjection')+' - 0.6 mm',hookz+' - 1.2 mm'),
 ('100 mm + '+S('DrawhookProjection')+' - 1.4 mm',hookz+' - 1.2 mm'),
 ('100 mm + '+S('DrawhookProjection')+' - 1.4 mm',hookz+' - 0.6 mm'),
 ('100 mm + '+S('DrawhookProjection')+' - 0.7 mm',hookz+' - 0.6 mm'),
 ('100 mm + '+S('DrawhookProjection')+' - 0.7 mm',hookz+' - 0.1 mm'),
 ('100 mm',hookz+' - 0.1 mm')]
hook=profile('DrawhookOutline',hp,[hookx+' - 100 mm',S('DrawhookStock')+'/2','0 mm'],xz,S('DrawhookStock'))
hookplate=box('DrawhookMountPlate','0.4 mm','2.4 mm','1.9 mm',bx,'-1.2 mm',bz+' - 0.85 mm')
hookB=fuse('DummyDrawhookB',[hook,hookplate]);hookA=mirror('DummyDrawhookA',hookB,(1,0,0))
for o in [hookB,hookA]:note(o,'Non-working dummy drawhook with adhesive mounting face. Replace with bought metal drawgear for train loads. Existing underframe M2 provisions remain accessible; no NEM claim.')

# Visible central air-reservoir envelope with straps; detailed piping unproven.
rx=S('AirReservoirX');rz=S('AirReservoirZ');rr=S('AirReservoirRadius');rl=S('AirReservoirLength')
airparts=[cylinder('AirReservoirCylinder',rr,rl,rx+' - '+rl+'/2','0 mm',rz,'x'),
          cylinder('AirReservoirEndCapA',rr+' + 0.05 mm','0.25 mm',rx+' - '+rl+'/2','0 mm',rz,'x'),
          cylinder('AirReservoirEndCapB',rr+' + 0.05 mm','0.25 mm',rx+' + '+rl+'/2 - 0.25 mm','0 mm',rz,'x')]
for j,off in enumerate([-2.5,2.5]):
    xx=rx+f' + ({off} mm)'
    airparts.append(box('AirReservoirHanger'+str(j),'0.6 mm','1.0 mm',P('DeckUnderside')+' - ('+rz+')',xx+' - 0.3 mm','-0.5 mm',rz))
    ring=cylinder('AirReservoirStrap'+str(j),rr+' + 0.12 mm','0.4 mm',xx+' - 0.2 mm','0 mm',rz,'x')
    airparts.append(ring)
air=fuse('AirReservoirAssembly',airparts);air.Label='Air reservoir and mounting straps - inferred envelope'
note(air,'Visible central reservoir represented by inferred envelope. Exact tank size, valve layout, disc brake calipers and air plumbing not established or modelled as surveyed detail.')

doc.recompute();print('DETAILS_BUILT',flush=True)
retained=['MainFrame','FixedCarrier','RockingCarrier','FixedLeftBearingHolder','FixedRightBearingHolder','RockerLeftBearingHolder','RockerRightBearingHolder','SolebarLeft','SolebarRight','BodyEndA','BodyEndB']
new=[sideR,sideL,floor,bufBR,bufBL,bufAR,bufAL,brR,brL,hookB,hookA,air]
parts=[doc.getObject(n) for n in retained]+new
if os.environ.get('SEAHORSE_SAVE_DEBUG')=='1':
    doc.saveAs(str(ROOT/'_construction_debug.FCStd'))
for oo in doc.Objects:
    if oo.Name.startswith(('FixedSide','Seahorse')) and ('Invalid' in oo.State or 'Error' in oo.State or (hasattr(oo,'Shape') and oo.Shape.isNull())):
        print('DIAGNOSTIC',oo.Name,oo.State,oo.getStatusString() if hasattr(oo,'getStatusString') else '',flush=True)
refs=[o for o in doc.Objects if o.Name.startswith(('WheelsetReference','RockerPinReference','HolderBoltReference','HolderNutReference','FixedBoltReference','SideframeBoltReference','SideframeNutReference')) and len(o.InList)==0]
# Explicit reference root names prevent accidentally selecting construction shapes.
refnames=['WheelsetReferenceA','WheelsetReferenceB','RockerPinReference','HolderBoltReferenceAL1','HolderNutReferenceAL1','HolderBoltReferenceAR1','HolderNutReferenceAR1','HolderBoltReferenceBL1','HolderNutReferenceBL1','HolderBoltReferenceBR1','HolderNutReferenceBR1','FixedBoltReferenceL','FixedBoltReferenceR','SideframeBoltReferenceAL','SideframeNutReferenceAL','SideframeBoltReferenceAR','SideframeNutReferenceAR','SideframeBoltReferenceBL','SideframeNutReferenceBL','SideframeBoltReferenceBR','SideframeNutReferenceBR']
refs=[doc.getObject(n) for n in refnames]
for o in parts:
    if o.Shape.isNull(): raise RuntimeError('Null final part: '+o.Name+' '+str(o.State))
    if not o.Shape.isValid() or len(o.Shape.Solids)!=1:
        raise RuntimeError('Invalid final part: '+o.Name+f' solids={len(o.Shape.Solids)} valid={o.Shape.isValid()}')
    print('PART',o.Name,'V',round(o.Shape.Volume,5),flush=True)

# One source for each part, with linked assembled and exploded presentations.
definitions=doc.addObject('App::DocumentObjectGroup','ComponentDefinitions');definitions.Label='03 COMPONENT DEFINITIONS - edit native features here'
definitions.Group=parts
bought=doc.addObject('App::DocumentObjectGroup','BoughtPartDefinitions');bought.Label='04 BOUGHT PART ENVELOPES - display only, not print files';bought.Group=refs
assembly=doc.addObject('App::Part','AssembledView');assembly.Label='05 ASSEMBLED - shared component links'
exploded=doc.addObject('App::Part','ExplodedView');exploded.Label='06 EXPLODED - same shared component links'
couponGroup=doc.addObject('App::DocumentObjectGroup','TrialCoupons');couponGroup.Label='07 OPTIONAL BEARING FIT COUPON - inherited, not a new approval gate';couponGroup.addObject(doc.getObject('BearingFitCoupon'))
palette={'frame':(0.16,0.20,0.22),'body':(0.52,0.58,0.58),'floor':(0.43,0.47,0.46),'metal':(0.33,0.37,0.38),'detail':(0.72,0.75,0.71)}
def kind(n):
    if n.startswith(('FixedSide','BodyEnd')):return 'body'
    if n=='SmoothFloorInsert':return 'floor'
    if n.startswith('Handbrake'):return 'detail'
    if n.startswith(('HydraulicBuffer','DummyDrawhook')) or 'Reference' in n:return 'metal'
    return 'frame'
def explode(o):
    n=o.Name
    if n=='SmoothFloorInsert':return ['0 mm','0 mm',S('ExplodeFloor')]
    if n.startswith('FixedSide'):return ['0 mm',('-' if n.endswith('Left') else '')+S('ExplodeBody'),'10 mm']
    if n in ['BodyEndA','BodyEndB'] or n.startswith(('HydraulicBuffer','DummyDrawhook')):
        sign='-' if o.Shape.BoundBox.Center.x<0 else ''
        return [sign+S('ExplodeBody'),'0 mm','7 mm']
    if n.startswith('HandbrakeAssembly'):return ['0 mm',('-' if n.endswith('Left') else '')+S('ExplodeBody'),'0 mm']
    if n=='AirReservoirAssembly':return ['0 mm','0 mm','-12 mm']
    return ['0 mm','0 mm','0 mm']
for o in doc.Objects:hide(o)
for o in parts+refs:
    for prefix,group in [('Assembled_',assembly),('Exploded_',exploded)]:
        link=doc.addObject('App::Link',prefix+o.Name);link.setLink(o);link.LinkTransform=True;link.Label=o.Label;group.addObject(link)
        if prefix=='Exploded_':
            for k,v in zip(['LinkPlacement.Base.x','LinkPlacement.Base.y','LinkPlacement.Base.z'],explode(o)):expr(link,k,v)
        try:link.Visibility=prefix=='Assembled_'
        except Exception:pass
hide(exploded);hide(definitions);hide(bought);hide(couponGroup)
try:assembly.Visibility=True
except Exception:pass
meta=doc.addObject('App::DocumentObjectGroup','ReadMe');meta.Label='READ ME - DC112040, digital design; print/running tests outstanding'
for key,value in {
 'Prototype':'DC112040 ZCA Seahorse; Bristol East, 24 July 2007. Paul Bartlett DC112042 (1989) supports class configuration; fine geometry uses Martyn Read close-ups.',
 'Standard':'BR 3D Modelling Reference Pack R01, fine-detail railway profile adapted to Form Studio 1 resin. OO 1:76.2; all model coordinates mm; rail Z0, wagon centre X0/Y0.',
 'Edit':'Edit yellow Seahorse cells then recompute. Parameters retains accepted OCA controls. All component geometry uses native features. No external Python proxy is required.',
 'Preserved':'T05 frame, cassettes, four spring/axlebox holders, solebars, high ends, bearing interfaces and 12 mm wheel reference preserved exactly.',
 'Inference':'Low side 6.5 mm +/-0.8; rib stations +/-1.5 mm; small sections, opposite-side brake location, plain floor and reservoir are inferred. No complete brake plumbing or opposite-side survey.',
 'Print':'Fine export 0.005 mm absolute /2 degrees, Relative=False. PreForm/Form Studio 1 slicing, supports, cure distortion, fit and running NOT RUN. Alpha Model/50 microns is a proposed starting point.',
 'Operation':'Use purchased wheelsets, bearings and fixings. Dummy resin buffers/drawhooks are static appearance parts. Fit metal operational coupling parts. Leave floor loose for screw access.',
 'Provenance':'Accepted OCA sources include user-supplied PJD1974 private-use model study; no public redistribution licence is asserted.'}.items():
    meta.addProperty('App::PropertyString',key,'Project');setattr(meta,key,value)
doc.recompute()
native=ROOT/(NAME+'.FCStd');doc.saveAs(str(native))
manifest={'model':NAME,'standard':'BR 3D Modelling Reference Pack R01','native_file':native.name,
 'source_file':str(SOURCE.relative_to(ROOT)),'source_sha256':hashlib.sha256(SOURCE.read_bytes()).hexdigest(),
 'freecad_version':A.Version(),'scale':76.2,'units':'mm','coordinate_system':'X longitudinal; Y transverse; Z up; origin wagon centre at rail top',
 'retained_parts':retained,'printed_parts':[o.Name for o in parts],'reference_parts':refnames,
 'new_parts':[o.Name for o in new],'parameter_rows':rows,'mesh_settings':{'linear_deflection_mm':0.005,'angular_deflection_degrees':2,'angular_deflection_radians':math.radians(2),'relative':False},
 'parts':[], 'slicer':'NOT RUN','physical_trial':'NOT RUN'}
scene=[]
for directory in ['STL','render_meshes']:(ROOT/directory).mkdir(exist_ok=True)
for i,o in enumerate(parts+refs,1):
    sh=o.Shape.copy();mesh=MeshPart.meshFromShape(Shape=sh,LinearDeflection=0.005,AngularDeflection=math.radians(2),Relative=False)
    renderpath=ROOT/'render_meshes'/(o.Name+'.stl');mesh.write(str(renderpath))
    scene.append({'name':o.Name,'mesh_file':str(renderpath),'color':palette[kind(o.Name)],
         'kind':kind(o.Name),'exploded_offset':[float(doc.getObject('Exploded_'+o.Name).LinkPlacement.Base[k]) for k in range(3)]})
    if o in parts:
        # Individual geometry-only print components: translated to positive XYZ.
        # No supports, no shrink compensation, no printer job is claimed.
        bb=sh.BoundBox;delta=A.Vector(-bb.XMin,-bb.YMin,-bb.ZMin)
        mesh.translate(delta.x,delta.y,delta.z)
        file=f'{i:02d}_{o.Name}.stl';mesh.write(str(ROOT/'STL'/file))
        manifest['parts'].append({'name':o.Name,'stl':file,'material_role':'FDM functional or engineering resin' if o.Name in ['MainFrame','FixedCarrier','RockingCarrier'] else 'fine-detail resin',
          'triangles':mesh.CountFacets,'valid':sh.isValid(),'solids':len(sh.Solids),'volume_mm3':sh.Volume,
          'assembly_bounds_mm':[bb.XMin,bb.XMax,bb.YMin,bb.YMax,bb.ZMin,bb.ZMax],
          'print_translation_mm':[delta.x,delta.y,delta.z],'size_mm':[bb.XLength,bb.YLength,bb.ZLength]})
        print('EXPORTED',o.Name,mesh.CountFacets,flush=True)
Part.export(parts,str(ROOT/(NAME+'.step')))
doc.recompute();doc.saveAs(str(native))
(ROOT/'build_manifest.json').write_text(json.dumps(manifest,indent=2))
(ROOT/'render_scene.json').write_text(json.dumps(scene,indent=2))
with (ROOT/'Parameters_Seahorse.csv').open('w',newline='') as f:
    w=csv.writer(f);w.writerow(['Parameter','Cell','Input','Current value','Meaning / range'])
    for alias,row in rows.items():w.writerow([alias,'B'+str(row),sheet.getContents('B'+str(row)),str(getattr(sheet,alias)),sheet.getContents('C'+str(row))])
print('BUILD_COMPLETE',native,flush=True)
A.closeDocument(doc.Name)
