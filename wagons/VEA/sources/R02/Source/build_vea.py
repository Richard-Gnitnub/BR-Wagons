"""BR VEA Vanwide R02, native FreeCAD model, OO 1:76.2.
Build-time: FreeCAD 1.0+, Part, Sketcher, MeshPart. No custom document proxy.
Run with FreeCAD Python or execute this source as a macro.
"""
from pathlib import Path
import sys, os, math, json, time, traceback
if '/usr/lib/freecad-python3/lib' not in sys.path:
    sys.path.append('/usr/lib/freecad-python3/lib')
import FreeCAD as App, Part, Sketcher, Mesh, MeshPart
from FreeCAD import Vector as V

HERE=Path(__file__).resolve().parent
OUT=Path(os.environ.get('VEA_OUTPUT',str(HERE.parent/'rebuilt')))
for s in ['CAD','STL','STEP','source','evidence','guide','previews']:(OUT/s).mkdir(parents=True,exist_ok=True)
NAME='VEA_Vanwide_R02'
if NAME in App.listDocuments():App.closeDocument(NAME)
doc=App.newDocument(NAME)
params=doc.addObject('Spreadsheet::Sheet','Parameters')
params.Label='Parameters — OO mm; see parameter guide'
rows=[
('BodyLength','70 mm','BR VE001B: 5334 / 76.2; headstock faces'),
('BodyWidth',str(2400/76.2)+' mm','Inferred plain skins: BR diagram trace, ±50 mm prototype'),
('FloorZ','16 mm','BR rail-to-floor 1219 / 76.2, rounded 0.0026 mm'),
('SideHeight','25.55 mm','Diagram/photo section; below removable roof'),
('RoofCrownZ',str(3603/76.2)+' mm','BR rail-to-crown 3603 / 76.2'),
('RoofWidth',str(2520/76.2)+' mm','BR diagram trace: roof span ±40 mm prototype'),
('RoofRise',str(393/76.2)+' mm','Inferred circular roof section from BR diagram'),
('RoofLength','71.16 mm','Calibrated reference; 0.58 mm end overhang'),
('WallThickness','0.9 mm','Resin design allowance, inward'),
('RoofThickness','0.8 mm','Resin design allowance, radial'),
('FloorThickness','1.5 mm','Structural floor, FDM or resin'),
('JointClearance','0.15 mm','Per side body/floor and roof location clearance'),
('DoorOpening',str(2743/76.2)+' mm','BR nominal clear opening; closed doors represented'),
('DoorHeight',str(1900/76.2)+' mm','BR clear doorway height'),
('OverallWidth',str(2590/76.2)+' mm','BR envelope over fittings; U-handle outer faces'),
('DoorGap','0.16 mm','Shallow visible closed seam, not working door clearance'),
('RodDiameter','0.40 mm','Manufacturing allowance for integral operating rods'),
('HandleDiameter','0.32 mm','Fine integral handles; physical survival untested'),
('RivetRadius','0.12 mm','Fine raised bolt/rivet indication'),
('DetailRelief','0.16 mm','Plate relief above body skin'),
('PocketDepth','0.28 mm','R02 shallow formed door pockets; leaves 0.62 mm skin locally'),
('CorrugationRelief','0.29 mm','R02 pressed-end rib crown above skin; photo inference'),
('BonnetWidth','10.5 mm','R02 BR outline and photographs; inferred +/-0.5 mm model'),
('BonnetProjection','2.8 mm','R02 oblique-photo estimate; not dimensioned'),
('Wheelbase','40 mm','BR 3048 / 76.2'),
('WheelDiameter',str(952/76.2)+' mm','BR wheel diameter; bought metal wheels'),
('AxleZ',str(952/152.4)+' mm','Half wheel diameter above rail datum'),
('BearingBore','2 mm','Provisional brass cup pocket; measure chosen bearings'),
('BearingDepth','1.5 mm','Provisional brass cup pocket'),
('BearingSpacing','26.2 mm','Model manufacturing datum, not BR journal centres'),
('BufferProjection',str(620/76.2)+' mm','BR headstock to buffer face'),
('BufferPitch',str(1714/76.2)+' mm','BR transverse buffer centres'),
('BufferZ',str(1048/76.2)+' mm','BR buffer centre above rail'),
('BufferHeadDiameter',str(330/76.2)+' mm','BR hydraulic buffer head'),
('ExplodeGap','16 mm','Presentation only'),
]
for i,(a,v,n) in enumerate(rows,2):
    params.set('A'+str(i),a);params.set('B'+str(i),v);params.setAlias('B'+str(i),a);params.set('C'+str(i),n)
params.set('A1','CONTROL');params.set('B1','VALUE (mm)');params.set('C1','EVIDENCE / PURPOSE')
params.setColumnWidth('A',180);params.setColumnWidth('B',120);params.setColumnWidth('C',540)
doc.recompute()
construction=[];components=[];sketches=[]
def log(s):print(s,flush=True)
def expr(o,prop,v):
    if isinstance(v,str):o.setExpression(prop,v)
    else:setattr(o,prop,v)
def pe(a):return 'Parameters.'+a
def box(n,l,w,h,x=0,y=0,z=0):
    o=doc.addObject('Part::Box',n)
    for prop,val in [('Length',l),('Width',w),('Height',h),('Placement.Base.x',x),('Placement.Base.y',y),('Placement.Base.z',z)]:
        if '.' in prop:
            if isinstance(val,str):o.setExpression(prop,val)
            else:setattr(o.Placement.Base,prop.split('.')[-1],val)
        else:expr(o,prop,val)
    construction.append(o);return o
def cylinder(n,r,h,base,axis=(0,0,1)):
    o=doc.addObject('Part::Cylinder',n);expr(o,'Radius',r);expr(o,'Height',h)
    o.Placement.Rotation=App.Rotation(V(0,0,1),V(*axis))
    for c,v in zip('xyz',base):
        if isinstance(v,str):o.setExpression('Placement.Base.'+c,v)
        else:setattr(o.Placement.Base,c,v)
    construction.append(o);return o
def rod_between(n,a,b,r):
    d=V(*b)-V(*a);return cylinder(n,r,d.Length,a,(d.x,d.y,d.z))
