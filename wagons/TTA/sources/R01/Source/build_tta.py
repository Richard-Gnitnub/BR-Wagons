#!/usr/bin/env python3
"""TTA TT077A R01. Build-time script; the saved FCStd needs no Python proxy.

Tested: QT_QPA_PLATFORM=offscreen /usr/bin/python3 source/build_tta.py
FreeCAD 1.0.0, native Part and Sketcher features. All dimensions are mm.
"""
import os, sys, math, json, re, time
from pathlib import Path
sys.path.insert(0, '/usr/lib/freecad/lib')
sys.path.extend(['/usr/share/freecad/Mod','/usr/share/freecad/Mod/Part','/usr/share/freecad/Mod/Sketcher','/usr/share/freecad/Mod/AttachmentEditor'])
os.environ.setdefault('QT_QPA_PLATFORM','offscreen')
import FreeCAD as A, Part, Sketcher, Mesh, MeshPart
import FreeCADGui as G
def print(*args,**kwargs):
 os.write(1,(' '.join(str(x) for x in args)+'\n').encode())
G.showMainWindow()
ROOT=Path(__file__).resolve().parents[1]
for sub in ('CAD','STL','STEP','3MF','evidence','images','guide'):(ROOT/sub).mkdir(exist_ok=True)
D=A.newDocument('TTA_TT077A_R01')
D.Label='TTA TT077A / CAIB 55503 / OO / R01'
P=D.addObject('Spreadsheet::Sheet','Parameters')
P.Label='01 Parameters - millimetres and documented limits'
rows=[
 ('Scale',76.2,'ratio','OO denominator; source mesh is 3 mm scale','fixed for this job'),
 ('FrameLength',7900/76.2,'mm','TT077A Issue 2: over headstocks','fixed prototype'),
 ('OverallWidth',2716/76.2,'mm','TT077A Issue 2: overall envelope; not solebar width','fixed prototype'),
 ('FrameWidth',2440/76.2,'mm','End drawing flange-tip trace; 2440 +/-50 prototype','31.7 to 32.3'),
 ('Wheelbase',5000/76.2,'mm','TT077A Issue 2: axle centres','64.6 to 66.6; study only'),
 ('WheelDiameter',952/76.2,'mm','TT077A Issue 2; bought nominal 12.5 wheels','12.45 to 12.55'),
 ('BufferProjection',620/76.2,'mm','TT077A Issue 2: headstock to face','fixed prototype'),
 ('BufferSpacing',1730/76.2,'mm','TT077A Issue 2: centres','fixed prototype'),
 ('BufferDiameter',406/76.2,'mm','TT077A Issue 2','fixed prototype'),
 ('BufferHeight',1060/76.2,'mm','TT077A Issue 2: above rail','fixed prototype'),
 ('TankDiameter',2700/76.2,'mm','End diagram trace; prototype 2700 +/-50','35.0 to 35.9'),
 ('TankLength',7600/76.2,'mm','Photo + diagram envelope + capacity; +/-150 prototype','98 to 101.5'),
 ('TankCentreHeight',2400/76.2,'mm','Vertical diagram trace; +/-60 prototype','31.0 to 32.2; review cradle'),
 ('HeadDepth',510/76.2,'mm','Photograph; 510 +/-150 prototype','5.0 to 8.5'),
 ('TankWall',1.0,'mm','Resin engineering allowance; inward','0.9 to 1.3'),
 ('HeadWall',1.15,'mm','Ellipsoidal offset approximation; sampled thickness','1.0 to 1.35'),
 ('JointClearance',0.15,'mm','End-cap spigot RADIAL clearance','0.10 to 0.25'),
 ('SpigotLength',2.0,'mm','End-cap locating engagement','1.6 to 2.5'),
 ('SpigotWall',0.8,'mm','End-cap locating lip thickness','0.7 to 1.0'),
 ('FrameTop',16.45,'mm','Diagram trace, inferred','16.2 to 16.7'),
 ('FrameBottom',12.5,'mm','Diagram trace + wheel clearance','12.4 to 12.7'),
 ('FrameWeb',0.65,'mm','Resin allowance, not full-size plate gauge','0.6 to 0.8'),
 ('CradleWall',0.7,'mm','Resin allowance','0.6 to 0.9'),
 ('CradleClearance',0.18,'mm','Radial glue clearance to tank','0.10 to 0.25'),
 ('CradleLipZ',18.35,'mm','Photo/diagram inference','17.9 to 18.7'),
 ('BearingBore',2.0,'mm','Provisional brass bearing shank, measure bought bearing','1.9 to 2.2'),
 ('BearingDepth',2.0,'mm','Provisional brass bearing pocket depth','1.8 to 2.3'),
 ('CarrierPeg',2.0,'mm','FDM locator diameter','1.9 to 2.1'),
 ('FdmClearance',0.20,'mm','RADIAL carrier peg allowance','0.15 to 0.25'),
 ('CarrierLength',7.0,'mm','Hidden functional carrier X length','6.5 to 7.5'),
 ('AxleLength',26.0,'mm','Bought metal pinpoint wheelset assumption','measure hardware'),
 ('BackToBack',14.5,'mm','Display wheelset only; match chosen OO wheelset','hardware dependent'),
 ('ShoeClearance',0.5,'mm','Radial CAD clearance to flange envelope','0.4 to 0.7'),
 ('TreadThickness',0.45,'mm','Resin platform engineering allowance','0.4 to 0.6'),
 ('LadderStrap',0.55,'mm','Resin stiles; widened for handling','0.45 to 0.7'),
 ('RungDiameter',0.45,'mm','Resin rung, wire replacement permissible','0.4 to 0.6'),
 ('RivetDiameter',0.32,'mm','Fine cradle fastener representation; pitch inferred','0.25 to 0.4'),
 ('SeamRelief',0.07,'mm','Subtle weld representation; not measured weld','0.04 to 0.10'),
 ('ExplodeGap',20.0,'mm','Presentation only, no manufactured dimension','15 to 30'),
]
values={name:float(v) for name,v,*_ in rows}
for c,t in [('A1','Control'),('B1','Value'),('C1','Evidence / function'),('D1','Useful range')]:P.set(c,t)
alias_cells={}
for r,(name,v,u,note,rng) in enumerate(rows,2):
 P.set('A'+str(r),name);P.set('B'+str(r),format(v,'.10g'))
 P.setAlias('B'+str(r),name);alias_cells[name]='B'+str(r)
 P.set('C'+str(r),note);P.set('D'+str(r),rng)
