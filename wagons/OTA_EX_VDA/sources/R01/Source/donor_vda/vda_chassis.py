"""VDA VD001A chassis, built with native FreeCAD features.

Construction methods and hidden carrier/mount architecture derive from VBB R02.
Prototype datums are VDA-specific: BR VD001A issue 3 (lots 3855 / 3908),
860 mm wheels, long-link suspension and AIR DISC / HAND LEVER brakes.
Visible suspension and lever form use 210283, Bridgend, 1 December 1988, with 200955 York 13 April 2007 as supplemental detail.
Unseen disc/caliper geometry and pipe route remain explicitly inferred.
Saved geometry uses no external Python proxy and recomputes in stock FreeCAD.
"""
import math
import FreeCAD as App
import Part, Sketcher
from native import Builder, note

V=App.Vector


def headstock_parameter_rows():
    return [
        ('EndPostSpacing',12.6,'DRAWING/PHOTO ESTIMATE','Shared with body: intermediate end-post centres.'),
        ('EndPostWidth',1.25,'PHOTO ESTIMATE','Shared with body: broad post-flange width.'),
        ('HeadstockFaceRecess',0.25,'PHOTO + MANUFACTURING','Supported recess behind flush post/buffer lands; leaves0.95mm default web. Exact steel section unmeasured.'),
        ('HeadstockPostFoot',1.1,'PHOTO ESTIMATE','Broad post flange stops1.1mm above beam bottom; narrow web continues below.'),
        ('HeadstockPostWebWidth',0.35,'PHOTO + MANUFACTURING','Narrow continuation beneath broad flange; supported face relief.'),
        ('HeadstockCornerLand',0.8,'PHOTO ESTIMATE','Unrecessed outer corner-post land width.'),
    ]


def headstock_face_recess(B, beam, end, tag):
    """Native recessed face preserves original interfaces and front datum.

    Protected lands make the body posts appear to continue across the beam
    without projecting them beyond the end plane. Exact relief depth and local
    flange termination are same-design photo estimates for210283.
    """
    face=str(end)+'*$FrameLength/2'
    start='('+face+')-$HeadstockFaceRecess' if end>0 else '('+face+')-0.1 mm'
    depth='$HeadstockFaceRecess+0.1 mm'
    mask=B.box('HeadstockFrontRecessMask'+tag,depth,'$BodyWidth+0.2 mm',
               '$FloorHeight-$HeadstockBottom+0.2 mm',start,'-$BodyWidth/2-0.1 mm','$HeadstockBottom-0.1 mm')
    lands=[]
    def land(name,width,height,y,z):
        lands.append(B.box('HeadstockProtected'+tag+name,depth,width,height,start,y,z))
    for side in (-1,1):
        st='L' if side<0 else 'R';yy=str(side)+'*$EndPostSpacing/2'
        land('PostFlange'+st,'$EndPostWidth','$FloorHeight-$HeadstockBottom-$HeadstockPostFoot+0.1 mm',
             '('+yy+')-$EndPostWidth/2','$HeadstockBottom+$HeadstockPostFoot')
        land('PostWeb'+st,'$HeadstockPostWebWidth','$HeadstockPostFoot+0.2 mm',
             '('+yy+')-$HeadstockPostWebWidth/2','$HeadstockBottom-0.1 mm')
        by=str(side)+'*$BufferSpacing/2'
        land('BufferPad'+st,4.4,3.6,'('+by+')-2.2 mm','$BufferHeight-1.8 mm')
        ey='$BodyWidth/2-$HeadstockCornerLand' if side>0 else '-$BodyWidth/2'
        land('Corner'+st,'$HeadstockCornerLand','$FloorHeight-$HeadstockBottom+0.2 mm',ey,'$HeadstockBottom-0.1 mm')
    land('Drawhook',2.8,3.4,-1.4,'$BufferHeight-1.7 mm')
    kept=B.fuse('HeadstockProtectedLands'+tag,lands)
    cutter=B.cut('HeadstockRecessField'+tag,mask,kept)
    result=B.cut('HeadstockRecessed'+tag,beam,cutter)
    note(result,'PhotoInterpretation','200955 supplementary end photograph: broad intermediate post flanges cross headstock and stop above beam bottom; narrow webs continue. Applied to210283 as same-design inference.0.25mm supported recess is a modelling allowance, not a measured plate depth.')
    note(result,'Interfaces','Front plane, buffer mounting rectangles4.4×3.6mm, coupling pilot region and outer corner lands retained. Recess reduces free beam web from1.2to0.95mm; floor/back faces and buffer peg holes unchanged.')
    return result