def union(n,objs):
    if len(objs)==1:return objs[0]
    o=doc.addObject('Part::MultiFuse',n);o.Shapes=objs;o.Refine=True;construction.append(o);return o
def cut(n,a,b):
    o=doc.addObject('Part::Cut',n);o.Base=a;o.Tool=b;o.Refine=True;construction.append(o);return o
ROT_YZ=App.Rotation(V(0,1,0),V(0,0,1),V(1,0,0),'ZXY')
ROT_XZ=App.Rotation(V(1,0,0),V(0,0,1),V(0,-1,0),'ZXY')
def poly(n,points,rot=None,base=(0,0,0)):
    s=doc.addObject('Sketcher::SketchObject',n)
    for i,a in enumerate(points):
        b=points[(i+1)%len(points)];k=s.addGeometry(Part.LineSegment(V(a[0],a[1],0),V(b[0],b[1],0)),False)
        s.addConstraint(Sketcher.Constraint('Block',k))
    s.Placement=App.Placement(V(*[0 if isinstance(c,str) else c for c in base]),rot or App.Rotation())
    for c,v in zip('xyz',base):
        if isinstance(v,str):s.setExpression('Placement.Base.'+c,v)
    construction.append(s);sketches.append(s);return s
def extrusion(n,s,length,axis):
    e=doc.addObject('Part::Extrusion',n);e.Base=s;e.DirMode='Custom';e.Dir=V(*axis);e.Solid=True;expr(e,'LengthFwd',length)
    construction.append(e);return e
def cap_profile(n,r_expr,c_expr,b_expr,r,c,b,x):
    """Circular cap: five arc degrees and four line degrees fully constrained."""
    s=doc.addObject('Sketcher::SketchObject',n);ang=math.asin((b-c)/r);half=math.sqrt(r*r-(b-c)**2)
    s.addGeometry(Part.ArcOfCircle(Part.Circle(V(0,c,0),V(0,0,1),r),ang,math.pi-ang),False)
    s.addGeometry(Part.LineSegment(V(-half,b,0),V(half,b,0)),False)
    s.addConstraint(Sketcher.Constraint('Coincident',0,2,1,1));s.addConstraint(Sketcher.Constraint('Coincident',1,2,0,1))
    s.addConstraint(Sketcher.Constraint('DistanceX',0,3,0.0))
    for nm,con,ex in [('Centre',Sketcher.Constraint('DistanceY',0,3,c),c_expr),('Radius',Sketcher.Constraint('Radius',0,r),r_expr),('EdgeA',Sketcher.Constraint('DistanceY',0,1,b),b_expr),('EdgeB',Sketcher.Constraint('DistanceY',0,2,b),b_expr)]:
        k=s.addConstraint(con);s.renameConstraint(k,nm);s.setExpression('Constraints.'+nm,ex)
    s.Placement.Rotation=ROT_YZ;expr(s,'Placement.Base.x',x)
    construction.append(s);sketches.append(s);return s
def circles(n,centres,r,rot,base):
    s=doc.addObject('Sketcher::SketchObject',n)
    for a,b in centres:
        k=s.addGeometry(Part.Circle(V(a,b,0),V(0,0,1),r),False)
        # Detail positions fixed; radius is shared and editable.
        s.addConstraint(Sketcher.Constraint('DistanceX',k,3,float(a)))
        s.addConstraint(Sketcher.Constraint('DistanceY',k,3,float(b)))
        j=s.addConstraint(Sketcher.Constraint('Radius',k,r));s.setExpression('Constraints['+str(j)+']',pe('RivetRadius'))
    s.Placement=App.Placement(V(*[0 if isinstance(c,str) else c for c in base]),rot)
    for c,v in zip('xyz',base):
        if isinstance(v,str):s.setExpression('Placement.Base.'+c,v)
    construction.append(s);sketches.append(s);return s

def rounded_profile(n,cx,cy,w,h,r,rot=None,base=(0,0,0)):
    """Native closed sketch for a formed recess or pressed-rib section.

    The measured outline is fixed with native block constraints. Placement and
    depth remain expression driven; no imported mesh or Python proxy is used.
    """
    s=doc.addObject('Sketcher::SketchObject',n)
    xa,xb=cx-w/2,cx+w/2;ya,yb=cy-h/2,cy+h/2
    r=min(r,w/2,h/2)
    def line(a,b):
        if (V(*a,0)-V(*b,0)).Length>1e-8:
            k=s.addGeometry(Part.LineSegment(V(*a,0),V(*b,0)),False)
            s.addConstraint(Sketcher.Constraint('Block',k))
    def arc(x,y,a,b):
        k=s.addGeometry(Part.ArcOfCircle(Part.Circle(V(x,y,0),V(0,0,1),r),a,b),False)
        s.addConstraint(Sketcher.Constraint('Block',k))
    line((xa+r,ya),(xb-r,ya));arc(xb-r,ya+r,-math.pi/2,0)
    line((xb,ya+r),(xb,yb-r));arc(xb-r,yb-r,0,math.pi/2)
    line((xb-r,yb),(xa+r,yb));arc(xa+r,yb-r,math.pi/2,math.pi)
    line((xa,yb-r),(xa,ya+r));arc(xa+r,ya+r,math.pi,3*math.pi/2)
    s.Placement=App.Placement(V(*[0 if isinstance(c,str) else c for c in base]),rot or App.Rotation())
    for c,v in zip('xyz',base):
        if isinstance(v,str):s.setExpression('Placement.Base.'+c,v)
    construction.append(s);sketches.append(s);return s

def loft(n,profiles):
    o=doc.addObject('Part::Loft',n);o.Sections=profiles;o.Solid=True;o.Ruled=False;o.Closed=False
    construction.append(o);return o