P.setColumnWidth('A',180);P.setColumnWidth('B',110);P.setColumnWidth('C',440);P.setColumnWidth('D',240)
P.setStyle('A1:D1','bold','add');P.setBackground('A1:D1',(0.10,0.22,0.32));P.setForeground('A1:D1',(1.,1.,1.))
D.recompute()
H=D.addObject('App::DocumentObjectGroup','Construction');H.Label='02 Native construction history (hidden)'
C=D.addObject('App::DocumentObjectGroup','Components');C.Label='03 Authoritative physical components (hidden)'
Asm=D.addObject('App::DocumentObjectGroup','Assembled');Asm.Label='04 Assembled - linked component definitions'
Exp=D.addObject('App::DocumentObjectGroup','Exploded');Exp.Label='05 Exploded - same linked definitions'
Ref=D.addObject('App::DocumentObjectGroup','Hardware');Ref.Label='06 Bought hardware - reference only'
def expr(s):
 s=str(s)
 return re.sub(r'\{(\w+)\}',r'Parameters.\1',s)
def val(s):
 if not isinstance(s,str):return float(s)
 return float(eval(re.sub(r'\{(\w+)\}',lambda m:str(values[m.group(1)]),s).replace('^','**'),{'__builtins__':{},'sqrt':math.sqrt,'sin':math.sin,'cos':math.cos,'pi':math.pi}))
def prop(o,k,v):
 if isinstance(v,str):o.setExpression(k,expr(v))
 elif '.' in k:o.setExpression(k,str(v))
 else:setattr(o,k,v)
def xyz(o,x=0,y=0,z=0,rot=None):
 if rot is not None:o.Placement.Rotation=rot
 for k,v in zip(('x','y','z'),(x,y,z)):prop(o,'Placement.Base.'+k,v)
 return o
def new(typ,name):
 o=D.addObject(typ,name);H.addObject(o);return o
def box(name,l,w,h,x=0,y=0,z=0):
 o=new('Part::Box',name)
 for k,v in [('Length',l),('Width',w),('Height',h)]:prop(o,k,v)
 return xyz(o,x,y,z)
def cyl(name,r,h,x=0,y=0,z=0,axis=(0,0,1)):
 o=new('Part::Cylinder',name);prop(o,'Radius',r);prop(o,'Height',h)
 return xyz(o,x,y,z,A.Rotation(A.Vector(0,0,1),A.Vector(*axis)))
def ellipse(name,r,d,x=0,y=0,z=0):
 o=new('Part::Ellipsoid',name)
 prop(o,'Radius1',r);prop(o,'Radius2',r);prop(o,'Radius3',d)
 return xyz(o,x,y,z,A.Rotation(A.Vector(0,0,1),90))
def fuse(name,parts):
 o=new('Part::MultiFuse',name);o.Shapes=parts;o.Refine=True;return o
def compound(name,parts):
 o=new('Part::Compound',name);o.Links=parts;return o
def cut(name,b,t):
 o=new('Part::Cut',name);o.Base=b;o.Tool=t;o.Refine=True;return o
def common(name,parts):
 o=new('Part::MultiCommon',name);o.Shapes=parts;return o
def polygon(name,points,depth,plane='XY',base=(0,0,0)):
 s=new('Sketcher::SketchObject',name+'_Profile')
 q=[(val(x),val(y)) for x,y in points];n=len(q)
 for i in range(n):s.addGeometry(Part.LineSegment(A.Vector(*q[i],0),A.Vector(*q[(i+1)%n],0)),False)
 for i,(x,y) in enumerate(points):
  s.addConstraint(Sketcher.Constraint('Coincident',i,2,(i+1)%n,1))
  for typ,v in [('DistanceX',x),('DistanceY',y)]:
   ci=s.addConstraint(Sketcher.Constraint(typ,i,1,val(v)))
   if isinstance(v,str):s.setExpression('Constraints['+str(ci)+']',expr(v))
 rot=A.Rotation()
 if plane=='XZ':rot=A.Rotation(A.Vector(1,0,0),90);direction=(0,1,0)
 elif plane=='YZ':rot=A.Rotation(A.Vector(0,0,1),A.Vector(1,0,0));direction=(1,0,0)
 else:direction=(0,0,1)
 xyz(s,*base,rot)
 o=new('Part::Extrusion',name);o.Base=s;o.DirMode='Custom';o.Dir=A.Vector(*direction);prop(o,'LengthFwd',depth);o.Solid=True
 return o
def rod(name,a,b,r):
 av=A.Vector(*[val(t) for t in a]);bv=A.Vector(*[val(t) for t in b]);delta=bv-av
 o=cyl(name,r,delta.Length,*a,axis=(delta.x,delta.y,delta.z));return o
components=[];occurrences=[]
colours={'resin':(0.62,0.66,0.65),'frame':(0.50,0.18,0.105),'dark':(0.20,0.23,0.23),'fdm':(0.24,0.30,0.33),'buffer':(0.25,0.28,0.28),'hardware':(0.12,0.14,0.15)}
def finish(o,label,material='resin',quantity=1,notes=''):
 print('RECOMPUTE',o.Name)
 D.recompute()
 print('READY',o.Name,'solids',len(o.Shape.Solids),'volume',round(o.Shape.Volume,4))
 H.removeObject(o);C.addObject(o);o.Label=label
 o.addProperty('App::PropertyString','Manufacturing','Documentation');o.Manufacturing=material
 o.addProperty('App::PropertyString','Evidence','Documentation');o.Evidence=notes
 o.addProperty('App::PropertyInteger','Quantity','Documentation');o.Quantity=quantity
 components.append({'source_name':o.Name,'label':label,'quantity':quantity,'role':material,'notes':notes})
 o.ViewObject.ShapeColor=colours.get(material,colours['resin']);o.ViewObject.LineColor=(0.08,0.10,0.10)
 return o
