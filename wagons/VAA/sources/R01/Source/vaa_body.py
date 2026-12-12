"""VAA 200116 R01 body: native VBB R02 construction adapted to VA001D.

Prototype: lot3685, ventilated1/267 / laterVA001D, Tees Yard25September1988.
Original BR main dimensions; selected150px photo controls coarse fittings/livery.
Fine fixing schedules are intentionally omitted where no VAA evidence resolves them.
VBB donor files remain untouched. No custom proxy is needed by the saved document.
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
    """Reusable native fixing-field helper; not used by this VAA build.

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
    note(sketch,'Evidence','Construction method only; VAA fixing schedule unresolved and field omitted.')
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

def parameter_rows():
    return [
        ('BodyWidth',34.2,'inferred exterior','34.0-34.5 mm; inferred beneath 35.328 mm roof envelope'),
        ('WallThickness',0.9,'manufacturing','0.8-1.2 mm inward wall; not prototype plywood thickness'),
        ('DoorSpan',9766/76.2,'D datum / I closed-leaf span','Closed door run anchored to 9766 mm inside length; NOT a working clear doorway'),
        ('DoorHeight',1994/76.2,'D - BR VA001D','Nominal doorway height; doors remain closed; interior is not a scale lining'),
        ('RoofWidth',2692/76.2,'D - BR VA001D','Maximum overall width of roof'),
        ('RoofCrown',3746/76.2,'D - BR VA001D','Crown above rail; controls body end profile too'),
        ('RoofRise',5.8,'E - VA001D diagram trace','5.8 +/-0.5 mm from scaled end outline; circular fitted approximation, not a dimensioned radius'),
        ('RoofHemDrop',1.6,'E - VA001D end outline','1.6 +/-0.4 mm vertical skirt; profile not a measured works section'),
        ('RoofHemThickness',0.25,'manufacturing','Thin supported eaves hem; coupon required'),
        ('RoofThickness',0.8,'manufacturing','0.7-1.1 mm radial roof wall'),
        ('RoofOverhang',0.25,'inferred','Per end; beyond end panel'),
        ('RoofRadius','=(RoofWidth*RoofWidth/4+RoofRise*RoofRise)/(2*RoofRise)','derived','Circular roof section'),
        ('RoofCentreZ','=RoofCrown-RoofRadius','derived','Shared roof/end cylinder centre'),
        ('RibHeight',0.18,'manufacturing','Visible horizontal strip height 0.14-0.25'),
        ('DetailRelief',0.18,'manufacturing','Raised surface relief 0.12-0.25'),
        ('RecessWidth',3.8,'E/I - VAA coarse photo + family','Three latch wells/door; approximate +/-0.4 mm'),
        ('RecessHeight',6.2,'E/I - VAA coarse photo + family','Approximate +/-0.4 mm'),
        ('RecessDepth',0.42,'manufacturing','0.3-0.5; must leave >=0.35 mm wall'),
        ('RecessBottom',6.8,'E/I - VAA coarse photo + family','Above floor; approximately +/-0.4 mm'),
        ('LatchShaftInset',0.45,'I - donor-derived construction','Shaft axis inside right edge of well, viewed from outside; selected VAA photograph does not resolve inset or crank geometry'),
        ('LatchPivotDiameter',0.7,'E/I - VAA coarse photo + family','Supported visible latch boss; plausible 0.6-0.8 mm, not a measured fastener'),
        ('RivetDiameter',0.22,'manufacturing','Supported resin relief; test coupon before production'),
        ('RivetRelief',0.10,'manufacturing','Raised fixing heads, not full spherical rivets'),
        ('HorizontalFixingPitch',1.0,'RECORD ONLY - omitted fixing fields','Inactive donor record only. Dense fixing fields omitted from VAA; pitch and fixing count unverified.'),
        ('VerticalFixingPitch',1.05,'RECORD ONLY - omitted fixing fields','Inactive donor record only. Dense fixing fields omitted from VAA; pitch and fixing count unverified.'),
        ('EndPostFixingDiameter',0.32,'RECORD ONLY - omitted fixing fields','Inactive donor nominal diameter; selected VAA corner fixing size/count unresolved'),
        ('RoofEndFixingDiameter',0.32,'RECORD ONLY - omitted fixing fields','Inactive donor nominal diameter; VAA roof-fascia fixing groups/count unresolved'),
        ('DoorStopBottom',14.0,'I - family method','Above floor; retained provisional family-method stop, selected VAA position unresolved'),
        ('DoorStopHeight',1.6,'E/I - VAA coarse photo + family','Upper and lower stop flanges; exact section is inferred'),
        ('LampBracketOffset',6.1,'I - family method','Off centre, opposite transverse side to the high door stop; +/-0.4 mm'),
        ('VentWidth',13.0,'E - selected thumbnail','13 +/-4 mm, coarse projected-end estimate only'),
        ('VentHeight',5.0,'E - selected thumbnail','5 +/-2 mm; small source limits precision'),
        ('VentProjection',1.8,'I - trial geometry','Projection not measurable; inferred working envelope 1.4-2.4 mm'),
        ('VentTopZ',45.5,'E - selected thumbnail','Top above rail, +/-2 mm'),
        ('VentWall',0.45,'M - resin trial','Inward thickened hood/cheeks;0.40-0.60 mm trial, actual vent coupon required'),
        ('VentBacking',0.35,'M - resin trial','Closed backing for glue/support; prototype visible backing unresolved'),
        ('VentPegDiameter',0.8,'M - locating interface','Two blind locating pegs per hood; print-fit unproven'),
        ('VentPegDepth',0.55,'M - locating interface','Into0.65mm-deep blind pockets,0.25mm substrate remains at baseline'),
        ('VentEndAOffsetY',0.0,'I - selected near end','Centred working estimate; identify EndA as photographed end convention'),
        ('VentEndBOffsetY',0.0,'I - unseen end','Independently editable; symmetry assumption, not photographic verification'),
        ('RailfreightBandBottom',34.38,'E - selected photo','Approximate +/-1.1mm; divides coplanar paint faces only, leaves solid volume/envelope unchanged'),
    ]

