"""VAA VA001D chassis, using native, self-contained FreeCAD features.

Separate VAA project derived from VBB R02 interfaces and VCA R01 disc-brake
methods. Original donor files remain unchanged. BR VA001D issue 1 (lot 3685,
ex diagram 1/267) fixes principal dimensions, AIR DISC / HAND LEVER,
DOUBLE LINK suspension, hydraulic 457 mm heads and 952 mm wheels.
BR 1/248 revision 1 (23 March 1972), a same-lot family analogue rather than
the selected ventilated drawing, supports UIC double link, ten-plate
laminated springs and wheel-mounted discs. Ten illustrative leaf bands
and the two-link/shackle topology are inferred for the ventilated wagon;
no selected-wagon dimensional works detail has been recovered.
The static brake annuli and upward service slots are manufacturing
substitutions for prototype wheel-mounted rotating discs.
No through-vacuum pipe is carried into the selected later VAA condition.
Ordinary recompute needs stock FreeCAD only, never this build module.
"""
import math
import FreeCAD as App
import Part, Sketcher
from native import Builder, note
V=App.Vector


def disc_entry_slot(B,xx,yy,axle_z,tag):
    return B.box('DiscAxleEntrySlot'+tag,'$AxleDiameter+2*$DiscAxleClearance','$DiscThickness+0.2 mm',
                 '$DiscDiameter/2+0.3 mm','('+xx+')-$AxleDiameter/2-$DiscAxleClearance',
                 '('+yy+')-0.1 mm',axle_z)