def hood_profile(n,sx,inner=False):
    back=sx*(34.75 if inner else 34.94)
    low=38.90 if inner else 39.20; high=44.98 if inner else 45.50
    front=sx*(35+params.BonnetProjection.Value-(.40 if inner else 0))
    tip=sx*(35.06 if inner else 35.12)
    pts=[(back,low),(front,low),(tip,high),(back,high)]
    s=doc.addObject('Sketcher::SketchObject',n)
    for i,a in enumerate(pts):
        b=pts[(i+1)%4];s.addGeometry(Part.LineSegment(V(a[0],a[1],0),V(b[0],b[1],0)),False)
    for i in range(4):s.addConstraint(Sketcher.Constraint('Coincident',i,2,(i+1)%4,1))
    for i in [0,2]:s.addConstraint(Sketcher.Constraint('Horizontal',i))
    s.addConstraint(Sketcher.Constraint('Vertical',3))
    for c in [Sketcher.Constraint('DistanceX',0,1,back),Sketcher.Constraint('DistanceY',0,1,low),Sketcher.Constraint('DistanceY',2,1,high),Sketcher.Constraint('DistanceX',2,1,tip)]:s.addConstraint(c)
    k=s.addConstraint(Sketcher.Constraint('DistanceX',0,2,front))
    s.setExpression('Constraints['+str(k)+']',str(sx)+'*(Parameters.BodyLength/2+Parameters.BonnetProjection'+('-0.40 mm' if inner else '')+')')
    s.Placement.Rotation=ROT_XZ;s.setExpression('Placement.Base.y','-Parameters.BonnetWidth/2'+('+0.35 mm' if inner else ''))
    construction.append(s);sketches.append(s);return s

def pressed_rib(n,sx,z,y0,y1):
    """Three rounded sections model a broad pressed ridge with soft shoulders."""
    yc=(y0+y1)/2;length=y1-y0
    sections=[]
    for i,(wide,height,r,depth) in enumerate([(length,.94,.47,'-0.03 mm'),(length-.18,.74,.37,'0.52*Parameters.CorrugationRelief'),(length-.38,.44,.22,'Parameters.CorrugationRelief')]):
        ex=str(sx)+'*(Parameters.BodyLength/2+('+depth+'))'
        sections.append(rounded_profile(n+'_Section_'+str(i),yc,z,wide,height,r,ROT_YZ,(ex,0,0)))
    return loft(n,sections)

def curved_grab(n,sy,x,z,length=3.7):
    """Native circular sweep along a bent U path, with circular end returns."""
    sf=sy*params.BodyWidth.Value/2
    outer=sy*(params.OverallWidth.Value/2-params.HandleDiameter.Value/2)
    rr=.27
    # Construct in Y/Z with local positive U pointing out from each side.
    reach=abs(outer-sf)
    path=doc.addObject('Sketcher::SketchObject',n+'_Path')
    geos=[Part.LineSegment(V(-reach-.04,z,0),V(-rr,z,0)),
          Part.ArcOfCircle(Part.Circle(V(-rr,z+rr,0),V(0,0,1),rr),-math.pi/2,0),
          Part.LineSegment(V(0,z+rr,0),V(0,z+length-rr,0)),
          Part.ArcOfCircle(Part.Circle(V(-rr,z+length-rr,0),V(0,0,1),rr),0,math.pi/2),
          Part.LineSegment(V(-rr,z+length,0),V(-reach-.04,z+length,0))]
    for g in geos:
        k=path.addGeometry(g,False);path.addConstraint(Sketcher.Constraint('Block',k))
    path.Placement=App.Placement(V(x,outer,0),App.Rotation(V(0,sy,0),V(0,0,1),V(sy,0,0),'ZXY'))
    path.setExpression('Placement.Base.y',str(sy)+'*(Parameters.OverallWidth/2-Parameters.HandleDiameter/2)')
    profile=doc.addObject('Sketcher::SketchObject',n+'_Section')
    profile.addGeometry(Part.Circle(V(0,0,0),V(0,0,1),params.HandleDiameter.Value/2),False)
    profile.addConstraint(Sketcher.Constraint('Coincident',0,3,-1,1))
    k=profile.addConstraint(Sketcher.Constraint('Radius',0,params.HandleDiameter.Value/2));profile.setExpression('Constraints['+str(k)+']','Parameters.HandleDiameter/2')
    profile.Placement=App.Placement(V(x,sf-sy*.04,z),ROT_XZ)
    profile.setExpression('Placement.Base.y',str(sy)+'*(Parameters.OverallWidth/2-Parameters.HandleDiameter/2-'+str(reach+.04)+' mm)')
    pipe=doc.addObject('Part::Sweep',n);pipe.Sections=[profile];pipe.Spine=(path,[]);pipe.Solid=True;pipe.Frenet=True
    construction.extend([path,profile,pipe]);sketches.extend([path,profile]);return pipe

# Master outer shape. Inward wall growth preserves measured outer envelope.
log('Building native body envelope')
outer=box('Body_Outer',pe('BodyLength'),pe('BodyWidth'),pe('SideHeight'),'-Parameters.BodyLength/2','-Parameters.BodyWidth/2',pe('FloorZ'))
void=box('Body_InnerVoid','Parameters.BodyLength-2*Parameters.WallThickness','Parameters.BodyWidth-2*Parameters.WallThickness','Parameters.SideHeight+2 mm','-Parameters.BodyLength/2+Parameters.WallThickness','-Parameters.BodyWidth/2+Parameters.WallThickness','Parameters.FloorZ-1 mm')
walls=cut('Body_OpenRing',outer,void)
R=(params.RoofWidth.Value**2/4+params.RoofRise.Value**2)/(2*params.RoofRise.Value)
C=params.RoofCrownZ.Value-R
Rexpr='(Parameters.RoofWidth^2/4+Parameters.RoofRise^2)/(2*Parameters.RoofRise)'
Cexpr='Parameters.RoofCrownZ-('+Rexpr+')'
Rinnerexpr='('+Rexpr+')-Parameters.RoofThickness'
gableparts=[]
for side in [-1,1]:
    xp='-Parameters.BodyLength/2' if side<0 else 'Parameters.BodyLength/2-Parameters.WallThickness'
    gp=cap_profile('Gable_Profile_'+str(side).replace('-','M'),Rinnerexpr+'-Parameters.JointClearance',Cexpr,'Parameters.FloorZ+Parameters.SideHeight-1 mm',R-params.RoofThickness.Value-params.JointClearance.Value,C,params.FloorZ.Value+params.SideHeight.Value-1,xp)
    gex=extrusion('Gable_Plate_'+str(side).replace('-','M'),gp,pe('WallThickness'),(1,0,0))
    gc=box('Gable_Width_Limit_'+str(side).replace('-','M'),pe('WallThickness'),pe('BodyWidth'),10,xp,'-Parameters.BodyWidth/2','Parameters.FloorZ+Parameters.SideHeight-1 mm')
    gg=doc.addObject('Part::Common','Gable_Trimmed_'+str(side).replace('-','M'));gg.Base=gex;gg.Tool=gc;gg.Refine=True;construction.append(gg);gableparts.append(gg)
