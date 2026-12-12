"""HAA hopper R01: native, self-contained FreeCAD reconstruction.
Run /usr/bin/python3 build_haa.py. Ordinary editing needs only the saved FCStd.
Prototype controls are separated from resin allowances. No Python feature proxies.
"""
import sys, os, math, json, time
from pathlib import Path
sys.path.append('/usr/lib/freecad-python3/lib')
import FreeCAD as App, Part, Sketcher, Mesh
from FreeCAD import Vector as V

ROOT=Path(__file__).resolve().parent.parent
OUT=Path(os.environ.get('HAA_OUTPUT_DIR',str(ROOT/'output'/'HAA_Hopper_R01'))).resolve()
OUT.mkdir(parents=True,exist_ok=True)
doc=App.newDocument('HAA_Hopper_R01')
P=doc.addObject('Spreadsheet::Sheet','Parameters')
rows=[
 ('Scale','76.2','OO scale denominator; model in mm'),
 ('HeadstockLength','105 mm','26 ft 3 in; dimensional research paper'),
 ('Wheelbase','73 mm','18 ft 3 in; dimensional research paper'),
 ('LengthOverBuffers','118.6666667 mm','29 ft 8 in; museum and operator corroboration'),
 ('BodyLength','100 mm','Photogrammetric estimate; about +/-2 mm'),
 ('BodyWidth','33.5 mm','Source mesh cross-section + photo proportion; +/-1 mm'),
 ('TopZ','42.5 mm','Rail-to-rim photo estimate; about +/-2 mm'),
 ('BeltZ','26 mm','Photo estimate, about +/-1.5 mm'),
 ('EndSlope','60 deg','Operator technical comparison; to horizontal'),
 ('BeltLength','=B5-2*(B7-B8)/tan(B9)','Derived from straight end slope'),
 ('CornerFold','13 mm','Photo-led lower corner fold along X; about +/-2 mm'),
 ('CornerDepth','8 mm','Lower corner fold across Y; modelling licence'),
 ('TopCorner','0.8 mm','Small folded top corner, modelling licence'),
 ('Wall','0.8 mm','Profile offset allowance; normal slope thickness is smaller'),
 ('ChuteBottomZ','10.2 mm','Photograph inferred'),
 ('ChuteLength','18 mm','Three discharge throats; inferred'),
 ('ChuteWidth','12.5 mm','Discharge throat width, inferred'),
 ('FrameTop','16 mm','Rail datum; photograph inferred'),
 ('FrameDepth','3 mm','Structural solebar depth'),
 ('FrameHalfWidth','14.0 mm','Solebar outer face'),
 ('FrameWeb','0.85 mm','Printable structural web'),
 ('FitClearance','0.15 mm','Per-side rectangular tab/socket clearance'),
 ('TabLength','3 mm','Body/chassis locator length X'),
 ('TabWidth','2 mm','Body/chassis locator width Y'),
 ('TabDepth','1.2 mm','Body/chassis locator depth'),
 ('BodyFootX','50 mm','Photo-led end-stay feet; about +/-1.5 mm'),
 ('BodyFootY','7.8 mm','Four end-stay feet, Y from centre'),
 ('StayAttachFraction','0.24','End stay joins lower quarter of upper end panel'),
 ('AxleZ','6.25 mm','12.5 mm nominal bought wheel diameter'),
 ('BearingY','13.6 mm','Provisional bearing location, not qualified'),
 ('AxleBore','2.05 mm','Provisional bearing seat, measure selected hardware'),
 ('SpringLeaf','0.23 mm','Resin leaf separation/section control'),
 ('RivetDiameter','0.26 mm','Visible fixing diameter allowance'),
 ('RivetRelief','0.12 mm','Relief above side sheet'),
 ('GrabDiameter','0.35 mm','Resin grab; metal wire alternative'),
 ('BrakeLeverThickness','0.70 mm','Separate fixed handbrake lever; resin allowance'),
 ('BufferSpacing','22.333333 mm','5 ft 7 in buffer centres; provisional'),
 ('BufferZ','13.8 mm','Nominal buffer datum, confirm running chassis'),
 ('BufferHeadDiameter','5.2 mm','Photo inferred'),
 ('ExplodeGap','16 mm','Presentation only'),
]
P.set('A1','CONTROL');P.set('B1','VALUE');P.set('C1','BASIS / MEANING')
for row,(alias,value,note) in enumerate(rows,2):
    # Derived cell uses named aliases below, avoiding fragile row references.
    if alias=='BeltLength':value='=BodyLength-2*(TopZ-BeltZ)/tan(EndSlope)'
    P.set('A'+str(row),alias);P.set('B'+str(row),value);P.setAlias('B'+str(row),alias);P.set('C'+str(row),note)
P.setColumnWidth('A',190);P.setColumnWidth('B',120);P.setColumnWidth('C',480)
doc.recompute()
feature_root=doc.addObject('App::DocumentObjectGroup','Native_Construction')
components=[];groups={}

