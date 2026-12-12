"""Native FreeCAD authoring helpers adapted from the inspected Norsk Hydro R01.

BBA additions provide dimensionally constrained profile segments and arcs.
Saved documents require no project code or Python proxy for ordinary edits.
Component geometry is new; the authoring method is reused.
"""
import math
import FreeCAD as App
import Part, Sketcher
V=App.Vector

def hide(o):
    try:o.Visibility=False
    except Exception:pass
    if getattr(o,'ViewObject',None):o.ViewObject.Visibility=False

def note(o,key,value,group='Engineering notes'):
    if key not in o.PropertiesList:o.addProperty('App::PropertyString',key,group)
    setattr(o,key,str(value))

def sheet(doc,name,rows,title=None):
    s=doc.addObject('Spreadsheet::Sheet',name);s.Label=title or name
    for c,t in zip('ABCD',['Parameter','Value','Evidence','Meaning / edit scope']):s.set(c+'1',t)
    for r,row in enumerate(rows,2):
        key,value,status,meaning=row
        s.set('A'+str(r),key);s.set('B'+str(r),str(value)+' mm' if isinstance(value,(int,float)) else value)
        s.setAlias('B'+str(r),key);s.set('C'+str(r),status);s.set('D'+str(r),meaning)
    for c,w in [('A',230),('B',135),('C',130),('D',680)]:s.setColumnWidth(c,w)
    s.setBackground('A1:D1',(.09,.18,.23));s.setForeground('A1:D1',(1.,1.,1.));s.setStyle('A1:D1','bold','add')
    # Evaluate the new sheet alone while authoring. Callers recompute the full
    # native document after all new operands exist, avoiding repeated rebuilding
    # of an intermediate, partly edited assembly.
    s.setBackground('B2:B'+str(len(rows)+1),(1.,.95,.77));s.recompute();return s

class Builder:
    def __init__(self,doc,group,params):self.d=doc;self.g=group;self.p=params
    def add(self,typ,name):
        o=self.d.addObject(typ,name);self.g.addObject(o);hide(o);return o
    def expr(self,v):return v.replace('$',self.p.Name+'.') if isinstance(v,str) else str(v)+' mm'
    def ex(self,o,k,v):o.setExpression(k,self.expr(v))
    def val(self,v):
        if not isinstance(v,str):return float(v)
        q=self.p.evalExpression(self.expr(v));return float(q.Value if hasattr(q,'Value') else q)
    def box(self,n,l,w,h,x,y,z):
        o=self.add('Part::Box',n)
        for k,v in [('Length',l),('Width',w),('Height',h),('Placement.Base.x',x),('Placement.Base.y',y),('Placement.Base.z',z)]:
            if isinstance(v,str):self.ex(o,k,v)
            elif k.startswith('Placement'):setattr(o.Placement.Base,k[-1],v)
            else:setattr(o,k,v)
        return o
    def cyl(self,n,r,h,x,y,z,axis=(0,0,1)):
        o=self.add('Part::Cylinder',n);o.Placement=App.Placement(V(),App.Rotation(V(0,0,1),V(*axis)))
        for k,v in [('Radius',r),('Height',h),('Placement.Base.x',x),('Placement.Base.y',y),('Placement.Base.z',z)]:
            if isinstance(v,str):self.ex(o,k,v)
            elif k.startswith('Placement'):setattr(o.Placement.Base,k[-1],v)
            else:setattr(o,k,v)
        return o
    def fuse(self,n,items):
        if len(items)==1:return items[0]
        o=self.add('Part::MultiFuse',n);o.Shapes=list(items);o.Refine=True;return o
    def cut(self,n,a,b):
        o=self.add('Part::Cut',n);o.Base=a;o.Tool=b;o.Refine=True;return o
    def common(self,n,a,b):
        o=self.add('Part::Common',n);o.Base=a;o.Tool=b;o.Refine=True;return o
    def poly(self,n,pts,placement=None):
        o=self.add('Sketcher::SketchObject',n)
        if placement:o.Placement=placement
        for a,b in zip(pts,pts[1:]+pts[:1]):
            g=o.addGeometry(Part.LineSegment(V(a[0],a[1],0),V(b[0],b[1],0)),False)
            o.addConstraint(Sketcher.Constraint('Block',g))
        note(o,'Construction','Ordinary editable native sketch. No imported mesh is used by this feature.')
        return o
    def poly3(self,n,pts):
        """Expression-driven native polygon, adapted from VGA R03.

        Unlike a frozen mesh, Nodes is a saved FreeCAD expression. Each input
        may be a numeric millimetre value or a $Parameter expression.
        """
        o=self.add('Part::Polygon',n);o.Close=True
        o.setExpression('Nodes','list('+';'.join('vector('+';'.join(self.expr(v) for v in p)+')' for p in pts)+')')
        return o
    def torus(self,n,rmajor,rminor,x,y,z,axis=(0,0,1)):
        o=self.add('Part::Torus',n)
        o.Placement=App.Placement(V(),App.Rotation(V(0,0,1),V(*axis)))
        for k,v in [('Radius1',rmajor),('Radius2',rminor),('Placement.Base.x',x),('Placement.Base.y',y),('Placement.Base.z',z)]:
            if isinstance(v,str):self.ex(o,k,v)
            elif k.startswith('Placement'):setattr(o.Placement.Base,k[-1],v)
            else:setattr(o,k,v)
        return o
    def extrude(self,n,base,vec,length=None):
        o=self.add('Part::Extrusion',n);o.Base=base;o.DirMode='Custom';o.Dir=V(*vec);o.Solid=True;o.Symmetric=False
        if isinstance(length,str):self.ex(o,'LengthFwd',length)
        else:o.LengthFwd=length if length is not None else V(*vec).Length
        return o
    def offset(self,n,base,value,fill=False):
        o=self.add('Part::Offset2D',n);o.Source=base;o.Join=0;o.Fill=fill;o.Intersection=False
        if isinstance(value,str):self.ex(o,'Value',value)
        else:o.Value=value
        return o
    def loft(self,n,sections,ruled=False):
        o=self.add('Part::Loft',n);o.Sections=sections;o.Solid=True;o.Ruled=ruled;o.Closed=False;o.MaxDegree=3;return o
    def link(self,n,base,offset=(0,0,0),rotation=None):
        o=self.add('App::Link',n);o.setLink(base);o.LinkTransform=True
        o.LinkPlacement=App.Placement(V(*offset),rotation or App.Rotation());return o