def link(o,name,dx=0,dy=0,dz=0,rot=None,ex=(0,0,1)):
 aa=D.addObject('App::Link','A_'+name);aa.setLink(o);Asm.addObject(aa);xyz(aa,dx,dy,dz,rot)
 ee=D.addObject('App::Link','E_'+name);ee.setLink(o);Exp.addObject(ee)
 for k,v,e in zip(('x','y','z'),(dx,dy,dz),ex):
  add=str(v) if not isinstance(v,str) else v
  prop(ee,'Placement.Base.'+k,add+'+'+str(e)+'*{ExplodeGap}')
 if rot:ee.Placement.Rotation=rot
 occurrences.append({'name':name,'source_name':o.Name,'assembled':aa.Name,'exploded':ee.Name,'placement':[dx,dy,dz],'explode_vector':ex})
 return aa
print('Building underframe',flush=True)
bits=[]
for side in (-1,1):
 yy='{FrameWidth}/2-2.35' if side==1 else '-{FrameWidth}/2'
 weby='{FrameWidth}/2-{FrameWeb}' if side==1 else '-{FrameWidth}/2'
 bits += [box('SolebarWeb'+str(side),'{FrameLength}', '{FrameWeb}','{FrameTop}-{FrameBottom}', '-{FrameLength}/2',weby,'{FrameBottom}'),
          box('SolebarTopFlange'+str(side),'{FrameLength}',2.35,0.65,'-{FrameLength}/2',yy,'{FrameTop}-0.65'),
          box('SolebarLowerFlange'+str(side),'{FrameLength}',2.35,0.65,'-{FrameLength}/2',yy,'{FrameBottom}')]
 for f in (-0.5,0,0.5):
  xx=str(f)+'*{Wheelbase}-0.35'
  bits.append(box('WebStiffener'+str(side)+'_'+str(f),0.7,1.8,'{FrameTop}-{FrameBottom}',xx,yy,'{FrameBottom}'))
for end in (-1,1):
 xx='-{FrameLength}/2' if end<0 else '{FrameLength}/2-1.15'
 hb=box('Headstock'+str(end),1.15,'{FrameWidth}','{FrameTop}-{FrameBottom}',xx,'-{FrameWidth}/2','{FrameBottom}')
 slot=box('ScrewCouplingSlot'+str(end),2.0,1.7,2.2,'-{FrameLength}/2-0.2' if end<0 else '{FrameLength}/2-1.35',-0.85,'{BufferHeight}-1.1')
 bits.append(cut('SlottedHeadstock'+str(end),hb,slot))
 for side in (-1,1):
  bits.append(box('BufferMountPad'+str(end)+str(side),0.4,5.8,3.7,'-{FrameLength}/2' if end<0 else '{FrameLength}/2-0.4',str(side)+'*{BufferSpacing}/2-2.9','{BufferHeight}-1.8'))
for f in (-0.5,0.5):
 bits.append(box('FrameCrossTie'+str(f),3.0,'{FrameWidth}-3.0',0.7,str(f)+'*{Wheelbase}'+('+10.5' if f<0 else '-13.5'),'-{FrameWidth}/2+1.5','{FrameBottom}-0.6'))
frame=fuse('FrameBlank',bits)
holes=[]
for e in(-1,1):
 for side in(-1,1):
  holes.append(cyl('CarrierPegSocket'+str(e)+str(side),'{CarrierPeg}/2+{FdmClearance}',3.0,str(e)+'*{Wheelbase}/2',str(side)+'*({FrameWidth}/2-1.3)','{FrameBottom}-0.1'))
frame=cut('Underframe',frame,compound('CarrierSocketTools',holes))
finish(frame,'01 TTA-specific channel underframe','frame',1,'TT077A dimensions; native channel rails, coupling slots and FDM carrier sockets. No OCA frame reuse.')
link(frame,'Underframe',ex=(0,0,-0.4))

print('Building tank and shallow heads',flush=True)
barlen='({TankLength}-2*{HeadDepth})'
outer=cyl('BarrelOuter','{TankDiameter}/2',barlen,'-'+barlen+'/2',0,'{TankCentreHeight}',(1,0,0))
inner=cyl('BarrelInner','{TankDiameter}/2-{TankWall}',barlen+'+0.4','-'+barlen+'/2-0.2',0,'{TankCentreHeight}',(1,0,0))
shell=cut('OpenBarrel',outer,inner)
seams=[]
for xx in(-22,22):
 ss=cyl('WeldSeamOuter'+str(xx),'{TankDiameter}/2+{SeamRelief}',0.16,xx-0.08,0,'{TankCentreHeight}',(1,0,0))
 tt=cyl('WeldSeamInner'+str(xx),'{TankDiameter}/2-0.03',0.4,xx-0.2,0,'{TankCentreHeight}',(1,0,0))
 seams.append(cut('FineWeldSeam'+str(xx),ss,tt))
neck=cyl('ManholeNeck',3.65,2.0,0,0,'{TankCentreHeight}+{TankDiameter}/2-0.6')
body=fuse('BarrelAndNeck',[shell,neck]+seams)
aperture=cyl('OpenManhole',2.8,5,0,0,'{TankCentreHeight}+{TankDiameter}/2-2.0')
drain=cyl('DischargeSocket',1.7,4.0,0,0,'{TankCentreHeight}-{TankDiameter}/2-0.5')
barrel=cut('TankBarrel',body,compound('TankOpenings',[aperture,drain]))
finish(barrel,'02 Open-ended tank barrel and manhole neck','resin',1,'OD, length and head depth inferred from calibrated drawing/photo. Two subtle seam representations. Open ends for internal cleaning/cure.')
link(barrel,'TankBarrel',ex=(0,0,1.1))
# Ellipsoidal heads have a shallow photographic profile, not a faceted source mesh.
ho=ellipse('HeadOuterEllipsoid','{TankDiameter}/2','{HeadDepth}',0,0,'{TankCentreHeight}')
hi=ellipse('HeadInnerEllipsoid','{TankDiameter}/2-{HeadWall}','{HeadDepth}-{HeadWall}',0,0,'{TankCentreHeight}')
hs=cut('HeadHollowEllipsoid',ho,hi)
half=box('HeadPositiveHalf','{HeadDepth}+1','{TankDiameter}+2','{TankDiameter}+2',0,'-{TankDiameter}/2-1','{TankCentreHeight}-{TankDiameter}/2-1')
hs=common('HeadDish',[hs,half])
flange=cyl('HeadShoulderOuter','{TankDiameter}/2',0.45,0,0,'{TankCentreHeight}',(1,0,0))
fi=cyl('HeadShoulderBore','{TankDiameter}/2-{TankWall}-{JointClearance}-{SpigotWall}',0.8,-0.1,0,'{TankCentreHeight}',(1,0,0))
flange=cut('HeadShoulder',flange,fi)
sp=cyl('SpigotOuter','{TankDiameter}/2-{TankWall}-{JointClearance}','{SpigotLength}+0.25','-{SpigotLength}',0,'{TankCentreHeight}',(1,0,0))
si=cyl('SpigotBore','{TankDiameter}/2-{TankWall}-{JointClearance}-{SpigotWall}','{SpigotLength}+0.65','-{SpigotLength}-0.2',0,'{TankCentreHeight}',(1,0,0))
sp=cut('HollowSpigot',sp,si)
head=fuse('TankEndCap',[hs,flange,sp])
finish(head,'03 Shallow dished end cap with locating spigot','resin',2,'Native analytic ellipsoid; shallow 510 +/-150 mm prototype depth from photo. JointClearance is radial. HeadWall is an approximate offset.')
link(head,'EndCap_B',dx=barlen+'/2',ex=(1.15,0,1.1))
link(head,'EndCap_A',dx='-'+barlen+'/2',rot=A.Rotation(A.Vector(0,0,1),180),ex=(-1.15,0,1.1))
# A native outer vessel envelope trims glue seats without leaving intersecting parts.
envelope_cyl=cyl('VesselClearanceCylinder','{TankDiameter}/2+{CradleClearance}',barlen,'-'+barlen+'/2',0,'{TankCentreHeight}',(1,0,0))
envelope_a=ellipse('VesselClearanceHeadA','{TankDiameter}/2+{CradleClearance}','{HeadDepth}+{CradleClearance}','-'+barlen+'/2',0,'{TankCentreHeight}')
envelope_b=ellipse('VesselClearanceHeadB','{TankDiameter}/2+{CradleClearance}','{HeadDepth}+{CradleClearance}',barlen+'/2',0,'{TankCentreHeight}')