def log(s):print(s,flush=True)
def val(e):
    if isinstance(e,(float,int)):return float(e)
    q=P.evalExpression(e);return float(q.Value if hasattr(q,'Value') else q)
def ex(o,k,e):
    if isinstance(e,(int,float)):setattr(o,k,e)
    else:o.setExpression(k,str(e))
def group(name):
    g=doc.addObject('App::DocumentObjectGroup',name);feature_root.addObject(g);groups[name]=g;return g
G=None
def add(typ,name):
    o=doc.addObject(typ,name)
    if G:G.addObject(o)
    return o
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
def cone(n,r1,r2,h,x,y,z,axis=(0,0,1)):
    o=add('Part::Cone',n)
    for k,e in [('Radius1',r1),('Radius2',r2),('Height',h)]:ex(o,k,e)
    o.Placement.Rotation=App.Rotation(V(0,0,1),V(*axis));place(o,x,y,z);return o
def fuse(n,parts):
    o=add('Part::MultiFuse',n);o.Shapes=parts;o.Refine=True;return o
def cut(n,a,b):
    o=add('Part::Cut',n);o.Base=a;o.Tool=b;o.Refine=True;return o
def poly(n,pts,z=0,plane='XY',offset=0):
    """Closed, fully dimensionally constrained native sketch; each vertex driven."""
    o=add('Sketcher::SketchObject',n)
    for i,p in enumerate(pts):
        q=pts[(i+1)%len(pts)]
        o.addGeometry(Part.LineSegment(V(val(p[0]),val(p[1]),0),V(val(q[0]),val(q[1]),0)),False)
    for i in range(len(pts)):
        o.addConstraint(Sketcher.Constraint('Coincident',i,2,(i+1)%len(pts),1))
        for j,(kind,axis) in enumerate([('DistanceX','U'),('DistanceY','V')]):
            e=pts[i][j];c=o.addConstraint(Sketcher.Constraint(kind,i,1,val(e)))
            o.renameConstraint(c,axis+str(i))
            if isinstance(e,str):o.setExpression('Constraints.'+axis+str(i),e)
    if plane=='XZ':
        o.Placement.Rotation=App.Rotation(V(1,0,0),90);place(o,0,offset,0)
    elif plane=='YZ':
        o.Placement.Rotation=App.Rotation(V(0,0,1),V(1,0,0));place(o,offset,0,0)
    else:place(o,0,0,z)
    return o
def octagon(n,L,W,C,z,dx='0 mm',dy='0 mm',D=None):
    a='('+str(L)+')/2';b='('+str(W)+')/2';c='('+str(C)+')'
    d='('+str(D if D is not None else C)+')'
    pts=[(f'{dx}+{a}-{c}',f'{dy}+{b}'),(f'{dx}-{a}+{c}',f'{dy}+{b}'),
         (f'{dx}-{a}',f'{dy}+{b}-{d}'),(f'{dx}-{a}',f'{dy}-{b}+{d}'),
         (f'{dx}-{a}+{c}',f'{dy}-{b}'),(f'{dx}+{a}-{c}',f'{dy}-{b}'),
         (f'{dx}+{a}',f'{dy}-{b}+{d}'),(f'{dx}+{a}',f'{dy}+{b}-{d}')]
    return poly(n,pts,z)
def loft(n,ss):
    o=add('Part::Loft',n);o.Sections=ss;o.Solid=True;o.Ruled=True;o.Closed=False
    return o
def extrude(n,s,d,normal=None):
    o=add('Part::Extrusion',n);o.Base=s;o.DirMode='Normal';o.Solid=True;ex(o,'LengthFwd',d)
    return o
def xzbeam(n,pts,y,width):return extrude(n,poly(n+'_Profile',pts,plane='XZ',offset=y),width)
def finish(o,label,color,printable=True,explode=(0,0,0)):
    o.Label=label;components.append({'name':o.Name,'label':label,'print':printable,'preview':True,'color':color,'explode':explode})
    return o