bodybase=union('Body_GabledRing',[walls]+gableparts)
doc.recompute()

# R02 closed doors: source-dimensioned opening with photographic fine detail.
# Recessed pulls and thin steel straps replace R01's proud rectangular frames
# and incised diagonal seams. Locations remain tied to this prototype condition.
grooves=[];pocket_tools={}
for sy in [-1,1]:
    yy='-Parameters.BodyWidth/2-0.05 mm' if sy<0 else 'Parameters.BodyWidth/2-0.20 mm'
    for k,xx in enumerate(['-Parameters.DoorGap/2','-Parameters.DoorOpening/2-0.70 mm','Parameters.DoorOpening/2+0.54 mm']):
        grooves.append(box('Door_Seam_%s_%s'%(sy,k),pe('DoorGap'),0.25,'Parameters.DoorHeight+0.5 mm',xx,yy,'Parameters.FloorZ+0.30 mm'))
    # Shallow plywood field borders, below the framing and runner.
    for zi in [17.05,39.90]:
        grooves.append(box('Door_Field_Horizontal_%s_%s'%(sy,int(zi*10)),37.0,.12,.10,-18.5,'Parameters.BodyWidth/2-0.08 mm' if sy>0 else '-Parameters.BodyWidth/2-0.04 mm',zi))
    for sx in [-1,1]:
        grooves.append(box('Door_Centre_Stile_Seam_%s_%s'%(sy,sx),.08,.12,22.85,sx*.65-.04,'Parameters.BodyWidth/2-0.08 mm' if sy>0 else '-Parameters.BodyWidth/2-0.04 mm',17.05))
    for sx in [-1,1]:
        for j,zz in enumerate([18.8,30.25]):
            cx=sx*14.95
            sections=[]
            for k,(ww,hh,rr,dy) in enumerate([(4.0,1.95,.25,'-Parameters.PocketDepth'),(4.4,2.35,.35,'0 mm'),(4.4,2.35,.35,'0.25 mm')]):
                yexpr=str(sy)+'*(Parameters.BodyWidth/2+('+dy+'))'
                sections.append(rounded_profile('Door_Pocket_Profile_%s_%s_%s_%s'%(sy,sx,j,k),cx,zz,ww,hh,rr,ROT_XZ,(0,yexpr,0)))
            tool=loft('Door_Pocket_Cutter_%s_%s_%s'%(sy,sx,j),sections)
            pocket_tools[(sy,sx,j)]=tool;grooves.append(tool)