print('Building cradle and fine fastener strip',flush=True)
crlen='('+barlen+'+1.5)'
co=cyl('CradleOuter','{TankDiameter}/2+{CradleClearance}+{CradleWall}',crlen,'-'+crlen+'/2',0,'{TankCentreHeight}',(1,0,0))
ci=cyl('CradleInner','{TankDiameter}/2+{CradleClearance}',crlen+'+0.4','-'+crlen+'/2-0.2',0,'{TankCentreHeight}',(1,0,0))
cs=cut('CradleCurve',co,ci)
limit=box('CradleLowerLimit',crlen+'+2','{TankDiameter}+4','{CradleLipZ}-8','-'+crlen+'/2-1','-{TankDiameter}/2-2',8)
cs=common('CradleLowerArc',[cs,limit])
lipy='sqrt((({TankDiameter}/2+{CradleClearance})^2)-(({TankCentreHeight}-{CradleLipZ})^2))'
# FreeCAD expressions use ^; initial values below use Python power.
ly=math.sqrt((values['TankDiameter']/2+values['CradleClearance'])**2-(values['TankCentreHeight']-values['CradleLipZ'])**2)
cb=[cs]
for side in(-1,1):
 yside='('+str(side)+'*('+lipy+'))'
 # Continuous lips join the lower arc and carry subtle round fasteners.
 lipbase=yside if side>0 else yside+'-0.8'
 cb.append(box('CradleLip'+str(side),crlen,0.8,0.55,'-'+crlen+'/2',lipbase,'{CradleLipZ}-0.55'))
 for j in range(49):
  xx=(j-24)*1.75
  cb.append(cyl('CradleFastener_'+str(side)+'_'+str(j),'{RivetDiameter}/2',0.18,xx,yside+'+'+str(side*0.73),'{CradleLipZ}-0.23',(0,side,0)))
 for xx in(-35,-16,16,35):
  # Brackets reach the solebar; lower arc stays clear of the vessel exterior.
  w='{FrameWidth}/2-0.8-('+lipy+')'
  y0=yside if side>0 else '-{FrameWidth}/2+0.8'
  cb.append(box('CradleBracket'+str(side)+str(xx),1.1,w,0.8,xx-0.55,y0,'{FrameTop}-0.2'))
  cb.append(box('CradleLipPost'+str(side)+str(xx),1.1,0.8,'{CradleLipZ}-{FrameTop}+0.05',xx-0.55,lipbase,'{FrameTop}-0.1'))
cradle=fuse('CradleBeforeOutlet',cb)
cradle=cut('CradleWithOutlet',cradle,cyl('CradleOutletClearance',1.72,5,0,0,10.5))
cradle=cut('TankCradle',cradle,frame)
finish(cradle,'04 Full-length curved cradle and fastener lips','frame',1,'Visible long lip confirmed in photograph. Fastener pitch, bracket count and plate thickness inferred/adjusted. Radial tank glue allowance 0.18 mm.')
link(cradle,'TankCradle',ex=(0,0,0.35))

print('Building Gloucester pedestal representation and carriers',flush=True)
# Cosmetic suspension on positive Y. Opposite side is a linked rotation;
# handed brake mechanisms are separate definitions below.
sb=[box('SuspensionMountStrip','{Wheelbase}+15',0.8,1.0,'-{Wheelbase}/2-7.5','{FrameWidth}/2-1.05','{FrameBottom}-0.65')]
for end in(-1,1):
 ax=str(end)+'*{Wheelbase}/2'
 pts=[(-5.0,12.6),(5.0,12.6),(5.0,8.6),(4.4,8.6),(4.4,4.7),(-4.4,4.7),(-4.4,8.6),(-5.0,8.6)]
 pp=polygon('PedestalPlate'+str(end),pts,0.9,'XZ',(ax,'{FrameWidth}/2-1.25',0))
 # Clear central opening leaves a genuine horseshoe pedestal, not a solid block.
 void=box('PedestalOpening'+str(end),6.4,2.0,5.6,ax+'-3.2','{FrameWidth}/2-1.6',4.45)
 pp=cut('PedestalFrame'+str(end),pp,void)
 sb.append(pp)
 sb.append(box('AxleboxSquare'+str(end),3.8,1.45,3.8,ax+'-1.9','{FrameWidth}/2-2.0','{WheelDiameter}/2-1.9'))
 sb.append(cyl('AxleboxCover'+str(end),1.45,0.45,ax,'{FrameWidth}/2-0.65','{WheelDiameter}/2',(0,1,0)))
 sb.append(cyl('AxleboxCentre'+str(end),0.68,0.22,ax,'{FrameWidth}/2-0.22','{WheelDiameter}/2',(0,1,0)))
 # Three graduated shallow bow leaves, native concentric cylindrical cuts.
 for n in range(3):
  rr=17.0+n*0.30; xx=val(ax)
  oo=cyl('LeafOuter'+str(end)+str(n),rr+0.28,1.3,ax,'{FrameWidth}/2-2.1',20.25,(0,1,0))
  ii=cyl('LeafInner'+str(end)+str(n),rr,1.7,ax,'{FrameWidth}/2-2.3',20.25,(0,1,0))
  arc=cut('LeafRing'+str(end)+str(n),oo,ii)
  trim=box('LeafTrim'+str(end)+str(n),11.0-n*1.5,2.0,4.35,ax+'-'+str((11-n*1.5)/2),'{FrameWidth}/2-2.3',1.8)
  sb.append(common('Leaf'+str(end)+str(n),[arc,trim]))
 for ss in(-1,1):
  sb.append(box('SpringHanger'+str(end)+str(ss),0.85,1.4,5.0,ax+('+' if ss>0 else '-')+'5.0-0.425','{FrameWidth}/2-2.1',4.0))
  sb.append(cyl('HangerPin'+str(end)+str(ss),0.42,0.3,ax+('+' if ss>0 else '-')+'5.0','{FrameWidth}/2-0.8',8.4,(0,1,0)))
 sb.append(box('SpringCentreTie'+str(end),0.9,1.55,4.35,ax+'-0.45','{FrameWidth}/2-2.15',2.2))
