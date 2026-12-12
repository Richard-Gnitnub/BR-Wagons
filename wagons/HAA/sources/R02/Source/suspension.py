"""Native HAA suspension modules.  Build-time only; saved model has no proxy.

Prototype arrangement: RAIB Report02/2008 figure4 (p12) and NWPG354966.
Dimensions of detail are photo-informed interpretations; bearing seats remain
provisional. Five cosmetic parabolic leaves share a substantial buckle; the
load path is the0.75mm axle guard and0.80mm cheek guides.

build(doc, params) returns four final native Part::Cut source objects. params
must be the Parameters Spreadsheet object with aliases listed in __main__.
The top mating plane is FrameTop-FrameDepth; geometry follows Wheelbase,
BearingY and AxleZ through ordinary native expressions/recompute.
"""
import math
import FreeCAD as App
import Part
import Sketcher


def build(doc, params):
    P=params.Name if hasattr(params,'Name') else str(params)
    results=[]
    rot_xz=App.Rotation(App.Vector(1,0,0),90)
    cyclic=App.Rotation(App.Vector(1,1,1),120)
    allgroup=doc.addObject('App::DocumentObjectGroup','SuspensionConstruction')
    allgroup.Label='Suspension | four native modules'

    def val(alias,default):
        try:
            v=getattr(params,alias)
            return v.Value if hasattr(v,'Value') else float(v)
        except Exception:
            return default
    h=val('FrameTop',16)-val('FrameDepth',3)-val('AxleZ',6.25)
    leaf=val('SpringLeaf',.23)
    h_expr=f'{P}.FrameTop - {P}.FrameDepth - {P}.AxleZ'

    for end in (-1,1):
        for side in (-1,1):
            tag=('A' if end<0 else 'B')+('L' if side<0 else 'R')
            group=doc.addObject('App::DocumentObjectGroup','Suspension_'+tag)
            group.Label=f'{tag} | suspension construction'
            allgroup.addObject(group)
            items=[]
            solids=[]

            def add(kind,name,label=None):
                ob=doc.addObject(kind,tag+'_'+name)
                ob.Label=label or name.replace('_',' ')
                group.addObject(ob);items.append(ob)
                return ob

            def poly(name,points,y=0,expressions=None):
                sk=add('Sketcher::SketchObject',name)
                for i,p in enumerate(points):
                    q=points[(i+1)%len(points)]
                    sk.addGeometry(Part.LineSegment(App.Vector(p[0],p[1],0),App.Vector(q[0],q[1],0)),False)
                for i,p in enumerate(points):
                    sk.addConstraint(Sketcher.Constraint('Coincident',i,2,(i+1)%len(points),1))
                    ci=sk.addConstraint(Sketcher.Constraint('DistanceX',i,1,float(p[0])))
                    sk.renameConstraint(ci,'X'+str(i))
                    ci=sk.addConstraint(Sketcher.Constraint('DistanceY',i,1,float(p[1])))
                    sk.renameConstraint(ci,'Z'+str(i))
                if expressions:
                    for key,expr in expressions.items():sk.setExpression('Constraints.'+key,expr)
                sk.Placement=App.Placement(App.Vector(0,y,0),rot_xz)
                return sk

            def extrude(name,points,y,thick,exprs=None):
                sk=poly(name+'_Profile',points,y,exprs)
                ex=add('Part::Extrusion',name)
                ex.Base=sk;ex.DirMode='Custom';ex.Dir=App.Vector(0,1,0)
                ex.LengthFwd=thick;ex.Solid=True;ex.Reversed=False
                solids.append(ex)
                return ex

            def box(name,l,w,zheight,x,y,z,expr=None):
                ob=add('Part::Box',name);ob.Length=l;ob.Width=w;ob.Height=zheight
                ob.Placement.Base=App.Vector(x,y,z)
                if expr:
                    for key,value in expr.items():ob.setExpression(key,value)
                solids.append(ob);return ob

            def cylinder(name,r,height,x,y,z,expr=None,axis=(0,1,0),include=True):
                ob=add('Part::Cylinder',name);ob.Radius=r;ob.Height=height
                ob.Placement=App.Placement(App.Vector(x,y,z),App.Rotation(App.Vector(0,0,1),App.Vector(*axis)))
                if expr:
                    for key,value in expr.items():ob.setExpression(key,value)
                if include:solids.append(ob)
                return ob

            # Substantial hidden mounting strap terminates exactly on the
            # underside of the solebar; all other features remain below it.
            box('Top_Mounting_Strap',19.4,1.05,.75,-9.7,-.80,h-.75,
                {'Placement.Base.z':h_expr+' - 0.75 mm'})

            # Continuous open axle guard, with the central lower opening kept.
            # Dimensional sketch coordinates control the two upper vertices.
            guard=[(-5.8,h),(-3.3,-3.5),(3.3,-3.5),(5.8,h),
                   (4.85,h),(2.65,-2.75),(-2.65,-2.75),(-4.85,h)]
            extrude('Open_Axle_Guard',guard,-.80,.75,
                    {f'Z{i}':h_expr for i in (0,3,4,7)})
            # Bearing guides carry the box down to the keeper and into the
            # rear guard. They are functional supports, distinct from rivets.
            for s in (-1,1):
                box('Guide_'+str(s),.85,1.35,6.5,1.80 if s>0 else -2.65,-.90,-3.5)
            box('Lower_Keeper',6.8,1.9,.75,-3.4,-.90,-3.5)

            # Axle box: sloped shoulders drawn as a native closed sketch.
            axle=[(-2.15,-1.9),(2.15,-1.9),(2.15,1.2),(1.65,1.9),(-1.65,1.9),(-2.15,1.2)]
            extrude('Roller_Axlebox',axle,-1.20,2.40)
            cylinder('Bearing_Cap_Recess_Ring',1.72,.35,0,1.13,0)
            cylinder('Bearing_Cap',1.48,.42,0,1.42,0)
            cylinder('Cap_Centre_Boss',.53,.10,0,1.80,0)
            box('Cone_Packing_Base',2.3,2.0,.55,-1.15,-.9,1.70)
            cone=add('Part::Cone','Cone_Packing')
            cone.Radius1=1.02;cone.Radius2=.77;cone.Height=.62
            cone.Placement.Base=App.Vector(0,.12,2.13);solids.append(cone)
            box('Spring_Buckle',1.25,2.20,2.20,-.625,-.95,2.45)

            # Five genuine quadratic B-spline parabola paths; rectangular
            # sections form native solid sweeps. Ordinary edits to SpringLeaf
            # change the section and vertical layering without any script.
            for i,half in enumerate((7.8,6.65,5.5,4.35,3.2)):
                centre_z=3.78
                rise=.018*half*half
                path=add('Sketcher::SketchObject',f'Leaf_{i+1}_Parabolic_Path')
                curve=Part.BSplineCurve()
                curve.buildFromPolesMultsKnots([
                    App.Vector(-half,centre_z+rise,0),
                    App.Vector(0,centre_z-rise,0),
                    App.Vector(half,centre_z+rise,0)],
                    [3,3],[0.,1.],False,2)
                path.addGeometry(curve,False)
                path.addConstraint(Sketcher.Constraint('Block',0))
                path.Placement=App.Placement(App.Vector(0,0,-i*1.12*leaf),rot_xz)
                path.setExpression('Placement.Base.z',f'-{i*1.12} * {P}.SpringLeaf')
                profile=add('Sketcher::SketchObject',f'Leaf_{i+1}_Section')
                ps=[(-.85,-leaf/2),(.85,-leaf/2),(.85,leaf/2),(-.85,leaf/2)]
                for j,a in enumerate(ps):
                    b=ps[(j+1)%4]
                    profile.addGeometry(Part.LineSegment(App.Vector(*a,0),App.Vector(*b,0)),False)
                for j,a in enumerate(ps):
                    profile.addConstraint(Sketcher.Constraint('Coincident',j,2,(j+1)%4,1))
                    ci=profile.addConstraint(Sketcher.Constraint('DistanceX',j,1,a[0]));profile.renameConstraint(ci,'W'+str(j))
                    ci=profile.addConstraint(Sketcher.Constraint('DistanceY',j,1,a[1]));profile.renameConstraint(ci,'T'+str(j))
                    profile.setExpression('Constraints.T'+str(j),(' - ' if j<2 else '')+f'{P}.SpringLeaf / 2')
                tangent_angle=math.degrees(math.atan(2*.018*half))
                rr=App.Rotation(App.Vector(0,1,0),tangent_angle).multiply(cyclic)
                profile.Placement=App.Placement(App.Vector(-half,.15,centre_z+rise-i*1.12*leaf),rr)
                profile.setExpression('Placement.Base.z',f'{centre_z+rise} mm - {i*1.12} * {P}.SpringLeaf')
                sweep=add('Part::Sweep',f'Parabolic_Leaf_{i+1}')
                sweep.Sections=[profile];sweep.Spine=(path,['Edge1']);sweep.Solid=True;sweep.Frenet=False
                solids.append(sweep)

            # Scroll irons and oblique single links are distinct silhouettes.
            for s in (-1,1):
                pts=[(s*7.55,h),(s*9.35,h),(s*8.85,4.35),(s*7.95,4.35)]
                if s<0:pts.reverse()
                expr={}
                for j,(x,z) in enumerate(pts):
                    if abs(z-h)<1e-8:expr['Z'+str(j)]=h_expr
                extrude('Scroll_Iron_'+str(s),pts,-.75,.90,expr)
                # A wider forged link has clear shoulders and pinned ends.
                x1=s*8.72;z1=5.72;x2=s*7.7;z2=4.76
                dx=x2-x1;dz=z2-z1;norm=math.hypot(dx,dz);nx=-dz/norm*.46;nz=dx/norm*.46
                linkpts=[(x1+nx,z1+nz),(x2+nx,z2+nz),(x2-nx,z2-nz),(x1-nx,z1-nz)]
                extrude('Single_Link_'+str(s),linkpts,.02,1.10)
                cylinder('Link_Pin_Upper_'+str(s),.50,1.25,x1,-.02,z1)
                cylinder('Link_Pin_Lower_'+str(s),.48,1.25,x2,-.02,z2)
                cylinder('Eye_Bolt_'+str(s),.42,1.14,s*7.8,-.03,4.85)
                # Scroll heel disc: photo-visible circular landing below link.
                cylinder('Scroll_Heel_'+str(s),.92,.52,s*8.37,-.05,4.30,axis=(0,0,1))

            # Raised fittings are geometric, not a texture. Fine rivets remain
            # attached to the guard/cheek and are not independent fragile rods.
            for s in (-1,1):
                for j,z in enumerate((-2.45,-1.2,.15,1.5,2.65)):
                    cylinder(f'Guide_Rivet_{s}_{j}',.13,.18,s*2.25,.39,z,
                             {'Radius':f'{P}.RivetDiameter / 2'})
                cylinder('Keeper_Bolt_'+str(s),.23,.28,s*2.88,1.00,-3.12)
                cylinder('Cap_Bolt_'+str(s),.18,.17,s*1.31,1.42,.82)

            doc.recompute()
            fused=add('Part::MultiFuse','Fused_Suspension')
            fused.Shapes=solids;fused.Refine=True
            seat=cylinder('Blind_Bearing_Seat',1.025,1.95,0,-1.50,0,
                          {'Radius':f'{P}.AxleBore / 2'},include=False)
            final=add('Part::Cut','Suspension_Final',f'{tag} | suspension and blind bearing seat')
            final.Base=fused;final.Tool=seat;final.Refine=True
            final.Placement.Rotation=App.Rotation(App.Vector(0,0,1),0 if side>0 else 180)
            final.setExpression('Placement.Base.x',f'{end} * {P}.Wheelbase / 2')
            final.setExpression('Placement.Base.y',f'{side} * {P}.BearingY')
            final.setExpression('Placement.Base.z',f'{P}.AxleZ')
            for prop,txt in [('SourceEvidence','RAIB02/2008 figure4 p12; NWPG354966 photographs'),
                             ('Manufacture','0.75mm structural guard;0.85mm guides; five cosmetic leaves; all fused'),
                             ('FitStatus','Blind bearing seat provisional; metal bearing and axle fit NOT PHYSICALLY VERIFIED')]:
                final.addProperty('App::PropertyString',prop,'Evidence');setattr(final,prop,txt)
            doc.recompute()
            for ob in items:
                if hasattr(ob,'Visibility'):ob.Visibility=False
            final.Visibility=True
            if final.Shape.isNull() or not final.Shape.isValid() or len(final.Shape.Solids)!=1:
                detail=[(o.Name,o.Shape.isValid(),len(o.Shape.Solids),o.Shape.Volume) for o in solids]
                raise RuntimeError(f'{tag}: suspension not valid single solid: solids={len(final.Shape.Solids)}; detail={detail}')
            results.append(final)
    doc.recompute()
    return results