def disc_entry_slot(B,xx,yy,axle_z,tag):
    return B.box('DiscAxleEntrySlot'+tag,'$AxleDiameter+2*$DiscAxleClearance','$DiscThickness+0.2 mm',
                 '$DiscDiameter/2+0.3 mm','('+xx+')-$AxleDiameter/2-$DiscAxleClearance',
                 '('+yy+')-0.1 mm',axle_z)


def patch_disc_entry_slots(doc):
    """Add upward axle-entry slots to the existing native disc cut tools.

    Caller recomputes/saves. Fit complete wheelsets first, then raise the brake
    units from below. Remove a brake unit before servicing that wheelset; the
    slots do not permit unrestricted axle removal with units fixed to floor.
    """
    B=Builder(doc,doc.getObject('Construction'),doc.getObject('Parameters'));added=[]
    for ax,tag in ((-1,'A'),(1,'B')):
        xx=str(ax)+'*$Wheelbase/2'
        for side in (-1,1):
            st=tag+('L' if side<0 else 'R');tool=doc.getObject('DiscFace'+st+'Tools')
            if tool is None:raise RuntimeError('Missing disc tooling '+st)
            yy='$DiscCentreY-$DiscThickness/2' if side>0 else '-$DiscCentreY-$DiscThickness/2'
            slot=doc.getObject('DiscAxleEntrySlot'+st)
            if slot is None:slot=disc_entry_slot(B,xx,yy,'$WheelDiameter/2',st);added.append(slot.Name)
            if slot not in tool.Shapes:tool.Shapes=list(tool.Shapes)+[slot]
        obj=doc.getObject('DiscBrakeAssembly'+tag)
        note(obj,'AxleInstallation','C-shaped static discs have upward3.4mm nominal axle/flange entry slots. Fit completed wheelsets and bearing blocks first, then lift brake unit from below. Attach with removable adhesive; remove brake unit before wheelset maintenance. Permanent glue restricts service access. Physical assembly trial NOT RUN.')
    return {'added_slots':added,'objects_preserved':['DiscBrakeAssemblyA','DiscBrakeAssemblyB'],'requires_recompute':True}


def patch_headstocks(doc):
    """Apply the same change to an existing native document; caller recomputes.

    Does not save, export or change accepted donor files. Existing final
    HeadstockA/B objects and all their links retain identity.
    """
    p=doc.getObject('Parameters');group=doc.getObject('Construction')
    if p is None or group is None:raise RuntimeError('Expected Parameters and Construction in VDA document')
    cells=p.getNonEmptyCells();row=max(int(''.join(ch for ch in c if ch.isdigit())) for c in cells)+1
    added=[]
    for alias,value,evidence,meaning in headstock_parameter_rows():
        if p.getCellFromAlias(alias):continue
        for col,text in zip('ABCD',(alias,str(value)+' mm',evidence,meaning)):p.set(col+str(row),text)
        p.setAlias('B'+str(row),alias);p.setBackground('B'+str(row),(1.,.95,.77));added.append(alias);row+=1
    p.recompute();B=Builder(doc,group,p)
    for end,tag in ((-1,'A'),(1,'B')):
        final=doc.getObject('Headstock'+tag);base=doc.getObject('HeadstockBored'+tag)
        if final is None or base is None:raise RuntimeError('Missing headstock '+tag)
        revised=doc.getObject('HeadstockRecessed'+tag) or headstock_face_recess(B,base,end,tag)
        old=list(final.Shapes);final.Shapes=[revised if o.Name==base.Name or o.Name=='HeadstockRecessed'+tag else o for o in old]
        for i in range(12):
            fixing=doc.getObject('HeadstockFixing'+tag+str(i))
            if fixing:B.ex(fixing,'Placement.Base.x',str(end)+'*($FrameLength/2-$HeadstockFaceRecess-0.02 mm)')
        note(final,'HeadstockContinuation','Flush post/buffer lands over a0.25mm recessed beam face; native controlled VDA variant. Broad flange ends1.1mm above lower beam edge, narrow web continues. Same-design photographic inference.')
    return {'added_parameters':added,'objects_preserved':['HeadstockA','HeadstockB'],'requires_recompute':True}