susp=fuse('SuspensionBeforePegs',sb)
susp_holes=[]
for end in(-1,1):
 susp_holes.append(cyl('SuspensionPegClearance'+str(end),'{CarrierPeg}/2+{FdmClearance}',3.2,str(end)+'*{Wheelbase}/2','{FrameWidth}/2-1.3','{FrameBottom}-0.2'))
 susp_holes.append(box('SuspensionEarClearance'+str(end),3.8,2.0,1.7,str(end)+'*{Wheelbase}/2-1.9','{FrameWidth}/2-2.95','{FrameBottom}-1.5'))
susp=cut('SuspensionWithSockets',susp,fuse('SuspensionPegTools',susp_holes))
susp=cut('PedestalSuspension',susp,frame)
finish(susp,'05 Gloucester pedestal suspension strip','dark',2,'Diagram-confirmed suspension family; subordinate leaf/hanger shapes inferred from source and limited photo. Cosmetic, rigid; bearings carried separately.')
link(susp,'Suspension_R',ex=(0,1.3,-0.6))
link(susp,'Suspension_L',rot=A.Rotation(A.Vector(0,0,1),180),ex=(0,-1.3,-0.6))
carrier=box('CarrierBlock','{CarrierLength}','{FrameWidth}/2-13.35','{FrameBottom}-3.8','-{CarrierLength}/2',11.1,3.8)
peg=cyl('CarrierLocator','{CarrierPeg}/2',2.1,0,'{FrameWidth}/2-1.3','{FrameBottom}-0.1')
ear=box('CarrierLocatorEar',3.5,1.7,1.3,-1.75,'{FrameWidth}/2-2.8','{FrameBottom}-1.3')
carrier=fuse('CarrierWithPeg',[carrier,ear,peg])
bore=cyl('BearingPocket','{BearingBore}/2','{BearingDepth}',0,11.05,'{WheelDiameter}/2',(0,1,0))
carrier=cut('BearingCarrier',carrier,bore)
finish(carrier,'06 FDM brass-bearing carrier','fdm',4,'Provisional 2 mm brass-bearing bore, 2 mm blind depth. Measure actual hardware and trial coupon. One definition, four linked instances.')
for end in(-1,1):
 for side in(-1,1):link(carrier,'Carrier_'+str(end)+'_'+str(side),dx=str(end)+'*{Wheelbase}/2',rot=A.Rotation(A.Vector(0,0,1),180) if side<0 else None,ex=(end*0.1,side*0.9,-1.4))

print('Building access end and open tread platform',flush=True)
# A-end ladders: two stiles at X positions; side access curves in YZ.
lad=[]
xxa='-{TankLength}/2-0.5';xxb='-{TankLength}/2+2.65'
lr=values['TankDiameter']/2-1.05
lrex='({TankDiameter}/2-1.05)'
for xi,xx in enumerate((xxa,xxb)):
 for side in(-1,1):
  yy=str(side)+'*'+lrex
  lad.append(box('LadderVertical'+str(xi)+str(side),'{LadderStrap}',0.75,'{TankCentreHeight}-8.0',xx,yy+'-0.375',8.0))
  # Curved top of each stile: annular sector, native cylinder/cuts.
  rr=cyl('LadderArcOuter'+str(xi)+str(side),lrex+'+0.375','{LadderStrap}',xx,0,'{TankCentreHeight}',(1,0,0))
  ri=cyl('LadderArcInner'+str(xi)+str(side),lrex+'-0.375','{LadderStrap}+0.2',xx+'-0.1',0,'{TankCentreHeight}',(1,0,0))
  rr=cut('LadderArcRing'+str(xi)+str(side),rr,ri)
  # Keep upper outer quadrant between y=7 and outer edge.
  bb=box('LadderArcClip'+str(xi)+str(side),1.1,lrex+'-6.5',lrex+'+1',xx+'-0.2',6.5 if side>0 else '-'+lrex+'-0.5','{TankCentreHeight}-0.1')
  lad.append(common('LadderArc'+str(xi)+str(side),[rr,bb]))
 for side in(-1,1):
  # Anchor foot against headstock; no opposite-end access is created.
  lad.append(box('LadderFoot'+str(xi)+str(side),1.0,1.15,1.0,xx,str(side)+'*'+lrex+'-0.575','{FrameTop}-0.7'))
for side in(-1,1):
 for j in range(8):
  zz=9.0+j*2.9
  lad.append(cyl('RungVertical'+str(side)+str(j),'{RungDiameter}/2',3.7,xxa,str(side)+'*'+lrex,zz,(1,0,0)))
 for j,a in enumerate((12,24,36,48,60)):
  yy=str(side*math.cos(math.radians(a)))+'*'+lrex;zz='{TankCentreHeight}+'+str(math.sin(math.radians(a)))+'*'+lrex
  lad.append(cyl('RungCurved'+str(side)+str(j),'{RungDiameter}/2',3.7,xxa,yy,zz,(1,0,0)))