# Upper shell. Folded corners grow into the conspicuous triangular cheek panels.
log('Building hopper parent geometry')
G=group('Hopper_Profiles_and_Sheetwork')
lower=octagon('Upper_Belt_Outer','Parameters.BeltLength','Parameters.BodyWidth','Parameters.CornerFold','Parameters.BeltZ',D='Parameters.CornerDepth')
upper=octagon('Upper_Rim_Outer','Parameters.BodyLength','Parameters.BodyWidth','Parameters.TopCorner','Parameters.TopZ')
upper_solid=loft('Upper_Hopper_Envelope',[lower,upper])
innerlower=octagon('Upper_Belt_Inner','Parameters.BeltLength-2*Parameters.Wall','Parameters.BodyWidth-2*Parameters.Wall','Parameters.CornerFold-Parameters.Wall/2','Parameters.BeltZ-0.15 mm',D='Parameters.CornerDepth-Parameters.Wall/2')
innerupper=octagon('Upper_Rim_Inner','Parameters.BodyLength-2*Parameters.Wall+0.6 mm','Parameters.BodyWidth-2*Parameters.Wall','Parameters.TopCorner/2','Parameters.TopZ+0.6 mm')
uppervoid=loft('Upper_Hopper_Interior',[innerlower,innerupper])
shell=cut('Upper_Sheet_Shell',upper_solid,uppervoid)
bodyparts=[shell]
for i in (-1,0,1):
    c=f'{i}*Parameters.BeltLength/3'
    # Three independently shaped discharge chutes with through-access throats.
    bottomc=f'{i}*(Parameters.BeltLength/3-4 mm)'
    a=octagon(f'Chute_{i+2}_Outer_Bottom','Parameters.ChuteLength','Parameters.ChuteWidth','0.8 mm','Parameters.ChuteBottomZ',bottomc)
    b=octagon(f'Chute_{i+2}_Outer_Top','Parameters.BeltLength/3+0.12 mm','Parameters.BodyWidth','0.8 mm','Parameters.BeltZ+0.05 mm',c)
    so=loft(f'Chute_{i+2}_Envelope',[a,b])
    ai=octagon(f'Chute_{i+2}_Inner_Bottom','Parameters.ChuteLength-2*Parameters.Wall','Parameters.ChuteWidth-2*Parameters.Wall','0.4 mm','Parameters.ChuteBottomZ-0.2 mm',bottomc)
    bi=octagon(f'Chute_{i+2}_Inner_Top','Parameters.BeltLength/3-2*Parameters.Wall','Parameters.BodyWidth-2*Parameters.Wall','0.4 mm','Parameters.BeltZ+0.2 mm',c)
    vi=loft(f'Chute_{i+2}_Interior',[ai,bi])
    bodyparts.append(cut(f'Chute_{i+2}_Thin_Shell',so,vi))
# Upper sheet must clear the three chute walls that otherwise rise through its corners.
lower_shell=fuse('Three_Discharge_Chutes',bodyparts[1:])
bodyparts=bodyparts[:1]+[lower_shell]
# Top angle: exact native polygon ring, modest section for handling.
rt=extrude('Rim_Outer_Angle',octagon('Rim_Outer_Profile','Parameters.BodyLength+0.8 mm','Parameters.BodyWidth+0.8 mm','Parameters.TopCorner+0.4 mm','Parameters.TopZ-0.3 mm'),'0.6 mm')
rv=extrude('Rim_Opening',octagon('Rim_Clear_Profile','Parameters.BodyLength-2*Parameters.Wall','Parameters.BodyWidth-2*Parameters.Wall','0.4 mm','Parameters.TopZ-0.5 mm'),'1.0 mm')
bodyparts.append(cut('Top_Capping_Angle',rt,rv))
# Three narrow transverse ties retained as an inferred, separately editable feature.
for i,f in enumerate((-0.25,0,0.25),1):
    bodyparts.append(box('Top_Tie_'+str(i),'0.8 mm','Parameters.BodyWidth-Parameters.Wall','0.75 mm',f'{f}*Parameters.BodyLength-0.4 mm','-Parameters.BodyWidth/2+Parameters.Wall/2','Parameters.TopZ-1.2 mm'))
# Belt/cradle integrated into the physical hopper. Independent named native features.
bl=extrude('Belt_Outer',octagon('Belt_Outer_Profile','Parameters.BeltLength+1.5 mm','Parameters.BodyWidth+1.5 mm','Parameters.CornerFold','Parameters.BeltZ-1.4 mm',D='Parameters.CornerDepth'),'1.8 mm')
bv=extrude('Belt_Inner',octagon('Belt_Inner_Profile','Parameters.BeltLength-0.9 mm','Parameters.BodyWidth-0.9 mm','Parameters.CornerFold-0.3 mm','Parameters.BeltZ-1.6 mm',D='Parameters.CornerDepth-0.3 mm'),'2.3 mm')
bodyparts.append(cut('Cradle_Perimeter_Belt',bl,bv))
# Lower reinforcing straps track each chute's slope and join the belt.
for sy in (-1,1):
    for k in (-2,-1,1,2):
        x=f'{k}*Parameters.BeltLength/6'
        # YZ plane is implemented as a loft between small native rectangular sections.
        lowy=f'{sy}*(Parameters.ChuteWidth/2+(Parameters.BodyWidth-Parameters.ChuteWidth)/2*(Parameters.FrameTop-Parameters.ChuteBottomZ)/(Parameters.BeltZ+0.05 mm-Parameters.ChuteBottomZ)+0.20 mm)'
        highy=f'{sy}*(Parameters.BodyWidth/2+0.20 mm)'
        riblo=poly(f'Lower_Strap_{sy}_{k}_Low',[(f'{x}-0.5 mm',f'{lowy}-0.5 mm'),(f'{x}+0.5 mm',f'{lowy}-0.5 mm'),(f'{x}+0.5 mm',f'{lowy}+0.5 mm'),(f'{x}-0.5 mm',f'{lowy}+0.5 mm')],'Parameters.FrameTop')
        ribhi=poly(f'Lower_Strap_{sy}_{k}_High',[(f'{x}-0.5 mm',f'{highy}-0.55 mm'),(f'{x}+0.5 mm',f'{highy}-0.55 mm'),(f'{x}+0.5 mm',f'{highy}+0.55 mm'),(f'{x}-0.5 mm',f'{highy}+0.55 mm')],'Parameters.BeltZ')
        bodyparts.append(loft(f'Lower_Strapping_{sy}_{k}',[riblo,ribhi]))