def suspension_body_head_reliefs(B, members, ax, side, tag):
    """Clear the retained body-mount head at the hidden upper attachments.

    The nominal bought head is diameter3.0 by1.6mm. Its floor counterbore
    leaves0.95mm below the floor; a diameter3.4 cut reaching1.10mm below the
    floor supplies0.20mm radial and0.15mm vertical trial allowance. These are
    manufacturing reliefs, not prototype suspension details.
    """
    cutter_name='SuspensionBodyHeadReliefTool'+tag
    cutter=B.d.getObject(cutter_name)
    if cutter is None:
        cutter=B.cyl(cutter_name,'$BodyMountHeadDiameter/2',1.2,
                     str(ax)+'*$BodyMountX',str(side)+'*$BodyMountY',
                     '$FloorHeight-$FloorThickness-1.10 mm')
    outer='M1' if ax<0 else '1'
    notch_name='SuspensionBodyHeadOpenNotch'+tag
    notch=B.d.getObject(notch_name)
    if notch is None:
        inner='$BearingMouthSpacing/2+$BearingDepth+$BearingBackWall+$SuspensionClearance'
        notch_y='('+inner+')-0.10 mm' if side>0 else '-('+inner+')-$SuspensionWeb-0.10 mm'
        notch=B.box(notch_name,'$BodyMountHeadDiameter','$SuspensionWeb+0.20 mm',1.2,
                    str(ax)+'*$BodyMountX-$BodyMountHeadDiameter/2',notch_y,
                    '$FloorHeight-$FloorThickness-1.10 mm')
    targets={'SuspensionFloorTab'+tag+outer:cutter,'LongLinkHanger'+tag+outer:notch}
    result=[]
    for member in members:
        if member.Name in targets:
            name=member.Name+'BodyHeadClear'
            result.append(B.d.getObject(name) or B.cut(name,member,targets[member.Name]))
        else:result.append(member)
    return result


def patch_suspension_body_head_reliefs(doc):
    """Apply the production-builder relief without replacing final objects.

    Caller recomputes and saves. Widen only the hidden floor/glue tabs from
    0.65 to0.80mm, leaving0.30mm beside the relief and0.15mm to the solebar.
    """
    B=Builder(doc,doc.getObject('Construction'),doc.getObject('Parameters'))
    for ax in (-1,1):
        for side in (-1,1):
            tag=('A' if ax<0 else 'B')+('L' if side<0 else 'R')
            for end in (-1,1):
                tab=doc.getObject('SuspensionFloorTab'+tag+str(end).replace('-','M'))
                B.ex(tab,'Width','0.80 mm')
                inner='$BearingMouthSpacing/2+$BearingDepth+$BearingBackWall+$SuspensionClearance'
                B.ex(tab,'Placement.Base.y',inner if side>0 else '-('+inner+')-0.80 mm')
            final=doc.getObject('SuspensionDetail'+tag)
            final.Shapes=suspension_body_head_reliefs(B,list(final.Shapes),ax,side,tag)
            note(final,'BodyScrewClearance','Hidden upper hanger/tab relief follows retained body-mount centres X±54,Y±12.6. NominalØ3×1.6mm cap head:Ø3.4mm round tab relief and3.4mm open hanger notch from floor underside−1.10 to+0.10mm. Tab width0.80mm leaves0.30mm beside relief and0.15mm to solebar flange; open hanger notch removes fragile residual skin. CAD envelope only; physical screw/driver trial NOT RUN.')
    return {'objects_preserved':['SuspensionDetail'+tag for tag in ('AL','AR','BL','BR')],
            'relief_diameter_mm':3.4,'relief_depth_mm':1.2,'tab_width_mm':.8,
            'radial_head_allowance_mm':.2,'vertical_head_allowance_mm':.15,'requires_recompute':True}