def build_body(B):
    B=BodyBuilder(B.d,B.g,B.p)
    parts=[]; solids=[]; cutters=[]; fixing_fields=[]
    # Four connected plates. The curved upper boundary is cut from a shared
    # true circular parent surface, rather than tessellated source geometry.
    for s in (-1,1):
        y='$BodyWidth/2-$WallThickness' if s==1 else '-$BodyWidth/2'
        solids.append(B.box('SideWall_'+str(s),'$FrameLength','$WallThickness','$RoofCrown-$FloorHeight','-$FrameLength/2',y,'$FloorHeight'))
        x='$FrameLength/2-$WallThickness' if s==1 else '-$FrameLength/2'
        solids.append(B.box('EndWall_'+str(s),'$WallThickness','$BodyWidth','$RoofCrown-$FloorHeight',x,'-$BodyWidth/2','$FloorHeight'))
    shellbox=B.fuse('FourWallParent',solids)
    bodycap=B.cyl('BodyUpperProfile','$RoofRadius-$RoofThickness-$JointClearance','$FrameLength+2', '-$FrameLength/2-1',0,'$RoofCentreZ',(1,0,0))
    shell=B.common('CurvedEndParent',shellbox,bodycap)
    detail=[]
    for side in (-1,1):
        # Local u increases from left to right when viewed from outside. Opposite
        # side is a 180-degree rotational counterpart, not a careless mirror.
        m=1 if side==-1 else -1
        def xx(u): return '('+str(m)+')*('+u+')'
        def face_y(depth): return '$BodyWidth/2-'+str(depth) if side==1 else '-$BodyWidth/2-'+str(depth)
        def strip(name,x,l,z,h,rel=None):
            r=str(rel) if rel is not None else '$DetailRelief'
            y='$BodyWidth/2-0.035' if side==1 else '-$BodyWidth/2-('+r+')'
            return B.box(name,l,'('+r+')+0.035',h,x,y,z)
        # Two large sliding leaves, seven narrow horizontal ribs each.
        for half in (-1,1):
            start='-$DoorSpan/2+0.22' if half==-1 else '0.25'
            ln='$DoorSpan/2-0.47'
            for k in range(1,8):
                detail.append(strip('Side%d_Door%d_Rib%d'%(side,half,k),start,ln,'$FloorHeight+$DoorHeight*%g/8-$RibHeight/2'%k,'$RibHeight'))
            for k,z in [('Sill','$FloorHeight+0.15'),('Top','$FloorHeight+$DoorHeight-0.32')]:
                detail.append(strip('Side%d_Door%d_%s'%(side,half,k),start,ln,z,0.32,'$DetailRelief+0.07'))
        # The meeting seal and end stopping posts remain heavier than the ribs.
        detail.append(strip('Side%d_CentreSeal'%side,-0.25,0.5,'$FloorHeight','$DoorHeight+0.4','$DetailRelief+0.1'))
        for end in (-1,1):
            sx='-$FrameLength/2' if end==-1 else '$DoorSpan/2'
            detail.append(strip('Side%d_EndPost%d'%(side,end),sx,'($FrameLength-$DoorSpan)/2','$FloorHeight','$DoorHeight+0.6','$DetailRelief+0.12'))
        detail.append(strip('Side%d_Cantrail'%side,'-$FrameLength/2','$FrameLength','$FloorHeight+$DoorHeight+0.12',0.42,0.15))
        detail.append(strip('Side%d_LowerDoorTrack'%side,'-$DoorSpan/2','$DoorSpan','$FloorHeight-0.04',0.38,'$DetailRelief+0.32'))
        well_regions=[]
        # Handle boxes are cut after the rib network is fused, so the horizontal
        # strips do not incorrectly run through the recessed handles.
        for i,f in enumerate((0.20,0.50,0.80),1):
            shaft_local='(-$DoorSpan/2+($DoorSpan/2)*%.4f)'%f
            centre='('+shaft_local+')-($RecessWidth/2-$LatchShaftInset)'
            xc=xx(centre)
            left='('+xc+')-$RecessWidth/2'
            yy='$BodyWidth/2-$RecessDepth' if side==1 else '-$BodyWidth/2-0.8'
            cutters.append(B.box('Side%d_LatchWell%d'%(side,i),'$RecessWidth','$RecessDepth+0.8','$RecessHeight',left,yy,'$FloorHeight+$RecessBottom'))
            well_regions.append((B.val(left),B.val(left)+B.val('$RecessWidth'),
                                 B.val('$FloorHeight+$RecessBottom'),B.val('$FloorHeight+$RecessBottom+$RecessHeight')))
            # Very shallow vertical reinforcement beside each operating shaft.
            shaftx=xx(shaft_local)
            detail.append(strip('Side%d_HandleColumn%d'%(side,i),'('+shaftx+')-0.08',0.16,'$FloorHeight+0.45','$DoorHeight-0.9',0.10))
        # Narrow outer grab well retained as donor-derived inference; VAA detail unresolved.
        rc=xx('$DoorSpan*0.476')
        yy='$BodyWidth/2-$RecessDepth' if side==1 else '-$BodyWidth/2-0.8'
        cutters.append(B.box('Side%d_OuterGrabWell'%side,0.95,'$RecessDepth+0.8',4.8,'('+rc+')-0.475',yy,'$FloorHeight+8.35'))
        well_regions.append((B.val(rc)-.475,B.val(rc)+.475,B.val('$FloorHeight+8.35'),B.val('$FloorHeight+13.15')))
        # The BR diagram outline supports seven horizontal
        # ribs and three handle positions. The selected photo confirms three wells only. The donor's dense regular fixing
        # pattern and extra vertical strips were NOT verified on VAA200116.
        # They are deliberately omitted, not presented as a historical count.
    shell=B.fuse('BodyAndSurfaceFraming',[shell]+detail)
    well_tools=B.fuse('HandleWellTools',cutters)
    shell=B.cut('BodyWithRecessedHandleWells',shell,well_tools)
    clipped=[B.cut(field.Name+'OutsideWells',field,well_tools) for field in fixing_fields]
    fittings=[]
    for side in (-1,1):
        m=1 if side==-1 else -1
        # Recess bottoms stay continuous; handles are supported relief parts.
        for i,f in enumerate((0.20,0.50,0.80),1):
            centre='(-$DoorSpan/2+($DoorSpan/2)*%.4f)-($RecessWidth/2-$LatchShaftInset)'%f
            xc='(%d)*('%m+centre+')'
            shaftx='('+xc+')+(%d)*($RecessWidth/2-$LatchShaftInset)'%m
            y='$BodyWidth/2-$RecessDepth-0.025' if side==1 else '-$BodyWidth/2+$RecessDepth-0.31'
            fittings.append(B.box('Side%d_LatchSpindle%d'%(side,i),0.28,0.335,'$RecessHeight-0.35','('+shaftx+')-0.14',y,'$FloorHeight+$RecessBottom+0.15'))
            # Donor-derived provisional folded lower grip: a horizontal handhold, rising
            # crank, spindle boss and separate slotted keeper. All are shallow
            # supported relief; nothing pretends to be a moving mechanism.
            def lp(u,v):return ('('+xc+')+(%d)*('%m+str(u)+')','$FloorHeight+$RecessBottom+'+str(v))
            outline=[lp('-$RecessWidth/2+0.10',0.62),lp(-0.82,0.62),lp(-0.12,0.96),
                     lp('$RecessWidth/2-$LatchShaftInset+0.36',0.96),lp('$RecessWidth/2-$LatchShaftInset+0.36',1.28),
                     lp(-0.03,1.28),lp(-0.73,0.94),lp('-$RecessWidth/2+0.10',0.94)]
            start='$BodyWidth/2-$RecessDepth-0.025' if side==1 else '-$BodyWidth/2+$RecessDepth+0.025'
            fittings.append(side_profile(B,'Side%d_CrankedLatch%d'%(side,i),outline,side,start,0.335))
            keeperx='('+xc+')+(%d)*(-0.30)-0.25'%m
            keeper=B.box('Side%d_LatchKeeperBlank%d'%(side,i),0.5,0.22,1.75,keeperx,
                         '$BodyWidth/2-$RecessDepth-0.025' if side==1 else '-$BodyWidth/2+$RecessDepth-0.195',
                         '$FloorHeight+$RecessBottom+0.25')
            slot=B.box('Side%d_LatchKeeperSlot%d'%(side,i),0.18,0.5,0.48,'('+keeperx+')+0.16',
                       '$BodyWidth/2-$RecessDepth-0.10' if side==1 else '-$BodyWidth/2+$RecessDepth-0.40',
                       '$FloorHeight+$RecessBottom+1.4')
            fittings.append(B.cut('Side%d_SlottedLatchKeeper%d'%(side,i),keeper,slot))
            yy='$BodyWidth/2-$RecessDepth-0.025' if side==1 else '-$BodyWidth/2+$RecessDepth+0.025'
            fittings.append(B.cyl('Side%d_LatchPivot%d'%(side,i),'$LatchPivotDiameter/2',0.37,shaftx,yy,'$FloorHeight+$RecessBottom+1.1',(0,side,0)))
        xc='(%d)*($DoorSpan*0.476)'%m
        y='$BodyWidth/2-$RecessDepth-0.025' if side==1 else '-$BodyWidth/2+$RecessDepth-0.31'
        fittings.append(B.box('Side%d_OuterGrab'%side,0.24,0.335,3.5,'('+xc+')-0.12',y,'$FloorHeight+8.95'))
    # Plain end sheets: no fictitious corrugations, vents, windows or ladders.
    for e in (-1,1):
        fx='$FrameLength/2-0.03' if e==1 else '-$FrameLength/2-0.14'
        for s in (-1,1):
            y='$BodyWidth/2-0.68' if s==1 else '-$BodyWidth/2'
            fittings.append(B.box('End%d_CornerStrap%d'%(e,s),0.17,0.68,'$DoorHeight+0.55',fx,y,'$FloorHeight'))
            # VAA end fixing count unresolved; no donor pair/single pattern.
        r='$RoofRadius-$RoofThickness-$JointClearance'
        outer=B.cyl('End%d_CurvedStrapOuter'%e,r,0.17,fx,0,'$RoofCentreZ',(1,0,0))
        inner=B.cyl('End%d_CurvedStrapInner'%e,'('+r+')-0.42',0.5,'('+fx+')-0.15',0,'$RoofCentreZ',(1,0,0))
        ring=B.cut('End%d_CurvedStrapRing'%e,outer,inner)
        clip=B.box('End%d_CurvedStrapClip'%e,1,'$BodyWidth',10,'('+fx+')-0.3','-$BodyWidth/2','$RoofCrown-9')
        fittings.append(B.common('End%d_CurvedTopStrap'%e,ring,clip))
        # The high corner projection is a door stop, not a lamp iron.
        by='(%d)*($BodyWidth/2-0.7)'%e
        fittings.append(B.box('End%d_CornerDoorStopBase'%e,0.45,1.1,'$DoorStopHeight',fx,'('+by+')-0.55','$FloorHeight+$DoorStopBottom'))
        tipx='$FrameLength/2+0.1' if e==1 else '-$FrameLength/2-0.9'
        fittings.append(B.box('End%d_CornerDoorStopLowerFlange'%e,0.8,1.1,0.28,tipx,'('+by+')-0.55','$FloorHeight+$DoorStopBottom'))
        fittings.append(B.box('End%d_CornerDoorStopUpperFlange'%e,0.8,1.1,0.28,tipx,'('+by+')-0.55','$FloorHeight+$DoorStopBottom+$DoorStopHeight-0.28'))
        ly='(%d)*$LampBracketOffset'%(-e)
        fittings.append(B.box('End%d_LowLampBracketBase'%e,0.45,0.60,1.7,fx,'('+ly+')-0.30','$FloorHeight+0.8'))
        fittings.append(B.box('End%d_LowLampBracketShelf'%e,0.8,0.44,0.22,tipx,'('+ly+')-0.22','$FloorHeight+1.15'))
        tonguex='$FrameLength/2+0.65' if e==1 else '-$FrameLength/2-0.9'
        fittings.append(B.box('End%d_LowLampBracketTongue'%e,0.25,0.40,1.4,tonguex,'('+ly+')-0.20','$FloorHeight+1.15'))
    body=B.fuse('DetailedBodyExterior', [shell]+fittings)
    # R02: the R01 post/hem distance was only 0.01404 mm. Concealed relief
    # enforces the named per-side fit without thinning the visible 0.25 mm hem.
    eaves_reliefs=[]
    eaves_inner='$RoofWidth/2-$RoofHemThickness-$JointClearance'
    for side in (-1,1):
        yy=eaves_inner if side==1 else '-('+eaves_inner+')-2'
        eaves_reliefs.append(B.box('ConcealedEavesRelief'+str(side),
            '$FrameLength+2',2,20,'-$FrameLength/2-1',yy,
            '$RoofCrown-$RoofRise-$RoofHemDrop-$JointClearance'))
    eaves_tools=B.fuse('ConcealedEavesReliefTools',eaves_reliefs)
    body=B.cut('BodyWithEavesClearance',body,eaves_tools)
    pads=[];holes=[]
    for a in (-1,1):
        for s in (-1,1):
            tag=('%d_%d'%(a,s)).replace('-','M')
            cx='(%d)*$BodyMountX'%a;cy='(%d)*$BodyMountY'%s
            py='$BodyMountY-2.6' if s==1 else '-$BodyWidth/2+$WallThickness-0.1'
            pads.append(B.box('BodyFloorFixingFoot'+tag,7.0,'$BodyWidth/2-$WallThickness-$BodyMountY+2.7','$BodyMountBossHeight','('+cx+')-3.5',py,'$FloorHeight'))
            holes.append(B.cyl('BodyFloorFixingHole'+tag,'$BodyMountClearance/2','$BodyMountBossHeight+0.2',cx,cy,'$FloorHeight-0.1'))
            nut=B.add('Part::Prism','CaptiveNutPocket'+tag);nut.Polygon=6
            B.ex(nut,'Circumradius','($BodyMountNutAF+2*$JointClearance)/sqrt(3)')
            B.ex(nut,'Height',1.55)
            for axis,val in [('x',cx),('y',cy),('z','$FloorHeight+$BodyMountBossHeight-1.45')]:B.ex(nut,'Placement.Base.'+axis,val)
            holes.append(nut)
    body=B.cut('BodySubstrateFinished',B.fuse('BodyWithFloorFixingFeet',[body]+pads),B.fuse('BodyFixingHoleTools',holes))
    vent_pockets=[]
    for e in (-1,1):
        ey='$VentEndAOffsetY' if e<0 else '$VentEndBOffsetY'
        for k,sgn in enumerate((-1,1)):
            yy='('+ey+')+(%d)*$VentWidth*0.27'%sgn
            xx='-$FrameLength/2-0.02' if e<0 else '$FrameLength/2+0.02'
            vent_pockets.append(B.cyl('VentPocket%d_%d'%(e,k),
                '$VentPegDiameter/2+$JointClearance','$VentPegDepth+0.12',xx,yy,
                '$VentTopZ-$VentHeight*0.55',(-e,0,0)))
    body=B.cut('BodyWithVentilatorPockets',body,B.fuse('VentilatorPocketTools',vent_pockets))
    # Finish all subtractive operations before adding the dense fixing relief.
    # Each simple field receives the same eaves trimming independently; a
    # later parameter edit must not cut thousands of already unified edges.
    clipped=[B.cut(field.Name+'ClearOfEaves',field,eaves_tools) for field in clipped]
    body=B.fuse('BodyShell',[body]+clipped)
    # Split coplanar exterior faces at the livery boundary. This adds no
    # raised paint or physical material: the united solid and envelope stay
    # unchanged. Native per-face colours can follow the red/grey separation.
    paintclip=B.box('PaintUpperRegion','$FrameLength+20','$BodyWidth+20',30,
        '-$FrameLength/2-10','-$BodyWidth/2-10','$RailfreightBandBottom')
    upper=B.common('BodyPaintUpper',body,paintclip)
    lower=B.cut('BodyPaintLower',body,paintclip)
    body=B.fuse('VAAColourSeparatedShell',[upper,lower]);body.Refine=False
    note(body,'FixingSchedule','Dense donor fixing fields omitted: VAA count, type and positions unresolved. HorizontalFixingPitch and VerticalFixingPitch are retained record-only aliases and do not alter this VAA geometry.')
    note(body,'Prototype','VAA200116, lot3685, diagram1/267 / VA001D, Tees Yard25September1988. Seven ribs and three LH operating wells; exact fixing counts omitted. Opposite side inferred.')
    note(body,'Manufacturing','Open top and bottom; closed non-working doors. Wall increased inward. Four M1.6 screws through the removable floor enter nuts loaded from above into open hexagonal pockets. Trial hardware dimensions require measurement. No hidden resin cavity. Latch count and coarse locations have selected-photo support; local relief and crank proportions remain donor-derived inference/manufacturing allowances.')
    parts.append(dict(id='01_VAA_Body',object=body,process='resin',description='VAA shell, two closed full-length leaves per side, ventilator mounting pockets and recessed latches',explode=[0,0,17]))
    # Separate true cylindrical roof with two internal locating ribs. The ribs
    # approach the end plates with the declared per-side axial allowance.
    roofout=B.cyl('RoofOuterSurface','$RoofRadius','$FrameLength+2*$RoofOverhang','-$FrameLength/2-$RoofOverhang',0,'$RoofCentreZ',(1,0,0))
    roofin=B.cyl('RoofInnerSurface','$RoofRadius-$RoofThickness','$FrameLength+2*$RoofOverhang+2','-$FrameLength/2-$RoofOverhang-1',0,'$RoofCentreZ',(1,0,0))
    roofring=B.cut('RoofRadialShell',roofout,roofin)
    clip=B.box('RoofArcTrim','$FrameLength+2*$RoofOverhang+1','$RoofWidth',20,'-$FrameLength/2-$RoofOverhang-0.5','-$RoofWidth/2','$RoofCrown-$RoofRise-$RoofThickness-0.5')
    roof=B.common('RoofArc',roofring,clip)
    tabs=[]
    for side in (-1,1):
        yy='$RoofWidth/2-$RoofHemThickness' if side==1 else '-$RoofWidth/2'
        tabs.append(B.box('RoofEavesHem'+str(side),'$FrameLength+2*$RoofOverhang','$RoofHemThickness','$RoofHemDrop+0.06','-$FrameLength/2-$RoofOverhang',yy,'$RoofCrown-$RoofRise-$RoofHemDrop'))
    for e in (-1,1):
        xp='$FrameLength/2-$WallThickness-$JointClearance-1.0' if e==1 else '-$FrameLength/2+$WallThickness+$JointClearance'
        out=B.cyl('RoofLocatorOuter'+str(e),'$RoofRadius-$RoofThickness+0.08',1.0,xp,0,'$RoofCentreZ',(1,0,0))
        inn=B.cyl('RoofLocatorInner'+str(e),'$RoofRadius-$RoofThickness-1.0',1.5,'('+xp+')-0.25',0,'$RoofCentreZ',(1,0,0))
        ar=B.cut('RoofLocatorRing'+str(e),out,inn)
        tr=B.box('RoofLocatorTrim'+str(e),2,'$BodyWidth-2*$WallThickness-2*$JointClearance',10,'('+xp+')-0.5','-($BodyWidth-2*$WallThickness-2*$JointClearance)/2','$RoofCrown-8')
        tabs.append(B.common('RoofLocator'+str(e),ar,tr))
        # Fascia fastener schedule is not resolved on the selected VAA.
    roof=B.fuse('RemovableRoof',[roof]+tabs)
    note(roof,'Joint','Two curved internal locating ribs; JointClearance is per side axially and radially at body crown. Roof removed upwards for screw access.')
    parts.append(dict(id='02_VAA_Roof',object=roof,process='resin',description='Smooth circular roof with concealed end locating ribs',explode=[0,0,40]))
    parts.extend(build_ventilators(B))
    # Representative mating strip uses the actual final roof/body definitions.
    # It does not qualify the long unsupported roof: print the actual roof too.
    cutbox=B.box('RoofCouponSection',5.0,'$RoofWidth+4',18,
        '-$FrameLength/2-$RoofOverhang-0.3','-$RoofWidth/2-2','$RoofCrown-12')
    cb=B.common('RoofBodyCoupon',body,cutbox)
    cr=B.common('RoofLidCoupon',roof,cutbox)
    for ident,obj,descr in [('91_RoofFit_Body',cb,'Actual end/side/roof mating strip'),
                            ('92_RoofFit_Roof',cr,'Actual roof arc, hem and end locator strip')]:
        note(obj,'Trial','Print as a pair at the production orientation/material/cure. Use JointClearance0.10/0.15/0.20mm variants. Whole roof still requires actual-part trial.')
        parts.append(dict(id=ident,object=obj,process='resin',description=descr,coupon=True,explode=[0,0,0]))
    return parts

