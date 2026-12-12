"""Native feature helpers for BR Ferry Van R01.

Builder, sheet and simple primitives come unchanged from VBA R01 native.py.
This extension creates only stock Part and Sketcher features, never proxies.
"""
import math
import FreeCAD as App
import Part, Sketcher
from native import note
V=App.Vector

def polygon(B,name,pts,origin=(0,0,0),rotation=None,direction=(0,0,1),depth=1):
    s=B.add('Sketcher::SketchObject',name+'Profile')
    s.Placement=App.Placement(V(),rotation or App.Rotation())
    for axis,value in zip('xyz',origin): B.ex(s,'Placement.Base.'+axis,value)
    # Shift local coordinates away from Sketcher's zero-distance special case.
    for a,b in zip(pts,pts[1:]+pts[:1]):
        g=s.addGeometry(Part.LineSegment(V(B.val(a[0]),B.val(a[1]),0),V(B.val(b[0]),B.val(b[1]),0)),False)
        for point,p in [(1,a),(2,b)]:
            for axis,value in zip('XY',p):
                ci=s.addConstraint(Sketcher.Constraint('Distance'+axis,g,point,B.val(value)))
                s.setExpression('Constraints['+str(ci)+']',B.expr(value))
    note(s,'Construction','Native dimensional constraints. Coincident endpoint expressions form a closed wire.')
    return B.extrude(name,s,direction,depth)

def xz(B,name,pts,y,depth):
    pts=[('100 mm+('+B.expr(x)+')','100 mm+('+B.expr(z)+')') for x,z in pts]
    return polygon(B,name,pts,(-100,y,-100),App.Rotation(V(1,0,0),90),(0,-1,0),depth)

def yz(B,name,pts,x,depth):
    pts=[('100 mm+('+B.expr(y)+')','100 mm+('+B.expr(z)+')') for y,z in pts]
    rot=App.Rotation(V(1,1,1),120)
    return polygon(B,name,pts,(x,-100,-100),rot,(1,0,0),depth)

def strip_xz(B,name,x1,z1,x2,z2,width,y,depth):
    if abs(B.val(z2)-B.val(z1))<1e-8:
        xa,xb=(x1,x2) if B.val(x1)<B.val(x2) else (x2,x1)
        return B.box(name,'('+B.expr(xb)+')-('+B.expr(xa)+')',depth,width,xa,'('+B.expr(y)+')-('+B.expr(depth)+')','('+B.expr(z1)+')-('+B.expr(width)+')/2')
    a='('+B.expr(x1)+')';b='('+B.expr(x2)+')';w='('+B.expr(width)+')/2'
    return xz(B,name,[(a+'-'+w,z1),(b+'-'+w,z2),(b+'+'+w,z2),(a+'+'+w,z1)],y,depth)

def rod(B,name,p1,p2,r):
    """Expression-driven native cylinder between two Cartesian points."""
    o=B.cyl(name,r,1,*p1)
    dx='(('+B.expr(p2[0])+')-('+B.expr(p1[0])+'))'
    dy='(('+B.expr(p2[1])+')-('+B.expr(p1[1])+'))'
    dz='(('+B.expr(p2[2])+')-('+B.expr(p1[2])+'))'
    o.setExpression('Height','sqrt('+dx+'^2+'+dy+'^2+'+dz+'^2)')
    # Axis vector can carry length units in the formula only after normalisation.
    for axis,delta in zip('xyz',[dx,dy,dz]):o.setExpression('Placement.Rotation.Axis.'+axis,delta+'/1 mm')
    # A cylinder's native Z direction rotated about a cross-product axis.
    o.setExpression('Placement.Rotation.Axis.x','-'+dy+'/1 mm')
    o.setExpression('Placement.Rotation.Axis.y',dx+'/1 mm')
    o.setExpression('Placement.Rotation.Axis.z','0')
    o.setExpression('Placement.Rotation.Angle','atan2(sqrt('+dx+'^2+'+dy+'^2),'+dz+')')
    return o

def oval(B,name,x,y,z,width,height,depth,sign=1):
    """Native ellipse sketch extruded on the X axis; no faceted source."""
    s=B.add('Sketcher::SketchObject',name+'Ellipse')
    w=B.val(width)/2;h=B.val(height)/2
    vertical=h>w
    major,minor=(h,w) if vertical else (w,h)
    major_expr,minor_expr=(height,width) if vertical else (width,height)
    s.addGeometry(Part.Ellipse(V(0,0,0),major,minor),False);s.exposeInternalGeometry(0)
    s.addConstraint(Sketcher.Constraint('Coincident',0,3,-1,1))
    s.addConstraint(Sketcher.Constraint('Horizontal',1))
    c=s.addConstraint(Sketcher.Constraint('Distance',1,2*major));s.setExpression('Constraints['+str(c)+']',B.expr(major_expr))
    c=s.addConstraint(Sketcher.Constraint('Distance',2,2*minor));s.setExpression('Constraints['+str(c)+']',B.expr(minor_expr))
    rot=App.Rotation(V(1,1,1),120)
    if vertical:rot=rot.multiply(App.Rotation(V(0,0,1),90))
    s.Placement=App.Placement(V(),rot)
    for axis,val in zip('xyz',[x,y,z]):B.ex(s,'Placement.Base.'+axis,val)
    return B.extrude(name,s,(sign,0,0),depth)

def hex_prism(B,name,x,y,z,across_flats,depth):
    r='('+B.expr(across_flats)+')/sqrt(3)'
    pts=[('100 mm+('+r+')*'+str(math.cos(math.pi/6+i*math.pi/3)),
          '100 mm+('+r+')*'+str(math.sin(math.pi/6+i*math.pi/3))) for i in range(6)]
    return polygon(B,name,pts,('('+B.expr(x)+')-100 mm','('+B.expr(y)+')-100 mm',z),None,(0,0,1),depth)