bodyseamed=cut('Body_PanelSeams',bodybase,union('All_Panel_Groove_Tools',grooves))
detail=[bodyseamed]
log('Building R02 recessed door pockets, bent grabs, raised straps and fixings')
for sy in [-1,1]:
    sideface=sy*params.BodyWidth.Value/2
    ypos='Parameters.BodyWidth/2-0.02 mm' if sy>0 else '-Parameters.BodyWidth/2+0.02 mm'
    sidebits=[];platebolts=[];skinbolts=[]
    for sx in [-1,1]:
        lower=[(sx*34.95,16.15),(sx*30.8,16.15),(sx*32.0,29.83),(sx*34.95,29.83)]
        upper=[(sx*34.95,29.65),(sx*31.8,29.65),(sx*33.7,41.55),(sx*34.95,41.55)]
        for nm,pts,depth in [('Lower',lower,.12),('Upper',upper,.16)]:
            sk=poly('Corner_'+nm+'_Profile_%s_%s'%(sy,sx),pts,ROT_XZ,(0,ypos,0))
            sidebits.append(extrusion('Corner_'+nm+'_Plate_%s_%s'%(sy,sx),sk,depth,(0,sy,0)))
        for zz in [17.0+i*1.45 for i in range(17)]:platebolts.append((sx*34.4,zz))
        for zz in [17.0+i*1.5 for i in range(8)]:platebolts.append((sx*(30.8+(zz-16.15)*1.2/13.68+.42),zz))
        for zz in [31.0+i*1.5 for i in range(7)]:platebolts.append((sx*(31.8+(zz-29.65)*1.9/11.9+.42),zz))
        for xx in [32.35,33.3,34.25]:platebolts.append((sx*xx,29.92))
        # Raised flat diagonal sheet strap, approximately 1 mm wide in OO.
        a=(sx*34.15,41.1);b=(sx*19.35,16.45)
        dx=b[0]-a[0];dz=b[1]-a[1];ll=math.hypot(dx,dz);nx=-dz/ll*.50;nz=dx/ll*.50
        pts=[(a[0]+nx,a[1]+nz),(b[0]+nx,b[1]+nz),(b[0]-nx,b[1]-nz),(a[0]-nx,a[1]-nz)]
        sk=poly('Diagonal_Strap_Profile_%s_%s'%(sy,sx),pts,ROT_XZ,(0,ypos,0))
        sidebits.append(extrusion('Diagonal_Raised_Strap_%s_%s'%(sy,sx),sk,.14,(0,sy,0)))
        for t in [.16,.39,.62,.85]:platebolts.append((a[0]+t*dx,a[1]+t*dz))
        yy='Parameters.BodyWidth/2-0.02 mm' if sy>0 else '-Parameters.BodyWidth/2-Parameters.DetailRelief+0.02 mm'
        sidebits.append(box('Door_Jamb_%s_%s'%(sy,sx),.56,pe('DetailRelief'),25.5,sx*19.45-.28,yy,16.0))
        for j in range(18):platebolts.append((sx*19.45,16.65+j*1.40))
        for xx in [21,23,25,27,29]:skinbolts.append((sx*xx,16.8))
        for xx in [31,32.5,34]:platebolts.append((sx*xx,16.8))
        sidebits.append(box('Lower_Capping_%s_%s'%(sy,sx),15.1,.14,.47,-34.7 if sx<0 else 19.6,'Parameters.BodyWidth/2-0.02 mm' if sy>0 else '-Parameters.BodyWidth/2-0.12 mm',16.05))
    # Deeper fascia retained below the roof; extra depth grows downwards.
    yy='Parameters.BodyWidth/2-0.02 mm' if sy>0 else '-Parameters.BodyWidth/2-0.18 mm'
    sidebits.append(box('Upper_Door_Runner_%s'%sy,69.5,.20,.90,-34.75,yy,40.65))
    sidebits.append(cylinder('Runner_Lower_Edge_%s'%sy,.11,69.3,(-34.65,sideface+sy*.10,40.68),(1,0,0)))
    for sx in [-1,1]:
        xx=sx*14.04;cy=sideface+sy*.30
        sidebits.append(cylinder('Door_Operating_Rod_%s_%s'%(sy,sx),'Parameters.RodDiameter/2',22.0,(xx,cy,17.55)))
        for j,zz in enumerate([17.15,23.0,40.0]):
            # End offset crank and bearing plate, visibly distinct from the recess.
            px=xx+sx*(.95 if j!=1 else 0)
            sidebits.append(box('Rod_Bearing_Plate_%s_%s_%s'%(sy,sx,j),.80,.15,.90,px-.40,sideface-.02 if sy>0 else sideface-.13,zz-.12))
            sidebits.append(cylinder('Rod_Bearing_%s_%s_%s'%(sy,sx,j),.28,.45,(px,cy,zz)))
            sidebits.append(box('Rod_Bearing_Foot_%s_%s_%s'%(sy,sx,j),.65,.45,.35,px-.325,min(sideface,cy)-.08,zz+.05))
            if j!=1:
                zturn=zz+.2
                sidebits.append(rod_between('Rod_Offset_Crank_%s_%s_%s'%(sy,sx,j),(xx,cy,zturn),(px,cy,zturn),'Parameters.RodDiameter/2'))
                sidebits.append(cylinder('Rod_End_Return_%s_%s_%s'%(sy,sx,j),'Parameters.RodDiameter/2',1.20,(xx,cy,zturn if j==0 else zturn-1.15)))
        for j,zz in enumerate([18.8,30.25]):
            rim=extrusion('Door_Pocket_Lip_Blank_%s_%s_%s'%(sy,sx,j),rounded_profile('Door_Pocket_Lip_Profile_%s_%s_%s'%(sy,sx,j),sx*14.95,zz,4.70,2.65,.43,ROT_XZ,(0,ypos,0)),.10,(0,sy,0))
            sidebits.append(cut('Door_Recess_Thin_Lip_%s_%s_%s'%(sy,sx,j),rim,pocket_tools[(sy,sx,j)]))
        for j,(wire_bottom,wire_height) in enumerate([(16.85,4.05),(28.15,4.20)]):
            zz=wire_bottom+params.HandleDiameter.Value/2
            hh=wire_height-params.HandleDiameter.Value
            hx=sx*10.50
            sidebits.append(curved_grab('Door_Bent_Grab_%s_%s_%s'%(sy,sx,j),sy,hx,zz,hh))
            for zf in [zz,zz+hh]:
                pad=extrusion('Grab_Foot_Pad_%s_%s_%s_%s'%(sy,sx,j,int(zf*100)),rounded_profile('Grab_Foot_Profile_%s_%s_%s_%s'%(sy,sx,j,int(zf*100)),hx,zf,.60,.72,.22,ROT_XZ,(0,ypos,0)),.13,(0,sy,0))
                sidebits.append(pad)
        # Small angled latch and its keeper, fixed as visible prototype detail.
        latch=poly('Door_Latch_Profile_%s_%s'%(sy,sx),[(xx-.18,23.25),(xx+sx*1.2-.18,24.05),(xx+sx*1.2+.18,24.28),(xx+.18,23.55)],ROT_XZ,(0,cy-sy*.12,0))
        sidebits.append(extrusion('Door_Latch_Lever_%s_%s'%(sy,sx),latch,.28,(0,sy,0)))
        sidebits.append(box('Door_Latch_Keeper_%s_%s'%(sy,sx),.65,.48,.52,xx+sx*1.08-.325,min(sideface,cy)-.10,23.95))
        # Loose locking chains are reserved for fine metal chain/wire; the
        # native resin body retains the operating lever and keeper detail.
        sk=poly('Centre_Top_Plate_Profile_%s_%s'%(sy,sx),[(sx*.10,40.85),(sx*2.35,40.85),(sx*.40,38.45)],ROT_XZ,(0,ypos,0))
        sidebits.append(extrusion('Centre_Top_Plate_%s_%s'%(sy,sx),sk,.14,(0,sy,0)))
        for bx,bz in [(sx*.65,40.45),(sx*1.55,40.45),(sx*.62,39.15)]:platebolts.append((bx,bz))
        sidebits.append(box('Centre_Bottom_Plate_%s_%s'%(sy,sx),.85,.16,1.15,sx*.48-.425,'Parameters.BodyWidth/2-0.02 mm' if sy>0 else '-Parameters.BodyWidth/2-0.14 mm',16.2))
        sidebits.append(box('Door_Lower_Stile_%s_%s'%(sy,sx),18.1,.10,.72,-18.45 if sx<0 else .35,'Parameters.BodyWidth/2-0.02 mm' if sy>0 else '-Parameters.BodyWidth/2-0.08 mm',16.2))
        for xx2 in [1,4,7,10,13,16,18]:skinbolts.append((sx*xx2,16.55))
    for label,coords,height in [('Plate',platebolts,.23),('Skin',skinbolts,.14)]:
        rs=circles('Side_'+label+'_Fixing_Sketch_%s'%sy,coords,.14,ROT_XZ,(0,sideface-sy*.02,0))
        sidebits.append(extrusion('Side_'+label+'_Fixings_%s'%sy,rs,height,(0,sy,0)))
    detail.extend(sidebits)