# End channels, horizontal tie, diagonal stays and underside locating tabs.
for sx in (-1,1):
    endx=f'{sx}*(Parameters.BeltLength/2)'
    midx=f'{sx}*(Parameters.BeltLength/2+(Parameters.TopZ-Parameters.BeltZ)*Parameters.StayAttachFraction/tan(Parameters.EndSlope))'
    for sy in (-1,1):
        y=f'{sy}*Parameters.BodyFootY+0.9 mm'
        # Strip on the sloping hopper end; X thickness is deliberate resin allowance.
        bodyparts.append(xzbeam(f'End_Channel_{sx}_{sy}',[(f'{endx}-{0.4*sx} mm','Parameters.BeltZ-0.7 mm'),(f'{endx}+{0.8*sx} mm','Parameters.BeltZ-0.7 mm'),(f'{sx}*Parameters.BodyLength/2+{0.4*sx} mm','Parameters.TopZ-0.3 mm'),(f'{sx}*Parameters.BodyLength/2-{0.8*sx} mm','Parameters.TopZ-0.3 mm')],y,'1.8 mm'))
        bodyparts.append(xzbeam(f'Diagonal_End_Stay_{sx}_{sy}',[(f'{sx}*Parameters.BodyFootX-0.65 mm','Parameters.FrameTop'),(f'{sx}*Parameters.BodyFootX+0.65 mm','Parameters.FrameTop'),(f'{midx}+0.65 mm','Parameters.BeltZ+Parameters.StayAttachFraction*(Parameters.TopZ-Parameters.BeltZ)'),(f'{midx}-0.65 mm','Parameters.BeltZ+Parameters.StayAttachFraction*(Parameters.TopZ-Parameters.BeltZ)')],y,'1.8 mm'))
        bodyparts.append(box(f'Stay_Foot_{sx}_{sy}','4.0 mm','3.2 mm','0.8 mm',f'{sx}*Parameters.BodyFootX-2.0 mm',f'{sy}*Parameters.BodyFootY-1.6 mm','Parameters.FrameTop'))
        bodyparts.append(box(f'Body_Locating_Tab_{sx}_{sy}','Parameters.TabLength','Parameters.TabWidth','Parameters.TabDepth+0.4 mm',f'{sx}*Parameters.BodyFootX-Parameters.TabLength/2',f'{sy}*Parameters.BodyFootY-Parameters.TabWidth/2','Parameters.FrameTop-Parameters.TabDepth'))
    bodyparts.append(box(f'End_Horizontal_Tie_{sx}','1.2 mm','2*Parameters.BodyFootY+2 mm','0.9 mm',f'{midx}-0.6 mm','-Parameters.BodyFootY-1 mm','Parameters.BeltZ+Parameters.StayAttachFraction*(Parameters.TopZ-Parameters.BeltZ)-0.5 mm'))
primary_hopper=fuse('Primary_Hopper_Fusion',bodyparts)
doc.recompute()
bodyparts=[primary_hopper]
log('Adding photo-led sheet seams and fine fixings')
# Raised lap strips and fine circular heads on both sides. Local positions are inferred.
for sy in (-1,1):
    for j,f in enumerate((-0.30,-0.18,-0.06,0.06,0.18,0.30)):
        z0='Parameters.BeltZ+0.2 mm' if abs(f)<0.25 else 'Parameters.BeltZ+4.0 mm'
        bodyparts.append(box(f'Sheet_Lap_{sy}_{j}','0.18 mm','0.13 mm',f'Parameters.TopZ-0.6 mm-({z0})',f'{f}*Parameters.BodyLength-0.09 mm',f'{sy}*Parameters.BodyWidth/2'+('-0.03 mm' if sy>0 else '-0.10 mm'),z0))
        for k in range(12):
            z=f'({z0})+({k}+0.5)*(Parameters.TopZ-1 mm-({z0}))/12'
            bodyparts.append(cyl(f'Side_Rivet_{sy}_{j}_{k}','Parameters.RivetDiameter/2','Parameters.RivetRelief+0.10 mm',f'{f}*Parameters.BodyLength',f'{sy}*(Parameters.BodyWidth/2-0.10 mm)',z,(0,sy,0)))
    for k in range(47):
        x=f'(-0.46+{k}/50)*Parameters.BodyLength'
        bodyparts.append(cyl(f'Rim_Fixing_{sy}_{k}','Parameters.RivetDiameter/2','Parameters.RivetRelief+0.10 mm',x,f'{sy}*(Parameters.BodyWidth/2-0.10 mm)','Parameters.TopZ-0.9 mm',(0,sy,0)))
hopper=finish(fuse('Hopper_and_Cradle',bodyparts),'01 Hopper, three chutes and cradle',[0.67,0.69,0.68],True,(0,0,1.9))
doc.recompute();log('Hopper recomputed: '+str(len(hopper.Shape.Solids))+' solids')

