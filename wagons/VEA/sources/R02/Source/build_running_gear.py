"""R02: native VEA long-link suspension and air-brake modules, OO mm.

Builds ordinary FreeCAD Part primitives, dimensional sketches and boolean features.
No Proxy or frozen Part::Feature geometry is used. The dimensional source is BR
VE001B for wheelbase/axle height; suspension and brake appearance are interpreted
from the supplied TT mesh and photograph of preserved WGB4228 / former 230380.
Bearing seats and adhesive interfaces are unqualified manufacturing choices.
R02 adds photograph-supported open axleguards, shaped bearing castings and
spring-eye/pin detail, plus wheel-adjacent clasp-block/hanger representations.
Brake dimensions are photo/model-reference estimates with explicit model
wheel clearance, not unlabelled BR drawing dimensions. R01 remains unchanged.
"""
import math
import FreeCAD as App
import Part
import Sketcher
from FreeCAD import Vector


def build_running_gear(doc, params):
    """Return three printable source features and their native construction tree.

    params is the main document's Parameters spreadsheet (or an unused mapping);
    expressions explicitly reference Parameters so normal spreadsheet edits work.
    BearingSpacing locates seat mid-planes; seats are circular, blind and untested.
    """
    made = []
    finals = []

    # Append the few manufacturing/detail controls without overwriting the
    # root project's existing sheet rows. They remain native expressions.
    added_controls=[
        ('BrakeShoeClearance','0.35 mm','R02 model tread-to-block clearance; not prototype wear clearance'),
        ('BrakeShoeDepth','0.75 mm','R02 visible block radial depth; photo-derived representation'),
        ('BrakeShoeWidth','1.2 mm','R02 block tread width; suits current visual OO wheel reference')]
    lastrow=1
    for r in range(1,301):
        try:
            if params.getContents('A'+str(r)):lastrow=r
        except Exception:pass
    for alias,val,note in added_controls:
        try:found=bool(params.getCellFromAlias(alias))
        except Exception:found=False
        if not found:
            lastrow+=1
            params.set('A'+str(lastrow),alias);params.set('B'+str(lastrow),val)
            params.setAlias('B'+str(lastrow),alias);params.set('C'+str(lastrow),note)
    doc.recompute()

    def add(kind, name):
        obj = doc.addObject(kind, 'RG_' + name)
        made.append(obj)
        return obj

    def value(obj, prop, v):
        if isinstance(v, str):
            obj.setExpression(prop, v)
        else:
            setattr(obj, prop, v)

    def placement(obj, x, y, z):
        for axis, v in zip('xyz', (x,y,z)):
            if isinstance(v, str):
                obj.setExpression('Placement.Base.' + axis, v)
            else:
                setattr(obj.Placement.Base, axis, v)
        # FreeCAD returns copies of nested values on some versions.
        p = obj.Placement
        for axis,v in zip('xyz',(x,y,z)):
            if not isinstance(v,str): setattr(p.Base,axis,v)
        obj.Placement=p
        for axis,v in zip('xyz',(x,y,z)):
            if isinstance(v,str): obj.setExpression('Placement.Base.'+axis,v)

    def box(name, length, width, height, x, y, z):
        b = add('Part::Box', name)
        for k,v in [('Length',length),('Width',width),('Height',height)]: value(b,k,v)
        placement(b,x,y,z)
        return b

    def cylinder(name, radius, height, x,y,z, axis=(0,0,1)):
        c=add('Part::Cylinder',name)
        value(c,'Radius',radius); value(c,'Height',height)
        c.Placement.Rotation=App.Rotation(Vector(0,0,1),Vector(*axis))
        placement(c,x,y,z)
        return c

    def sphere(name, radius, x,y,z):
        s=add('Part::Sphere',name);s.Radius=radius;placement(s,x,y,z);return s

    def fuse(name, items):
        f=add('Part::MultiFuse',name);f.Shapes=items;f.Refine=True;return f

    def cut(name, base, tool):
        c=add('Part::Cut',name);c.Base=base;c.Tool=tool;c.Refine=True;return c

    def polygon_plate(name, points, depth, x, y, z=0, side=1):
        """Dimensioned polygon in local XZ, extruded towards outside of van."""
        s=add('Sketcher::SketchObject',name+'_Outline')
        n=len(points)
        for i,(px,pz) in enumerate(points):
            qx,qz=points[(i+1)%n]
            s.addGeometry(Part.LineSegment(Vector(px,pz,0),Vector(qx,qz,0)),False)
        for i in range(n):
            s.addConstraint(Sketcher.Constraint('Coincident',i,2,(i+1)%n,1))
        # Each vertex is explicitly dimensioned, without fixed/block geometry.
        for i,(px,pz) in enumerate(points):
            ix=s.addConstraint(Sketcher.Constraint('DistanceX',i,1,px))
            iz=s.addConstraint(Sketcher.Constraint('DistanceY',i,1,pz))
            s.renameConstraint(ix,'Vertex%d_X'%i)
            s.renameConstraint(iz,'Vertex%d_Z'%i)
        # local X -> global X, local Y -> global Z, normal -> -global Y.
        s.Placement.Rotation=App.Rotation(Vector(1,0,0),90)
        placement(s,x,y,z)
        e=add('Part::Extrusion',name)
        e.Base=s;e.DirMode='Custom';e.Dir=Vector(0,side,0)
        e.LengthFwd=depth;e.Solid=True
        return e

    def leaf(name, halfspan, midz, side, axleexpr, level):
        # Native arc-strip profile gives smooth, shallow spring curvature.
        s=add('Sketcher::SketchObject',name+'_Arc_Profile')
        radius=48.0
        rise=radius-math.sqrt(radius*radius-halfspan*halfspan)
        thickness=0.23
        left=Vector(-halfspan,midz+rise,0);mid=Vector(0,midz,0);right=Vector(halfspan,midz+rise,0)
        lt=Vector(-halfspan,midz+rise+thickness,0);mt=Vector(0,midz+thickness,0);rt=Vector(halfspan,midz+rise+thickness,0)
        s.addGeometry(Part.Arc(left,mid,right),False)
        s.addGeometry(Part.LineSegment(right,rt),False)
        s.addGeometry(Part.Arc(lt,mt,rt),False)
        s.addGeometry(Part.LineSegment(lt,left),False)
        # Both arc strips remain native, editable Sketcher geometry. Initial
        # segment shapes carry dimensional constraints, not opaque shape data.
        for a,p,b,q in [(0,2,1,1),(1,2,2,2),(2,1,3,1),(3,2,0,1)]:
            s.addConstraint(Sketcher.Constraint('Coincident',a,p,b,q))
        # Fully fix each arc by centre and radius; end x coordinates fix span.
        for arc,cy in [(0,midz+radius),(2,midz+thickness+radius)]:
            ci=s.addConstraint(Sketcher.Constraint('DistanceX',arc,3,0.0))
            s.renameConstraint(ci,'CentreX%d'%arc)
            ci=s.addConstraint(Sketcher.Constraint('DistanceY',arc,3,cy))
            s.renameConstraint(ci,'CentreZ%d'%arc)
            ci=s.addConstraint(Sketcher.Constraint('Radius',arc,radius))
            s.renameConstraint(ci,'Radius%d'%arc)
        for arc,pt,xpos in [(0,1,-halfspan),(0,2,halfspan),(2,1,-halfspan),(2,2,halfspan)]:
            ci=s.addConstraint(Sketcher.Constraint('DistanceX',arc,pt,xpos))
            s.renameConstraint(ci,'Span%d_%d'%(arc,pt))
        s.Placement.Rotation=App.Rotation(Vector(1,0,0),90)
        placement(s,axleexpr,side*13.9,'Parameters.AxleZ - 6.24672 mm')
        e=add('Part::Extrusion',name);e.Base=s;e.DirMode='Custom';e.Dir=Vector(0,side,0)
        e.LengthFwd=1.08;e.Solid=True
        return e

    def brake_shoe(name, axleexpr, side, end):
        """Native annular block sector, deliberately clear of the bought wheel."""
        s=add('Sketcher::SketchObject',name+'_Contact_Profile')
        wheelr=float(params.AxleZ.Value)
        ri=wheelr+float(params.BrakeShoeClearance.Value)
        ro=ri+float(params.BrakeShoeDepth.Value)
        theta=math.radians(18)
        a0,a1=(-theta,theta) if end>0 else (math.pi-theta,math.pi+theta)
        def point(r,a):return Vector(r*math.cos(a),r*math.sin(a),0)
        s.addGeometry(Part.ArcOfCircle(Part.Circle(Vector(0,0,0),Vector(0,0,1),ro),a0,a1),False)
        s.addGeometry(Part.LineSegment(point(ro,a1),point(ri,a1)),False)
        s.addGeometry(Part.ArcOfCircle(Part.Circle(Vector(0,0,0),Vector(0,0,1),ri),a0,a1),False)
        s.addGeometry(Part.LineSegment(point(ri,a0),point(ro,a0)),False)
        for a,p,b,q in [(0,2,1,1),(1,2,2,2),(2,1,3,1),(3,2,0,1)]:
            s.addConstraint(Sketcher.Constraint('Coincident',a,p,b,q))
        for arc,label,r,re in [(0,'Outer',ro,'Parameters.AxleZ + Parameters.BrakeShoeClearance + Parameters.BrakeShoeDepth'),
                               (2,'Inner',ri,'Parameters.AxleZ + Parameters.BrakeShoeClearance')]:
            s.addConstraint(Sketcher.Constraint('DistanceX',arc,3,0.0))
            s.addConstraint(Sketcher.Constraint('DistanceY',arc,3,0.0))
            c=s.addConstraint(Sketcher.Constraint('Radius',arc,r));s.renameConstraint(c,label+'Radius')
            s.setExpression('Constraints.'+label+'Radius',re)
            for p,a,suffix in [(1,a0,'Start'),(2,a1,'End')]:
                c=s.addConstraint(Sketcher.Constraint('DistanceY',arc,p,r*math.sin(a)))
                s.renameConstraint(c,label+suffix+'Z')
                sign=1 if math.sin(a)>0 else -1
                s.setExpression('Constraints.'+label+suffix+'Z',str(sign)+'*('+re+')*sin(18 deg)')
        s.Placement.Rotation=App.Rotation(Vector(1,0,0),90)
        placement(s,axleexpr,('' if side>0 else '-')+'(8.25 mm - Parameters.BrakeShoeWidth/2)','Parameters.AxleZ')
        e=add('Part::Extrusion',name);e.Base=s;e.DirMode='Custom';e.Dir=Vector(0,side,0)
        e.setExpression('LengthFwd','Parameters.BrakeShoeWidth');e.Solid=True
        return e

    for side,side_name in [(1,'RH'),(-1,'LH')]:
        bits=[]
        bits.append(box(side_name+'_Glue_Rail','Parameters.BodyLength - 4 mm',1.2,1.3,
                        '-(Parameters.BodyLength - 4 mm) / 2',12.6 if side>0 else -13.8,
                        'Parameters.FloorZ - 2.8 mm'))
        bore_tools=[]
        for axle,axle_name in [(-1,'A'),(1,'B')]:
            xc=('' if axle>0 else '-')+'Parameters.Wheelbase / 2'
            prefix=side_name+'_'+axle_name
            axlez='Parameters.AxleZ - 6.24672 mm'
            # Keep the 40 mm bearing axes. Open the characteristic guard eyes
            # and lower keeper window instead of a solid spade silhouette.
            guard=[(-4.1,13.4),(4.1,13.4),(4.1,11.5),(3.0,7.5),(3.0,2.85),(-3.0,2.85),(-3.0,7.5),(-4.1,11.5)]
            guardstock=polygon_plate(prefix+'_Axleguard_Blank',guard,1.05,xc,side*12.8,axlez,side)
            guardtools=[]
            for eye,dx in [('L',-2.45),('R',2.45)]:
                guardtools.append(cylinder(prefix+'_Guard_Eye_'+eye,0.45,1.5,
                                          xc+(' - ' if dx<0 else ' + ')+str(abs(dx))+' mm',side*12.6,
                                          'Parameters.AxleZ + 2.65 mm',axis=(0,side,0)))
            guardtools.append(box(prefix+'_Keeper_Window',4.5,1.6,0.9,xc+' - 2.25 mm',12.55 if side>0 else -14.15,
                                  'Parameters.AxleZ - 2.72 mm'))
            bits.append(cut(prefix+'_Open_Axleguard',guardstock,fuse(prefix+'_Axleguard_Tools',guardtools)))
            # Lower tie bar and bearing housing stay connected to the guard.
            bits.append(box(prefix+'_Tie_Bar',6.4,1.45,0.7,xc+' - 3.2 mm',13.1 if side>0 else -14.55,
                            'Parameters.AxleZ - 3.4 mm'))
            seat_inner=('' if side>0 else '-')+'(Parameters.BearingSpacing / 2 - Parameters.BearingDepth / 2)'
            box_y=seat_inner if side>0 else '-(Parameters.BearingSpacing / 2 - Parameters.BearingDepth / 2) - 2.85 mm'
            bearing_outline=[(-1.7,-1.7),(1.7,-1.7),(2.05,-1.35),(2.05,1.35),(1.7,1.7),(-1.7,1.7),(-2.05,1.35),(-2.05,-1.35)]
            bits.append(polygon_plate(prefix+'_Axlebox_Casting',bearing_outline,2.85,xc,seat_inner,'Parameters.AxleZ',side))
            capbase=('' if side>0 else '-')+'(Parameters.BearingSpacing / 2 - Parameters.BearingDepth / 2 + 2.65 mm)'
            bits.append(cylinder(prefix+'_Roller_Cap',1.52,0.78,xc,capbase,'Parameters.AxleZ',axis=(0,side,0)))
            bits.append(cylinder(prefix+'_Cap_Flange_Rim',1.65,0.18,xc,capbase,'Parameters.AxleZ',axis=(0,side,0)))
            bits.append(cylinder(prefix+'_Roller_Cap_Centre',1.13,0.24,xc,
                                 ('' if side>0 else '-')+'(Parameters.BearingSpacing / 2 - Parameters.BearingDepth / 2 + 3.34 mm)',
                                 'Parameters.AxleZ',axis=(0,side,0)))
            for bolt,bx,bz in [('LT',-1.65,1.25),('RT',1.65,1.25),('LB',-1.65,-1.25),('RB',1.65,-1.25)]:
                bits.append(cylinder(prefix+'_Axlebox_Bolt_'+bolt,0.22,0.25,xc+(' + ' if bx>=0 else ' - ')+str(abs(bx))+' mm',
                                     ('' if side>0 else '-')+'(Parameters.BearingSpacing / 2 - Parameters.BearingDepth / 2 + 2.7 mm)',
                                     'Parameters.AxleZ'+(' + ' if bz>=0 else ' - ')+str(abs(bz))+' mm',axis=(0,side,0)))
            # Spring clamp forms the common solid joining the separate leaves.
            bits.append(box(prefix+'_Spring_Saddle',1.3,1.75,4.2,xc+' - 0.65 mm',13.5 if side>0 else -15.25,
                            'Parameters.AxleZ + 1.3 mm'))
            for level,half in enumerate([6.8,6.25,5.7,5.1,4.5,3.8]):
                bits.append(leaf(prefix+'_Leaf_%02d'%(level+1),half,10.9-level*0.28,side,xc,level))
            # Distinctive sloping long-link suspension hanger cheeks, interpreted
            # from the photograph; lightening apertures remain genuinely open.
            for end,end_name in [(-1,'L'),(1,'R')]:
                outline=[(5.8,13.45),(7.4,13.45),(10.0,6.95),(8.5,6.2),(7.7,7.3)]
                aperture=[(6.62,12.55),(6.97,12.55),(8.93,7.75),(8.57,7.46)]
                if end<0:
                    outline=[(-x,z) for x,z in outline][::-1]
                    aperture=[(-x,z) for x,z in aperture][::-1]
                plate=polygon_plate(prefix+'_Long_Link_'+end_name,outline,0.95,xc,side*13.45,
                                    'Parameters.FloorZ - 16 mm',side)
                slot=polygon_plate(prefix+'_Long_Link_Slot_'+end_name,aperture,1.5,xc,side*13.20,
                                   'Parameters.FloorZ - 16 mm',side)
                link=cut(prefix+'_Slotted_Link_'+end_name,plate,slot)
                bits.append(link)
                bits.append(cylinder(prefix+'_Link_Pin_'+end_name,0.45,0.32,
                                     xc+(' + ' if end>0 else ' - ')+'8.75 mm',side*14.28,
                                     'Parameters.FloorZ - 8.95 mm',axis=(0,side,0)))
                # A rounded spring eye and visible pin replace the R01 cube.
                ex=xc+(' + ' if end>0 else ' - ')+'6.8 mm'
                eye=cylinder(prefix+'_Spring_Eye_Blank_'+end_name,0.55,1.15,ex,side*13.75,
                             'Parameters.AxleZ + 5.1 mm',axis=(0,side,0))
                eyehole=cylinder(prefix+'_Spring_Eye_Bore_'+end_name,0.2,1.4,ex,side*13.65,
                                 'Parameters.AxleZ + 5.1 mm',axis=(0,side,0))
                bits.append(cut(prefix+'_Spring_Eye_'+end_name,eye,eyehole))
                bits.append(cylinder(prefix+'_Spring_Pin_'+end_name,0.28,0.3,ex,side*14.8,
                                     'Parameters.AxleZ + 5.1 mm',axis=(0,side,0)))
                bits.append(cylinder(prefix+'_Upper_Link_Pin_'+end_name,0.34,0.28,
                                     xc+(' + ' if end>0 else ' - ')+'6.65 mm',side*14.25,
                                     'Parameters.FloorZ - 3.95 mm',axis=(0,side,0)))
                # Wheel-adjacent blocks are visible in the primary photographs
                # and supplied TT reference. Clearance is a modelling choice.
                bits.append(brake_shoe(prefix+'_Brake_Block_'+end_name,xc,side,end))
                hanger=[(6.6,8.25),(7.25,8.25),(6.95,14.35),(6.3,14.35)]
                if end<0:hanger=[(-x,z) for x,z in hanger][::-1]
                bits.append(polygon_plate(prefix+'_Brake_Hanger_'+end_name,hanger,0.7,xc,side*7.95,axlez,side))
                bits.append(box(prefix+'_Brake_Hanger_Mount_'+end_name,0.8,5.6,0.5,
                                xc+(' + 6.15 mm' if end>0 else ' - 6.95 mm'),8.0 if side>0 else -13.6,
                                'Parameters.FloorZ - 2 mm'))
            bore_tools.append(cylinder(prefix+'_Bearing_Seat_Tool','Parameters.BearingBore / 2',
                                       'Parameters.BearingDepth + 0.02 mm',xc,
                                       ('' if side>0 else '-')+'(Parameters.BearingSpacing / 2 - Parameters.BearingDepth / 2 - 0.02 mm)',
                                       'Parameters.AxleZ',axis=(0,side,0)))
        stock=fuse(side_name+'_Suspension_Stock',bits)
        # Upper cheeks are relieved inward beneath the separate solebar casting.
        # Inner 0.4 mm remains connected; 0.1 mm transverse clearance to flange.
        clearance=box(side_name+'_Solebar_Clearance', 'Parameters.BodyLength', 3.0, 2.1, '-Parameters.BodyLength/2', 13.85 if side>0 else -16.85, 'Parameters.FloorZ-3.15 mm')
        stock=cut(side_name+'_Suspension_Relieved',stock,clearance)
        bores=fuse(side_name+'_Bearing_Tools',bore_tools)
        cassette=cut('Suspension_'+side_name,stock,bores)
        cassette.Label='Suspension '+side_name+' — open guards, long links and clasp blocks'
        cassette.addProperty('App::PropertyString','ManufacturingNote','Verification')
        cassette.ManufacturingNote='R01 bearing seats retained; 0.35 mm nominal shoe/tread clearance; glue plane FloorZ-1.5 mm; physical fits and fine-detail survival untested.'
        cassette.addProperty('App::PropertyString','EvidenceNote','Verification')
        cassette.EvidenceNote='Guard openings, shaped bearing cover, spring eyes and wheel-adjacent blocks follow photographed character. Exact outlines/clearance are explicit model estimates; no fabrication drawing recovered.'
        finals.append(cassette)

    # Separate underfloor air-brake tray. Components and connecting brackets
    # are interpreted visible detail rather than claimed pipework completeness.
    air=[]
    air.append(box('Air_Mount_Plate',23.0,15.5,0.5,-11.5,-7.75,'Parameters.FloorZ - 2 mm'))
    air.append(cylinder('Reservoir_Barrel',1.65,8.6,-5.0,-3.0,10.4,axis=(1,0,0)))
    air.append(sphere('Reservoir_End_A',1.65,-5.0,-3.0,10.4))
    air.append(sphere('Reservoir_End_B',1.65,3.6,-3.0,10.4))
    for x,name in [(-3.8,'A'),(2.4,'B')]:
        air.append(box('Reservoir_Bracket_'+name,0.75,2.0,3.1,x,-4.0,11.1))
        air.append(cylinder('Reservoir_Band_'+name,1.76,0.55,x,-3.0,10.4,axis=(1,0,0)))
    air.append(cylinder('Brake_Cylinder',1.55,6.7,5.3,-4.7,10.3,axis=(0,1,0)))
    air.append(cylinder('Brake_Cylinder_End',1.75,0.45,5.3,1.7,10.3,axis=(0,1,0)))
    air.append(box('Brake_Cylinder_Bracket',2.5,1.2,3.2,4.0,-0.1,11.1))
    air.append(cylinder('Brake_Pushrod',0.4,4.7,5.3,1.8,10.3,axis=(0,1,0)))
    air.append(box('Brake_Lever',4.5,0.8,0.8,1.1,6.0,9.9))
    air.append(box('Distributor_Body',3.5,3.0,3.5,-8.6,2.5,10.7))
    air.append(box('Distributor_Cap',3.8,3.3,0.45,-8.75,2.35,13.7))
    air.append(cylinder('Air_Pipe_Long',0.28,12.0,-6.7,4.0,11.1,axis=(1,0,0)))
    air.append(cylinder('Air_Pipe_To_Cylinder',0.28,5.0,5.3,-1.0,11.1,axis=(0,1,0)))
    air.append(cylinder('Air_Pipe_To_Reservoir',0.28,7.2,-2.7,-3.2,11.1,axis=(0,1,0)))
    air.append(cylinder('Handbrake_Cross_Shaft',0.48,15.5,0,-7.75,9.0,axis=(0,1,0)))
    air.append(box('Handbrake_Crank',5.6,0.75,1.5,-0.25,6.0,8.85))
    tray=fuse('Air_Brake_Tray',air)
    tray.Label='Air-brake tray — reservoir, cylinder, distributor and linkage'
    tray.addProperty('App::PropertyString','EvidenceNote','Verification')
    tray.EvidenceNote='General visible arrangement inferred from TT reference and photography; pipe routing and hidden gear are not measured prototype geometry.'
    finals.append(tray)
    doc.recompute()
    for o in finals:
        if o.Shape.isNull() or not o.Shape.isValid() or len(o.Shape.Solids)!=1:
            raise RuntimeError('%s invalid or disconnected: valid=%s solids=%s'%(o.Name,o.Shape.isValid(),len(o.Shape.Solids)))
    return {'components':finals,'construction':[o for o in made if o not in finals]}