# R02 pressed corrugated ends and broader open-bottom bonnet ventilators.
log('Building R02 pressed end ribs, arch fixings and bonnet vents')
endcut=[];enddetail=[]
for sx in [-1,1]:
    ex=sx*35.0
    levels=[18.30+1.47*j for j in range(8)]+[31.15,32.75,34.30,36.05,37.95]
    for j,zz in enumerate(levels):enddetail.append(pressed_rib('End_Pressed_Rib_%s_%02d'%(sx,j),sx,zz,-14.4,14.4))
    for j,zz in enumerate([39.25,40.60,41.95]):
        for sy in [-1,1]:
            ya,yb=(-14.4,-5.55) if sy<0 else (5.55,14.4)
            enddetail.append(pressed_rib('End_Upper_Pressed_Rib_%s_%s_%s'%(sx,sy,j),sx,zz,ya,yb))
    lapx=34.98 if sx>0 else -35.14
    enddetail.append(box('End_Mid_Lap_%s'%sx,.16,31.6,.46,lapx,-15.8,29.52))
    boltcoords=[(-14.6+i*29.2/22,29.75) for i in range(23)]
    for yy in [-15.45,15.45]:
        for j in range(18):boltcoords.append((yy,17.3+1.38*j))
    # Arch fixings follow the actual circular roof line, inset from the roof.
    for yy in [-14.6+i*1.46 for i in range(21)]:
        zz=C+math.sqrt((R-params.RoofThickness.Value-params.JointClearance.Value)**2-yy*yy)-.34
        boltcoords.append((yy,zz))
    for yy in [-13.6+i*1.70 for i in range(17)]:boltcoords.append((yy,16.85))
    rs=circles('End_Fixing_Sketch_%s'%sx,boltcoords,.14,ROT_YZ,(ex-sx*.02,0,0))
    enddetail.append(extrusion('End_Fixings_%s'%sx,rs,.23,(sx,0,0)))
    # Small heads on selected pressed ridges; photo-supported distribution.
    rb=[(yy,zz) for zz in [31.15,37.95] for yy in [-12,-8,-4,0,4,8,12]]
    rs=circles('Pressed_Rib_Fixing_Sketch_%s'%sx,rb,.14,ROT_YZ,(sx*(35+.24),0,0))
    enddetail.append(extrusion('Pressed_Rib_Fixings_%s'%sx,rs,.16,(sx,0,0)))
    # Folded hood section: plain face, triangular cheeks, accessible bottom mouth.
    ho=extrusion('Vent_Hood_Outer_%s'%sx,hood_profile('Vent_Hood_Profile_%s'%sx,sx),pe('BonnetWidth'),(0,1,0))
    hi=extrusion('Vent_Hood_Inner_%s'%sx,hood_profile('Vent_Mouth_Profile_%s'%sx,sx,True),'Parameters.BonnetWidth-0.70 mm',(0,1,0))
    enddetail.append(cut('Vent_Open_Bonnet_%s'%sx,ho,hi))
    endcut.append(box('Vent_End_Aperture_%s'%sx,1.63,'Parameters.BonnetWidth-1.1 mm',5.1,33.4 if sx>0 else -35.03,'-Parameters.BonnetWidth/2+0.55 mm',39.45))
# Preserve the proven roof-thickness interface correction, driven by its control.
for sy in [-1,1]:
    yy='Parameters.BodyWidth/2+0.001 mm' if sy>0 else '-Parameters.BodyWidth/2-1.001 mm'
    endcut.append(box('Roof_Thickness_Edge_Relief_%s'%sy,'Parameters.BodyLength+2 mm',1.0,10,'-Parameters.BodyLength/2-1 mm',yy,'41.55 mm - 1.25*(Parameters.RoofThickness-0.8 mm)'))
body_details=union('Body_All_Relief',detail+enddetail);body_details.Refine=False
body=cut('BodyShell',body_details,union('Vent_Aperture_Tools',endcut));body.Label='01 Body shell — photo-refined doors, pressed ends and bonnet vents'
components.append(body);doc.recompute()
log('Body solids %s valid %s'%(len(body.Shape.Solids),body.Shape.isValid()))

# Smooth native roof, separate for supports, painting and internal access.
log('Building removable analytical roof')
outerp=cap_profile('Roof_Outer_Profile',Rexpr,Cexpr,'Parameters.RoofCrownZ-Parameters.RoofRise-2 mm',R,C,params.RoofCrownZ.Value-params.RoofRise.Value-2,'-Parameters.RoofLength/2')
outerroof=extrusion('Roof_Outer_Extrusion',outerp,pe('RoofLength'),(1,0,0))
innerp=cap_profile('Roof_Inner_Profile',Rinnerexpr,Cexpr,'Parameters.RoofCrownZ-Parameters.RoofRise-4 mm',R-params.RoofThickness.Value,C,params.RoofCrownZ.Value-params.RoofRise.Value-4,'-Parameters.RoofLength/2-1 mm')
innerroof=extrusion('Roof_Inner_Cutter',innerp,'Parameters.RoofLength+2 mm',(1,0,0))
roofcap=cut('Roof_Thin_Curved_Skin',outerroof,innerroof)
rooflimit=box('Roof_Width_Limit',pe('RoofLength'),pe('RoofWidth'),10,'-Parameters.RoofLength/2','-Parameters.RoofWidth/2','Parameters.RoofCrownZ-Parameters.RoofRise-2 mm')
rooftrim=doc.addObject('Part::Common','Roof_Trimmed_Skin');rooftrim.Base=roofcap;rooftrim.Tool=rooflimit;rooftrim.Refine=True;construction.append(rooftrim)
roofbits=[rooftrim]
for sy in [-1,1]:
    roofbits.append(cylinder('Roof_Rainstrip_%s'%sy,0.13,70.6,(-35.3,sy*(params.RoofWidth.Value/2-0.03),params.RoofCrownZ.Value-params.RoofRise.Value+0.02),(1,0,0)))
    stripy=str(sy)+'*(Parameters.RoofWidth/2-0.95 mm)'
    stripz='('+Cexpr+')+sqrt(('+Rexpr+')^2-(Parameters.RoofWidth/2-0.95 mm)^2)-0.06 mm'
    roofbits.append(box('Roof_Inner_Rainstrip_%s'%sy,67.4,.24,.22,-33.7,'('+stripy+')-0.12 mm',stripz))
    # Four inside pads locate against side walls; nominal clearance per side.
    for sx in [-1,1]:
        yy='Parameters.BodyWidth/2-Parameters.WallThickness-Parameters.JointClearance-0.7 mm' if sy>0 else '-Parameters.BodyWidth/2+Parameters.WallThickness+Parameters.JointClearance'
        roofbits.append(box('Roof_Locating_Pad_%s_%s'%(sy,sx),4.0,0.7,3.2,sx*27-2,yy,40.1))