def parameter_rows():
    return [
        ('HeadstockThickness',1.2,'MANUFACTURING','Native mounting architecture; resin web 1.0–1.6 mm.'),
        ('HeadstockBottom',10.6,'INFERRED','Provisional lower end-beam datum retained from construction method; not measured from selected-wagon photograph.'),
        ('SolebarDepth',3.4,'DRAWING TRACE','VA001D raised axle bays and straight centre; estimated depth ±0.4 mm.'),
        ('SolebarWeb',0.55,'MANUFACTURING','Visible resin channel web; not prototype steel thickness.'),
        ('SolebarFlange',0.3,'MANUFACTURING','Supported flange and stiffener thickness; coupon required.'),
        ('SolebarFlangeInset',1.80,'MANUFACTURING','Inboard reach from body face; reduced from donor2.35 to clear26mm-axle double-link plates by0.15mm.'),
        ('AxleBayRise',1.2,'DRAWING TRACE','Shallow lower-flange rise over each axle; diagram silhouette, ±0.3 mm.'),
        ('AxleBayHalfLength',10.5,'DRAWING TRACE','Half raised axle-bay region; silhouette estimate ±1 mm.'),
        ('BearingBackWall',0.6,'REUSED TRIAL','VBB material behind bearing socket; hardware unmeasured.'),
        ('BearingMountPilot',1.25,'REUSED TRIAL','M1.6 hand-tapped pilot in FDM; measure actual screw.'),
        ('BearingMountClearance',1.9,'REUSED TRIAL','Floor M1.6 clearance hole; actual fit NOT RUN.'),
        ('BearingMountOffset',3.25,'REUSED INTERFACE','Fixing axis ahead of axle avoids the bearing cup.'),
        ('SpringSpan',18.0,'SAME-LOT INFERENCE','Same-family VBB envelope; ventilated VAA span unmeasured. Trial estimate ±2 mm.'),
        ('SpringSag',0.6,'INFERRED','Circular laminated-pack approximation, estimated ±0.2 mm.'),
        ('SpringRise',5.0,'INFERRED','Top-leaf ends above nominal axle axis; estimated ±0.6 mm.'),
        ('SpringLeafThickness',0.18,'MANUFACTURING','Ten illustrative bands: BR 1/248 same-lot analogue, not directly verified on VAA 200116.'),
        ('SpringLeafGap',0.08,'MANUFACTURING','Supported relief spacing, not a validated cured opening.'),
        ('SpringDepth',1.45,'INFERRED','Transverse pack depth; no works section obtained.'),
        ('SuspensionClearance',0.15,'MANUFACTURING','Per-side space outside hidden bearing carriers.'),
        ('SuspensionWeb',0.55,'MANUFACTURING','Rigid cosmetic double-shackle strap; no working suspension.'),
        ('DoubleLinkTopPinProjection',0.60,'MANUFACTURING','Short upper pin projection leaves 0.15 mm to inward solebar flange; lower visible pins retain inferred relief.'),
        ('AxleboxDomeRise',0.35,'INFERRED - donor-derived form','Provisional rounded roller-box cap; selected 1988 housing contour and maker unverified.'),
        ('BufferBarrelDiameter',2.5,'INFERRED - donor-derived form','Retained provisional hydraulic barrel; diameter and maker not established for selected 1988 wagon.'),
        ('BufferCollarDiameter',2.7,'INFERRED - donor-derived form','Retained provisional collar; diameter and shape unverified on selected 1988 wagon.'),
        ('HeadstockRivetDiameter',0.32,'MANUFACTURING','Supported fixing relief; exact end-beam count/type unresolved.'),
        ('AirPipeDiameter',0.55,'MANUFACTURING','Bought formed-wire/flexible-hose reference only; no vacuum pipe.'),
        ('DiscDiameter',9.2,'INFERRED','Wheel-face cosmetic rotor; no dimensioned brake works drawing found.'),
        ('DiscThickness',0.2,'MANUFACTURING','Stationary cosmetic rotor with running-wheel clearance.'),
        ('DiscBearingClearance',0.15,'MANUFACTURING','Axial gap between stationary resin disc and FDM bearing-carrier mouth.'),
        ('AirDiscCrossbeamClearance',0.15,'MANUFACTURING','Hidden cosmetic brake crossbeam passes below inferred air route by this vertical gap.'),
        ('DiscCentreY','=(BearingMouthSpacing-DiscThickness)/2-DiscBearingClearance','DERIVED INTERFACE','Outboard disc leaves explicit axial bearing gap; wheel face clearance checked separately.'),
        ('DiscAxleClearance',0.7,'MANUFACTURING','Radial allowance gives 3.4 mm shaft/flange entry opening.'),
        ('HandbrakePivotL',12.0,'INFERRED','Provisional outside-view local u; selected 1988 position unmeasured; ±4 mm.'),
        ('HandbrakeGuideL',37.0,'INFERRED','Provisional compact guide position; selected 1988 detail unresolved; ±4 mm.'),
        ('HandbrakeLengthL',29.0,'INFERRED','Provisional pivot-to-grip; not copied as VAA photographic evidence; ±5 mm.'),
        ('HandbrakePivotR',12.0,'INFERRED','Independent opposite-side control, rotational counterpart not directly proven.'),
        ('HandbrakeGuideR',37.0,'INFERRED','Independent opposite-side guide; two-side condition unresolved.'),
        ('HandbrakeLengthR',29.0,'INFERRED','Independent opposite-side length; two-side condition unresolved.'),
        ('HandbrakePivotHeight',10.3,'INFERRED','Provisional operating pose; selected 1988 handbrake height unresolved.'),
        ('HandbrakeLowHeight',9.1,'INFERRED','Lever crank low point; approximate ±0.6 mm.'),
        ('HandbrakePeakHeight',11.6,'INFERRED','Raised crank before guide; approximate ±0.6 mm.'),
        ('HandbrakeGripHeight',11.0,'INFERRED','Grip end after guide; approximate ±0.6 mm.'),
    ]