# Native folded channel underframe. End platforms remain open at coupling centre.
G=group('Underframe_Native_Features');frame=[]
for sy in (-1,1):
    y=f'{sy}*Parameters.FrameHalfWidth'+('-Parameters.FrameWeb' if sy>0 else '')
    frame.append(box(f'Solebar_Web_{sy}','Parameters.HeadstockLength','Parameters.FrameWeb','Parameters.FrameDepth','-Parameters.HeadstockLength/2',y,'Parameters.FrameTop-Parameters.FrameDepth'))
    for zz in ['Parameters.FrameTop-0.5 mm','Parameters.FrameTop-Parameters.FrameDepth']:
        frame.append(box(f'Solebar_Flange_{sy}_{len(frame)}','Parameters.HeadstockLength','2.2 mm','0.5 mm','-Parameters.HeadstockLength/2',f'{sy}*Parameters.FrameHalfWidth'+('-2.2 mm' if sy>0 else ''),zz))
for sx in (-1,1):
    frame.append(box(f'Headstock_{sx}','1.5 mm','2*Parameters.FrameHalfWidth','Parameters.FrameDepth',f'{sx}*Parameters.HeadstockLength/2'+('-1.5 mm' if sx>0 else ''),'-Parameters.FrameHalfWidth','Parameters.FrameTop-Parameters.FrameDepth'))
    frame.append(box(f'End_Deck_{sx}','14.5 mm','2*Parameters.FrameHalfWidth','2.4 mm',f'{sx}*Parameters.HeadstockLength/2'+('-14.5 mm' if sx>0 else ''),'-Parameters.FrameHalfWidth','Parameters.FrameTop-2.4 mm'))
    # Central drawgear mounting bridge and prototype-style hook aperture.
    frame.append(box(f'Drawgear_Bridge_{sx}','7 mm','7 mm','1.6 mm',f'{sx}*(Parameters.HeadstockLength/2-7 mm)'+('-3.5 mm' if sx>0 else '-3.5 mm'),'-3.5 mm','Parameters.FrameTop-3.8 mm'))
for i,xf in enumerate((-0.15,0.15)):
    frame.append(box('Chute_Separator_Crossmember_'+str(i),'1.6 mm','2*Parameters.FrameHalfWidth','1.5 mm',f'{xf}*Parameters.BeltLength-0.8 mm','-Parameters.FrameHalfWidth','Parameters.FrameTop-1.5 mm'))
framebase=fuse('Welded_Channel_Frame',frame)
holes=[]
for sx in (-1,1):
    for sy in (-1,1):
        holes.append(box(f'Body_Socket_{sx}_{sy}','Parameters.TabLength+2*Parameters.FitClearance','Parameters.TabWidth+2*Parameters.FitClearance','Parameters.TabDepth+0.2 mm',f'{sx}*Parameters.BodyFootX-Parameters.TabLength/2-Parameters.FitClearance',f'{sy}*Parameters.BodyFootY-Parameters.TabWidth/2-Parameters.FitClearance','Parameters.FrameTop-Parameters.TabDepth-0.1 mm'))
    holes.append(box(f'Draw_Hook_Slot_{sx}','4 mm','1.4 mm','2 mm',f'{sx}*Parameters.HeadstockLength/2-2 mm','-0.7 mm','Parameters.BufferZ-1 mm'))
chassis=finish(cut('Chassis',framebase,fuse('Frame_Apertures',holes)),'02 Chassis with clearance-controlled sockets',[0.14,0.16,0.16],True,(0,0,0))
doc.recompute();log('Chassis recomputed')

# Three closed-position door cassettes. Removable for access and resin drainage.
G=group('Discharge_Doors')
for i in (-1,0,1):
    c=f'{i}*(Parameters.BeltLength/3-4 mm)';parts=[]
    plate=box(f'Door_Plate_{i}','Parameters.ChuteLength+1.0 mm','Parameters.ChuteWidth+0.7 mm','0.8 mm',f'{c}-Parameters.ChuteLength/2-0.5 mm','-Parameters.ChuteWidth/2-0.35 mm','Parameters.ChuteBottomZ-0.8 mm')
    parts.append(plate)
    for sy in (-1,1):
        parts.append(box(f'Door_Long_Rim_{i}_{sy}','Parameters.ChuteLength+1 mm','0.65 mm','0.65 mm',f'{c}-Parameters.ChuteLength/2-0.5 mm',f'{sy}*(Parameters.ChuteWidth/2)-0.325 mm','Parameters.ChuteBottomZ-1.35 mm'))
    for sx in (-1,1):
        parts.append(box(f'Door_Cross_Rim_{i}_{sx}','0.65 mm','Parameters.ChuteWidth+0.7 mm','0.65 mm',f'{c}+{sx}*(Parameters.ChuteLength/2)-0.325 mm','-Parameters.ChuteWidth/2-0.35 mm','Parameters.ChuteBottomZ-1.35 mm'))
    parts.append(cyl(f'Door_Hinge_{i}','0.45 mm','Parameters.ChuteLength+1 mm',f'{c}-Parameters.ChuteLength/2-0.5 mm','Parameters.ChuteWidth/2','Parameters.ChuteBottomZ-0.6 mm',(1,0,0)))
    finish(fuse('Discharge_Door_'+str(i+2),parts),f'{i+4:02d} Discharge door {i+2}',[0.27,0.25,0.23],True,(0,0,-1.0-0.25*(i+1)))
