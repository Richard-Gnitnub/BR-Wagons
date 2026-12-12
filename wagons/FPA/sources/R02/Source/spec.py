"""Shared declarative source for candidate CAD and FreeCAD native rebuild.
All units millimetres; X longitudinal, Y transverse, Z above railhead.
Each primitive dimension/position is an expression in named model parameters.
"""
import math
PARAMS={
 'LOB':11251/76.2, 'WB':6325/76.2, 'BufferProjection':6.,
 'FrameWidth':34.6,'FrameBottom':12.8,'FrameTop':15.4,
 'ContainerLength':120.,'ContainerWidth':32.,'ContainerHeight':26.,
 'ContainerSeat':17.,'Wall':0.85,'RibDepth':0.65,'RibWidth':0.85,
 'RibCount':20, 'ClampClearance':0.25,'LoadClearance':0.30,
 'BearingY':11.0,'BearingDiameter':2.1,'BearingDepth':2.2,
 'AxleZ':6.3,'WheelDiameter':12.6,'FlangeDiameter':14.2,'BackToBack':14.5,
 'WheelWidth':2.5,'AxleTipSpan':26.,'BufferY':11.5,'BufferZ':13.9,
 'WeightLength':48.,'WeightWidth':10.,'WeightDepth':2.4,
}
# Derived expressions are expanded recursively in both builders.
DERIVED={'FL':'LOB-2*BufferProjection','FW':'FrameWidth','CL':'ContainerLength','CW':'ContainerWidth','CH':'ContainerHeight','CZ':'ContainerSeat','SkinW':'CW-2*RibDepth','SkinL':'CL-2*RibDepth','IL':'SkinL-2*Wall','IW':'SkinW-2*Wall','LT':'IL-2*LoadClearance','LW':'IW-2*LoadClearance'}

def expanded(s):
 import re
 if not isinstance(s,str): return str(s)
 for _ in range(20):
  n=re.sub(r'\b[A-Za-z][A-Za-z0-9_]*\b',lambda m:'('+DERIVED[m.group()]+')' if m.group() in DERIVED else m.group(),s)
  if n==s:return n
  s=n
 raise ValueError(s)
def val(s,p=PARAMS):return float(eval(expanded(s),{'__builtins__':{}},p))
def B(label,x,y,z,dx,dy,dz,rot=0):return dict(kind='box',label=label,at=[x,y,z],dim=[dx,dy,dz],rot=rot)
def C(label,x,y,z,r,h,axis='z'):return dict(kind='cyl',label=label,at=[x,y,z],dim=[r,h],axis=axis)
def part(name,colour,process,add,cut=(),orient='z',ref=False):return dict(name=name,colour=colour,process=process,add=add,cut=list(cut),orient=orient,reference=ref)