def section(B,name,x,waist,shoulder,bottom,shoulder_z,crown,corner=1.5):
    """Fully constrained analytic ellipse, straight sides and circular sole corners.

    Every controlling size/position is a native Sketcher dimensional constraint.
    It remains editable with stock FreeCAD after all creation scripts are removed.
    """
    s=B.add('Sketcher::SketchObject',name)
    ev=B.val; ex=B.expr
    wb,wt,z0,zs,zt,r=map(ev,[waist,shoulder,bottom,shoulder_z,crown,corner])
    def f(v):return ex(v)
    def e(a,op,b):return '('+f(a)+')'+op+'('+f(b)+')'
    def c(typ,*args,expr=None,label=None):
        idx=s.addConstraint(Sketcher.Constraint(typ,*args))
        if label:s.renameConstraint(idx,label)
        if expr is not None:s.setExpression('Constraints['+str(idx)+']',expr)
        return idx
    def coord(g,p,axis,value,label):
        c('Distance'+axis,g,p,ev(value),expr=f(value),label=label)
    ell=Part.Ellipse(V(0,zs,0),wt,zt-zs)
    gi=s.addGeometry(Part.ArcOfEllipse(ell,0,math.pi),False);s.exposeInternalGeometry(gi)
    c('Horizontal',1)
    c('DistanceX',0,3,0.0,label='RoofCentreY')
    coord(0,3,'Y',shoulder_z,'ShoulderHeight')
    c('Distance',1,2*wt,expr='2*('+f(shoulder)+')',label='ShoulderWidth')
    c('Distance',2,2*(zt-zs),expr='2*('+e(crown,'-',shoulder_z)+')',label='RoofRise')
    c('Coincident',0,1,1,1);c('Coincident',0,2,1,2)
    def line(n,a,b):
        g=s.addGeometry(Part.LineSegment(V(ev(a[0]),ev(a[1]),0),V(ev(b[0]),ev(b[1]),0)),False)
        for p,q in [(1,a),(2,b)]:
            for axis,v in zip('XY',q):coord(g,p,axis,v,n+str(p)+axis)
    # Equal parameter expressions keep joined vertices exactly coincident without
    # redundant coincidence constraints at independent conic/line junctions.
    line('RightSide',(shoulder,shoulder_z),(waist,e(bottom,'+',corner)))
    line('LeftSide',('-('+f(shoulder)+')',shoulder_z),('-('+f(waist)+')',e(bottom,'+',corner)))
    line('Sole',('-('+e(waist,'-',corner)+')',bottom),(e(waist,'-',corner),bottom))
    for side in [-1,1]:
        cx=side*(wb-r);cy=z0+r
        a1,a2=(-math.pi/2,0) if side>0 else (math.pi,math.pi*1.5)
        g=s.addGeometry(Part.ArcOfCircle(Part.Circle(V(cx,cy,0),V(0,0,1),r),a1,a2),False)
        cxexpr=('' if side>0 else '-')+'('+e(waist,'-',corner)+')'
        coord(g,3,'X',cxexpr,('R' if side>0 else 'L')+'CornerCentreY')
        coord(g,3,'Y',e(bottom,'+',corner),('R' if side>0 else 'L')+'CornerCentreZ')
        c('Radius',g,r,expr=f(corner),label=('R' if side>0 else 'L')+'CornerRadius')
        if side>0:
            coord(g,1,'X',cxexpr,'RStartY');coord(g,2,'Y',e(bottom,'+',corner),'REndZ')
        else:
            coord(g,1,'Y',e(bottom,'+',corner),'LStartZ');coord(g,2,'X',cxexpr,'LEndY')
    s.Placement=App.Placement(V(ev(x),0,0),App.Rotation(V(1,1,1),120))
    if isinstance(x,str):B.ex(s,'Placement.Base.x',x)
    note(s,'SurfaceMethod','Analytic elliptical crown, straight taper, circular lower returns. Dimensions are live native Sketcher constraints.')
    B.d.recompute()
    if not s.FullyConstrained:raise RuntimeError(name+' section must be fully constrained')
    return s