doc.recompute()

# Four fixed buffers; their pins and flanges belong to the buffer definition.
G=group('Buffer_Components')
for sx in (-1,1):
    for sy in (-1,1):
        x=f'{sx}*Parameters.HeadstockLength/2';y=f'{sy}*Parameters.BufferSpacing/2';z='Parameters.BufferZ'
        parts=[box(f'Buffer_Plate_{sx}_{sy}','0.55 mm','3.7 mm','3.7 mm',x if sx>0 else x+'-0.55 mm',y+'-1.85 mm',z+'-1.85 mm')]
        parts.append(cyl(f'Buffer_Housing_{sx}_{sy}','1.25 mm','3.6 mm',x,y,z,(sx,0,0)))
        parts.append(cone(f'Buffer_Taper_{sx}_{sy}','1.25 mm','0.85 mm','0.8 mm',x+f'+{sx}*3.1 mm',y,z,(sx,0,0)))
        parts.append(cyl(f'Buffer_Shank_{sx}_{sy}','0.68 mm','(Parameters.LengthOverBuffers-Parameters.HeadstockLength)/2-0.45 mm',x,y,z,(sx,0,0)))
        parts.append(cyl(f'Buffer_Head_{sx}_{sy}','Parameters.BufferHeadDiameter/2','0.45 mm',f'{sx}*(Parameters.LengthOverBuffers/2-0.45 mm)',y,z,(sx,0,0)))
        for by in (-1,1):
            for bz in (-1,1):parts.append(cyl(f'Buffer_Bolt_{sx}_{sy}_{by}_{bz}','0.18 mm','0.22 mm',x+f'+{sx}*0.5 mm',y+f'+{by}*1.45 mm',z+f'+{bz}*1.45 mm',(sx,0,0)))
        finish(fuse(f'Buffer_{sx}_{sy}',parts),f'Buffer {sx:+d}/{sy:+d}',[0.24,0.25,0.24],True,(sx*1.0,sy*0.35,0))

# External longitudinal door operating gear, asymmetric visible covers, bracing.
G=group('Door_Operating_Gear')
for sy in (-1,1):
    parts=[];y=f'{sy}*(Parameters.FrameHalfWidth+0.30 mm)'
    parts.append(cyl(f'Operating_Rod_{sy}','0.30 mm','Parameters.HeadstockLength-12 mm','-Parameters.HeadstockLength/2+6 mm',y,'Parameters.FrameTop-0.9 mm',(1,0,0)))
    for j,x in enumerate((-43,-16,11,38)):
        # Tabs meet outer solebar face at a plane, providing a glue land.
        parts.append(box(f'Rod_Mount_{sy}_{j}','1.2 mm','0.65 mm','1.7 mm',x-0.6,'Parameters.FrameHalfWidth' if sy>0 else '-Parameters.FrameHalfWidth-0.65 mm','Parameters.FrameTop-1.8 mm'))
    for j,x in enumerate((17,39) if sy>0 else (-39,-17)):
        parts.append(cyl(f'Door_Cam_{sy}_{j}','1.55 mm','0.8 mm',x,y,'Parameters.FrameTop-0.7 mm',(0,sy,0)))
        parts.append(box(f'Door_Guard_{sy}_{j}','3.7 mm','0.50 mm','2.7 mm',x-1.85,f'{sy}*(Parameters.FrameHalfWidth+0.75 mm)'+('' if sy>0 else '-0.50 mm'),'Parameters.FrameTop-1.1 mm'))
        parts.append(cyl(f'Door_Cam_Pin_{sy}_{j}','0.23 mm','1.5 mm',x,y,'Parameters.FrameTop-0.7 mm',(0,sy,0)))
    # A connected row of V links below the rod is a fixed representation, not a mechanism.
    for i in (-1,0,1):
        c=f'{i}*(Parameters.BeltLength/3-4 mm)'
        for s in (-1,1):
            parts.append(xzbeam(f'Door_Vlink_{sy}_{i}_{s}',[(f'{c}+{s}*2.5 mm-0.35 mm','Parameters.FrameTop-1.1 mm'),(f'{c}+{s}*2.5 mm+0.35 mm','Parameters.FrameTop-1.1 mm'),(f'{c}+0.35 mm','7.2 mm'),(f'{c}-0.35 mm','7.2 mm')],f'{sy}*(Parameters.FrameHalfWidth+0.65 mm)'+(' + 0.65 mm' if sy<0 else ''),'0.65 mm'))
        parts.append(cyl(f'Door_Link_Pin_{sy}_{i}','0.5 mm','0.9 mm',c,y,'7.5 mm',(0,sy,0)))
    finish(fuse(f'Operating_Gear_{sy}',parts),f'Door operating gear side {sy:+d}',[0.30,0.22,0.18],True,(0,sy*1.8,-0.15))