if __name__ == '__main__':
    import json
    from pathlib import Path
    doc=App.newDocument('Running_Gear_R02_Probe')
    p=doc.addObject('Spreadsheet::Sheet','Parameters')
    initial={'Wheelbase':'40 mm','AxleZ':str(952/152.4)+' mm','FloorZ':'16 mm','BodyWidth':str(2400/76.2)+' mm',
             'BodyLength':'70 mm','BearingBore':'2 mm','BearingDepth':'1.5 mm','BearingSpacing':'26.2 mm',
             'JointClearance':'0.15 mm','DetailRelief':'0.18 mm'}
    for row,(alias,val) in enumerate(initial.items(),1):
        p.set('A'+str(row),alias);p.set('B'+str(row),val);p.setAlias('B'+str(row),alias)
    doc.recompute()
    result=build_running_gear(doc,p)
    metrics={o.Name:{'valid':o.Shape.isValid(),'solids':len(o.Shape.Solids),'volume':o.Shape.Volume,
                       'bounds':[o.Shape.BoundBox.XMin,o.Shape.BoundBox.XMax,o.Shape.BoundBox.YMin,o.Shape.BoundBox.YMax,o.Shape.BoundBox.ZMin,o.Shape.BoundBox.ZMax]}
             for o in result['components']}
    failures=[(o.Name,list(o.State)) for o in doc.Objects if 'Invalid' in o.State or 'Error' in o.State]
    sketches=[(o.Name,o.FullyConstrained) for o in doc.Objects if o.TypeId=='Sketcher::SketchObject']
    out=Path(__file__).parent/'running_gear_r02_probe';out.mkdir(exist_ok=True)
    doc.saveAs(str(out/'running_gear.FCStd'))
    print(json.dumps({'metrics':metrics,'failures':failures,'sketches':sketches},indent=2),flush=True)
