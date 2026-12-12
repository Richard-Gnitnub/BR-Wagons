"""Production Cov AB / VBB exterior, built solely with native FreeCAD features.

Main datums: BR VB003K. Door divisions and handle layout: calibrated photographs
of 200260, 200280 and 200292 after their conversion to VBA. Through-pipe condition
belongs to the separate chassis; these later photographs do not prove its route.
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

def parameter_rows():
    return [
        ('BodyWidth',34.2,'inferred exterior','34.0-34.5 mm; inferred beneath 35.328 mm roof envelope'),
        ('WallThickness',0.9,'manufacturing','0.8-1.2 mm inward wall; not prototype plywood thickness'),
        ('DoorSpan',9766/76.2,'photo + drawing inference','Closed door run anchored to 9766 mm inside length; NOT a working clear doorway'),
        ('DoorHeight',1994/76.2,'VB003K','Nominal doorway height; doors remain closed; interior is not a scale lining'),
        ('RoofWidth',2692/76.2,'VB003K','Maximum overall width of roof'),
        ('RoofCrown',3746/76.2,'VB003K','Crown above rail; controls body end profile too'),
        ('RoofRise',5.4,'production drawing + photo','5.1-5.7 mm; circular approximation corroborated by rectified 200280 end'),
        ('RoofHemDrop',1.94,'production photo inference','Vertical skirt; with 5.4 rise retains 7.34 mm total crown-to-hem drop; +/-0.3 mm'),
        ('RoofHemThickness',0.25,'manufacturing','Thin supported eaves hem; coupon required'),
        ('RoofThickness',0.8,'manufacturing','0.7-1.1 mm radial roof wall'),
        ('RoofOverhang',0.25,'inferred','Per end; beyond end panel'),
        ('RoofRadius','=(RoofWidth*RoofWidth/4+RoofRise*RoofRise)/(2*RoofRise)','derived','Circular roof section'),
        ('RoofCentreZ','=RoofCrown-RoofRadius','derived','Shared roof/end cylinder centre'),
        ('RibHeight',0.18,'manufacturing','Visible horizontal strip height 0.14-0.25'),
        ('DetailRelief',0.18,'manufacturing','Raised surface relief 0.12-0.25'),
        ('RecessWidth',3.8,'photo estimate','Three latch wells/door; approximate +/-0.4 mm'),
        ('RecessHeight',6.2,'photo estimate','Approximate +/-0.4 mm'),
        ('RecessDepth',0.42,'manufacturing','0.3-0.5; must leave >=0.35 mm wall'),
        ('RecessBottom',6.8,'photo estimate','Above floor; approximately +/-0.4 mm'),
        ('LatchShaftInset',0.45,'drawing + photos','Shaft axis inside the RIGHT edge of the well, viewed from outside'),
        ('LatchPivotDiameter',0.7,'photo estimate','Supported visible latch boss; plausible 0.6-0.8 mm, not a measured fastener'),
        ('RivetDiameter',0.22,'manufacturing','Supported resin relief; test coupon before production'),
        ('RivetRelief',0.10,'manufacturing','Raised fixing heads, not full spherical rivets'),
        ('HorizontalFixingPitch',1.0,'photo regularisation','Top/middle/bottom rows only; 63 sites per leaf; photographed pitch about 0.9-1.1 mm'),
        ('VerticalFixingPitch',1.05,'photo regularisation','24 sites per column starting 1.35 mm above sill; useful range 1.00-1.06 mm'),
        ('EndPostFixingDiameter',0.32,'manufacturing','Photographed heavier corner fixings; printed diameter is an allowance'),
        ('RoofEndFixingDiameter',0.32,'manufacturing','Four paired groups on roof fascia per end; unmeasured head diameter'),
        ('DoorStopBottom',14.0,'two-photo estimate','Above floor; corrected from R01 17.0 mm; approximately +/-0.4 mm'),
        ('DoorStopHeight',1.6,'photo estimate','Upper and lower stop flanges; exact section is inferred'),
        ('LampBracketOffset',6.1,'rectified end photo','Off centre, opposite transverse side to the high door stop; +/-0.4 mm'),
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
        # Narrow outer handle on the other leaf, confirmed by the photographs.
        rc=xx('$DoorSpan*0.476')
        yy='$BodyWidth/2-$RecessDepth' if side==1 else '-$BodyWidth/2-0.8'
        cutters.append(B.box('Side%d_OuterGrabWell'%side,0.95,'$RecessDepth+0.8',4.8,'('+rc+')-0.475',yy,'$FloorHeight+8.35'))
        well_regions.append((B.val(rc)-.475,B.val(rc)+.475,B.val('$FloorHeight+8.35'),B.val('$FloorHeight+13.15')))
        # R02: the two photographs resolve seven subtle fixing columns on each
        # leaf. Only the three LH operating shafts are heavier vertical lines.
        # Continuous horizontal fastener rows occur at the top, middle joint
        # and bottom, not along every one of the seven horizontal stiffeners.
        head_start='$BodyWidth/2-0.02' if side==1 else '-$BodyWidth/2+0.02'
        fields={'Panel':[],'Shaft':[],'Rib':[],'Border':[]}
        fractions=(.10,.20,.35,.50,.65,.80,.90)
        for half in (-1,1):
            base='-$DoorSpan/2' if half==-1 else '0'
            for ci,f in enumerate(fractions,1):
                u='('+base+')+$DoorSpan/2*%.4f'%f
                x=xx(u);is_shaft=half==-1 and f in (.20,.50,.80)
                if not is_shaft:
                    detail.append(strip('Side%d_Leaf%d_FixingLine%d'%(side,half,ci),
                        '('+x+')-0.04',0.08,'$FloorHeight+0.48','$DoorHeight-0.96',0.035))
                for k in range(24):
                    z='$FloorHeight+1.35+$VerticalFixingPitch*%d'%k
                    # Heads at a stiffener crossing stand on that stiffener;
                    # their stems remain embedded into the continuous panel.
                    baseline_z=1.35+1.05*k
                    on_rib=min(abs(baseline_z-B.val('$DoorHeight')*j/8) for j in range(1,8))<.10
                    group='Rib' if on_rib else ('Shaft' if is_shaft else 'Panel')
                    fields[group].append((x,z,'$RivetDiameter'))
            leaf_centre='('+base+')+$DoorSpan/4'
            for row,z,group in [('Top','$FloorHeight+$DoorHeight-0.30','Border'),
                                ('Middle','$FloorHeight+$DoorHeight/2+0.10','Rib'),
                                ('Bottom','$FloorHeight+0.35','Border')]:
                for k in range(63):
                    x=xx('('+leaf_centre+')+(%d)*$HorizontalFixingPitch'%(k-31))
                    fields[group].append((x,z,'$RivetDiameter'))
        for group,points in fields.items():
            # A regularised site at 12.90 mm would leave only a 0.01 mm
            # crescent above the nominal well. Omit complete heads in this
            # 0.20 mm guard instead of presenting unsupported slivers. This
            # selects the fixed fixing topology for this vehicle; surviving
            # centres and radii remain live native expressions.
            points=[p for p in points if not any(
                x0-.20000001<=B.val(p[0])<=x1+.20000001 and z0-.20000001<=B.val(p[1])<=z1+.20000001
                for x0,x1,z0,z1 in well_regions)]
            support={'Panel':'0.035','Shaft':'0.10','Rib':'$DetailRelief','Border':'$DetailRelief+0.07'}[group]
            fixing_fields.append(fixing_field(B,'Side%d_%sFixings'%(side,group),points,side,head_start,
                                             '('+support+')+$RivetRelief+0.02'))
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
            # Photographed folded lower grip: a horizontal handhold, rising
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
            # R02: six close pairs plus five offset singles, measured on the
            # near corner of 200280. Repeated on unseen corners as an explicit
            # family inference; no claim of an exact historical bolt schedule.
            for i,z in enumerate([c+dz for c in (2.3,6.65,10.85,15.55,19.4,23.55) for dz in (-.325,.325)]):
                xx='$FrameLength/2+0.12' if e==1 else '-$FrameLength/2-0.12'
                yy='(%d)*($BodyWidth/2-0.24)'%s
                fittings.append(B.cyl('End%d_PairedCornerFixing%d_%d'%(e,s,i),
                    '$EndPostFixingDiameter/2','$RivetRelief+0.02',xx,yy,'$FloorHeight+%.4f'%z,(e,0,0)))
            for i,z in enumerate((4.1,8.3,12.7,17.0,21.2)):
                xx='$FrameLength/2+0.12' if e==1 else '-$FrameLength/2-0.12'
                yy='(%d)*($BodyWidth/2-0.48)'%s
                fittings.append(B.cyl('End%d_SingleCornerFixing%d_%d'%(e,s,i),
                    '$EndPostFixingDiameter/2','$RivetRelief+0.02',xx,yy,'$FloorHeight+%.4f'%z,(e,0,0)))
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
    # Finish all subtractive operations before adding the dense fixing relief.
    # Each simple field receives the same eaves trimming independently; a
    # later parameter edit must not cut thousands of already unified edges.
    clipped=[B.cut(field.Name+'ClearOfEaves',field,eaves_tools) for field in clipped]
    body=B.fuse('BodyShell',[body]+clipped)
    note(body,'FixingSiteSelection','Regularised fixing sites within a 0.20 mm guard of the nominal handle wells are omitted as whole heads. This avoids tiny unsupported partial heads. The selected site topology is fixed; surviving positions and diameters remain native parameters. Substrate and fixing fields receive their well/eaves cuts separately before the final union. Body mounting bores are completed before the final union.')
    note(body,'Prototype','Representative unnumbered lot 3726 VBB, body details checked against later VBA photographs of 200260, 200280 and 200292.')
    note(body,'Manufacturing','Open top and bottom; closed non-working doors. Wall increased inward. Four M1.6 screws through the removable floor enter nuts loaded from above into open hexagonal pockets. Trial hardware dimensions require measurement. No hidden resin cavity. Relief/latch proportions are declared photographic estimates.')
    parts.append(dict(id='01_BodyShell',object=body,process='resin',description='Open body shell, closed sliding doors, plain ends and fine recessed latches',explode=[0,0,17]))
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
        # Paired fixings belong to the removable roof fascia, above the lower
        # body strap. Pair spacing follows the local tangent of the true arc.
        fascia_r='($RoofRadius-0.38)'
        for gi,yc in enumerate((-14.9,-5.95,5.95,14.9),1):
            y0='(%g)*$RoofWidth/(2692/76.2)'%yc
            for pi,ds in enumerate((-.425,.425),1):
                yp='('+y0+')+(%g)*sqrt('%ds+fascia_r+'^2-('+y0+')^2)/'+fascia_r
                zp='$RoofCentreZ+sqrt('+fascia_r+'^2-('+yp+')^2)'
                xp='$FrameLength/2+$RoofOverhang-0.02' if e==1 else '-$FrameLength/2-$RoofOverhang+0.02'
                tabs.append(B.cyl('RoofEnd%d_Pair%d_Head%d'%(e,gi,pi),
                    '$RoofEndFixingDiameter/2','$RivetRelief+0.02',xp,yp,zp,(e,0,0)))
    roof=B.fuse('RemovableRoof',[roof]+tabs)
    note(roof,'Joint','Two curved internal locating ribs; JointClearance is per side axially and radially at body crown. Roof removed upwards for screw access.')
    parts.append(dict(id='02_Roof',object=roof,process='resin',description='Smooth circular roof with concealed end locating ribs',explode=[0,0,40]))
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
    solid=B.fuse('ResinDetailCoupon',bits)
    note(solid,'Use','Print with the intended Alpha Model Resin support/orientation and cure. Four columns: rib/relief 0.10,0.15,0.20,0.25; thin walls 0.20,0.25,0.35,0.50. Raised dots identify columns 1-4. No production-qualified minimum is implied.')
    return dict(id='90_ResinDetailCoupon',object=solid,process='resin',description='Separate resin relief, rivet and thin-eaves coupon',explode=[0,0,0],coupon=True)