# Long external handbrake levers and perforated rack guides. Fixed cosmetic parts;
# dimensions are photo-led allowances, not a claim of a functioning brake mechanism.
G=group('Handbrake_Levers_and_Racks')
for sy in (-1,1):
    sx=sy
    y=f'{sy}*(Parameters.FrameHalfWidth+1.8 mm)'+('+Parameters.BrakeLeverThickness' if sy>0 else '')
    endx=f'{sx}*(Parameters.HeadstockLength/2-4 mm)'
    pts=[('0 mm','4.4 mm'),(f'{sx}*30 mm','8.9 mm'),(f'{endx}','Parameters.FrameTop-3.3 mm'),(f'{endx}','Parameters.FrameTop-2.4 mm'),(f'{sx}*30 mm','9.8 mm'),('0 mm','5.3 mm')]
    parts=[xzbeam(f'Handbrake_Lever_{sy}',pts,y,'Parameters.BrakeLeverThickness')]
    parts.append(cyl(f'Handbrake_Pivot_{sy}','0.65 mm','Parameters.BrakeLeverThickness+0.2 mm','0 mm',f'{sy}*(Parameters.FrameHalfWidth+1.7 mm)','4.85 mm',(0,sy,0)))
    parts.append(box(f'Handbrake_Rack_{sy}','0.9 mm','Parameters.BrakeLeverThickness','11.5 mm',f'{endx}-0.45 mm',f'Parameters.FrameHalfWidth+1.8 mm' if sy>0 else '-Parameters.FrameHalfWidth-1.8 mm-Parameters.BrakeLeverThickness','4.2 mm'))
    parts.append(box(f'Handbrake_Rack_Land_{sy}','1.5 mm','2.5 mm','1.2 mm',f'{endx}-0.75 mm','Parameters.FrameHalfWidth' if sy>0 else '-Parameters.FrameHalfWidth-2.5 mm','Parameters.FrameTop-1.4 mm'))
    whole=fuse(f'Handbrake_Lever_and_Rack_{sy}',parts)
    holes=[]
    for j in range(8):
        holes.append(cyl(f'Handbrake_Rack_Hole_{sy}_{j}','0.18 mm','2.0 mm',endx,'Parameters.FrameHalfWidth+1.4 mm' if sy>0 else '-Parameters.FrameHalfWidth-3.2 mm',f'{5.0+j*0.9} mm',(0,1,0)))
    finish(cut(f'Handbrake_Assembly_{sy}',whole,fuse(f'Handbrake_Rack_Holes_{sy}',holes)),f'Fixed handbrake lever side {sy:+d}',[0.31,0.29,0.25],True,(0,sy*2.2,-0.5))

# Air equipment under the end decks, kept as accessible separate parts.
G=group('Air_Brake_Equipment')
for sx,rad in [(-1,1.45),(1,1.8)]:
    x=f'{sx}*45.0 mm';p=[]
    p.append(cyl(f'Air_Canister_{sx}',rad,'6 mm',x,'-3 mm','Parameters.FrameTop-6.5 mm',(0,1,0)))
    p.append(box(f'Air_Mount_{sx}','2.6 mm','5 mm','2.0 mm',x+'-1.3 mm','-2.5 mm','Parameters.FrameTop-5.8 mm'))
    for sy in (-1,1):p.append(cyl(f'Canister_End_{sx}_{sy}',rad*.85,'0.3 mm',x,f'{sy}*3 mm','Parameters.FrameTop-6.5 mm',(0,sy,0)))
    finish(fuse(f'Air_Unit_{sx}',p),'Air reservoir' if sx<0 else 'Brake cylinder',[0.18,0.19,0.18],True,(sx*0.3,0,-1.2))

# End grabs: native cylinders with small spheres uniting the corners.
G=group('End_Grabs')
for sx in (-1,1):
    p=[];x=f'{sx}*(Parameters.HeadstockLength/2-2.0 mm)'
    for sy in (-1,1):p.append(cyl(f'Grab_Upright_{sx}_{sy}','Parameters.GrabDiameter/2','2.0 mm',x,f'{sy}*1.6 mm','Parameters.FrameTop'))
    p.append(cyl(f'Grab_Bridge_{sx}','Parameters.GrabDiameter/2','3.2 mm',x,'-1.6 mm','Parameters.FrameTop+1.8 mm',(0,1,0)))
    p.append(box(f'Grab_Foot_Land_{sx}','0.6 mm','4 mm','0.35 mm',x+'-0.3 mm','-2 mm','Parameters.FrameTop'))
    finish(fuse('End_Grab_'+str(sx),p),'End platform grab '+str(sx),[0.75,0.75,0.70],True,(sx*.4,0,0.8))