def parameter_rows():
    return headstock_parameter_rows() + [
        ('HeadstockThickness',1.2,'MANUFACTURING','Retained native mounting architecture; resin web 1.0–1.6 mm.'),
        ('HeadstockBottom',10.6,'PHOTO ESTIMATE','Lower beam datum; local headstock section is unmeasured.'),
        ('SolebarDepth',2.4,'DRAWING TRACE','Depth below floor underside at ends; VD001A profile estimate ±0.3 mm.'),
        ('SolebarCentreDrop',2.2,'DRAWING TRACE','Additional depth in centre of solebar; VD001A side outline ±0.3 mm.'),
        ('SolebarTaperOuter',27.0,'DRAWING TRACE','Centre-drop transition starts at X ±27 mm.'),
        ('SolebarTaperInner',12.5,'DRAWING TRACE','Full centre-drop depth begins at X ±12.5 mm.'),
        ('SolebarWeb',0.55,'MANUFACTURING','Resin visible channel web; useful range0.45–0.7 mm.'),
        ('SolebarFlange',0.3,'MANUFACTURING','Supported resin flange, not prototype plate thickness.'),
        ('BearingBackWall',0.6,'MANUFACTURING','Retained material behind the cup-bearing pocket.'),
        ('BearingMountPilot',1.25,'TRIAL HARDWARE','Retained M1.6 hand-tapped pilot; physical trial required.'),
        ('BearingMountClearance',1.9,'TRIAL HARDWARE','Floor M1.6 through hole; actual screws need measuring.'),
        ('BearingMountOffset',3.25,'REUSED INTERFACE','Screw axis ahead of each axle, independently of spring geometry.'),
        ('SpringSpan',22.0,'PHOTO ESTIMATE','Leaf-pack length from 200955 oblique photograph; ±2 mm model.'),
        ('SpringSag',0.6,'PHOTO ESTIMATE','Leaf ends above centre; circular approximation ±0.2 mm.'),
        ('SpringRise',5.1,'PHOTO ESTIMATE','Top-leaf ends above bought wheel axis; ±0.5 mm.'),
        ('SpringLeafThickness',0.18,'MANUFACTURING','Supported resin leaf-band relief; eleven illustrative leaves.'),
        ('SpringLeafGap',0.08,'MANUFACTURING','Visible relief gap between leaf bands.'),
        ('SpringDepth',1.45,'PHOTO ESTIMATE','Transverse leaf-pack depth, not works dimension.'),
        ('SuspensionClearance',0.15,'MANUFACTURING','Per-side clearance outside hidden bearing carriers.'),
        ('SuspensionWeb',0.55,'MANUFACTURING','Cosmetic hanger plate; long-link arrangement is rigid.'),
        ('AxleboxDomeRise',0.35,'PHOTO ESTIMATE','Rounded cap on squared roller-bearing housing.'),
        ('BufferBarrelDiameter',2.5,'PHOTO ESTIMATE','Hydraulic barrel estimate; VDA BR diagram establishes head/centres only.'),
        ('BufferCollarDiameter',2.7,'PHOTO ESTIMATE','Collar estimate matched to retained buffer method.'),
        ('HeadstockRivetDiameter',0.32,'MANUFACTURING','Supported fixing relief; exact hidden fixing schedule unverified.'),
        ('AirPipeDiameter',0.55,'MANUFACTURING','Formed wire/flexible hose reference; air only.'),
        ('DiscDiameter',9.2,'INFERRED','Approximate brake rotor diameter; not a recovered works dimension.'),
        ('DiscThickness',0.2,'MANUFACTURING','Stationary cosmetic rotor ring with running axle clearance.'),
        ('DiscCentreY','=(BearingMouthSpacing-DiscThickness)/2','DERIVED INTERFACE','Wheel-face rotor innerY10.05 gives0.30mm nominal moving-wheel clearance; outerface mates carrier mouth.' ),
        ('DiscAxleClearance',0.7,'MANUFACTURING','RADIAL0.7mm allowance givesØ3.4 opening, clearing nominalØ3.2 bearing flange.'),
        ('HandbrakePivotL',4.0,'PHOTO ESTIMATE','Outside-view local u; 210283 traced pivotu≈3.5mm estimate ±2 mm.'),
        ('HandbrakeGuideL',38.0,'PHOTO ESTIMATE','210283 traced guideu≈37.8mm; estimate ±2 mm.'),
        ('HandbrakeLengthL',38.0,'PHOTO ESTIMATE','210283 pivot-to-grip≈38mm; gripu≈41.3–42mm; photo estimate.'),
        ('HandbrakePivotR',4.0,'INFERRED','Separate opposite-side control; same-wagon opposite-side image unavailable.'),
        ('HandbrakeGuideR',38.0,'INFERRED','Rotational counterpart inferred; independently adjustable.'),
        ('HandbrakeLengthR',38.0,'INFERRED','Rotational counterpart inferred; independently adjustable.'),
    ]