bridgez='{TankCentreHeight}+sqrt('+lrex+'^2-7.0^2)'
lad.append(box('EndBridge',3.7,15.4,'{TreadThickness}',xxa,-7.7,bridgez+'-0.15'))
# A central bracket follows the visible end-bridge support.
lad.append(box('EndBridgeSupport',0.7,0.65,2.0,xxb,-0.325,bridgez+'-2.0'))
ladders=fuse('LaddersBeforeTankSeat',lad)
ladders=cut('AccessLadders',ladders,envelope_a)
finish(ladders,'07 Twin curved ladders and end bridge - A end only','dark',1,'Twin access inferred from source/end diagram; near-side confirmed by photo. Rungs widened to 0.45 mm; far-side photographic check remains open.')
link(ladders,'AccessLadders',ex=(-1.6,0,0.5))
# Open perforated roof platform, offset approach walkway.
tz='{TankCentreHeight}+{TankDiameter}/2+0.35'
walk=[box('WalkwayApproach',barlen+'/2-8.475',3.8,'{TreadThickness}','-'+barlen+'/2-1.525',0.5,tz),
      box('PlatformNearWalk',24,2.1,'{TreadThickness}',-10,-6.1,tz),
      box('PlatformFarWalk',24,2.1,'{TreadThickness}',-10,4.0,tz),
      box('PlatformAJoin',1.0,12.2,'{TreadThickness}',-10,-6.1,tz),
      box('PlatformBJoin',1.0,12.2,'{TreadThickness}',13,-6.1,tz)]
walk.append(polygon('AccessBridgeRamp',[(xxb+'+0.55',bridgez),('-'+barlen+'/2-1.425',tz),('-'+barlen+'/2-1.425',tz+'+{TreadThickness}'),(xxb+'+0.55',bridgez+'+{TreadThickness}')],3.8,'XZ',(0,0.5,0)))
for xx in(-35,-20):
 for yy in(1.0,3.5):walk.append(box('WalkSupport'+str(xx)+str(yy),0.6,0.6,1.5,xx,yy,tz+'-1.25'))
for xx in(-8,11):
 for yy in(-5.2,4.6):walk.append(box('PlatformSupport'+str(xx)+str(yy),0.7,0.65,1.6,xx,yy,tz+'-1.4'))
wb=fuse('WalkwayBlank',walk)
openings=[]
for j in range(22):
 xx=-43.6+j*1.45
 for yy in(1.05,2.65):openings.append(box('ApproachPerforation'+str(j)+str(yy),0.95,1.02,1.2,xx,yy,tz+'-0.2'))
for j in range(14):
 xx=-8.55+j*1.52
 for yy in(-5.6,4.5):openings.append(box('PlatformPerforation'+str(j)+str(yy),1.0,1.0,1.2,xx,yy,tz+'-0.2'))
openings.append(cyl('VentPlatformClearance',1.42,2.5,-9.5,0,tz+'-0.3'))
walk=cut('WalkwayPerforated',wb,compound('WalkwayPerforations',openings))
walk=cut('RoofWalkway',walk,outer)
finish(walk,'08 Open tread platform and offset approach','dark',1,'Outline from drawing/source; aperture pitch deliberately regularised. Resin tread 0.45 mm. Top photographic inspection incomplete.')
link(walk,'RoofWalkway',ex=(0,0,2.0))

print('Building single-action lid and asymmetric fittings',flush=True)
lidbase='{TankCentreHeight}+{TankDiameter}/2+1.4'
li=[cyl('LidPlate',3.55,0.5,0,0,lidbase),cyl('LidSpigot',2.65,0.7,0,0,lidbase+'-0.65'),
    box('LidLockingBeam',7.7,0.65,0.48,-3.85,-0.325,lidbase+'+0.43'),
    box('LidHinge',0.9,2.0,0.75,3.0,-1.0,lidbase+'+0.05'),
    cyl('LidLockPivot',0.48,1.0,-3.2,-0.5,lidbase+'+0.55',(0,1,0)),
    box('SingleActionHandle',1.9,0.5,0.4,-4.6,-0.25,lidbase+'+0.65')]
lid=fuse('SingleActionManlid',li)
finish(lid,'09 Single-action manlid representation','dark',1,'Family identification supports single-action closure; exact hinge/handle dimensions inferred. Replaces unsupported six-tab source lid.')
link(lid,'Manlid',ex=(0,0,2.7))
vbase='{TankCentreHeight}+{TankDiameter}/2-0.25'
vent=fuse('VentBeforeTankSeat',[cyl('VentStem',0.82,1.55,-9.5,0,vbase),cyl('VentFlange',1.1,0.25,-9.5,0,vbase+'+0.85'),cyl('VentCap',1.3,0.45,-9.5,0,vbase+'+1.2')])
vent=cut('MushroomVent',vent,outer)
finish(vent,'10 Mushroom fitting towards ladder end','dark',1,'Drawing-supported location; precise fitting type/dimensions remain inferred.')
link(vent,'MushroomFitting',ex=(-0.4,0,2.65))
cover=box('AuxiliaryRoofCoverBlank',3.4,2.4,0.6,8.0,-1.2,'{TankCentreHeight}+{TankDiameter}/2-0.1')
cover=cut('AuxiliaryRoofCover',cover,outer)
finish(cover,'11 Plain-end auxiliary roof cover','dark',1,'Small rectangular drawing feature; detailed pipe/cover identification unconfirmed.')
link(cover,'AuxiliaryRoofCover',ex=(0.5,0,2.65))

print('Building buffers and handed brake gear',flush=True)
bb=[box('BufferBase',0.55,4.1,3.8,0,-2.05,-1.9),cyl('HydraulicBufferBody',1.45,4.7,0.4,0,0,(1,0,0)),
    cyl('BufferRam',0.86,'{BufferProjection}-4.4',4.1,0,0,(1,0,0)),cyl('BufferHead','{BufferDiameter}/2',0.45,'{BufferProjection}-0.45',0,0,(1,0,0))]