def build_ventilators(B):
    # A weather hood with sloped outer face and open downward mouth. No louvres.
    # EndA is the selected-photo near-end convention; EndB is an independent
    # but initially symmetrical inference. Backing is a manufacture decision.
    parts=[]
    for e in (-1,1):
        tag='A' if e<0 else 'B';ey='$VentEndAOffsetY' if e<0 else '$VentEndBOffsetY'
        face='(%d)*$FrameLength/2'%e
        top='$VentTopZ';bottom='$VentTopZ-$VentHeight'
        # In an X/Z sketch, extrusion alongY produces planar cheeks and hood.
        def p(out,z):return ('('+face+')+(%d)*('%e+out+')',z)
        outer=[p('0',top),p('$VentProjection*0.60',top),
               p('$VentProjection',bottom),p('0',bottom)]
        raw=side_profile(B,'Vent'+tag+'HoodBlank',outer,1,
                         '('+ey+')-$VentWidth/2','$VentWidth')
        inner=[p('$VentBacking',top+'-$VentWall'),
               p('$VentProjection*0.60-$VentWall',top+'-$VentWall'),
               p('$VentProjection-$VentWall+0.1',bottom+'-0.3'),
               p('$VentBacking',bottom+'-0.3')]
        tool=side_profile(B,'Vent'+tag+'OpenMouth',inner,1,
                          '('+ey+')-$VentWidth/2+$VentWall','$VentWidth-2*$VentWall')
        hood=B.cut('Vent'+tag+'DownwardOpenHood',raw,tool)
        pegs=[]
        for k,sgn in enumerate((-1,1)):
            pegs.append(B.cyl('Vent'+tag+'Locator'+str(k),'$VentPegDiameter/2',
                '$VentPegDepth+0.06','('+face+')+(%d)*0.04'%e,
                '('+ey+')+(%d)*$VentWidth*0.27'%sgn,
                '$VentTopZ-$VentHeight*0.55',(-e,0,0)))
        hood=B.fuse('Ventilator'+tag,[hood]+pegs)
        note(hood,'PrototypeEvidence','Single high centred hopper hood on photographed near end. W13+/-4,H5+/-2,top45.5+/-2mm from150px image; projection and exact section inferred. No fixing pattern added.')
        note(hood,'ManufacturingDeparture','0.45mm hood/cheeks;0.35mm closed backing;downward-open simplified cavity;two0.8mm blind locating pegs. Backing and opening shape not fully documented. Physical print/cure/fit NOT RUN.')
        note(hood,'Coverage','Direct coarse selected-wagon appearance' if e<0 else 'UNSEEN END: same-design counterpart inferred; offset independently editable')
        parts.append(dict(id='03_Ventilator_'+tag,object=hood,process='resin',
            description='Separate hopper end ventilator; provisional photographic envelope',explode=[e*18,0,21]))
    return parts