if __name__=='__main__':
    import json,os
    from pathlib import Path
    out=str(Path(__file__).resolve().parent.parent/'output'/'Suspension_Module_Check')
    Path(out).mkdir(parents=True,exist_ok=True)
    doc=App.newDocument('SuspensionSmoke')
    pp=doc.addObject('Spreadsheet::Sheet','Parameters')
    defaults={'Wheelbase':73,'AxleZ':6.25,'BearingY':13.6,'FrameTop':16,'FrameDepth':3,'AxleBore':2.05,'SpringLeaf':.23,'RivetDiameter':.26}
    for i,(alias,v) in enumerate(defaults.items(),1):pp.set('A'+str(i),alias);pp.set('B'+str(i),str(v)+' mm');pp.setAlias('B'+str(i),alias)
    doc.recompute();outputs=build(doc,pp)
    summary=[]
    for ob in outputs:
        summary.append({'name':ob.Name,'valid':ob.Shape.isValid(),'solids':len(ob.Shape.Solids),'volume':ob.Shape.Volume,'bounds':str(ob.Shape.BoundBox)})
    print(json.dumps(summary,indent=2),flush=True)
    doc.saveAs(out+'/Suspension_Smoke.FCStd')
    import MeshPart
    for ob in outputs:
        mm=MeshPart.meshFromShape(Shape=ob.Shape,LinearDeflection=.01,AngularDeflection=math.radians(5),Relative=False)
        mm.write(out+'/'+ob.Name+'.stl')
    open(out+'/suspension_smoke.json','w').write(json.dumps(summary,indent=2))
