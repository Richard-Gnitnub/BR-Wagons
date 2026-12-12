"""VBB lot 3726 chassis, independently constructed from native FreeCAD features.

Primary dimensional reference: BR diagram VB003K, lot 3726.  Suspension form
and axlebox arrangement are read from the supplied 200280 photograph; local
sections, spring count, brake plumbing and manufacturing interfaces are openly
inferred.  This does not reuse the OCA source model's shapes.

The saved document needs no Python proxy or this module for ordinary edits.
"""
import math
import FreeCAD as App
import Part, Sketcher
from native import Builder, note

V=App.Vector


def parameter_rows():
    """Rows use the native.sheet four-column convention; model units are mm."""
    return [
        ('HeadstockThickness',1.2,'MODELLING','Printed headstock web; useful range 1.0–1.6.'),
        ('HeadstockBottom',10.6,'INFERRED','Rail datum; lower end-beam profile from photograph.'),
        ('SolebarDepth',3.4,'INFERRED','Channel below floor underside; photograph and VB003K silhouette.'),
        ('SolebarWeb',0.55,'MODELLING','Resin visible channel web, 0.45–0.7.'),
        ('SolebarFlange',0.3,'MODELLING','Resin flange and stiffener minimum; test in chosen material.'),
        ('AxleBayRise',1.2,'INFERRED','Raised lower channel over each axle.'),
        ('AxleBayHalfLength',10.5,'INFERRED','Half the raised channel region; VB003K silhouette.'),
        ('BearingBackWall',0.6,'MODELLING','Material behind the trial bought-bearing bore.'),
        ('BearingMountPilot',1.25,'TRIAL','Pilot for hand-tapped M1.6 screw in FDM bearing block.'),
        ('BearingMountClearance',1.9,'TRIAL','Floor through hole for M1.6 screw; measured hardware required.'),
        ('BearingMountOffset',3.25,'MODELLING','Screw axis ahead of each axle; avoids bearing cup.'),
        ('SpringSpan',18.0,'INFERRED','Top leaf length read approximately from photograph, not manufacturing drawing.'),
        ('SpringSag',0.55,'INFERRED','Top-leaf end-to-centre drop; 0.4–0.8 useful range.'),
        ('SpringRise',4.8,'INFERRED','Top-leaf end above wheel axis.'),
        ('SpringLeafThickness',0.18,'MODELLING','Resin leaf-band thickness; exact production leaf count is unconfirmed.'),
        ('SpringLeafGap',0.1,'MODELLING','Visible relief between ten inferred leaf bands.'),
        ('SpringDepth',1.45,'INFERRED','Transverse visible leaf depth.'),
        ('SuspensionClearance',0.15,'MODELLING','Per-side gap between hidden bearing blocks and cosmetic castings.'),
        ('SuspensionWeb',0.55,'MODELLING','Resin W-iron web; not prototype plate thickness.'),
        ('BrakeClearance',0.6,'MODELLING','Radial gap to nominal bought wheel tread; recheck chosen wheel/flange.'),
        ('BrakeShoeWidth',1.65,'INFERRED','Visible tread block width, positioned clear of flange.'),
        ('HandbrakePivotL',16.0,'PHOTO TRACE','200260 near-broadside: pivot local u about +16 mm; u increases rightwards when viewed from outside. Approx. ±1.5 mm.'),
        ('HandbrakeGuideL',52.0,'PHOTO TRACE','200260 near-broadside: outboard guide local u about +52 mm. Approx. ±1.5 mm; 200280/200292 differ.'),
        ('HandbrakeLengthL',42.0,'PHOTO TRACE','200260 near-broadside: pivot to grip end about 42 mm, local u +16 to +58. Approx. ±2 mm.'),
        ('HandbrakePivotR',16.0,'INFERRED','Opposite-side local u pivot; rotational counterpart of selected 200260 detail, not independently verified.'),
        ('HandbrakeGuideR',52.0,'INFERRED','Opposite-side local u guide; separately editable because same-vehicle opposite side is unverified.'),
        ('HandbrakeLengthR',42.0,'INFERRED','Opposite-side lever length; separately editable, no confirmed two-side symmetry claim.'),
        ('AxleboxDomeRise',0.35,'PHOTO ESTIMATE','Rounded front cap replaces flat lid; depth estimated from 200280 photograph, not a measured casting section.'),
        ('BufferBarrelDiameter',2.5,'PHOTO ESTIMATE','Barrel/head photo height ratio gives roughly 2.2–2.5 mm; choose upper end allowing depth/perspective. Not a prototype drawing dimension.'),
        ('BufferCollarDiameter',2.7,'PHOTO ESTIMATE','Restrained collar over 2.5 mm barrel; local photo estimate, not a measured part.'),
        ('HeadstockRivetDiameter',0.32,'MODELLING','Visible end-beam fixing relief, photo-led pattern; enlarged/resolved for fine resin.'),
        ('VacuumPipeDiameter',0.8,'MODELLING','Bought wire/tube representation; not a printed hose.'),
        ('AirPipeDiameter',0.55,'MODELLING','Bought wire/tube representation; not a printed hose.'),
    ]