roof=union('Roof',roofbits);roof.Label='02 Roof — native arc, separate locating pads';components.append(roof)

# Functional floor and underframe structure. Body rests at z=16 mm; four pads locate it.
log('Building underframe and buffer mounts')
floor=box('Floor_Plate','Parameters.BodyLength-2*Parameters.WallThickness-2*Parameters.JointClearance','Parameters.BodyWidth-2*Parameters.WallThickness-2*Parameters.JointClearance',pe('FloorThickness'),'-Parameters.BodyLength/2+Parameters.WallThickness+Parameters.JointClearance','-Parameters.BodyWidth/2+Parameters.WallThickness+Parameters.JointClearance','Parameters.FloorZ-Parameters.FloorThickness')
frameparts=[floor]
for sy in [-1,1]:
    frameparts.append(box('Solebar_Web_%s'%sy,70,0.75,3.0,-35,sy*14.75-0.375,13.0))
    frameparts.append(box('Solebar_Lower_Flange_%s'%sy,70,1.6,0.4,-35,sy*14.75-0.8,13.0))
    frameparts.append(box('Solebar_Upper_Flange_%s'%sy,70,1.6,0.4,-35,sy*14.75-0.8,15.6))
for sx in [-1,1]:
    frameparts.append(box('Headstock_%s'%sx,1.25,32.287,3.6,-35 if sx<0 else 33.75,-16.1435,12.4))
    frameparts.append(box('Body_Locating_End_%s'%sx,0.65,'Parameters.BodyWidth-2*Parameters.WallThickness-2*Parameters.JointClearance',1.4,'-Parameters.BodyLength/2+Parameters.WallThickness+Parameters.JointClearance' if sx<0 else 'Parameters.BodyLength/2-Parameters.WallThickness-Parameters.JointClearance-0.65 mm','-Parameters.BodyWidth/2+Parameters.WallThickness+Parameters.JointClearance',15.9))
for xx in [-12.5,12.5]:frameparts.append(box('Crossbearer_%s'%str(xx).replace('-','m'),0.8,24.0,1.4,xx-0.4,-12.0,13.6))
# Photo-refined flat handbrake levers and pierced guides.
from build_frame_details import build_handbrake_details
frameparts.extend(build_handbrake_details(doc,params,construction))
for sx in [-1,1]:
    frameparts.append(box('Air_Hose_Tap_Block_%s'%sx,0.8,1.0,1.4,34.85 if sx>0 else -35.65,3.0,12.6))
    frameparts.append(cylinder('Air_Hose_Socket_%s'%sx,0.48,0.9,(sx*35.5,3.5,12.95),(sx,0,0)))
    frameparts.append(box('Air_Tap_Handle_%s'%sx,0.45,1.1,0.22,35.3 if sx>0 else -35.75,3.1,13.75))
frameblank=union('Underframe_Structure',frameparts)
frameblank.Refine=False  # Preserve valid thin pierced handbrake topology in OCCT7.8.
ftools=[]
for sx in [-1,1]:ftools.append(cylinder('Wire_Hose_Drill_%s'%sx,0.20,1.4,(sx*35.2,3.5,12.95),(sx,0,0)))
for sx in [-1,1]:
    for sy in [-1,1]:
        x=-35.4 if sx<0 else 33.5
        ftools.append(cylinder('Buffer_Mount_Hole_%s_%s'%(sx,sy),0.9,2.1,(x,sy*params.BufferPitch.Value/2,params.BufferZ.Value),(1,0,0)))
    ftools.append(box('Screw_Coupling_Slot_%s'%sx,2.0,0.85,1.8,-35.3 if sx<0 else 33.5,-0.425,12.8))
frame=cut('Underframe',frameblank,union('Headstock_Interface_Tools',ftools));frame.Label='03 Underframe — removable structural floor';components.append(frame)
frame.Refine=False

# One hydraulic buffer source, instanced at four positions; peg is not part of projection.
bp=params.BufferProjection.Value
bufferparts=[box('Buffer_Baseplate',0.45,3.25,3.25,0,-1.625,-1.625),cylinder('Buffer_Locating_Peg',0.75,1.8,(-1.8,0,0),(1,0,0)),cylinder('Buffer_Housing',1.21,4.3,(0.35,0,0),(1,0,0)),cylinder('Buffer_Shank',0.72,'Parameters.BufferProjection-4.8 mm',(4.4,0,0),(1,0,0)),cylinder('Buffer_Head','Parameters.BufferHeadDiameter/2',0.4,('Parameters.BufferProjection-0.4 mm',0,0),(1,0,0))]
for yy in [-1.2,1.2]:
    for zz in [-1.2,1.2]:bufferparts.append(cylinder('Buffer_Bolt_%s_%s'%(str(yy).replace('-','m'),str(zz).replace('-','m')),0.16,0.15,(0.40,yy,zz),(1,0,0)))
buffer=union('Hydraulic_Buffer',bufferparts);buffer.Label='07 Hydraulic buffer — source, print four';components.append(buffer)

doc.recompute()
# Optional module creates fully native suspension and air-brake equipment.
gear_file=HERE/'build_running_gear.py'
if gear_file.exists() and os.environ.get('VEA_SKIP_GEAR')!='1':
    import importlib.util
    spec=importlib.util.spec_from_file_location('vea_running_gear',str(gear_file));gear=importlib.util.module_from_spec(spec);spec.loader.exec_module(gear)
    g=gear.build_running_gear(doc,params);components.extend(g['components']);construction.extend(g.get('construction',[]))
    sketches.extend([o for o in g.get('construction',[]) if o.TypeId=='Sketcher::SketchObject'])
doc.recompute()

# Group history; authoritative components stay hidden behind linked arrangements.
history=doc.addObject('App::DocumentObjectGroup','Native_Construction');history.Label='Construction — native sketches and features'
finals=doc.addObject('App::DocumentObjectGroup','Physical_Components');finals.Label='Physical components — authoritative definitions'
for o in construction:
    if o not in components:history.addObject(o)