def make_parts():
 p=[]; a=[]
 # Open frame: longitudinal solebars, central spine, transverse ties and two longitudinal container runners.
 for side in [-1,1]:
  y='-FW/2' if side==-1 else 'FW/2-2.4'
  a += [B('Solebar web','-FL/2',y,'FrameBottom','FL',2.4,'FrameTop-FrameBottom')]
  # Representative central deepening, bottom flange and rivet pads, not a dimensioned section.
  a += [B('Central reinforcing flange','-WB/2+3',y,'FrameBottom-0.55','WB-6',2.4,0.65)]
  ry='-CW/2+2.8' if side==-1 else 'CW/2-4.6'
  a += [B('Container runner','-CL/2-1.2',ry,'FrameTop-0.15','CL+2.4',1.8,'CZ-FrameTop+0.15')]
  for sx in [-1,1]:
   # Longitudinal end stops and side guides keep the removable box located.
   a += [B('Longitudinal stop','-CL/2-ClampClearance-0.9' if sx==-1 else 'CL/2+ClampClearance',ry,'CZ-0.2',0.9,1.8,1.3)]
   # Guides sit outside container, with nominal per-side gap.
   xx=f'{sx}*(CL/2-3)-1.5'
   yy='-CW/2-ClampClearance-0.65' if side==-1 else 'CW/2+ClampClearance'
   a += [B('Clamp base',xx,'-FW/2' if side==-1 else 'CW/2-4.6','FrameTop-0.15',3.0,'FW/2-CW/2+4.6','CZ-FrameTop+0.15'), B('Guide lug',xx,yy,'CZ-0.15',3.0,0.65,1.45)]
 for s in [-1,1]:
  a += [B('Headstock', '-FL/2' if s==-1 else 'FL/2-2.2','-FW/2','FrameBottom',2.2,'FW','FrameTop-FrameBottom')]
  a += [B('Axle crossmember',f'{s}*WB/2-1.5','-FW/2+0.15','FrameTop-1.4',3.0,'FW-0.3',1.4)]
  a += [B('End crossmember',f'{s}*(FL/2-12)-0.8','-FW/2+0.15','FrameTop-1.4',1.6,'FW-0.3',1.4)]
 # Two middle ties avoid filling the wagon with a fictional deck.
 for xx in ['-WeightLength/2-1','WeightLength/2-1']:
  a += [B('Weight crossmember',xx,'-FW/2+0.15','FrameBottom',2,'FW-0.3','FrameTop-FrameBottom')]
 a += [B('Central spine','-FL/2+1.8',-3.6,'FrameTop-1.4','FL-3.6',7.2,1.4)]
 # Open-top pocket, cut from the frame; a small metal strip sits below the container.
 a += [B('Weight pocket outer','-WeightLength/2-1','-WeightWidth/2-1','FrameBottom','WeightLength+2','WeightWidth+2','CZ-FrameBottom-0.2')]
 cuts=[B('Weight recess','-WeightLength/2','-WeightWidth/2','CZ-0.2-WeightDepth','WeightLength','WeightWidth','WeightDepth+0.4')]
 for sx in [-1,1]:
  for sy in [-1,1]:
   cuts += [C('Buffer locating socket',f'{sx}*(FL/2+0.2)',f'{sy}*BufferY','BufferZ',0.8,1.75,'-x' if sx==1 else 'x')]
 p.append(part('SAA_FPA_frame',(0.21,0.23,0.24),'FDM',a,cuts))
 # Two one-piece provisional sideframe assemblies. Bearing recesses are blind from inner face.
 for side,tag in [(-1,'A'),(1,'B')]:
  inner='-BearingY-2.8' if side==-1 else 'BearingY'
  outer='-BearingY-2.8' if side==-1 else 'BearingY+2.8-0.4'
  beam_y='-FW/2+0.2' if side==-1 else 'BearingY'
  beam_d='FW/2-BearingY-0.2'
  a=[B('Attachment rail','-WB/2-9',beam_y,'FrameBottom-1.65','WB+18',beam_d,1.65)]
  cuts=[B('Solebar flange relief','-WB/2+3-0.15','-FW/2-0.1','FrameBottom-0.65','WB-6+0.30','FW+0.2',0.75)]
  for s in [-1,1]:
   x=f'{s}*WB/2'
   a += [B('Axlebox',x+'-2.0',inner,'AxleZ-2.0',4.0,2.8,4.2), B('Axlebox roof',x+'-1.35',inner,'AxleZ+1.9',2.7,2.8,'FrameBottom-AxleZ-2.7')]
   # Stacked leaf springs plus vertical buckle. Outer spring face visible.
   for k,ln in enumerate([11.4,10.4,9.3,8.1,6.9]):
    a += [B('Leaf spring '+str(k+1),x+f'-{ln/2}',inner,'AxleZ+2.05+'+str(k*0.34),ln,2.8,0.40)]
   a += [B('Spring buckle',x+'-0.65',inner,'AxleZ+1.75',1.3,2.8,2.2)]
   # Link hangers, simplified verticals and diagonal links (candidate only).
   for ss in [-1,1]:
    a += [B('Spring hanger',x+f'+({ss}*5.0)-0.55',inner,'AxleZ+2.15',1.1,2.8,'FrameBottom-AxleZ-2.8')]
   a += [C('Axlebox cover',x,'-BearingY-2.5' if side==-1 else 'BearingY+2.5','AxleZ',1.40,0.55,'-y' if side==-1 else 'y')]
   # Cut from the inside to accept purchased bearings. Hardware not selected.
   cuts += [C('Blind bearing seat',x,'-BearingY+0.1' if side==-1 else 'BearingY-0.1','AxleZ','BearingDiameter/2','BearingDepth+0.1','-y' if side==-1 else 'y')]
  p.append(part('Suspension_'+tag,(0.25,0.25,0.24),'Resin',a,cuts,'-y' if side==-1 else 'y'))
 # Buffers, separately printed detail; exact style and projection remain unverified.
 for sx in [-1,1]:
  for sy in [-1,1]:
   x=f'{sx}*FL/2'; axis='x' if sx==1 else '-x'; yy=f'{sy}*BufferY'
   a=[C('Buffer locating pin',f'{sx}*(FL/2+0.15)',yy,'BufferZ',0.65,1.35,'-x' if sx==1 else 'x'), C('Buffer stock',x,yy,'BufferZ',1.55,'BufferProjection-2.0',axis),C('Buffer shank',f'{sx}*(FL/2+BufferProjection-2.2)',yy,'BufferZ',0.9,1.7,axis),C('Buffer head',f'{sx}*(FL/2+BufferProjection-0.75)',yy,'BufferZ',2.25,0.75,axis)]
   p.append(part('Buffer_'+('R' if sx==1 else 'L')+('B' if sy==1 else 'A'),(0.19,0.20,0.20),'Resin',a,orient=axis))
 # Separate underfloor air brake representation. Do not imply the actual rigging route.
 a=[B('Mounting plate',-11,-4,'FrameBottom-0.65',22,8,0.65),C('Air reservoir',-10,-2.6,'FrameBottom-2.1',1.5,10,'x'),C('Brake cylinder',2,1.0,'FrameBottom-1.9',1.35,6,'x'),B('Brake cylinder bracket',2,-0.4,'FrameBottom-2.1',5,2.8,1.5),B('Reservoir bracket',-7,-3.7,'FrameBottom-2.2',2,2.2,1.7),B('Lever',7,0.5,'FrameBottom-2.6',4,1,0.65),B('Lever connection',7,0.5,'FrameBottom-2.3',1.4,1,1.7)]
 p.append(part('Air_brake_module',(0.29,0.29,0.28),'Resin',a,orient='-z'))
 # Container shell: internal open cavity, full height ribs, framing, corner posts and end ladder.
 a=[B('Open shell outer','-SkinL/2','-SkinW/2','CZ','SkinL','SkinW','CH')]
 cuts=[B('Open interior','-IL/2','-IW/2','CZ+Wall','IL','IW','CH-Wall+0.2')]
 for sy in [-1,1]:
  y='-CW/2' if sy==-1 else 'SkinW/2-0.12'
  for i in range(PARAMS['RibCount']):
   # count is a build-time setting; changing count requires rebuilding the macro.
   x=f'-CL/2+4+(CL-8)*{i}/({PARAMS["RibCount"]}-1)-RibWidth/2'
   a += [B('Side rib',x,y,'CZ+0.85','RibWidth','RibDepth+0.12','CH-1.7')]
  for z in ['CZ','CZ+CH-0.9']:
   a += [B('Longitudinal rim','-CL/2',y,z,'CL','RibDepth+0.12',0.9)]
  # decal face on rib field intentionally omitted; use separate decals after photo verification.
 for sx in [-1,1]:
  x='-CL/2' if sx==-1 else 'SkinL/2-0.12'
  for z in ['CZ','CZ+CH-0.9']:
   a += [B('End rim',x,'-CW/2',z,'RibDepth+0.12','CW',0.9)]
  for yy in ['-CW/2','CW/2-1.25']:
   a += [B('Corner post', '-CL/2' if sx==-1 else 'CL/2-1.25',yy,'CZ',1.25,1.25,'CH')]
  for sy in [-1,1]:
   for zz in ['CZ+0.62','CZ+CH-0.62']:
    cuts += [C('Corner casting recess',f'{sx}*(CL/2-0.62)',f'{sy}*(CW/2+0.05)',zz,0.32,0.40,'-y' if sy==1 else 'y')]
  for i in [-1,0,1]:
   a += [B('End rib',x,f'{i}*CW/4-RibWidth/2','CZ+0.8','RibDepth+0.12','RibWidth','CH-1.6')]
 # Family photograph supports ladder at side end; opposite end not established.
 for z in [4.5,9.0,13.5,18.0,22.5]:
  a += [B('Ladder rung','-CL/2+0.9','-CW/2',f'CZ+{z}',3.5,'RibDepth+0.15',0.45)]
 p.append(part('Russell_container_shell_regular_rib_candidate',(0.53,0.55,0.53),'Resin',a,cuts))
 # Removable coal carrier tray: textured coal to be applied to the carrier, not a fabricated discharge mechanism.
 a=[B('Load carrier','-LT/2','-LW/2','CZ+CH-4.6','LT','LW',1.2)]
 for i in [-1,1]:
  a += [B('Underside support',f'{i}*LT/4-0.65','-LW/2','CZ+Wall+0.15',1.3,'LW','CH-4.6-Wall')]
 p.append(part('Coal_load_carrier',(0.12,0.13,0.14),'FDM',a,orient='-z'))
 # Purchased wheelsets are envelope solids, excluded from all manufacturing exports.
 for sx in [-1,1]:
  x=f'{sx}*WB/2'; a=[C('Axle envelope',x,'-AxleTipSpan/2','AxleZ',0.9,'AxleTipSpan','y')]
  for sy in [-1,1]:
   y='-BackToBack/2-WheelWidth' if sy==-1 else 'BackToBack/2'
   a += [C('Tread envelope',x,y,'AxleZ','WheelDiameter/2','WheelWidth','y'), C('Flange envelope',x,'-BackToBack/2-0.6' if sy==-1 else 'BackToBack/2','AxleZ','FlangeDiameter/2',0.6,'y')]
  p.append(part('Wheelset_'+str((sx+3)//2),(0.26,0.28,0.30),'Purchased reference',a,ref=True))
 return p
PARTS=make_parts()
CONFIGS={'Empty_wagon':[p['name'] for p in PARTS if not p['name'].startswith(('Russell','Coal'))], 'Empty_container':[p['name'] for p in PARTS if not p['name'].startswith('Coal')], 'Loaded_carrier':[p['name'] for p in PARTS]}