for n in range(4):bb.append(cyl('BufferBodyRing'+str(n),1.52,0.12,1.0+n*0.7,0,0,(1,0,0)))
buffer=fuse('HydraulicBuffer',bb)
finish(buffer,'12 Hydraulic buffer','buffer',4,'Issue 2 hydraulic specification, dimensioned projection/head diameter. Housing details inferred; non-sprung cosmetic part.')
for e in(-1,1):
 for s in(-1,1):link(buffer,'Buffer_'+str(e)+'_'+str(s),dx=str(e)+'*{FrameLength}/2',dy=str(s)+'*{BufferSpacing}/2',dz='{BufferHeight}',rot=A.Rotation(A.Vector(0,0,1),180) if e<0 else None,ex=(e*1.0,s*0.1,-0.25))
# Brake gear is deliberately handed; do not duplicate the entire left and right sides.
for side in(-1,1):
 leverend=1 if side>0 else -1
 ax=str(leverend)+'*{Wheelbase}/2'
 y=str(side)+'*({FrameWidth}/2+0.25)'
 pa=[(ax+'-'+str(14*leverend),13.6),(ax+'+'+str(7*leverend),13.3),(ax+'+'+str(7*leverend),12.8),(ax+'-'+str(14*leverend),13.05)]
 lever=polygon('HandbrakeLever'+str(side),pa,0.55,'XZ',(0,y+'-0.275',0))
 lock=box('LeverRack'+str(side),0.75,0.7,7.3,ax+'+'+str(3*leverend)+'-0.375',y+'-0.35',7.0)
 # Reach the lever and solebar; lower rack not fused to the suspension.
 pivot=cyl('LeverPivot'+str(side),0.72,1.0,ax+'-'+str(11.5*leverend),y+'-'+str(side*0.1),13.45,(0,side,0))
 lever=fuse('LeverBeforeFrameSeat'+str(side),[lever,lock,pivot])
 lever=cut('BrakeLever_'+('R' if side>0 else 'L'),lever,frame)
 finish(lever,'13 Handbrake lever '+('R' if side>0 else 'L'),'dark',1,'Handed lever ends inferred from source + diagram. Opposite-side detailed photographic check incomplete.')
 link(lever,'BrakeLever_'+str(side),ex=(0,side*1.8,-0.25))
# Central air/discharge tray includes separate, accessible solid pipes on a small hidden bridge.
ab=[box('BrakeTrayBridge',23,8.0,0.8,-11.5,-4,11.0),
    cyl('AirReservoir',1.8,12.0,-6.0,-3.0,9.3,(1,0,0)),
    cyl('BrakeCylinder',1.55,5.5,-2.0,2.3,9.5,(1,0,0)),
    box('Distributor',2.2,2.7,2.0,5.2,-1.35,9.5),
    cyl('DischargeSump',1.5,3.3,0,0,10.8),
    cyl('DischargeCrossPipe',0.65,21.0,0,-10.5,10.3,(0,1,0))]
for side in(-1,1):
 ab.append(cyl('DischargeOutlet'+str(side),0.9,2.5,0,side*10.5,10.3,(0,side,0)))
 ab.append(box('PipeSupport'+str(side),1.0,8.7,0.65,-0.5,3.5 if side>0 else -12.2,10.65))
 for xx in(-8,8):
  ab.append(box('BrakeTrayMount'+str(side)+str(xx),1.0,'{FrameWidth}/2-4.3',0.65,xx,3.0 if side>0 else '-{FrameWidth}/2+1.3',12.0))
  ab.append(box('BrakeTrayMountPost'+str(side)+str(xx),1.0,1.0,1.4,xx,3.0 if side>0 else -4.0,11.0))
air=fuse('AirGearBeforeFrameSeat',ab)
air=cut('AirAndDischargeGear',air,frame)
finish(air,'14 Air-brake and discharge equipment','dark',1,'Central downward plumbing visible in photo. Exact valve positions and underside routing are inferred, not fully surveyed.')
link(air,'AirAndDischargeGear',ex=(0,0,-1.9))
# Four brake shoes per wagon; separate paired transverse print units.
sh=[]
for side in(-1,1):
 for sign in(-1,1):
  xx=str(sign)+'*({WheelDiameter}/2+0.55+{ShoeClearance}+0.425)'
  sx='({WheelDiameter}/2+0.55+{ShoeClearance}+0.425)'
  sh.append(box('BrakeShoe'+str(side)+str(sign),0.85,2.0,3.0,xx+'-0.425',side*9.0-1.0,4.8))
  sh.append(box('BrakeHanger'+str(side)+str(sign),0.55,0.65,5.0,xx+'-0.275',side*9.0-0.325,7.4))
  sh.append(box('BrakeHangerTop'+str(side)+str(sign),0.65,2.35,0.6,xx+'-0.325',8.675 if side>0 else -11.025,11.8))
  sh.append(box('BrakeTopArm'+str(side)+str(sign),sx+'+0.7',0.65,0.6,-0.35 if sign>0 else xx,side*10.7-0.325,11.8))
sh.append(box('ShoeCrossTie',0.7,22.0,0.6,'{WheelDiameter}/2+0.55+{ShoeClearance}+0.425-0.35',-11,11.8))
shoes=fuse('BrakeShoeSet',sh)
finish(shoes,'15 Brake-shoe and hanger set','dark',2,'Simple inferred block-brake representation; 0.5 mm nominal radial clearance target. Running clearance physically untested.')
for end in(-1,1):link(shoes,'BrakeShoes'+str(end),dx=str(end)+'*{Wheelbase}/2',ex=(end*0.1,0,-1.3))

print('Building hardware reference and fit coupon',flush=True)
# Bought wheelset: reference only, excluded from all print STLs.
wheelbits=[cyl('ReferenceAxle',1.0,'{AxleLength}',0,'-{AxleLength}/2','{WheelDiameter}/2',(0,1,0))]
for side in(-1,1):
 yy=side*(values['BackToBack']/2+1.0)
 wheelbits.append(cyl('ReferenceWheel'+str(side),'{WheelDiameter}/2',2.0,0,yy-1.0,'{WheelDiameter}/2',(0,1,0)))
 fy=side*values['BackToBack']/2
 wheelbits.append(cyl('ReferenceFlange'+str(side),'{WheelDiameter}/2+0.55',0.6,0,fy-0.3,'{WheelDiameter}/2',(0,1,0)))
wheels=fuse('BoughtWheelset',wheelbits);wheels.Label='Bought 12.5 mm OO metal wheelset - reference only'
H.removeObject(wheels);Ref.addObject(wheels);wheels.ViewObject.ShapeColor=colours['hardware']
for end in(-1,1):
 ll=D.addObject('App::Link','HW_Wheelset'+str(end));ll.setLink(wheels);Asm.addObject(ll);xyz(ll,str(end)+'*{Wheelbase}/2')