for o in components:finals.addObject(o)
assembly=doc.addObject('App::Part','Assembled_View');assembly.Label='ASSEMBLED — shared component links'
exploded=doc.addObject('App::Part','Exploded_View');exploded.Label='EXPLODED — shared component links'
links=[]
for mode,group in [('Assembled',assembly),('Exploded',exploded)]:
    for idx,o in enumerate(components):
        if o==buffer:
            for sx in [-1,1]:
                for sy in [-1,1]:
                    l=doc.addObject('App::Link','%s_Buffer_%s_%s'%(mode,sx,sy));l.setLink(o);l.LinkTransform=True
                    l.Placement=App.Placement(V(sx*35,sy*params.BufferPitch.Value/2,params.BufferZ.Value),App.Rotation(V(0,0,1),0 if sx>0 else 180))
                    l.setExpression('Placement.Base.y',str(sy)+'*Parameters.BufferPitch/2');l.setExpression('Placement.Base.z','Parameters.BufferZ')
                    if mode=='Assembled':l.setExpression('Placement.Base.x',str(sx)+'*Parameters.BodyLength/2')
                    if mode=='Exploded':l.setExpression('Placement.Base.x',('1' if sx>0 else '-1')+'*(Parameters.BodyLength/2+Parameters.ExplodeGap)')
                    group.addObject(l);links.append(l)
        else:
            l=doc.addObject('App::Link',mode+'_'+o.Name);l.setLink(o);l.LinkTransform=True
            if mode=='Exploded':
                if o==body:l.setExpression('Placement.Base.z','Parameters.ExplodeGap')
                elif o==roof:l.setExpression('Placement.Base.z','2*Parameters.ExplodeGap')
                elif 'Suspension' in o.Name or 'Cassette' in o.Name:
                    sg=1 if ('Right' in o.Name or 'Plus' in o.Name or 'Positive' in o.Name or 'RH' in o.Name) else -1
                    l.setExpression('Placement.Base.y',str(sg)+'*Parameters.ExplodeGap')
                elif o!=frame:l.setExpression('Placement.Base.z','-Parameters.ExplodeGap/2')
            group.addObject(l);links.append(l)

# Bought metal wheelsets are visual reference, not printed exports.
wheelgroup=doc.addObject('App::Part','Bought_Wheelsets');wheelgroup.Label='BOUGHT PARTS — 12.49 mm metal wheels, visual reference'
for sx in [-1,1]:
    axle=cylinder('Reference_Axle_%s'%sx,1.0,26.0,(sx*20,-13,params.AxleZ.Value),(0,1,0));wheelgroup.addObject(axle);axle.setExpression('Placement.Base.x',str(sx)+'*Parameters.Wheelbase/2');axle.setExpression('Placement.Base.z','Parameters.AxleZ')
    for sy in [-1,1]:
        yy=sy*8.25-(1.0 if sy>0 else 1.0)
        wh=cylinder('Reference_Wheel_%s_%s'%(sx,sy),'Parameters.WheelDiameter/2',2.0,(sx*20,yy,params.AxleZ.Value),(0,1,0));wheelgroup.addObject(wh);wh.setExpression('Placement.Base.x',str(sx)+'*Parameters.Wheelbase/2');wh.setExpression('Placement.Base.z','Parameters.AxleZ')
        flange=cylinder('Reference_Flange_%s_%s'%(sx,sy),'Parameters.WheelDiameter/2+0.55 mm',0.5,(sx*20,sy*7.25-0.25,params.AxleZ.Value),(0,1,0));wheelgroup.addObject(flange);flange.setExpression('Placement.Base.x',str(sx)+'*Parameters.Wheelbase/2');flange.setExpression('Placement.Base.z','Parameters.AxleZ')
doc.recompute()

def metrics(o):
    s=o.Shape
    if s.isNull():
        errors=[(q.Name,q.getStatusString()) for q in doc.Objects if 'Invalid' in q.State or 'Error' in q.State]
        raise RuntimeError('Null component '+o.Name+'; feature errors '+repr(errors))
    b=s.optimalBoundingBox()
    return {'valid':s.isValid(),'solids':len(s.Solids),'volume_mm3':s.Volume,'bbox_mm':[b.XLength,b.YLength,b.ZLength],'bounds_mm':[b.XMin,b.YMin,b.ZMin,b.XMax,b.YMax,b.ZMax]}
baseline={o.Name:metrics(o) for o in components}
errors=[(o.Name,list(o.State)) for o in doc.Objects if 'Invalid' in o.State or 'Error' in o.State]
report={'FreeCAD_version':App.Version(),'OCC_version':Part.OCC_VERSION,'components':baseline,'feature_errors':errors,'native_sketches':{s.Name:bool(s.FullyConstrained) for s in doc.Objects if s.TypeId=='Sketcher::SketchObject'},'parameters':rows,'export_settings':{'linear_deflection_mm':0.005,'angular_degrees':2.0,'relative':False},'not_run':['PreForm slicing and support/island checks','Physical resin print, cure and fit','Functional wheelset/bearing trial','Full measured mesh-to-CAD maximum error']}
(OUT/'evidence'/'cad_build_metrics.json').write_text(json.dumps(report,indent=2))
for n,m in baseline.items():log('%s: valid=%s solids=%s volume=%.2f bounds=%s'%(n,m['valid'],m['solids'],m['volume_mm3'],m['bbox_mm']))
fc=OUT/'CAD'/'VEA_Vanwide_R02.FCStd';doc.recompute();doc.saveAs(str(fc))
if os.environ.get('VEA_EXPORT','1')=='1':
    exports=[]
    for o in components:
        if not o.Shape.isNull():
            m=MeshPart.meshFromShape(Shape=o.Shape,LinearDeflection=0.005,AngularDeflection=math.radians(2),Relative=False)
            p=OUT/'STL'/(o.Name+'.stl');m.write(str(p));rb=Mesh.Mesh(str(p));exports.append({'name':o.Name,'file':p.name,'triangles':m.CountFacets,'solid':rb.isSolid()})
    (OUT/'evidence'/'mesh_exports.json').write_text(json.dumps(exports,indent=2))
    from export_step import write_step
    write_step(components,OUT/'STEP'/'VEA_Vanwide_Components_R02.step')
log('BUILD_COMPLETE '+str(fc))