log('Loading native suspension module')
import suspension
sus=suspension.build(doc,P)
for i,o in enumerate(sus):
    # Module owns a separate feature group; source definitions are still authoritative.
    finish(o,'Suspension and axlebox '+str(i+1),[0.24,0.25,0.22],True,(0,(-1 if i%2==0 else 1)*1.3,-.4))

# Bought-wheel nominal envelopes, explicit non-printing references.
G=group('Bought_Hardware_Reference')
for sx in (-1,1):
    p=[]
    p.append(cyl(f'Axle_Envelope_{sx}','1 mm','26 mm',f'{sx}*Parameters.Wheelbase/2','-13 mm','Parameters.AxleZ',(0,1,0)))
    for sy in (-1,1):
        p.append(cyl(f'Wheel_Tread_{sx}_{sy}','Parameters.AxleZ','2.2 mm',f'{sx}*Parameters.Wheelbase/2',f'{sy}*8.3 mm'+('-2.2 mm' if sy<0 else ''),'Parameters.AxleZ',(0,1,0)))
        p.append(cyl(f'Wheel_Flange_{sx}_{sy}','Parameters.AxleZ+0.5 mm','0.45 mm',f'{sx}*Parameters.Wheelbase/2',f'{sy}*7.85 mm'+('-0.45 mm' if sy<0 else ''),'Parameters.AxleZ',(0,1,0)))
    finish(fuse('Wheelset_Reference_'+str(sx),p),'BOUGHT wheelset envelope '+str(sx),[0.25,0.27,0.26],False,(0,0,-1.8))

doc.recompute()
log('Creating linked arrangements')
assembled=doc.addObject('App::Part','Assembled_View')
exploded=doc.addObject('App::Part','Exploded_View')
exploded.setExpression('Placement.Base.x','Parameters.LengthOverBuffers+35 mm')
for c in components:
    o=doc.getObject(c['name'])
    for target,prefix in [(assembled,'A_'),(exploded,'E_')]:
        l=doc.addObject('App::Link',prefix+o.Name);l.setLink(o);l.LinkTransform=True;target.addObject(l)
        if target==exploded:
            for axis,fac in zip('xyz',c['explode']):
                if fac:l.setExpression('Placement.Base.'+axis,str(fac)+'*Parameters.ExplodeGap')
        l.Label=o.Label
    if 'Manufacture' not in o.PropertiesList:o.addProperty('App::PropertyString','Manufacture','HAA')
    o.Manufacture='Resin printable part; trial required' if c['print'] else 'REFERENCE ONLY - buy wheelset; not printable'
    if 'Evidence' not in o.PropertiesList:o.addProperty('App::PropertyString','Evidence','HAA')
    o.Evidence='HAA R01 source register; nominal geometry, photo-inferred local dimensions'
feature_root.Visibility=False
for o in doc.Objects:
    if o.TypeId not in ['App::Part','App::Link','Spreadsheet::Sheet']:o.Visibility=False
assembled.Visibility=True;exploded.Visibility=False
for c in components:doc.getObject('A_'+c['name']).Visibility=True;doc.getObject('E_'+c['name']).Visibility=True
doc.recompute()
refgroup=doc.addObject('App::DocumentObjectGroup','Supplied_STL_Reference_Only')
ref=doc.addObject('Mesh::Feature','Original_Mesh_Reference')
ref.Mesh=Mesh.Mesh(str(ROOT/'upload'/'Smashing Inari(4).stl'))
ref.Label='SUPPLIED STL - unaltered scale, centred and lifted to axle datum; NOT manufacturing geometry'
ref.Placement.Base=V(-0.2305,0,6.25-3.29);refgroup.addObject(ref);refgroup.Visibility=False;ref.Visibility=False
manifest={'model':'HAA_Hopper_R01','units':'mm','scale':76.2,'components':components}
(ROOT/'build').mkdir(parents=True,exist_ok=True)
(ROOT/'build'/'components.json').write_text(json.dumps(manifest,indent=2))
(OUT/'components.json').write_text(json.dumps(manifest,indent=2))
(OUT/'parameter_inventory.json').write_text(json.dumps([{'alias':a,'value':str(getattr(P,a)),'basis':n} for a,v,n in rows],indent=2))
metrics={}
for c in components:
    o=doc.getObject(c['name']);s=o.Shape
    metrics[o.Name]={'valid':not s.isNull() and s.isValid(),'solids':len(s.Solids),'volume':s.Volume if not s.isNull() else 0,'bbox':[s.BoundBox.XLength,s.BoundBox.YLength,s.BoundBox.ZLength]}
(OUT/'initial_geometry.json').write_text(json.dumps(metrics,indent=2))
(OUT/'native_diagnostic.json').write_text(json.dumps([{'name':o.Name,'type':o.TypeId,'state':list(o.State),'status':o.getStatusString(),'null':o.Shape.isNull() if hasattr(o,'Shape') else None,'solids':len(o.Shape.Solids) if hasattr(o,'Shape') else None} for o in doc.Objects],indent=2))
doc.saveAs(str(OUT/'HAA_Hopper_R01.FCStd'))
log(json.dumps(metrics))
log('Saved '+str(OUT/'HAA_Hopper_R01.FCStd'))