# Standalone coupon: four blind brass-bearing pockets and locator clearance holes.
coupon=box('CouponBlank',30,12,4,0,0,0)
tools=[]
for j,clear in enumerate((0.10,0.15,0.20,0.25)):
 tools.append(cyl('CouponPegHole'+str(j),'{CarrierPeg}/2+'+str(clear),4.4,4+j*7,3,-0.2))
 tools.append(cyl('CouponBearingHole'+str(j),'{BearingBore}/2+'+str((j-1)*0.05),'{BearingDepth}',4+j*7,8,4,axis=(0,0,-1)))
coupon=cut('FitCoupon',coupon,compound('CouponTools',tools))
finish(coupon,'16 Fit coupon - carrier pegs and brass bearings','fdm',1,'Left to right: peg RADIAL clearances 0.10/0.15/0.20/0.25; bearing DIAMETERS 1.90/2.00/2.10/2.20 at default. Not an assembly part.')

D.recompute()
print('Native model built; checking component status',flush=True)
buildchecks=[]
for c in components:
 o=D.getObject(c['source_name']);s=o.Shape
 item={'name':o.Name,'valid':s.isValid(),'solids':len(s.Solids),'volume':s.Volume,'bbox':[s.BoundBox.XLength,s.BoundBox.YLength,s.BoundBox.ZLength],'state':o.State}
 buildchecks.append(item);print(item,flush=True)
for c in components:
 D.getObject(c['source_name']).ViewObject.ShapeColor=colours.get(c['role'],colours['resin'])
wheels.ViewObject.ShapeColor=colours['hardware']
for o in D.Objects:
 if hasattr(o,'ViewObject') and o.ViewObject:
  if hasattr(o.ViewObject,'Deviation'):o.ViewObject.Deviation=0.01
  if hasattr(o.ViewObject,'AngularDeflection'):o.ViewObject.AngularDeflection=2.0
  if hasattr(o.ViewObject,'LineWidth'):o.ViewObject.LineWidth=1.0
  o.Visibility=False
for o in Asm.Group:o.Visibility=True
H.Visibility=False;C.Visibility=False;Ref.Visibility=False;Exp.Visibility=False;Asm.Visibility=True
P.Visibility=False
G.activeDocument().activeView().viewAxonometric();G.activeDocument().activeView().fitAll()
D.recompute()
for c in components:D.getObject(c['source_name']).ViewObject.ShapeColor=colours.get(c['role'],colours['resin'])
wheels.ViewObject.ShapeColor=colours['hardware']
D.saveAs(str(ROOT/'CAD/TTA_TT077A_R01.FCStd'))
manifest={'model':'TTA_TT077A_R01','identity':'CAIB 55503, Frodingham 6 April 1991; TT077A Issue 2 family geometry','scale':'OO 1:76.2','units':'mm','datums':'X longitudinal, +X plain B end; A ladder end is -X. Y across vehicle; Z from railhead. Origin on track centre midway between axles.','runtime':A.Version(),'components':components,'occurrences':occurrences,'alias_cells':alias_cells,'parameter_tests':{'Wheelbase':['Underframe','PedestalSuspension'],'TankWall':['TankBarrel','TankEndCap'],'BearingBore':['BearingCarrier'],'JointClearance':['TankEndCap'],'ExplodeGap':[]},'display':{'deviation_percent':0.01,'angular_degrees':2},'export':{'linear_deflection_mm':0.005,'angular_degrees':2,'relative':False},'hardware_references':['BoughtWheelset'],'build_checks':buildchecks}
(ROOT/'evidence/components.json').write_text(json.dumps(manifest,indent=2))
(ROOT/'evidence/parameters.json').write_text(json.dumps([dict(name=n,value=v,units=u,evidence=e,range=r) for n,v,u,e,r in rows],indent=2))
# Actual physical source definitions, tessellated explicitly. Translate only in exports.
mesh_info=[]
for c in components:
 o=D.getObject(c['source_name']);s=o.Shape.copy();bb=s.BoundBox
 shift=A.Vector(-(bb.XMin+bb.XMax)/2,-(bb.YMin+bb.YMax)/2,-bb.ZMin)
 s.translate(shift)
 m=MeshPart.meshFromShape(Shape=s,LinearDeflection=0.005,AngularDeflection=math.radians(2),Relative=False)
 fn=ROOT/'STL'/(o.Name+'.stl');m.write(str(fn))
 m2=Mesh.Mesh(str(fn))
 mesh_info.append({'source':o.Name,'filename':fn.name,'triangles':m.CountFacets,'readback_triangles':m2.CountFacets,'closed':m2.isSolid(),'translation':[shift.x,shift.y,shift.z],'quantity':c['quantity']})
 # Unmodified definition STEP retains native geometric position; assembly STEP carries occurrences.
 s.exportStep(str(ROOT/'STEP'/(o.Name+'.step')))
 print('Exported',o.Name,m.CountFacets,flush=True)
assembly=[o.Shape for o in Asm.Group if hasattr(o,'Shape') and not o.Name.startswith('HW_')]
Part.makeCompound(assembly).exportStep(str(ROOT/'STEP/TTA_TT077A_Assembly.step'))
(ROOT/'evidence/mesh_export.json').write_text(json.dumps(mesh_info,indent=2))
# Export placed occurrence meshes for an exact-colour external renderer; no copy feeds the master.
preview=[]
for o in Asm.Group:
 if not hasattr(o,'Shape'):continue
 m=MeshPart.meshFromShape(Shape=o.Shape,LinearDeflection=0.015,AngularDeflection=math.radians(4),Relative=False)
 fn=ROOT/'evidence'/(o.Name+'.stl');m.write(str(fn))
 so=o.LinkedObject if hasattr(o,'LinkedObject') else o
 preview.append({'name':o.Name,'path':str(fn),'colour':list(so.ViewObject.ShapeColor[:3]),'source':so.Name,'explode':[x['explode_vector'] for x in occurrences if x['assembled']==o.Name][0] if any(x['assembled']==o.Name for x in occurrences) else [0,0,-1.0]})
(ROOT/'evidence/render_manifest.json').write_text(json.dumps(preview,indent=2))
print('BUILD_FINISHED',flush=True)