def build_chassis(B):
    parts=[]

    def mm(v):
        return B.expr(v)

    def addpart(ident,obj,process,description,explode):
        process=process.lower()
        obj.Label=ident.replace('_',' ')+' — '+description
        note(obj,'ManufacturingProcess',process)
        note(obj,'SourceScope','BR VA001D issue 1, lot 3685, ex 1/267: principal datums, DOUBLE LINK, AIR DISC/HAND LEVER. Selected VAA 200116, Tees Yard 25 September 1988. BR 1/248 same-lot analogue supports ten-plate spring appearance. Local sections, fixing counts, brake layout and opposite-side pose remain inferred. VBB R02 interfaces and VCA/VDA native methods reused; donors unchanged.')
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
    for pi,(alias,yy) in enumerate([('AirPipeDiameter',4.5)]):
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
        flange_inner='$BodyWidth/2-$SolebarFlangeInset'
        flange_depth='$SolebarFlangeInset-$JointClearance'
        pp=[xz('SolebarWeb'+tag,lower+[(x1,bottom),(x0,bottom)],0,web_inner,'$SolebarWeb',side),
            B.box('SolebarTopFlange'+tag,x1+'-('+x0+')',flange_depth,'$SolebarFlange',x0,
                  ybase(flange_inner,flange_depth,side),bottom+'-$SolebarFlange')]
        lip=lower+[(x,'('+z+')+$SolebarFlange') for x,z in reversed(lower)]
        pp.append(xz('SolebarBottomFlange'+tag,lip,0,flange_inner,flange_depth,side))
        for k,rx in enumerate([-62,-56,-28,-20,-10,0,10,20,28,56,62]):
            pp.append(B.box('SolebarStiffener'+tag+str(k),'$SolebarFlange',flange_depth,
                            '$SolebarDepth',rx, ybase(flange_inner,flange_depth,side),deep))
        addpart('Solebar_'+tag,B.fuse('DetailedSolebar'+tag,pp),'RESIN',
                'VAA channel with diagram-traced raised axle bays',[0,side*22,-6])

    # Ten illustrative bands follow original BR 1/248 same-lot family evidence.
    # VA001D explicitly specifies DOUBLE LINK. The selected wagon's exact
    # spring/box section remains unresolved; these are rigid cosmetic parts.
    for ax in [-1,1]:
        xx=str(ax)+'*$Wheelbase/2'
        for side in [-1,1]:
            tag=('A' if ax<0 else 'B')+('L' if side<0 else 'R')
            sp=[];sy=susp_y
            leaf_inner='('+sy+')+0.20 mm'
            R='(($SpringSpan/2)*($SpringSpan/2)+$SpringSag*$SpringSag)/(2*$SpringSag)'
            spring_top=axle_z+'+$SpringRise'
            for i in range(10):
                half='$SpringSpan/2-'+str(i*0.58)+' mm'
                zc='('+spring_top+')+('+R+')-$SpringSag-'+str(i)+'*($SpringLeafThickness+$SpringLeafGap)'
                low=cy('LeafOuter'+tag+str(i),R,'$SpringDepth',xx,leaf_inner,'('+zc+')-$SpringLeafThickness',side)
                hi=cy('LeafInner'+tag+str(i),R,'$SpringDepth+0.04 mm',xx,'('+leaf_inner+')-0.02 mm',zc,side)
                band=B.cut('LeafCurvedBand'+tag+str(i),low,hi)
                clip=B.box('LeafLimit'+tag+str(i),'2*('+half+')','$SpringDepth+0.1 mm',
                           '$SpringSag+$SpringLeafThickness+0.2 mm','('+xx+')-('+half+')',
                           ybase('('+leaf_inner+')-0.05 mm','$SpringDepth+0.1 mm',side),
                           '('+spring_top+')-$SpringSag-'+str(i)+'*($SpringLeafThickness+$SpringLeafGap)-$SpringLeafThickness-0.1 mm')
                sp.append(B.common('SpringLeaf'+tag+str(i+1),band,clip))
            dome_r='(1.55 mm*1.55 mm+$AxleboxDomeRise*$AxleboxDomeRise)/(2*$AxleboxDomeRise)'
            dome=B.add('Part::Sphere','AxleboxDomeSphere'+tag);B.ex(dome,'Radius',dome_r)
            for axis,value in [('x',xx),('y',str(side)+'*(('+sy+')+1.78 mm+$AxleboxDomeRise-('+dome_r+'))'),('z',axle_z)]:B.ex(dome,'Placement.Base.'+axis,value)
            clip=B.box('AxleboxDomeClip'+tag,3.2,'$AxleboxDomeRise',3.2,'('+xx+')-1.6 mm',ybase('('+sy+')+1.78 mm','$AxleboxDomeRise',side),axle_z+'-1.6 mm')
            sp.append(B.common('AxleboxDomedLid'+tag,dome,clip))
            sp.extend([B.box('AxleboxCasting'+tag,4.2,1.6,3.8,'('+xx+')-2.1 mm',ybase(sy,1.6,side),axle_z+'-1.9 mm'),
                cy('AxleboxShoulder'+tag,1.9,0.4,xx,'('+sy+')+1.4 mm',axle_z,side),
                B.box('SpringCentreBand'+tag,1.15,'$SpringDepth+0.4 mm',3.5,'('+xx+')-0.575 mm',ybase(sy,'$SpringDepth+0.4 mm',side),axle_z+'+1.6 mm')])
            # Plain cap: roller-bearing type is documented, but the selected
            # cap/plug/fastener pattern is unresolved and therefore omitted.
            rear_y='('+sy+')-0.55 mm'
            # Hidden horn guides connect axlebox, spring and removable floor.
            for end in [-1,1]:
                e=str(end)
                coords=[(e+'*2.0 mm',axle_z+'-1.0 mm'),(e+'*3.0 mm',axle_z+'-1.0 mm'),
                        (e+'*5.4 mm',bottom+'-0.2 mm'),(e+'*4.2 mm',bottom+'-0.2 mm')]
                sp.append(xz('HornGuide'+tag+str(end).replace('-','M'),coords,xx,sy,0.6,side))
                # Two short articulated link outlines and three pin stations
                # represent a double-link suspension. Pin spacing and angles
                # are unresolved: this is a labelled geometric interpretation,
                # not a recovered VAA works pattern. Positive connection to the
                # upper tab, spring eye and centre band keeps one resin solid.
                eye_x=e+'*$SpringSpan/2'
                eye_z=spring_top+'-0.15 mm'
                knee_x=e+'*($SpringSpan/2+1.65 mm)'
                knee_z=spring_top+'-1.8 mm'
                anchor_x=e+'*($SpringSpan/2+2.45 mm)'
                anchor_z=bottom+'-0.45 mm'
                # Flat, restrained upper lug; no broad VCA long-link triangle.
                lug=[('('+anchor_x+')-0.55 mm',anchor_z+'-0.5 mm'),
                     ('('+anchor_x+')+0.55 mm',anchor_z+'-0.5 mm'),
                     ('('+anchor_x+')+0.55 mm',bottom),
                     ('('+anchor_x+')-0.55 mm',bottom)]
                sp.append(xz('DoubleLinkTopLug'+tag+str(end).replace('-','M'),lug,xx,sy,'$SuspensionWeb',side))
                for stage,(xa,za,xb,zb) in enumerate([(eye_x,eye_z,knee_x,knee_z),
                                                     (knee_x,knee_z,anchor_x,anchor_z)]):
                    # Thin short straps overlap their pin discs at both ends.
                    half='0.25 mm'
                    coords=[('('+xa+')-'+half,za),('('+xa+')+'+half,za),
                            ('('+xb+')+'+half,zb),('('+xb+')-'+half,zb)]
                    sp.append(xz('DoubleLinkStrap'+tag+str(end).replace('-','M')+str(stage),
                                 coords,xx,sy if stage==1 else '('+sy+')+0.22 mm',
                                 '$SuspensionWeb' if stage==1 else 0.70,side))
                for station,(pxoff,zz) in enumerate([(eye_x,eye_z),(knee_x,knee_z),(anchor_x,anchor_z)]):
                    sp.append(cy('DoubleLinkPin'+tag+str(end).replace('-','M')+str(station),
                                 0.43,'$DoubleLinkTopPinProjection' if station==2 else 1.15,
                                 '('+xx+')+('+pxoff+')',sy,zz,side))
                sp.append(cy('SpringEye'+tag+str(end).replace('-','M'),0.55,1.95,
                             '('+xx+')+('+eye_x+')',sy,eye_z,side))
                start='('+xx+')+$SpringSpan/2' if end>0 else '('+xx+')-$SpringSpan/2-5.5 mm'
                sp.append(B.box('SuspensionFloorTab'+tag+str(end).replace('-','M'),5.5,0.60,0.65,
                                start,ybase(sy,0.60,side),bottom+'-0.65 mm'))
            # Cosmetic lower keeper joins the horn structure beneath the axlebox.
            sp.append(B.box('HornKeeper'+tag,6.0,0.6,0.55,'('+xx+')-3 mm',ybase(sy,0.6,side),axle_z+'-1.7 mm'))
            # Keeper fastener count/type not established; no repeated bolt
            # pattern is presented as selected-wagon evidence.
            obj=B.fuse('SuspensionDetail'+tag,sp)
            note(obj,'Inference','VA001D documents DOUBLE LINK and roller bearings. BR 1/248 rev1 is a same-lot family analogue specifying ten-plate laminated springs; the ten visible bands are therefore inferred for ventilated 200116, not independently counted. Local link-pin positions, double-shackle outline, axlebox shape, pack span and sections are provisional. Rigid cosmetic assembly; no working suspension.')
            note(obj,'BodyScrewClearance','Double-link brackets retain clearance outside the26mm-axle bearing blocks. Cosmetic solebar inboard flange reach is reduced0.55mm versus donor to leave0.15mm nominal gap to upper guides/tabs. Hidden fastener clearance is CAD-only; physical screw, driver and wheelset trials NOT RUN.')
            addpart('Suspension_'+tag,obj,'RESIN','VAA inferred double-link, ten-band leaf pack and roller axlebox',[ax*5,side*31,-8])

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
        for suffix,yy,diam in [('Air',4.5,'$AirPipeDiameter+0.2 mm')]:
            holes.append(B.cyl(suffix+'HeadstockHole'+tag,'('+diam+')/2','$HeadstockThickness+0.4 mm',
                               '('+hx+')-0.2 mm',yy,bottom+'-0.5 mm',(1,0,0)))
        beam=cut('HeadstockBored'+tag,blank,holes)
        # Plain headstock face: no unverified VCA or VBB fixing schedule,
        # later V-bracket or through-vacuum opening is carried over.
        beam=B.fuse('Headstock'+tag,[beam])
        note(beam,'FixingPatternEvidence','Beam-fixing pattern omitted pending selected-wagon evidence. VA001D document hydraulic buffers and BR screw coupling; exact end-beam fixing count/type remains open. Plain beam face: VDA external post lands and VBB later-photo V-bracket are not carried over. No vacuum hole.')
        note(beam,'CouplingInterface','Retained 1.2×2.2 mm rectangular pilot opening only; buy and measure fine BR screw coupling. No NEM pocket or certified working fit.')
        addpart('Headstock_'+tag,beam,'RESIN','VAA plain end beam, air-pipe hole and retained buffer/coupling seats',[end*24,0,-5])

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
            r='(($BufferHeadDia/2)*($BufferHeadDia/2)+0.25 mm*0.25 mm)/(0.5 mm)'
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
            note(buffer,'LocalGeometryEvidence','BR VA001D: 520 mm projection, 457 mm head, 1054 mm rail height and 1714 mm centres match VBB R02. Native buffer geometry and locating peg retained. Barrel/collar and four mounting bolts remain inferred details; exact manufacturer not identified.')
            addpart('Hydraulic_Buffer_'+bt,buffer,'RESIN',
                    'hydraulic buffer: BR 457 mm head and 520 mm projection; barrel form inferred',[end*36,side*3,-2])

    # AIR DISC is documented for VAA. Static cosmetic disc construction reuses
    # VDA method, with VAA wheel/bearing datums. Disc detail is inferred and
    # deliberately separate from the rotating bought wheel envelope.
    for ax in [-1,1]:
        xx=str(ax)+'*$Wheelbase/2';tag='A' if ax<0 else 'B';pp=[]
        for side in [-1,1]:
            st=tag+('L' if side<0 else 'R')
            yy='$DiscCentreY-$DiscThickness/2' if side>0 else '-$DiscCentreY-$DiscThickness/2'
            outer=B.cyl('DiscRotorOuter'+st,'$DiscDiameter/2','$DiscThickness',xx,yy,axle_z,(0,1,0))
            inner=B.cyl('DiscAxleRunningBore'+st,'$AxleDiameter/2+$DiscAxleClearance','$DiscThickness+0.2 mm',
                        xx,'('+yy+')-0.1 mm',axle_z,(0,1,0))
            disc=B.cut('DiscRotorRing'+st,outer,inner)
            # No unsupported radial socket count. The plain cosmetic annulus
            # remains separately removable and intentionally stationary.
            holes=[]
            holes.append(disc_entry_slot(B,xx,yy,axle_z,st))
            pp.append(cut('DiscFace'+st,disc,holes))
            # Slender non-contact carrier at front upper quadrant. The entire
            # ring/carrier remains between wheel outer face and bearing mouth.
            cx='('+xx+')+$DiscDiameter/2-0.65 mm'
            pp.append(B.box('DiscCarrier'+st,0.55,'$DiscThickness',bottom+'-('+axle_z+')-0.6 mm',cx,yy,axle_z+'+0.6 mm'))
            # Forked caliper is an openly inferred form adapted from the VDA
            # method. Actual selected VAA caliper section and handedness are open.
            cal_y='10.05 mm' if side>0 else '-11.4 mm'
            for n,z in [('Lower',axle_z+'-0.55 mm'),('Upper',axle_z+'+1.35 mm')]:
                pp.append(B.box('CaliperArm'+st+n,4.05,1.35,0.65,'('+xx+')+3.95 mm',cal_y,z))
            pp.append(B.box('CaliperOuterBridge'+st,1.1,1.35,2.55,'('+xx+')+7.0 mm',cal_y,axle_z+'-0.55 mm'))
            pp.append(B.cyl('CaliperPivot'+st,0.3,0.25,'('+xx+')+7.55 mm',
                            '11.35 mm' if side>0 else '-11.35 mm',axle_z+'+0.7 mm',(0,side,0)))
            # A bracket at the very top reaches the floor inboard of bearing lug.
            pp.append(B.box('DiscFloorPad'+st,2.0,0.8,0.55,'('+cx+')-0.7 mm',
                            '9.25 mm' if side>0 else '-10.05 mm',bottom+'-0.55 mm'))
            # Lowering the central beam for the air pipe separates the former
            # floor pads from it. A local upright beneath each pad restores a
            # positive connection without crossing the air route at Y4.5.
            drop='0.5 mm+$AirPipeDiameter/2+$AirDiscCrossbeamClearance+0.45 mm'
            pp.append(B.box('DiscFloorPadDropper'+st,0.55,0.8,drop,cx,
                            '9.25 mm' if side>0 else '-10.05 mm',bottom+'-('+drop+')'))
        pp.append(B.box('DiscCarrierCrossbeam'+tag,0.55,'2*$DiscCentreY+$DiscThickness',0.45,
                        '('+xx+')+$DiscDiameter/2-0.65 mm','-$DiscCentreY-$DiscThickness/2',
                        bottom+'-0.5 mm-$AirPipeDiameter/2-$AirDiscCrossbeamClearance-0.45 mm'))
        obj=B.fuse('DiscBrakeAssembly'+tag,pp)
        note(obj,'Evidence','AIR DISC / HAND LEVER documented on VA001D issue 1. Plain wheel-face rotor and forked caliper use VDA/VCA native methods as explicitly inferred VAA detail; unresolved radial sockets omitted. Exact rotor diameter, fixing count, caliper form, handedness and hidden routing remain unresolved.')
        note(obj,'ManufacturingAdjustment','Static cosmetic wheel-face annuli and hidden carriers form one resin component per axle. They are offset from rotating bought wheels and haveØ3.4mm shaft/bearing-flange opening. These static discs do not rotate; 0.15mm default gap to carrier mouth; trial wheel/axle clearances required. This is deliberate appearance geometry, not working brake equipment.')
        note(obj,'AirRouteClearance','Hidden cosmetic crossbeam lowered beneath the inferred air route with AirDiscCrossbeamClearance vertical allowance. The vertical end carriers still connect it to the removable floor pads. This is a manufacturing fit correction, not a claimed prototype bracket position.')
        note(obj,'AxleInstallation','Upward3.4mm nominal axle/flange entry slots permit raising brake unit from below after fitting finished wheelsets. Use removable attachment; detach brake unit before wheelset maintenance. Permanent glue restricts servicing. Physical trial NOT RUN.')
        addpart('Disc_Brakes_'+tag,obj,'RESIN','wheel-face disc annuli with hidden stationary carriers',[ax*5,0,-25])

    for side in [-1,1]:
        tag='L' if side<0 else 'R';lever_y='$BodyWidth/2-$JointClearance';depth='0.4 mm';direction=-side
        pivot='$HandbrakePivot'+tag;guide='$HandbrakeGuide'+tag;tip='('+pivot+')+$HandbrakeLength'+tag
        ph='$HandbrakePivotHeight';lo='$HandbrakeLowHeight';hi='$HandbrakePeakHeight';gr='$HandbrakeGripHeight'
        coords=[(pivot,'('+ph+')-0.30 mm'),('('+pivot+')+2 mm','('+ph+')-0.25 mm'),
                ('('+guide+')-8.0 mm','('+lo+')-0.30 mm'),('('+guide+')-2.5 mm','('+hi+')-0.30 mm'),
                (tip,'('+gr+')-0.30 mm'),(tip,'('+gr+')+0.30 mm'),
                ('('+guide+')-2.5 mm','('+hi+')+0.30 mm'),('('+guide+')-8.0 mm','('+lo+')+0.30 mm'),
                ('('+pivot+')+2 mm','('+ph+')+0.35 mm'),(pivot,'('+ph+')+0.30 mm')]
        coords=[(str(direction)+'*('+x+')',z) for x,z in coords]
        px=str(direction)+'*('+pivot+')';gx=str(direction)+'*('+guide+')'
        pp=[xz('HandbrakeLever'+tag,coords,0,lever_y,depth,side),
            cy('HandbrakePivot'+tag,0.65,0.4,px,lever_y,ph,side),
            B.box('HandbrakePivotBracket'+tag,0.9,0.4,2.2,'('+px+')-0.45 mm',
                  ybase(lever_y,0.4,side),'('+ph+')-0.1 mm')]
        guide_blank=B.box('HandbrakeGuideBlank'+tag,0.68,0.4,bottom+'-5.35 mm','('+gx+')-0.34 mm',ybase(lever_y,0.4,side),5.35)
        holes=[cy('HandbrakePinHole'+tag+str(i),0.12,0.44,gx,'('+lever_y+')-0.02 mm',5.95+0.65*i,side) for i in range(8)]
        pp.append(cut('HandbrakePiercedGuide'+tag,guide_blank,holes))
        web_outer='$BodyWidth/2-1.55 mm+$SolebarWeb';bridge='('+lever_y+')+0.4 mm-('+web_outer+')'
        for suf,ux,zz in [('Pivot',px,'$HandbrakePivotHeight+1.35 mm'),('Guide',gx,'13.15 mm')]:
            pp.append(B.box('HandbrakeGlueLand'+tag+suf,1.0,bridge,0.5,'('+ux+')-0.5 mm',ybase(web_outer,bridge,side),zz))
        obj=B.fuse('HandbrakeDetail'+tag,pp)
        note(obj,'PhotoEstimate','Provisional compact lever: local u pivot 12, guide 37 and grip 41 mm. Selected VAA 200116 1988 handbrake details are unresolved; no VCA 2010 pose is claimed as evidence. Longitudinal uncertainty approximately 4-5 mm and height approximately 1 mm. Opposite side separately controlled and inferred.')
        note(obj,'Attachment','Two hidden glue lands meet solebar outer web; cosmetic fixed lever and guide. Guide pin holes are indicative; exact count unresolved. No working brake action.')
        addpart('Handbrake_'+tag,obj,'RESIN','VAA provisional compact cranked lever and pierced guide; both sides inferred',[0,side*27,-5])

    # Representative air components, kept separate and clearly labelled inferred.
    tank=B.cyl('AirReservoirCylinder',1.75,8,-10,-4,10,(0,1,0));pp=[tank]
    for sy in [-2.7,2.7]:
        pp.append(B.box('ReservoirStrap'+str(sy).replace('-','M').replace('.','p'),3.6,0.5,0.6,-11.8,sy-0.25,11.0))
        pp.append(B.box('ReservoirMount'+str(sy).replace('-','M').replace('.','p'),1.2,0.5,bottom+'-11.4 mm',-10.6,sy-0.25,11.4))
    tank=B.fuse('ReservoirWithMounts',pp);note(tank,'Inference','Air reservoir location/diameter and straps remain underframe inference, not documented VAA dimensions.')
    addpart('Air_Reservoir',tank,'RESIN','inferred air reservoir and mounting straps',[0,-5,-28])
    cylinder=B.cyl('BrakeCylinderBody',1.5,4.8,10,0,10.2,(1,0,0))
    pp=[cylinder,B.cyl('BrakeCylinderRod',0.4,4.0,14.7,0,10.2,(1,0,0)),
        B.box('BrakeCylinderBracket',2.3,1.0,bottom+'-11.2 mm',11.0,-0.5,11.2)]
    cylinder=B.fuse('AirBrakeCylinder',pp);note(cylinder,'Inference','Representative pneumatic cylinder and pushrod; actual VAA pipe/distributor/bracket arrangement unverified.')
    addpart('Brake_Cylinder',cylinder,'RESIN','inferred pneumatic brake actuator',[0,5,-28])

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
    for label,alias,yy,bend,tail_bottom in [('Air','AirPipeDiameter',4.5,1.0,8.5)]:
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
    note(obj,'CouponSequence','From notched end: BearingDiameter −0.10 mm, nominal, +0.10 mm. Defaults 2.05 / 2.15 / 2.25 mm; common 2.8 mm depth and 3.2 × 0.4 mm flange seat. VBB pocket geometry and 26 mm axle convention retained; physical bearing fit unproved.')
    note(obj,'CouponUse','Print with the same material, orientation and dimensional compensation as the bearing blocks. Measure the actual bought bearing; this coupon does not validate axle endplay or running.')
    addpart('Bearing_Fit_Coupon',obj,'FDM','three trial bearing seats; NOT an assembly part',[0,0,0])
    parts[-1]['coupon']=True
    B.d.recompute()
    return parts