def build_chassis(B):
    parts=[]

    def mm(v):
        return B.expr(v)

    def addpart(ident,obj,process,description,explode):
        process=process.lower()
        obj.Label=ident.replace('_',' ')+' — '+description
        note(obj,'ManufacturingProcess',process)
        note(obj,'SourceScope','BR VD001A issue3 principal datums and long-link / air-disc specification; 210283 Bridgend1Dec1988 condition;200955 York13Apr2007 supplementary same-design detail. See parameter sheet for estimates, inference and manufacturing adjustments; VBB R02 native methods only.')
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

    # VD001A has a deeper centre sill with long sloping transitions.  This is
    # redrawn from the VDA diagram, not the VBB raised-axle-bay outline.
    shallow=bottom+'-$SolebarDepth';deep=shallow+'-$SolebarCentreDrop'
    x0='-$FrameLength/2+$HeadstockThickness+$JointClearance'
    x1='$FrameLength/2-$HeadstockThickness-$JointClearance'
    lower=[(x0,shallow),('-$SolebarTaperOuter',shallow),('-$SolebarTaperInner',deep),
           ('$SolebarTaperInner',deep),('$SolebarTaperOuter',shallow),(x1,shallow)]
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
        for k,rx in enumerate([-56,-52.5,-30.5,-27.5,27.5,30.5,52.5,56]):
            pp.append(B.box('SolebarStiffener'+tag+str(k),'$SolebarFlange',flange_depth,
                            '$SolebarDepth',rx,ybase(flange_inner,flange_depth,side),shallow))
        addpart('Solebar_'+tag,B.fuse('DetailedSolebar'+tag,pp),'RESIN',
                'VDA deep-centre channel with tapered transitions',[0,side*22,-6])

    # Eleven curved leaf bands and long triangular outboard hanger plates follow
    # the visible form in 200955. Leaf count/sections and hidden horn structure
    # are photographic estimates. These are cosmetic, not working suspension.
    for ax in [-1,1]:
        xx=str(ax)+'*$Wheelbase/2'
        for side in [-1,1]:
            tag=('A' if ax<0 else 'B')+('L' if side<0 else 'R')
            sp=[];sy=susp_y
            leaf_inner='('+sy+')+0.20 mm'
            R='(($SpringSpan/2)*($SpringSpan/2)+$SpringSag*$SpringSag)/(2*$SpringSag)'
            spring_top=axle_z+'+$SpringRise'
            for i in range(11):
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
            # Plain circular cap face; no VBB central nipple is copied.
            # Three small peripheral fixings are the restrained photographic
            # interpretation of the roller-box cap (exact thread type unknown).
            for k in range(3):
                theta=math.radians(90+120*k)
                sp.append(cy('AxleboxCapFixing'+tag+str(k),0.12,0.14,
                             '('+xx+')+'+str(round(1.7*math.cos(theta),8))+' mm',
                             '('+sy+')+1.77 mm','('+axle_z+')+'+str(round(1.7*math.sin(theta),8))+' mm',side))
            rear_y='('+sy+')-0.55 mm'
            # Hidden horn guides connect axlebox, spring and removable floor.
            for end in [-1,1]:
                e=str(end)
                coords=[(e+'*2.0 mm',axle_z+'-1.0 mm'),(e+'*3.0 mm',axle_z+'-1.0 mm'),
                        (e+'*5.4 mm',bottom+'-0.2 mm'),(e+'*4.2 mm',bottom+'-0.2 mm')]
                sp.append(xz('HornGuide'+tag+str(end).replace('-','M'),coords,xx,sy,0.6,side))
                # Broad triangular long-link plates, with their narrow lower
                # tongue beside the spring eye. Surface rivets represent pins.
                coords=[(e+'*($SpringSpan/2+2.1 mm)',spring_top+'-4.3 mm'),
                        (e+'*($SpringSpan/2+2.9 mm)',spring_top+'-4.3 mm'),
                        (e+'*($SpringSpan/2+5.4 mm)',bottom+'-0.2 mm'),
                        (e+'*($SpringSpan/2+0.2 mm)',bottom+'-0.2 mm')]
                sp.append(xz('LongLinkHanger'+tag+str(end).replace('-','M'),coords,xx,sy,'$SuspensionWeb',side))
                px='('+xx+')+'+e+'*$SpringSpan/2'
                sp.append(cy('SpringEye'+tag+str(end).replace('-','M'),0.55,1.95,px,sy,spring_top+'-0.15 mm',side))
                # Long inclined swing link from spring eye to low plate pin.
                link_coords=[(e+'*($SpringSpan/2-0.5 mm)',spring_top+'+0.5 mm'),
                             (e+'*($SpringSpan/2+0.35 mm)',spring_top+'+0.5 mm'),
                             (e+'*($SpringSpan/2+3.05 mm)',spring_top+'-4.15 mm'),
                             (e+'*($SpringSpan/2+2.20 mm)',spring_top+'-4.15 mm')]
                sp.append(xz('LongLinkStrap'+tag+str(end).replace('-','M'),link_coords,xx,'('+sy+')+0.25 mm',0.8,side))
                for k,(pxoff,zz) in enumerate([(0.0,spring_top+'-0.15 mm'),(2.6,spring_top+'-3.7 mm')]):
                    sp.append(cy('HangerPin'+tag+str(end).replace('-','M')+str(k),0.38,0.28,
                                 '('+px+')+'+e+'*'+str(pxoff)+' mm','('+sy+')+0.95 mm',zz,side))
                start='('+xx+')+$SpringSpan/2' if end>0 else '('+xx+')-$SpringSpan/2-5.5 mm'
                sp.append(B.box('SuspensionFloorTab'+tag+str(end).replace('-','M'),5.5,0.80,0.65,
                                start,ybase(sy,0.80,side),bottom+'-0.65 mm'))
            # Cosmetic lower keeper joins the horn structure beneath the axlebox.
            sp.append(B.box('HornKeeper'+tag,6.0,0.6,0.55,'('+xx+')-3 mm',ybase(sy,0.6,side),axle_z+'-1.7 mm'))
            # Four hexagonal keeper fasteners, supported by the lower keeper.
            for k,dx in enumerate((-2.8,-2.35,2.35,2.8)):
                bolt=B.add('Part::Prism','KeeperBolt'+tag+str(k));bolt.Polygon=6;bolt.Circumradius=0.17;bolt.Height=0.14
                bolt.Placement=App.Placement(V(),App.Rotation(V(0,0,1),V(0,side,0)))
                for axis,value in [('x','('+xx+')+'+str(dx)+' mm'),('y',str(side)+'*(('+sy+')+0.55 mm)'),('z',axle_z+'-1.4 mm')]:B.ex(bolt,'Placement.Base.'+axis,value)
                sp.append(bolt)
            sp=suspension_body_head_reliefs(B,sp,ax,side,tag)
            obj=B.fuse('SuspensionDetail'+tag,sp)
            note(obj,'Inference','Long-link type documented VD001A; broad hanger/roller-cap form observed on200955. Eleven leaf bands, local thicknesses, link angles and hidden horn guides are estimates/manufacturing adjustments. Rigid cosmetic assembly; no compensation or working suspension.')
            note(obj,'BodyScrewClearance','Hidden upper hanger/tab relief follows retained body-mount centres X±54,Y±12.6. NominalØ3×1.6mm cap head:Ø3.4mm round tab relief and3.4mm open hanger notch from floor underside−1.10 to+0.10mm. Tab width0.80mm leaves0.30mm beside relief and0.15mm to solebar flange; open hanger notch removes fragile residual skin. CAD envelope only; physical screw/driver trial NOT RUN.')
            addpart('Suspension_'+tag,obj,'RESIN','VDA long-link leaf pack, broad hangers and roller axlebox',[ax*5,side*31,-8])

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
        beam=headstock_face_recess(B,beam,end,tag)
        # Restrained fixing pattern around the beam ends.  Exact bolt schedule
        # is not recoverable in the dated photograph; no VBB V-bracket is copied.
        beam_parts=[beam];face=str(end)+'*$FrameLength/2'
        for fi,(fy,fz) in enumerate([(s*y,z) for s in (-1,1) for y in (7.0,15.4) for z in (11.4,13.2,15.0)]):
            riv=B.cyl('HeadstockFixing'+tag+str(fi),'$HeadstockRivetDiameter/2',0.12,
                      '('+face+')-'+str(end)+'*($HeadstockFaceRecess+0.02 mm)',fy,fz,(end,0,0))
            beam_parts.append(riv)
        beam=B.fuse('Headstock'+tag,beam_parts)
        note(beam,'FixingPatternEvidence','Restrained inferred beam-fixing pattern; clear VDA buffer and screw-coupling layout is documented. Exact headstock fixing count/type remains open. No VBB lower V-bracket or vacuum hole carried over.')
        note(beam,'CouplingInterface','Retained 1.2×2.2 mm rectangular pilot opening only; buy and measure fine BR screw coupling. No NEM pocket or certified working fit.')
        addpart('Headstock_'+tag,beam,'RESIN','VDA end beam with recessed face, continuous post lands and retained buffer/coupling seats',[end*24,0,-5])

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
            note(buffer,'LocalGeometryEvidence','BR VD001A:520 mm projection,457 mm head,1041 mm rail height and1740 mm centres. Native buffer construction and locating peg retained from VBB R02; barrel/collar and mounting bolt geometry remain photographic estimates, not identified manufacturer dimensions.')
            addpart('Hydraulic_Buffer_'+bt,buffer,'RESIN',
                    'photo-refined hydraulic barrel, ram and 457 mm prototype head',[end*36,side*3,-2])

    # AIR DISC is documented. Supplemental200955 photo shows a bolted annulus
    # on the OUTBOARD wheel face. Static cosmetic discs sit outside the bought
    # wheel envelope: there are no inappropriate central axle rotors/tread shoes.
    for ax in [-1,1]:
        xx=str(ax)+'*$Wheelbase/2';tag='A' if ax<0 else 'B';pp=[]
        for side in [-1,1]:
            st=tag+('L' if side<0 else 'R')
            yy='$DiscCentreY-$DiscThickness/2' if side>0 else '-$DiscCentreY-$DiscThickness/2'
            outer=B.cyl('DiscRotorOuter'+st,'$DiscDiameter/2','$DiscThickness',xx,yy,axle_z,(0,1,0))
            inner=B.cyl('DiscAxleRunningBore'+st,'$AxleDiameter/2+$DiscAxleClearance','$DiscThickness+0.2 mm',
                        xx,'('+yy+')-0.1 mm',axle_z,(0,1,0))
            disc=B.cut('DiscRotorRing'+st,outer,inner)
            # Eight shallow sockets represent the visible circumferential bolt
            # pattern. Count on210283 is not resolved;200955 is supplemental.
            holes=[]
            for k in range(8):
                a=2*math.pi*k/8
                px='('+xx+')+'+str(round(math.cos(a),10))+'*($DiscDiameter/2-0.8 mm)'
                pz='('+axle_z+')+'+str(round(math.sin(a),10))+'*($DiscDiameter/2-0.8 mm)'
                holes.append(B.cyl('DiscBoltSocket'+st+str(k),0.16,'$DiscThickness+0.2 mm',px,'('+yy+')-0.1 mm',pz,(0,1,0)))
            holes.append(disc_entry_slot(B,xx,yy,axle_z,st))
            pp.append(cut('DiscFace'+st,disc,holes))
            # Slender non-contact carrier at front upper quadrant. The entire
            # ring/carrier remains between wheel outer face and bearing mouth.
            cx='('+xx+')+$DiscDiameter/2-0.65 mm'
            pp.append(B.box('DiscCarrier'+st,0.55,'$DiscThickness',bottom+'-('+axle_z+')-0.6 mm',cx,yy,axle_z+'+0.6 mm'))
            # Same-design2019 detail photograph corroborates a forked caliper
            # beyond the wheel's leading edge. Its local dimensions and the
            # counterpart hand remain inferred for210283 in1988.
            cal_y='10.05 mm' if side>0 else '-11.4 mm'
            for n,z in [('Lower',axle_z+'-0.55 mm'),('Upper',axle_z+'+1.35 mm')]:
                pp.append(B.box('CaliperArm'+st+n,4.05,1.35,0.65,'('+xx+')+3.95 mm',cal_y,z))
            pp.append(B.box('CaliperOuterBridge'+st,1.1,1.35,2.55,'('+xx+')+7.0 mm',cal_y,axle_z+'-0.55 mm'))
            pp.append(B.cyl('CaliperPivot'+st,0.3,0.25,'('+xx+')+7.55 mm',
                            '11.35 mm' if side>0 else '-11.35 mm',axle_z+'+0.7 mm',(0,side,0)))
            # A bracket at the very top reaches the floor inboard of bearing lug.
            pp.append(B.box('DiscFloorPad'+st,2.0,0.8,0.55,'('+cx+')-0.7 mm',
                            '9.25 mm' if side>0 else '-10.05 mm',bottom+'-0.55 mm'))
        pp.append(B.box('DiscCarrierCrossbeam'+tag,0.55,'2*$DiscCentreY+$DiscThickness',0.45,
                        '('+xx+')+$DiscDiameter/2-0.65 mm','-$DiscCentreY-$DiscThickness/2',bottom+'-0.45 mm'))
        obj=B.fuse('DiscBrakeAssembly'+tag,pp)
        note(obj,'Evidence','Air-disc brakes documented onVD001A. Outboard bolted wheel-face disc observed on200955; applied as same-design inference to210283. Rotor diameter and eight bolt sockets approximate; forked caliper type corroborated by200955 in2019; exact210283 caliper dimensions/handedness and pipe routing unresolved.')
        note(obj,'ManufacturingAdjustment','Static cosmetic wheel-face annuli and hidden carriers form one resin component per axle. They are offset from rotating bought wheels and haveØ3.4mm shaft/bearing-flange opening. These static discs do not rotate; trial wheel/axle clearances required. This is deliberate appearance geometry, not working brake equipment.')
        note(obj,'AxleInstallation','Upward3.4mm nominal axle/flange entry slots permit raising brake unit from below after fitting finished wheelsets. Use removable attachment; detach brake unit before wheelset maintenance. Permanent glue restricts servicing. Physical trial NOT RUN.')
        addpart('Disc_Brakes_'+tag,obj,'RESIN','wheel-face disc annuli with hidden stationary carriers',[ax*5,0,-25])

    for side in [-1,1]:
        tag='L' if side<0 else 'R';lever_y='$BodyWidth/2-$JointClearance';depth='0.4 mm';direction=-side
        pivot='$HandbrakePivot'+tag;guide='$HandbrakeGuide'+tag;tip='('+pivot+')+$HandbrakeLength'+tag
        coords=[(pivot,'9.1 mm'),('('+pivot+')+1.5 mm','9.2 mm'),('('+guide+')-3 mm','10.2 mm'),
                ('('+guide+')+0.5 mm','11.4 mm'),(tip,'11.45 mm'),(tip,'12.0 mm'),
                ('('+guide+')+0.2 mm','12.0 mm'),('('+guide+')-3.3 mm','10.9 mm'),
                ('('+pivot+')+1.5 mm','9.9 mm'),(pivot,'9.85 mm')]
        coords=[(str(direction)+'*('+x+')',z) for x,z in coords]
        px=str(direction)+'*('+pivot+')';gx=str(direction)+'*('+guide+')'
        pp=[xz('HandbrakeLever'+tag,coords,0,lever_y,depth,side),
            cy('HandbrakePivot'+tag,0.65,0.4,px,lever_y,9.55,side)]
        guide=B.box('HandbrakeGuideBlank'+tag,0.68,0.4,bottom+'-5.35 mm','('+gx+')-0.34 mm',ybase(lever_y,0.4,side),5.35)
        holes=[cy('HandbrakePinHole'+tag+str(i),0.12,0.44,gx,'('+lever_y+')-0.02 mm',5.95+0.65*i,side) for i in range(10)]
        pp.append(cut('HandbrakePiercedGuide'+tag,guide,holes))
        web_outer='$BodyWidth/2-1.55 mm+$SolebarWeb';bridge='('+lever_y+')+0.4 mm-('+web_outer+')'
        for suf,ux,zz in [('Pivot',px,10.1),('Guide',gx,12.4)]:
            pp.append(B.box('HandbrakeGlueLand'+tag+suf,1.0,bridge,0.5,'('+ux+')-0.5 mm',ybase(web_outer,bridge,side),zz))
        obj=B.fuse('HandbrakeDetail'+tag,pp)
        note(obj,'PhotoEstimate','210283 side photograph calibrated to6320mm wheelbase: pivotu≈3.5, guide≈37.8, grip≈41.3mm. Model4/38/42mm; approximate Z and thickness. Opposite side retained independently as inferred rotational counterpart; no full two-side verification.')
        addpart('Handbrake_'+tag,obj,'RESIN','210283 cranked side lever and pierced guide',[0,side*27,-5])

    # Representative air components, kept separate and clearly labelled inferred.
    tank=B.cyl('AirReservoirCylinder',1.75,8,-10,-4,10,(0,1,0));pp=[tank]
    for sy in [-2.7,2.7]:
        pp.append(B.box('ReservoirStrap'+str(sy).replace('-','M').replace('.','p'),3.6,0.5,0.6,-11.8,sy-0.25,11.0))
        pp.append(B.box('ReservoirMount'+str(sy).replace('-','M').replace('.','p'),1.2,0.5,bottom+'-11.4 mm',-10.6,sy-0.25,11.4))
    tank=B.fuse('ReservoirWithMounts',pp);note(tank,'Inference','Air reservoir location/diameter and straps remain underframe inference, not documented VDA dimensions.')
    addpart('Air_Reservoir',tank,'RESIN','inferred air reservoir and mounting straps',[0,-5,-28])
    cylinder=B.cyl('BrakeCylinderBody',1.5,4.8,10,0,10.2,(1,0,0))
    pp=[cylinder,B.cyl('BrakeCylinderRod',0.4,4.0,14.7,0,10.2,(1,0,0)),
        B.box('BrakeCylinderBracket',2.3,1.0,bottom+'-11.2 mm',11.0,-0.5,11.2)]
    cylinder=B.fuse('AirBrakeCylinder',pp);note(cylinder,'Inference','Representative pneumatic cylinder and pushrod; actual VDA pipe/distributor/bracket arrangement unverified.')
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
    note(obj,'CouponSequence','From notched end: BearingDiameter −0.10 mm, nominal, +0.10 mm. Defaults 2.05 / 2.15 / 2.25 mm; common 2.8 mm depth and 3.2 × 0.4 mm flange seat. VBB pocket geometry retained; VDA carrier positions differ.')
    note(obj,'CouponUse','Print with the same material, orientation and dimensional compensation as the bearing blocks. Measure the actual bought bearing; this coupon does not validate axle endplay or running.')
    addpart('Bearing_Fit_Coupon',obj,'FDM','three trial bearing seats; NOT an assembly part',[0,0,0])
    parts[-1]['coupon']=True
    B.d.recompute()
    return parts