def driven_profile(B,name,points,origin=(0,0,0),rotation=None):
    """Closed native sketch with independently dimensioned endpoints.

    Shift local x and y by 100 mm to avoid FreeCAD's zero-distance special
    case. Repeated endpoint expressions maintain closure. This method
    deliberately avoids face-edge attachments and fully fixes the 2D datum.
    """
    s=B.add('Sketcher::SketchObject',name)
    rot=rotation or App.Rotation()
    shift=rot.multVec(V(100,100,0))
    s.Placement=App.Placement(V(),rot)
    for ax,val,off in zip('xyz',origin,[shift.x,shift.y,shift.z]):
        B.ex(s,'Placement.Base.'+ax,'('+B.expr(val)+')-'+str(off)+' mm')
    for a,b in zip(points,points[1:]+points[:1]):
        p=[B.val(x)+100 for x in a];q=[B.val(x)+100 for x in b]
        g=s.addGeometry(Part.LineSegment(V(p[0],p[1],0),V(q[0],q[1],0)),False)
        for vertex,pt in [(1,a),(2,b)]:
            for axis,v in zip('XY',pt):
                ci=s.addConstraint(Sketcher.Constraint('Distance'+axis,g,vertex,B.val(v)+100))
                s.setExpression('Constraints['+str(ci)+']','100 mm+('+B.expr(v)+')')
    note(s,'Construction','Fully dimensioned native sketch. Endpoint values are live expressions; no fixed Block constraints, mesh or custom proxy.')
    return s


def xz_solid(B,name,points,y_outer,thickness):
    """Sketch XZ, normal -Y; extrude from outer Y face inward."""
    s=driven_profile(B,name+'Profile',points,(0,y_outer,0),App.Rotation(V(1,0,0),90))
    return B.extrude(name,s,(0,-1,0),thickness)


def yz_solid(B,name,points,x_inner,thickness):
    """Sketch YZ, normal +X."""
    s=driven_profile(B,name+'Profile',points,(x_inner,0,0),App.Rotation(V(1,1,1),120))
    return B.extrude(name,s,(1,0,0),thickness)