def build_resin_coupon(B):
    B=BodyBuilder(B.d,B.g,B.p)
    base=B.box('ResinCouponBase',27,13,1.2,-13.5,-6.5,0)
    bits=[base]
    # Relief columns increase from left to right: 0.10 / 0.15 / 0.20 / 0.25.
    for i,r in enumerate((0.10,0.15,0.20,0.25)):
        x=-11+i*6.5
        bits.append(B.box('CouponRib'+str(i),4.5,r,r,x,-4.2,1.19))
        bits.append(B.cyl('CouponRivet'+str(i),0.11,r+0.02,x+2,-2.5,1.18))
        # Different small wall gauges, including the actual selected roof hem.
        thick=(0.20,0.25,0.35,0.50)[i]
        bits.append(B.box('CouponWall'+str(i),4.5,thick,2.0,x,0.0,1.19))
        for j in range(i+1):bits.append(B.cyl('CouponIndex%d_%d'%(i,j),0.25,0.2,x+j*.8,4.5,1.19))
    solid=B.fuse('ResinDetailCouponBlank',bits)
    tools=[]
    for i,depth in enumerate((0.20,0.30,0.42,0.50)):
        x=-11+i*6.5
        tools.append(B.box('CouponRecess'+str(i),3.8,1.6,depth+0.02,x,1.4,1.2-depth))
        tools.append(B.box('CouponFineSlot'+str(i),(.15,.20,.30,.40)[i],3.0,.45,x+4.9,-4.5,.78))
    solid=B.cut('ResinDetailCoupon',solid,B.fuse('ResinCouponRecessTools',tools))
    note(solid,'Use','Print with the intended Alpha Model Resin support/orientation and cure. Four columns: rib/relief 0.10,0.15,0.20,0.25; thin walls 0.20,0.25,0.35,0.50. Raised dots identify columns 1-4. Additional 3.8mm recesses0.20/0.30/0.42/0.50mm deep, fine slots0.15/0.20/0.30/0.40mm wide. No production-qualified minimum is implied.')
    return dict(id='90_ResinDetailCoupon',object=solid,process='resin',description='Separate resin relief, rivet and thin-eaves coupon',explode=[0,0,0],coupon=True)