def build_chassis(B):
    parts=[]

    def mm(v):
        return B.expr(v)

    def addpart(ident,obj,process,description,explode):
        process=process.lower()
        obj.Label=ident.replace('_',' ')+' — '+description
        note(obj,'ManufacturingProcess',process)
        note(obj,'SourceScope','VB003K principal datums; 200280 photograph for suspension/end equipment; 200260 selected handbrake condition. See parameter evidence and R02 audit for inferences and observed variants.')
        parts.append(dict(id=ident,object=obj,process=process,description=description,explode=list(explode)))
        return obj

    def cut(name,base,tools):
        return B.cut(name,base,B.fuse(name+'Tools',tools))

    def polygon(name,pts,origin,rotation,vec,depth):
        # Independent endpoint constraints avoid unconstrained tracing geometry.
        # The 100 mm local-X offset keeps dimensions away from the zero-distance
        # special case, while placements restore the actual vehicle coordinates.
        s=B.add('Sketcher::SketchObject',name+'Profile')
        s.Placement=App.Placement(V(),rotation)
        for axis,value in zip('xyz',origin):B.ex(s,'Placement.Base.'+axis,value)
        for p,q in zip(pts,pts[1:]+pts[:1]):
            gi=s.addGeometry(Part.LineSegment(V(B.val(p[0]),B.val(p[1]),0),V(B.val(q[0]),B.val(q[1]),0)),False)
            for point,coords in [(1,p),(2,q)]:
                for axis,val in zip('XY',coords):
                    ci=s.addConstraint(Sketcher.Constraint('Distance'+axis,gi,point,B.val(val)))
                    s.setExpression('Constraints['+str(ci)+']',mm(val))
        note(s,'Construction','Native dimensionally constrained outline; matching endpoint expressions form the closed wire.')
        return B.extrude(name,s,vec,depth)

    side_rot=App.Rotation(V(1,0,0),90)
    end_rot=App.Rotation(V(0,1,0),V(0,0,1),V(1,0,0),'ZXY')

    def xz(name,coords,xorigin,yinner,depth,side=1):
        # Sketch normal is -Y.  Positive-side extrusion begins at its outer face.
        outer='('+mm(yinner)+') + ('+mm(depth)+')' if side>0 else '-('+mm(yinner)+')'
        return polygon(name,[('100 mm + ('+mm(x)+')',z) for x,z in coords],
                       ['('+mm(xorigin)+') - 100 mm',outer,0],side_rot,(0,-1,0),depth)

    def ybase(inner,depth,side):
        return inner if side>0 else '-('+mm(inner)+') - ('+mm(depth)+')'

    def cy(name,r,h,x,inner,z,side):
        return B.cyl(name,r,h,x,str(side)+'*('+mm(inner)+')',z,(0,side,0))

    bottom='$FloorHeight-$FloorThickness'
    floor_len='$FrameLength-2*$HeadstockThickness'
    floor_w='$BodyWidth-2*$JointClearance'
    floor_blank=B.box('FloorBlank',floor_len,floor_w,'$FloorThickness',
                      '-$FrameLength/2+$HeadstockThickness','-$BodyWidth/2+$JointClearance',bottom)
    floor_add=[floor_blank];floor_cut=[]
    # Four concealed body fixings make the floor removable from the resin shell.
    # Counterbores enter from below; their depth is distinct from the through bore.
    for bx in [-1,1]:
        for by in [-1,1]:
            tag=('A' if bx<0 else 'B')+('L' if by<0 else 'R')
            xx=str(bx)+'*$BodyMountX';yy=str(by)+'*$BodyMountY'
            floor_cut.append(B.cyl('BodyMountFloorThrough'+tag,'$BodyMountClearance/2',
                                  '$FloorThickness+0.4 mm',xx,yy,bottom+'-0.2 mm'))
            floor_cut.append(B.cyl('BodyMountHeadCounterbore'+tag,'$BodyMountHeadDiameter/2',
                                  0.70,xx,yy,bottom+'-0.05 mm'))
    # Bought wire seats: channels remain accessible from the ends.  Their native
    # holes establish the sizes, without claiming a complete prototype pipe route.
    for pi,(alias,yy) in enumerate([('VacuumPipeDiameter',-4.5),('AirPipeDiameter',4.5)]):
        for j,xx in enumerate([-56,-20,20,56]):
            name='PipeSeat'+str(pi)+str(j)
            rad='$'+alias+'/2+0.6 mm'
            floor_add.append(B.cyl(name+'Blank',rad,1.4,xx-0.7,yy,bottom+'-0.5 mm',(1,0,0)))
            floor_cut.append(B.cyl(name+'Bore','$'+alias+'/2+0.1 mm',1.8,xx-0.9,yy,bottom+'-0.5 mm',(1,0,0)))

    holder_depth='$BearingDepth+$BearingBackWall'
    holder_y='$BearingMouthSpacing/2'
    susp_y='$BearingMouthSpacing/2+$BearingDepth+$BearingBackWall+$SuspensionClearance'
    axle_z='$WheelDiameter/2'
    holder_fix_y='$BearingMouthSpacing/2+($BearingDepth+$BearingBackWall)/2'
    for ai,ax in enumerate([-1,1]):
        xx=str(ax)+'*$Wheelbase/2'
        for si,side in enumerate([-1,1]):
            tag=('A' if ax<0 else 'B')+('L' if side<0 else 'R')
            mount_x='('+xx+')+$BearingMountOffset'
            mount_y=str(side)+'*('+holder_fix_y+')'
            floor_cut.append(B.cyl('HolderFloorDrill'+tag,'$BearingMountClearance/2',
                                  '$FloorThickness+0.4 mm',mount_x,mount_y,bottom+'-0.2 mm'))
            raw=[cy('BearingCore'+tag,2.2,holder_depth,xx,holder_y,axle_z,side),
                 B.box('BearingNeck'+tag,3.8,holder_depth,bottom+'-('+axle_z+')',
                       '('+xx+')-1.9 mm',ybase(holder_y,holder_depth,side),axle_z),
                 B.box('BearingScrewLug'+tag,3.0,holder_depth,4.3,
                       '('+mount_x+')-1.5 mm',ybase(holder_y,holder_depth,side),bottom+'-4.3 mm')]
            holes=[cy('BearingCup'+tag,'$BearingDiameter/2','$BearingDepth+0.02 mm',xx,
                      '$BearingMouthSpacing/2-0.01 mm',axle_z,side),
                   cy('BearingFlange'+tag,'$BearingFlangeDia/2','$BearingFlangeDepth+0.02 mm',xx,
                      '$BearingMouthSpacing/2-0.01 mm',axle_z,side),
                   B.cyl('BearingFixPilot'+tag,'$BearingMountPilot/2',4.2,mount_x,mount_y,bottom+'-4.1 mm')]
            holder=cut('BearingBlock'+tag,B.fuse('BearingBlank'+tag,raw),holes)
            note(holder,'FitStatus','TRIAL: bought flanged bearing dimensions and M1.6 hand-tapped pilot need physical measurement. Remove roof to reach the mounting screw.')
            addpart('Bearing_Block_'+tag,holder,'FDM','removable hidden bought-bearing block',[ax*4,side*18,-7])

    floor=cut('FloorAndPipeSeats',B.fuse('FloorWithSeats',floor_add),floor_cut)
    addpart('Structural_Floor',floor,'FDM','flat floor, bearing fixings and bought-wire seats',[0,0,-17])

    # Open channels follow the production drawing's raised lower edge over axles.
    deep=bottom+'-$SolebarDepth';raised=deep+'+$AxleBayRise'
    x0='-$FrameLength/2+$HeadstockThickness+$JointClearance'
    x1='$FrameLength/2-$HeadstockThickness-$JointClearance'
    lower=[(x0,deep)]
    for ax in [-1,1]:
        xx=str(ax)+'*$Wheelbase/2'
        lower.extend([('('+xx+')-$AxleBayHalfLength-3 mm',deep),
                      ('('+xx+')-$AxleBayHalfLength',raised),
                      ('('+xx+')+$AxleBayHalfLength',raised),
                      ('('+xx+')+$AxleBayHalfLength+3 mm',deep)])
    lower.append((x1,deep))
    for side in [-1,1]:
        tag='L' if side<0 else 'R'
        web_inner='$BodyWidth/2-1.55 mm'
        flange_inner='$BodyWidth/2-2.35 mm'
        flange_depth='2.35 mm-$JointClearance'
        pp=[xz('SolebarWeb'+tag,lower+[(x1,bottom),(x0,bottom)],0,web_inner,'$SolebarWeb',side),
            B.box('SolebarTopFlange'+tag,x1+'-('+x0+')',flange_depth,'$SolebarFlange',x0,
                  ybase(flange_inner,flange_depth,side),bottom+'-$SolebarFlange')]
        lip=lower+[(x,'('+z+')+$SolebarFlange') for x,z in reversed(lower)]
        pp.append(xz('SolebarBottomFlange'+tag,lip,0,flange_inner,flange_depth,side))
        for k,rx in enumerate([-62,-56,-28,-20,-10,0,10,20,28,56,62]):
            pp.append(B.box('SolebarStiffener'+tag+str(k),'$SolebarFlange',flange_depth,
                            '$SolebarDepth',rx, ybase(flange_inner,flange_depth,side),deep))
        addpart('Solebar_'+tag,B.fuse('DetailedSolebar'+tag,pp),'RESIN',
                'open channel with raised axle bays and local stiffeners',[0,side*22,-6])

    # Native curved leaf bands are differences of translated analytic cylinders,
    # clipped to progressive lengths.  This retains smooth circular surfaces.
    for ax in [-1,1]:
        xx=str(ax)+'*$Wheelbase/2'
        for side in [-1,1]:
            tag=('A' if ax<0 else 'B')+('L' if side<0 else 'R')
            sp=[]
            sy=susp_y
            leaf_inner='('+sy+')+0.20 mm'
            R='(($SpringSpan/2)^2+$SpringSag^2)/(2*$SpringSag)'
            spring_top=axle_z+'+$SpringRise'
            for i in range(10):
                half='$SpringSpan/2-'+str(i*0.63)+' mm'
                zc='('+spring_top+')+('+R+')-$SpringSag-'+str(i)+'*($SpringLeafThickness+$SpringLeafGap)'
                low=cy('LeafOuter'+tag+str(i),R,'$SpringDepth',xx,leaf_inner,
                       '('+zc+')-$SpringLeafThickness',side)
                hi=cy('LeafInner'+tag+str(i),R,'$SpringDepth+0.04 mm',xx,
                      '('+leaf_inner+')-0.02 mm',zc,side)
                band=B.cut('LeafCurvedBand'+tag+str(i),low,hi)
                clip=B.box('LeafLimit'+tag+str(i),'2*('+half+')','$SpringDepth+0.1 mm',
                           '$SpringSag+$SpringLeafThickness+0.2 mm',
                           '('+xx+')-('+half+')',ybase('('+leaf_inner+')-0.05 mm','$SpringDepth+0.1 mm',side),
                           '('+spring_top+')-$SpringSag-'+str(i)+'*($SpringLeafThickness+$SpringLeafGap)-$SpringLeafThickness-0.1 mm')
                sp.append(B.common('SpringLeaf'+tag+str(i+1),band,clip))
            # The photograph shows a rounded projecting lid rather than the
            # flat circular disc used in R01.  The rear housing/interface stays
            # fixed; a native analytic spherical cap supplies the visible dome.
            # Keep the literal square as multiplication. FreeCAD 1.0 serialises
            # `(1.55 mm)^2` as `1.55 mm ^ 2`, which changes its numerical value
            # after reopen (a unit power rather than the intended length square).
            dome_r='(1.55 mm * 1.55 mm+$AxleboxDomeRise*$AxleboxDomeRise)/(2*$AxleboxDomeRise)'
            dome=B.add('Part::Sphere','AxleboxDomeSphere'+tag)
            B.ex(dome,'Radius',dome_r)
            for axis,value in [('x',xx),('y',str(side)+'*(('+sy+')+1.78 mm+$AxleboxDomeRise-('+dome_r+'))'),('z',axle_z)]:
                B.ex(dome,'Placement.Base.'+axis,value)
            dome_clip=B.box('AxleboxDomeClip'+tag,3.2,'$AxleboxDomeRise',3.2,
                            '('+xx+')-1.6 mm',ybase('('+sy+')+1.78 mm','$AxleboxDomeRise',side),axle_z+'-1.6 mm')
            sp.append(B.common('AxleboxDomedLid'+tag,dome,dome_clip))
            sp.extend([
                B.box('AxleboxCasting'+tag,4.2,1.6,3.8,'('+xx+')-2.1 mm',ybase(sy,1.6,side),axle_z+'-1.9 mm'),
                cy('AxleboxShoulder'+tag,1.9,0.40,xx,'('+sy+')+1.4 mm',axle_z,side),
                cy('AxleboxPlug'+tag,0.35,0.12,xx,'('+sy+')+1.75 mm+$AxleboxDomeRise',axle_z,side),
                B.box('SpringCentreBand'+tag,1.15,'$SpringDepth+0.4 mm',3.2,
                      '('+xx+')-0.575 mm',ybase(sy,'$SpringDepth+0.4 mm',side),axle_z+'+1.6 mm')])
            # Two small inboard tabs avoid the open-channel flanges and the
            # hidden bearing block.  They bond against the floor underside.
            rear_y='('+sy+')-0.55 mm'
            for end in [-1,1]:
                start='('+xx+')+7 mm' if end>0 else '('+xx+')-12 mm'
                sp.append(B.box('SuspensionFloorTab'+tag+str(end).replace('-','M'),5.0,0.6,0.65,
                                start,ybase(rear_y,0.6,side),bottom+'-0.65 mm'))
            # Two W legs, keeper and inclined hangers stay behind the spring face.
            for end in [-1,1]:
                e=str(end)
                coords=[(e+'*3.05 mm',3.1),(e+'*4.0 mm',3.1),
                        (e+'*8.6 mm',bottom+'-0.2 mm'),(e+'*7.55 mm',bottom+'-0.2 mm')]
                sp.append(xz('WLeg'+tag+str(end).replace('-','M'),coords,xx,rear_y,'$SuspensionWeb',side))
                # The links' precise angle is not obtainable from the dark photo.
                # Use a restrained visible approximation; do not assert a
                # precisely recovered shackle section or pivot spacing.
                coords=[(e+'*($SpringSpan/2-0.7 mm)',spring_top+'-0.4 mm'),
                        (e+'*($SpringSpan/2+0.2 mm)',spring_top+'-0.2 mm'),
                        (e+'*($SpringSpan/2+2.1 mm)',bottom+'-0.1 mm'),
                        (e+'*($SpringSpan/2+1.1 mm)',bottom+'-0.1 mm')]
                link=xz('HangerBlank'+tag+str(end).replace('-','M'),coords,xx,rear_y,0.6,side)
                pinx='('+xx+')+'+e+'*$SpringSpan/2'
                sp.extend([link,
                    cy('SpringEye'+tag+str(end).replace('-','M'),0.55,1.95,pinx,sy,spring_top+'-0.15 mm',side),
                    cy('HangerPin'+tag+str(end).replace('-','M'),0.28,0.20,
                       '('+xx+')+'+e+'*($SpringSpan/2+1.5 mm)','('+rear_y+')+0.55 mm',bottom+'-0.55 mm',side)])
            sp.append(B.box('HornKeeper'+tag,8.1,'$SuspensionWeb',0.55,'('+xx+')-4.05 mm',ybase(rear_y,'$SuspensionWeb',side),2.75))
            assembly=B.fuse('SuspensionDetail'+tag,sp)
            note(assembly,'Inference','Ten progressively shorter leaf bands approximate the photographed pack; exact leaf count and link angles are unconfirmed. All spring detail is rigid cosmetic geometry. No working suspension is claimed.')
            addpart('Suspension_'+tag,assembly,'RESIN','laminated pack, W irons, links and axlebox',[ax*5,side*31,-8])

    # End beams: genuine tapered lower corners and separate coupling/pipe seats.
    for end in [-1,1]:
        tag='A' if end<0 else 'B'
        hx='-$FrameLength/2' if end<0 else '$FrameLength/2-$HeadstockThickness'
        coords=[('100 mm-$BodyWidth/2','$FloorHeight'),('100 mm+$BodyWidth/2','$FloorHeight'),
                ('100 mm+$BodyWidth/2','$HeadstockBottom+1.5 mm'),
                ('100 mm+$BodyWidth/2-1.5 mm','$HeadstockBottom'),
                ('100 mm-$BodyWidth/2+1.5 mm','$HeadstockBottom'),
                ('100 mm-$BodyWidth/2','$HeadstockBottom+1.5 mm')]
        blank=polygon('HeadstockWeb'+tag,coords,[hx,-100,0],end_rot,(1,0,0),'$HeadstockThickness')
        holes=[B.box('CouplingSlot'+tag,'$HeadstockThickness+0.4 mm',1.2,2.2,
                     '('+hx+')-0.2 mm',-0.6,'$BufferHeight-1.1 mm')]
        for side in [-1,1]:
            holes.append(B.cyl('BufferPegSeat'+tag+str(side).replace('-','M'),'0.55 mm+$JointClearance',
                               '$HeadstockThickness+0.4 mm','('+hx+')-0.2 mm',str(side)+'*$BufferSpacing/2',
                               '$BufferHeight',(1,0,0)))
        for suffix,yy,diam in [('Vacuum',-4.5,'$VacuumPipeDiameter+0.2 mm'),('Air',4.5,'$AirPipeDiameter+0.2 mm')]:
            holes.append(B.cyl(suffix+'HeadstockHole'+tag,'('+diam+')/2','$HeadstockThickness+0.4 mm',
                               '('+hx+')-0.2 mm',yy,bottom+'-0.5 mm',(1,0,0)))
        beam=cut('HeadstockBored'+tag,blank,holes)
        # End-plane tracing of 200280 (cross-checked against 200260) exposes
        # paired fixing rows that were absent from R01.  Hidden counterparts and
        # the opposite end are inferred; the pattern is not a works bolt schedule.
        beam_parts=[beam]
        fixings=[(sgn*yy,zz) for sgn in (-1,1)
                 for yy in (6.5,8.0) for zz in (11.1,12.45,13.8,15.1)]
        fixings += [(sgn*yy,zz) for sgn in (-1,1)
                    for yy in (15.0,16.0) for zz in (13.05,13.9,14.85)]
        face=str(end)+'*$FrameLength/2'
        for fi,(fy,fz) in enumerate(fixings):
            riv=B.add('Part::Sphere','HeadstockFixing'+tag+str(fi))
            B.ex(riv,'Radius','$HeadstockRivetDiameter/2')
            riv.Angle1=0; riv.Angle2=90; riv.Angle3=360
            riv.Placement=App.Placement(V(),App.Rotation(V(0,0,1),V(end,0,0)))
            for axis,value in [('x','('+face+')-'+str(end)+'*0.02 mm'),('y',fy),('z',fz)]:
                B.ex(riv,'Placement.Base.'+axis,value)
            beam_parts.append(riv)
        # Neutral name: photographs show the shape, but no obtained primary
        # source identifies its function.  It must not be called a shunter step
        # or used to justify an original VBB vacuum-hose arrangement.  A/B use
        # opposite transverse positions as an explicitly inferred counterpart.
        vc=str(end)+'*8.0 mm'
        bracket_x='('+face+')-0.10 mm' if end>0 else '('+face+')-0.40 mm'
        for wing in (-1,1):
            coords=[('100 mm+('+vc+')+'+str(wing)+'*4.5 mm','$HeadstockBottom+0.35 mm'),
                    ('100 mm+('+vc+')+'+str(wing)+'*3.9 mm','$HeadstockBottom+0.35 mm'),
                    ('100 mm+('+vc+')+'+str(wing)+'*0.15 mm','$HeadstockBottom-3.8 mm'),
                    ('100 mm+('+vc+')+'+str(wing)+'*0.75 mm','$HeadstockBottom-3.8 mm')]
            beam_parts.append(polygon('LowerEndVStrap'+tag+str(wing).replace('-','M'),coords,
                                      [bracket_x,-100,0],end_rot,(1,0,0),0.5))
        loopblank=B.box('LowerEndVTipBlank'+tag,0.5,1.5,1.6,bracket_x,
                        '('+vc+')-0.75 mm','$HeadstockBottom-5.0 mm')
        loopslot=B.box('LowerEndVTipSlot'+tag,0.7,0.55,0.9,'('+bracket_x+')-0.1 mm',
                       '('+vc+')-0.275 mm','$HeadstockBottom-4.65 mm')
        beam_parts.append(B.cut('LowerEndVSlottedTip'+tag,loopblank,loopslot))
        beam=B.fuse('Headstock'+tag,beam_parts)
        note(beam,'FixingPatternEvidence','200280 end-plane photo trace: inner paired columns |Y|6.5/8.0 at Z11.1/12.45/13.8/15.1; outer pairs |Y|15/16 at Z13.05/13.9/14.85 mm. 200260 corroborates grouped rows. Hidden repeats, opposite end and exact counts remain inferred; diameter/relief are fine-resin modelling allowances.')
        note(beam,'LowerVBracketEvidence','Neutral lower end V-bracket: paired diagonal straps and short slotted tip observed below the beam in later VBA 200260/200280 photos. Approximate 9 mm width / 5 mm drop and transverse centre ±8 mm. Function, exact section, handedness and original VBB carry-over remain inferred. This is not labelled or designed as a load-bearing step.')
        note(beam,'CouplingInterface','Pilot rectangular opening only; obtain and measure bought fine screw coupling. No NEM pocket or working coupling is asserted.')
        addpart('Headstock_'+tag,beam,'RESIN','tapered end beam, buffer seats, wire holes and coupling slot',[end*24,0,-5])

        for side in [-1,1]:
            bt=tag+('L' if side<0 else 'R')
            face=str(end)+'*$FrameLength/2';yy=str(side)+'*$BufferSpacing/2'
            def axis_cyl(suffix,r,h,offset):
                return B.cyl('Buffer'+bt+suffix,r,h,'('+face+')+'+str(end)+'*('+mm(offset)+')',yy,'$BufferHeight',(end,0,0))
            pp=[B.box('BufferMount'+bt,0.3,4.4,3.6,
                      face if end>0 else '('+face+')-0.3 mm','('+yy+')-2.2 mm','$BufferHeight-1.8 mm'),
                axis_cyl('Barrel','$BufferBarrelDiameter/2',3.8,0.2),axis_cyl('Collar','$BufferCollarDiameter/2',0.4,3.6),
                axis_cyl('Ram',1.02,'$BufferProjection-4.0 mm-0.60 mm',3.95),
                axis_cyl('Head','$BufferHeadDia/2',0.40,'$BufferProjection-0.65 mm'),
                B.cyl('BufferPeg'+bt,0.55,0.95,'('+face+')+'+str(end)+'*0.05 mm',yy,'$BufferHeight',(-end,0,0))]
            # A shallow analytic spherical cap gives the head its convex face.
            r='(($BufferHeadDia/2)^2+0.25 mm*0.25 mm)/(0.5 mm)'
            sphere=B.add('Part::Sphere','BufferDomeSphere'+bt);B.ex(sphere,'Radius',r)
            for axis,value in [('x','('+face+')+'+str(end)+'*($BufferProjection-('+r+'))'),('y',yy),('z','$BufferHeight')]:
                B.ex(sphere,'Placement.Base.'+axis,value)
            cx='('+face+')+$BufferProjection-0.25 mm' if end>0 else '('+face+')-$BufferProjection'
            clip=B.box('BufferDomeClip'+bt,0.25,'$BufferHeadDia+0.1 mm','$BufferHeadDia+0.1 mm',cx,
                       '('+yy+')-$BufferHeadDia/2-0.05 mm','$BufferHeight-$BufferHeadDia/2-0.05 mm')
            pp.append(B.common('BufferDome'+bt,sphere,clip))
            for by in [-1,1]:
                for bz in [-1,1]:
                    pp.append(B.cyl('BufferBolt'+bt+str(by).replace('-','M')+str(bz).replace('-','M'),0.21,0.16,
                                    '('+face+')+'+str(end)+'*0.26 mm','('+yy+')+'+str(by)+'*1.55 mm',
                                    '$BufferHeight+'+str(bz)+'*1.2 mm',(end,0,0)))
            buffer=B.fuse('HydraulicBuffer'+bt,pp)
            note(buffer,'LocalGeometryEvidence','Principal centres, 520 mm projection and 457 mm head from VB003K. 200280 photo barrel/head heights 38–40 px / 92–107 px indicate about 2.2–2.5 mm barrel at OO, subject to depth/perspective. Barrel 2.5 and collar 2.7 mm are estimates; four mounting bolts and convex head form remain local inferences.')
            addpart('Hydraulic_Buffer_'+bt,buffer,'RESIN',
                    'photo-refined hydraulic barrel, ram and 457 mm prototype head',[end*36,side*3,-2])

    # Production lot 3726 uses air block brakes (VB003K), not the wheel-disc
    # experimental 3696 variant shown in the earlier 1/257 sheet.
    for ax in [-1,1]:
        xx=str(ax)+'*$Wheelbase/2';tag='A' if ax<0 else 'B';pp=[]
        for end in [-1,1]:
            e=str(end);bx='('+xx+')+'+e+'*($WheelDiameter/2+$BrakeClearance+0.55 mm)'
            pp.append(B.box('BrakeCrossbeam'+tag+str(end).replace('-','M'),0.8,19.1,0.65,
                            '('+bx+')-0.4 mm',-9.55,axle_z+'+1.5 mm'))
            for side in [-1,1]:
                st=tag+str(end).replace('-','M')+str(side).replace('-','M')
                shoe_y='8.0 mm' if side>0 else '-8.0 mm-$BrakeShoeWidth'
                shoe_x='('+xx+')+$WheelDiameter/2-0.05 mm' if end>0 else '('+xx+')-$WheelDiameter/2-$BrakeClearance-1.1 mm'
                blank=B.box('BrakeShoeBlank'+st,'$BrakeClearance+1.15 mm','$BrakeShoeWidth',4.4,shoe_x,shoe_y,axle_z+'-2.2 mm')
                bore=B.cyl('BrakeTreadClearance'+st,'$WheelDiameter/2+$BrakeClearance','$BrakeShoeWidth+0.2 mm',
                           xx,'('+shoe_y+')-0.1 mm',axle_z,(0,1,0))
                pp.append(B.cut('CurvedBrakeShoe'+st,blank,bore))
                pp.append(B.box('BrakeHanger'+st,0.7,0.65,bottom+'-('+axle_z+')-1.2 mm',
                                '('+bx+')-0.35 mm',str(side*8.7-0.325),axle_z+'+1.2 mm'))
        pp.append(B.box('BrakePullRod'+tag,'$WheelDiameter+2*$BrakeClearance+1.1 mm',0.65,0.65,
                        '('+xx+')-($WheelDiameter/2+$BrakeClearance+0.55 mm)',-0.325,axle_z+'+1.5 mm'))
        obj=B.fuse('TreadBrakeAssembly'+tag,pp)
        note(obj,'BrakeEvidence','VB003K specifies AIR BLOCK, HAND LEVER. Block shape and linkage routing are representative inferences; 0.6 mm nominal wheel-tread gap is a manufacturing adjustment.')
        addpart('Tread_Brakes_'+tag,obj,'RESIN','four curved blocks with crossbeams and hangers',[ax*5,0,-25])

    for side in [-1,1]:
        tag='L' if side<0 else 'R'
        lever_y='$BodyWidth/2-$JointClearance';depth='0.4 mm'
        # u increases rightwards when viewed from outside, matching the body
        # conventions.  The two controls remain independent: photographs prove
        # inboard/outboard-guide variation, but not two sides of one vehicle.
        direction=-side
        pivot='$HandbrakePivot'+tag;guide='$HandbrakeGuide'+tag
        tip='('+pivot+')+$HandbrakeLength'+tag
        coords=[(pivot,'9.2 mm'),('('+pivot+')+2 mm','9.5 mm'),
                ('('+guide+')-3.2 mm','9.85 mm'),('('+guide+')+0.6 mm','12.55 mm'),
                (tip,'12.85 mm'),(tip,'13.4 mm'),('('+guide+')+0.4 mm','13.1 mm'),
                ('('+guide+')-3.5 mm','10.55 mm'),('('+pivot+')+2 mm','10.2 mm'),
                (pivot,'9.95 mm')]
        coords=[(str(direction)+'*('+x+')',z) for x,z in coords]
        px=str(direction)+'*('+pivot+')';gx=str(direction)+'*('+guide+')'
        pp=[xz('HandbrakeLever'+tag,coords,0,lever_y,depth,side),
            cy('HandbrakePivot'+tag,0.65,0.4,px,lever_y,9.6,side),
            B.box('HandbrakePivotBracket'+tag,0.8,0.4,2.35,'('+px+')-0.4 mm',
                  ybase(lever_y,0.4,side),9.55)]
        guide_blank=B.box('HandbrakeGuideBlank'+tag,0.68,0.4,bottom+'-5.35 mm',
                          '('+gx+')-0.34 mm',ybase(lever_y,0.4,side),5.35)
        guide_holes=[cy('HandbrakePinHole'+tag+str(i),0.12,0.44,gx,'('+lever_y+')-0.02 mm',
                        5.95+0.65*i,side) for i in range(10)]
        pp.append(cut('HandbrakePiercedGuide'+tag,guide_blank,guide_holes))
        # Small glue lands meet the solebar outer web without penetrating it.
        # They replace R01's nearly edge-only floor contact; no floor or bearing
        # interface changes.  Their hidden reach is a deliberate model allowance.
        web_outer='$BodyWidth/2-1.55 mm+$SolebarWeb'
        bridge_depth='('+lever_y+')+0.4 mm-('+web_outer+')'
        for suffix,ux,zz in [('Pivot',px,11.35),('Guide',gx,13.15)]:
            pp.append(B.box('HandbrakeGlueLand'+tag+suffix,1.0,bridge_depth,0.45,
                            '('+ux+')-0.5 mm',ybase(web_outer,bridge_depth,side),zz))
        lever=B.fuse('HandbrakeDetail'+tag,pp)
        note(lever,'PhotoTrace','Selected 200260 visible condition: rectified pivot u≈16.1, guide≈51.8–52.0, grip end≈58.1 mm; about ±1.5–2 mm model uncertainty. Native polygon represents cranked lever, guide and indicative pin holes. 200280/200292 show an inboard guide: unresolved side/vehicle/period variation, not blended into this default.')
        note(lever,'Handedness','L is the selected near-broadside pattern in outside-view local u. R is an explicitly inferred rotational counterpart with independent position and length aliases. No same-vehicle two-side verification.')
        note(lever,'Attachment','Two local glue faces meet the outer solebar web; hidden bridge sections are manufacturing additions. Cosmetic rigid lever; no working brake is claimed.')
        addpart('Handbrake_'+tag,lever,'RESIN',
                '200260-pattern cranked lever, pierced guide and independent side controls',[0,side*27,-5])

    # Low visibility air components are deliberately separate and labelled.
    tank=B.cyl('AirReservoirCylinder',1.75,8,-10,-4,10,(0,1,0))
    mounts=[tank]
    for sy in [-2.7,2.7]:
        mounts.append(B.box('ReservoirStrap'+str(sy).replace('-','M').replace('.','p'),3.6,0.5,0.6,-11.8,sy-0.25,11.0))
        mounts.append(B.box('ReservoirMount'+str(sy).replace('-','M').replace('.','p'),1.2,0.5,bottom+'-11.4 mm',-10.6,sy-0.25,11.4))
    addpart('Air_Reservoir',B.fuse('ReservoirWithMounts',mounts),'RESIN',
            'inferred air reservoir and mounting straps',[0,-5,-28])
    cylinder=B.cyl('BrakeCylinderBody',1.5,4.8,10,0,10.2,(1,0,0))
    pp=[cylinder,B.cyl('BrakeCylinderRod',0.4,4.0,14.7,0,10.2,(1,0,0)),
        B.box('BrakeCylinderBracket',2.3,1.0,bottom+'-11.2 mm',11.0,-0.5,11.2)]
    addpart('Brake_Cylinder',B.fuse('AirBrakeCylinder',pp),'RESIN',
            'inferred pneumatic brake cylinder and pushrod',[0,5,-28])

    # Bought BR screw couplings complete the intended fitted appearance.  These
    # are native connected envelope references, not production couplings or
    # printable working mechanisms; actual purchased hardware sets the fit.
    for end in (-1,1):
        tag='A' if end<0 else 'B'
        face=str(end)+'*$FrameLength/2'
        def exx(offset):return '('+face+')+'+str(end)+'*('+mm(offset)+')'
        hookcentre=exx(1.6)
        outer=B.cyl('CouplingHookOuter'+tag,1.25,0.65,hookcentre,-0.325,'$BufferHeight-0.1 mm',(0,1,0))
        bore=B.cyl('CouplingHookBore'+tag,0.72,0.85,hookcentre,-0.425,'$BufferHeight-0.1 mm',(0,1,0))
        gapx=exx(1.6) if end>0 else exx(3.0)
        gap=B.box('CouplingHookMouth'+tag,1.4,0.85,1.4,gapx,-0.425,'$BufferHeight-0.1 mm')
        hook=cut('CouplingOpenHook'+tag,outer,[bore,gap])
        shankx=exx(-0.65) if end>0 else exx(0.75)
        neckx=exx(0.3) if end>0 else exx(1.65)
        pp=[hook,
            B.box('CouplingSlotShank'+tag,1.4,0.7,0.75,shankx,-0.35,'$BufferHeight+0.1 mm'),
            B.box('CouplingHookNeck'+tag,1.35,0.65,0.5,neckx,-0.325,'$BufferHeight+0.45 mm')]
        xfront=exx(1.8) if end>0 else exx(2.3)
        for ln,(lo,hi) in enumerate([(-4.4,-0.9),(-7.9,-4.4)]):
            label=tag+str(ln)
            zlow='$BufferHeight'+('%+.3f mm'%lo)
            zhigh='$BufferHeight'+('%+.3f mm'%hi)
            straight=hi-lo-1.4
            outerparts=[B.box('CouplingLinkWeb'+label,0.5,1.4,straight,xfront,-0.7,zlow+'+0.7 mm')]
            innerparts=[B.box('CouplingLinkWindow'+label,0.7,0.7,straight,'('+xfront+')-0.1 mm',-0.35,zlow+'+0.7 mm')]
            for cap,zz in [('Bottom',zlow+'+0.7 mm'),('Top',zhigh+'-0.7 mm')]:
                outerparts.append(B.cyl('CouplingLink'+cap+label,0.7,0.5,xfront,0,zz,(1,0,0)))
                innerparts.append(B.cyl('CouplingLinkBore'+cap+label,0.35,0.7,'('+xfront+')-0.1 mm',0,zz,(1,0,0)))
            pp.append(cut('CouplingLink'+label,B.fuse('CouplingLinkBlank'+label,outerparts),innerparts))
        pp.extend([B.cyl('CouplingScrewBoss'+tag,0.28,1.4,exx(2.05),0,'$BufferHeight-5.1 mm'),
                   B.cyl('CouplingTommyBar'+tag,0.12,2.0,exx(2.05),-1,'$BufferHeight-4.4 mm',(0,1,0))])
        coupling=B.fuse('BoughtScrewCouplingReference'+tag,pp)
        note(coupling,'ReferenceOnly','Approximate bought BR screw-coupling envelope: open drawhook, two oval links, screw boss and tommy bar. Indicates the intended fitted appearance and existing pilot slot. No exact product geometry, working mechanism, screw threads or fit certification.')
        note(coupling,'Fitting','Purchase and measure a fine BR screw coupling. The 1.2 × 2.2 mm headstock pilot opening remains unchanged. Reference is excluded from print exports and manufacturing STEP.')
        addpart('Screw_Coupling_'+tag+'_REFERENCE',coupling,'METAL',
                'approximate bought screw-coupling fitting reference',[end*31,0,-10])
        parts[-1]['reference']=True
        parts[-1]['hardware_reference']='BR screw coupling; approximate fitted envelope, no thread or function/fit claim.'

    # These are bought-wire references, not printed parts.  The same native
    # geometry makes the proposed route and the bending dimensions reviewable.
    for label,alias,yy,bend,tail_bottom in [('Vacuum','VacuumPipeDiameter',-4.5,1.3,7.0),
                                           ('Air','AirPipeDiameter',4.5,1.0,8.5)]:
        pipe_z=bottom+'-0.5 mm'
        centre_z=pipe_z+'-'+str(bend)+' mm'
        tail='('+centre_z+')-'+str(tail_bottom)+' mm'
        pp=[B.cyl(label+'StraightPipe','$'+alias+'/2','$FrameLength+3 mm',
                  '-$FrameLength/2-1.5 mm',yy,pipe_z,(1,0,0))]
        for end in [-1,1]:
            name=label+('A' if end<0 else 'B')
            tx=str(end)+'*($FrameLength/2+1.5 mm)'
            torus=B.add('Part::Torus',name+'QuarterBend')
            B.ex(torus,'Radius1',bend);B.ex(torus,'Radius2','$'+alias+'/2')
            torus.Angle1=-180;torus.Angle2=180;torus.Angle3=90
            torus.Placement=App.Placement(V(),App.Rotation(V(0,0,1),180 if end<0 else 0).multiply(App.Rotation(V(1,0,0),90)))
            for axis,value in [('x',tx),('y',yy),('z',centre_z)]:B.ex(torus,'Placement.Base.'+axis,value)
            pp.extend([torus,B.cyl(name+'HoseTail','$'+alias+'/2',tail,
                       '('+tx+')+'+str(end*bend)+' mm',yy,tail_bottom)])
        obj=B.fuse(label+'BoughtPipeReference',pp)
        note(obj,'ReferenceOnly','Bought metal wire or flexible hose representation. Exact underframe route and end-tail geometry are inferred; do not resin-print this reference as a production pipe.')
        note(obj,'BendingTemplate','Main straight = FrameLength + 3 mm; two 90 degree bends at R'+str(bend)+' mm; tails extend to Z'+str(tail_bottom)+' mm. Bend after threading through floor and headstock seats.')
        addpart(label+'_Pipe_REFERENCE',obj,'METAL','bought wire / flexible hose reference',[0,yy,-32])
        parts[-1]['reference']=True
        parts[-1]['wire_template']={
            'diameter_mm':B.val('$'+alias),'main_straight_mm':B.val('$FrameLength+3 mm'),
            'bend_radius_mm':bend,'bend_degrees_each':90,'bend_count':2,
            'tail_length_mm_each':B.val(tail),
            'centreline_cut_length_mm':B.val('$FrameLength+3 mm')+math.pi*bend+2*B.val(tail),
            'route_status':'INFERRED; use displayed native geometry as a fitting template, not certified prototype pipe routing.'}

    coupon=B.box('BearingCouponBlank',21,9,4,-10.5,39.5,0)
    cuts=[]
    for i,delta in enumerate([-0.1,0,0.1]):
        cx=-7+7*i
        cuts.append(B.cyl('CouponBearingSeat'+str(i),'($BearingDiameter+'+str(delta)+' mm)/2',
                          '$BearingDepth+0.05 mm',cx,44,'4.05 mm',(0,0,-1)))
        cuts.append(B.cyl('CouponFlangeSeat'+str(i),'$BearingFlangeDia/2',
                          '$BearingFlangeDepth+0.05 mm',cx,44,'4.05 mm',(0,0,-1)))
    # The notched end identifies the smallest bore, without tiny printed text.
    cuts.append(B.box('CouponSmallEndNotch',1.5,2.0,4.2,-10.6,39.4,-0.1))
    obj=cut('BearingTrialCoupon',coupon,cuts)
    note(obj,'CouponSequence','From notched end: BearingDiameter −0.10 mm, nominal, +0.10 mm. Defaults 2.05 / 2.15 / 2.25 mm; common 2.8 mm depth and 3.2 × 0.4 mm flange seat.')
    note(obj,'CouponUse','Print with the same material, orientation and dimensional compensation as the bearing blocks. Measure the actual bought bearing; this coupon does not validate axle endplay or running.')
    addpart('Bearing_Fit_Coupon',obj,'FDM','three trial bearing seats; NOT an assembly part',[0,0,0])
    parts[-1]['coupon']=True
    B.d.recompute()
    return parts
