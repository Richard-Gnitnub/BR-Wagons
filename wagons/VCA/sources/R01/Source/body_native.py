"""Native sketch/field helpers carried from VBB R02 unchanged.
These are construction methods, not VDA prototype geometry.
"""
import math,re
import FreeCAD as App
import Part,Sketcher
from native import note,Builder

class BodyBuilder(Builder):
    def expr(self,v):
        # Exterior construction expressions are written consistently in model
        # millimetres. Normalise length aliases to scalars before arithmetic,
        # then restore units explicitly for FreeCAD's dimensional engine.
        if not isinstance(v,str): return str(v)+' mm'
        v=re.sub(r'\$([A-Za-z][A-Za-z0-9_]*)',lambda m:'('+self.p.Name+'.'+m.group(1)+' / 1 mm)',v)
        return '('+v+') * 1 mm'

def fixing_field(B,name,points,side,start_y,relief):
    """An editable native sketch/extrusion for a photographed fixing field.

    Each tuple is (world X expression, world Z expression, head diameter).
    Individual centres and radii remain dimensionally constrained and driven
    by expressions. A field is one native feature, not hundreds of frozen
    copied solids; the final body fusion supplies the continuous substrate.
    """
    sketch=B.add('Sketcher::SketchObject',name+'Profile')
    sketch.Placement=App.Placement(App.Vector(),App.Rotation(App.Vector(1,0,0),90))
    B.ex(sketch,'Placement.Base.y',start_y)
    for x,z,diameter in points:
        xv,zv,rv=B.val(x),B.val(z),B.val(diameter)/2
        idx=sketch.addGeometry(Part.Circle(App.Vector(xv,zv,0),App.Vector(0,0,1),rv),False)
        for typ,args,expr in (
            ('DistanceX',(idx,3,xv),x),
            ('DistanceY',(idx,3,zv),z),
            ('Radius',(idx,rv),'('+str(diameter)+')/2')):
            ci=sketch.addConstraint(Sketcher.Constraint(typ,*args))
            sketch.setExpression('Constraints['+str(ci)+']',B.expr(expr))
    note(sketch,'Evidence','Photo-led fixing positions; photographed patterns with inferred hidden/paint-obscured sites. Radius and placement controls are native constraints.')
    result=B.extrude(name,sketch,(0,side,0),relief)
    note(result,'HeadForm','Shallow supported circular fixing-head relief. Exact original fastener type and crown profile cannot be resolved from the source photographs.')
    return result

def side_profile(B,name,points,side,start_y,depth):
    """Fully constrained outline in the X/Z plane, with live vertex controls."""
    sk=B.add('Sketcher::SketchObject',name+'Profile')
    sk.Placement=App.Placement(App.Vector(),App.Rotation(App.Vector(1,0,0),90))
    B.ex(sk,'Placement.Base.y',start_y)
    for a,b in zip(points,points[1:]+points[:1]):
        idx=sk.addGeometry(Part.LineSegment(App.Vector(B.val(a[0]),B.val(a[1]),0),App.Vector(B.val(b[0]),B.val(b[1]),0)),False)
        for point,pair in ((1,a),(2,b)):
            for axis,v in zip(('X','Y'),pair):
                ci=sk.addConstraint(Sketcher.Constraint('Distance'+axis,idx,point,B.val(v)))
                sk.setExpression('Constraints['+str(ci)+']',B.expr(v))
    return B.extrude(name,sk,(0,side,0),depth)

