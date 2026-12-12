"""Native Shildon OBA body and structural modules.

BR OB001C issues 1/2 fix principal rail datums. Four equal timber door panels,
square stops, long bangers and end framing use the dated 110678 photographs and
preserved 110711 construction photographs. Local sections not dimensioned by
those sources are explicitly inferred. No photo texture or mesh drives CAD.
"""
import math
import FreeCAD as App
import Part, Sketcher
from native import note, hide
V=App.Vector
DOOR_LAYOUT=[(.12,.87,.07,.93),(.19,.87,.23,.92),(.12,.81,.09,.77),(.12,.88,.07,.93)]

def parameter_rows():
    return [
      ('InsideLength','=FrameLength-0.78740157480315 mm','BR OB001C / DERIVED','Published10390mm inside at10450mm headstocks; preserves60mm prototype difference when chassis length is edited.'),
      ('OverallWidth',2674/76.2,'BR OB001C','Maximum prototype envelope; includes fittings, not door panel width.'),
      ('BetweenStanchions',2284/76.2,'BR OB001C','Published transverse clear space between stanchions.'),
      ('OverallHeight',2616/76.2,'BR OB001C','Rail to highest fixed end.'),
      ('BodyWidth',2540/76.2,'PHOTO / FAMILY INFERENCE','Width over door outer faces; +/-0.5mm at OO. Ashford diagram and Shildon photos support estimate; overall 35.092mm is separate.'),
      ('DoorHeight',11.55,'PHOTO INFERENCE','Five horizontal planks; +/-0.6mm. Ends are higher.'),
      ('DoorThickness',0.75,'MANUFACTURING','Solid resin door web; 0.65-0.95mm trial range.'),
      ('DoorPanelWidth',32.55,'PHOTO / DIMENSION INFERENCE','Four nominally equal panels within the published inside length. BR clear apertures are2405/2445mm, not panel widths; local sections inferred.'),
      ('StanchionWidth',1.5,'PHOTO INFERENCE','Intermediate post width along vehicle.'),
      ('StanchionDepth',1.50,'PHOTO INFERENCE','Transverse outside section; inner face follows between-stanchion datum.'),
      ('DoorPitch','=DoorPanelWidth+StanchionWidth+2*JointClearance','DERIVED','Equal door centres; fixed topology of four per side.'),
      ('PlankGap',0.075,'MANUFACTURING','Shallow joint groove width, TOTAL; no deep grain.'),
      ('PlankGrooveDepth',0.075,'MANUFACTURING','Surface recess only; does not separate planks structurally.'),
      ('StrapWidth',0.42,'PHOTO / MANUFACTURING','Supported metal strap relief; exact section not measured.'),
      ('StrapRelief',0.16,'MANUFACTURING','Raised from door surface; coupon required.'),
      ('EndThickness',0.75,'MANUFACTURING','Native end panel thickness; 0.65-1.0mm trial range.'),
      ('EndCornerRadius',1.25,'PHOTO INFERENCE','Analytic circular upper corner radius, +/-0.35mm.'),
      ('EndFrameRelief',0.65,'PHOTO INFERENCE','External framing depth; +/-0.25mm.'),
      ('EndPosition','=InsideLength/2+EndThickness','DERIVED / MANUFACTURING','Inner panel faces preserve the published inside length. Thickened resin panels place outer faces0.3563mm beyond headstocks; framing projects a further0.65mm.'),
      ('EndHeight','=OverallHeight-DeckHeight','DERIVED','Top above deck; total published height held fixed.'),
      ('EndPostY',8.0,'PHOTO INFERENCE','Two main vertical end ribs, each side of centre.'),
      ('EndTabWidth',3.0,'MANUFACTURING','Two positive locating tabs per end.'),
      ('EndTabDepth',1.5,'MANUFACTURING','Longitudinal locating tongue depth.'),
      ('EndTabHeight',2.8,'MANUFACTURING','Insertion depth below deck; dry fit before glue.'),
      ('EndTabY',8.0,'MANUFACTURING','End tongue centres +/-8mm transversely, inboard of the buffer mounting pegs.'),
      ('FloorLength','=InsideLength-2*JointClearance','DERIVED','Removable resin deck has0.15mm end clearance PER SIDE from the published end inner planes.'),
      ('FloorWidth',2384/76.2,'PHOTO / FAMILY INFERENCE','Ashford clear-body dimension supports Shildon deck estimate; not a published C floor width.'),
      ('FloorPlankPitch',2.15,'PHOTO / FAMILY INFERENCE','Transverse floor timbers. Fixed 62-joint topology; material and exact pitch unverified for110678.'),
      ('FloorJointDepth',0.06,'MANUFACTURING','Shallow visible floor joints.'),
      ('BolsterPitch',19.0,'FAMILY INFERENCE','Six transverse turnover timbers at +/-0.5,1.5,2.5 pitch; exact stations unmeasured.'),
      ('BolsterWidth',2.3,'FAMILY INFERENCE','Longitudinal timber breadth when stowed; provisional.'),
      ('BolsterThickness',0.85,'MANUFACTURING / INFERENCE','Flat timber thickness; whole recess retains a structural base.'),
      ('BolsterLength','=FloorWidth-1.7 mm','DERIVED','Six separate transverse timbers, with0.85mm end space per side for pivots and door-tongue clearance.'),
      ('BolsterLift',0.0,'CONFIGURATION','0mm stowed. Vertical removal-study offset only; a deployed turnover state is not established by this parameter.'),
      ('StanchionExtension',0.0,'CONFIGURATION','0mm lowered; up to EndHeight-DoorHeight-0.8mm raised. Wire loop adds0.8mm.'),
      ('InnerStanchionWidth',0.64,'MANUFACTURING','Solid replaceable inner post, not a working miniature telescopic tube.'),
      ('StanchionCapWidth',2.05,'MANUFACTURING','Widened loop seat leaves0.30mm material beyond each0.45mm wire hole at1.00mm leg spacing; prototype section unmeasured.'),
      ('StanchionCapDepth',1.05,'MANUFACTURING','Loop seat depth leaves0.30mm material beside the0.45mm wire holes; handling coupon required.'),
      ('PostFootHeight',2.3,'MANUFACTURING','Static outer post tongue depth below deck.'),
      ('PostFootDepth',0.90,'MANUFACTURING','Concealed foot narrows inward to clear visible solebar web.'),
      ('PostFitClearance',0.15,'MANUFACTURING','PER SIDE clearance in frame/floor sockets.'),
      ('BangerDrop',7.8,'PHOTO INFERENCE','Length below solebar top; +/-0.6mm.'),
      ('SolebarTop','=DeckHeight-.65 mm','PHOTO INFERENCE','External channel datum independent of thickened resin floor and hidden FDM plate.'),
      ('SolebarDepth',2.9,'PHOTO INFERENCE','Open channel depth; +/-0.3mm.'),
      ('SolebarWeb',0.55,'MANUFACTURING','Visible resin web.'),
      ('SolebarFlange',0.30,'MANUFACTURING','Supported resin flange, not prototype sheet thickness.'),
      ('SolebarInset',1.4,'MANUFACTURING','Inboard channel reach from body face.'),
      ('FrameWidth','=BodyWidth-2*SolebarInset','DERIVED','Rigid concealed FDM frame width.'),
      ('BallastLength',50.0,'MANUFACTURING','Accessible concealed flat ballast recess length.'),
      ('BallastWidth',18.0,'MANUFACTURING','Recess transverse width.'),
      ('BallastDepth',0.65,'MANUFACTURING','Recess depth; secure a measured steel/brass strip before deck installation.'),
      ('DeckFixX',29.0,'MANUFACTURING','Four removable deck-to-frame M1.6 mounting axes +/-X.'),
      ('DeckFixY',8.0,'MANUFACTURING','Four removable deck mounting axes +/-Y.'),
      ('DeckScrewClearance',1.8,'MANUFACTURING','DIAMETER through-hole for M1.6; actual hardware unmeasured.'),
      ('DeckPilot',1.25,'MANUFACTURING','DIAMETER pilot in resin bosses; hand tap after coupon.'),
      ('WireHoleDiameter','=WireDiameter+0.10 mm','MANUFACTURING','0.10mm DIAMETRAL clearance over nominal wire.'),
      ('DoorHingeDiameter',0.8,'MANUFACTURING','Supported fixed hinge knuckle; no working hinge claim.'),
      ('Explode','1','PRESENTATION','Dimensionless explosion spacing multiplier.'),
    ] + [('Door%d%s'%(k+1,key),str(value),'110678 PHOTO TRACE','Fraction from left edge, photographed Side L; +/-0.03. Side R uses explicit structural inference, not photographic evidence.') for k,vals in enumerate(DOOR_LAYOUT) for key,value in zip(('HingeLeft','HingeRight','StopLeft','StopRight'),vals)]

def polygon(B,name,pts,origin,rotation,vec,depth):
    """Independent endpoint constraints; closed expressions, ordinary recompute."""
    s=B.add('Sketcher::SketchObject',name+'Sketch')
    s.Placement=App.Placement(V(),rotation)
    for axis,value in zip('xyz',origin):B.ex(s,'Placement.Base.'+axis,value)
    for p,q in zip(pts,pts[1:]+pts[:1]):
        gi=s.addGeometry(Part.LineSegment(V(B.val(p[0]),B.val(p[1]),0),V(B.val(q[0]),B.val(q[1]),0)),False)
        for point,coords in [(1,p),(2,q)]:
            for axis,value in zip('XY',coords):
                idx=s.addConstraint(Sketcher.Constraint('Distance'+axis,gi,point,B.val(value)))
                s.setExpression('Constraints['+str(idx)+']',B.expr(value))
    note(s,'Construction','Every endpoint dimension is an expression. Coincident numerical endpoints form a closed native wire.')
    return B.extrude(name,s,vec,depth)

def rounded_end(B,name):
    """Six-edge end profile: four straight sides/top/base and true circular corners."""
    s=B.add('Sketcher::SketchObject',name+'Sketch')
    ox,oy=100.0,50.0
    w=B.val('$BodyWidth')/2;h=B.val('$EndHeight');r=B.val('$EndCornerRadius')
    def cc(g,p,axis,value):
        i=s.addConstraint(Sketcher.Constraint('Distance'+axis,g,p,B.val(value)))
        s.setExpression('Constraints['+str(i)+']',B.expr(value))
    def ln(a,b):
        g=s.addGeometry(Part.LineSegment(V(B.val(a[0]),B.val(a[1]),0),V(B.val(b[0]),B.val(b[1]),0)),False)
        for p,point in [(1,a),(2,b)]:
            for axis,val in zip('XY',point):cc(g,p,axis,val)
    left='100 mm-$BodyWidth/2';right='100 mm+$BodyWidth/2';bottom='50 mm';top='50 mm+$EndHeight';spring='50 mm+$EndHeight-$EndCornerRadius'
    ln((left,bottom),(right,bottom));ln((right,bottom),(right,spring))
    ln(('100 mm+$BodyWidth/2-$EndCornerRadius',top),('100 mm-$BodyWidth/2+$EndCornerRadius',top))
    ln((left,spring),(left,bottom))
    for side in (-1,1):
        cx=ox+side*(w-r);cy=oy+h-r
        a,b=(math.pi/2,math.pi) if side<0 else (0,math.pi/2)
        g=s.addGeometry(Part.ArcOfCircle(Part.Circle(V(cx,cy,0),V(0,0,1),r),a,b),False)
        xexpr='100 mm+('+str(side)+')*($BodyWidth/2-$EndCornerRadius)'
        cc(g,3,'X',xexpr);cc(g,3,'Y',spring)
        i=s.addConstraint(Sketcher.Constraint('Radius',g,r));s.setExpression('Constraints['+str(i)+']',B.expr('$EndCornerRadius'))
        if side>0:cc(g,1,'Y',spring);cc(g,2,'X',xexpr)
        else:cc(g,1,'X',xexpr);cc(g,2,'Y',spring)
    # local sketch X -> world Y, Y -> Z, normal -> X.
    s.Placement=App.Placement(V(0,-100,-50),App.Rotation(V(1,1,1),120))
    note(s,'Construction','Dimensionally constrained circular upper corners; true analytical geometry, not mesh facets.')
    return B.extrude(name,s,(-1,0,0),'$EndThickness')

def build_body(B):
    parts=[]
    def add(ident,obj,process,description,explode,color,**kw):
        note(obj,'PartID',ident);note(obj,'Manufacture',process)
        parts.append(dict(id=ident,object=obj,process=process,description=description,explode=list(explode),color=list(color),**kw));return obj
    def cut(name,base,tools):return B.cut(name,base,B.fuse(name+'Tools',tools)) if tools else base
    def ins(name,base,xyz,rotation=None):
        o=B.link(name,base,rotation=rotation)
        for axis,value in zip('xyz',xyz):B.ex(o,'LinkPlacement.Base.'+axis,value)
        return o
    dark=(0.16,0.17,0.17);grey=(0.49,0.51,0.50);red=(0.56,0.08,0.07);wood=(0.44,0.37,0.28)
    frame_bottom='$FrameTop-$FrameThickness'
    frame_len='$FrameLength-2*($HeadstockThickness+1 mm+$JointClearance)'
    raw=[B.box('RigidFramePlate',frame_len,'$FrameWidth','$FrameThickness','-('+frame_len+')/2','-$FrameWidth/2',frame_bottom)]
    holes=[]
    # Longitudinal beams make the chassis independent of resin doors and load.
    for side in (-1,1):
        raw.append(B.box('StructuralRail'+str(side),frame_len,1.45,2.2,'-('+frame_len+')/2',str(side)+'*($FrameWidth/2-1.5 mm)-0.725 mm',frame_bottom+'-2.18 mm'))
    for j,x in enumerate((-55,-22,22,55)):
        raw.append(B.box('StructuralCrossmember'+str(j),1.4,'$FrameWidth-3 mm',2.0,x-.7,'-($FrameWidth-3 mm)/2',frame_bottom+'-1.98 mm'))
        holes.append(B.cyl('AirMainCrossmemberPassage'+str(j),'$AirPipeDiameter/2+.15 mm',2.0,x-1,'$AirMainY','$AirMainZ',(1,0,0)))
    holes.append(B.box('ConcealedBallastRecess','$BallastLength','$BallastWidth','$BallastDepth+0.1 mm','-$BallastLength/2','-$BallastWidth/2','$FrameTop-$BallastDepth'))
    for ax in (-1,1):
        for side in (-1,1):
            x=str(ax)+'*$Wheelbase/2+$CarrierFixOffsetX';y=str(side)+'*$CarrierFixY';tag=str(ax)+str(side)
            holes.append(B.cyl('CarrierFrameHole'+tag,'$MountClearanceDiameter/2',6,x,y,frame_bottom+'-3 mm'))
            holes.append(B.cyl('CarrierFrameHeadRelief'+tag,1.65,.65,x,y,'$FrameTop-0.6 mm'))
            holes.append(B.box('CarrierTowerRibRelief'+tag,3.7,3.5,2.5,'('+x+')-1.85 mm','('+y+')-1.75 mm',frame_bottom+'-2.45 mm'))
            for e in (-1,1):
                hx=str(ax)+'*$Wheelbase/2+('+str(e)+')*8.75 mm'
                holes.append(B.box('SuspensionPadRibRelief'+tag+str(e),2.3,3.3,.8,'('+hx+')-1.15 mm',str(side)+'*14.85 mm-1.65 mm',frame_bottom+'-.75 mm'))
    for side,x in [(1,'$HandbrakeAPivotX'),(-1,'$HandbrakeBPivotX')]:
        holes.append(B.box('HandbrakePadRibRelief'+str(side),2.3,2.8,1.55,x+'-1.15 mm',str(side)+'*14.4 mm-1.4 mm',frame_bottom+'-1.5 mm'))
    for end in (-1,1):
        for side in (-1,1):
            x=str(end)+'*($EndPosition-$EndThickness-$EndTabDepth/2)';y=str(side)+'*$EndTabY'
            holes.append(B.box('EndTongueSocket'+str(end)+str(side),'$EndTabDepth+2*$JointClearance','$EndTabWidth+2*$JointClearance',5,
                  '('+x+')-$EndTabDepth/2-$JointClearance','('+y+')-$EndTabWidth/2-$JointClearance',frame_bottom+'-2 mm'))
    for side in (-1,1):
        y=str(side)+'*($BetweenStanchions/2+$StanchionDepth/2)'
        for j in (-1,0,1):
            x=str(j)+'*$DoorPitch';tag=str(side)+str(j)
            # A small local outrigger provides a positive socket outside the plate.
            raw.append(B.box('StanchionOutrigger'+tag,3.6,3.0,1.6,'('+x+')-1.8 mm',str(side)+'*($FrameWidth/2-0.7 mm)-1.5 mm',frame_bottom))
            footy=str(side)+'*($BetweenStanchions/2+$PostFootDepth/2)'
            holes.append(B.box('StanchionFrameSocket'+tag,'$StanchionWidth+2*$PostFitClearance','$PostFootDepth+2*$PostFitClearance',4.5,
                  '('+x+')-$StanchionWidth/2-$PostFitClearance','('+footy+')-$PostFootDepth/2-$PostFitClearance',frame_bottom+'-2 mm'))
    for sx in (-1,1):
        for sy in (-1,1):
            holes.append(B.cyl('DeckFixFrame'+str(sx)+str(sy),'$DeckScrewClearance/2',5,str(sx)+'*$DeckFixX',str(sy)+'*$DeckFixY',frame_bottom+'-2 mm'))
            holes.append(B.cyl('DeckBossFrameSeat'+str(sx)+str(sy),1.85,1.4,str(sx)+'*$DeckFixX',str(sy)+'*$DeckFixY','$FrameTop-1.3 mm'))
    for end in (-1,1):
        holes.append(B.cyl('CouplingMountFrame'+str(end),'$MountClearanceDiameter/2',6,str(end)+'*($FrameLength/2-$NEMPivotSetback)',0,frame_bottom+'-3 mm'))
    frame=cut('PrimaryChassis',B.fuse('FrameWithBearers',raw),holes)
    add('Primary_Chassis',frame,'fdm','Rigid frame, four carrier fixings, removable deck, ballast recess',(0,0,-22),dark)
    # Visible channels and characteristic downward door bangers are separate resin parts.
    for side in (-1,1):
        tag='L' if side<0 else 'R';outer=str(side)+'*$BodyWidth/2'
        y0='-$BodyWidth/2' if side<0 else '$BodyWidth/2-$SolebarInset'
        z='$SolebarTop-$SolebarDepth'
        weby='-$BodyWidth/2' if side<0 else '$BodyWidth/2-$SolebarWeb'
        pp=[B.box('SolebarWeb'+tag,frame_len,'$SolebarWeb','$SolebarDepth','-('+frame_len+')/2',weby,z),
            B.box('SolebarUpperLip'+tag,frame_len,'$SolebarInset','$SolebarFlange','-('+frame_len+')/2',y0,'$SolebarTop-$SolebarFlange'),
            B.box('SolebarLowerLip'+tag,frame_len,'$SolebarInset','$SolebarFlange','-('+frame_len+')/2',y0,z)]
        for k in range(4):
            centre='('+str(k)+'-1.5)*$DoorPitch'
            for j in (-1,1):
                x=centre+'+($Door'+str(k+1)+('StopLeft' if j<0 else 'StopRight')+'-0.5)*$DoorPanelWidth';bn=tag+str(k)+str(j)
                by='-$BodyWidth/2-0.55 mm' if side<0 else '$BodyWidth/2+0.05 mm'
                # Bracket bridges body channel to the long external flat banger.
                pp.append(B.box('BangerBracket'+bn,1.1,1.0,.6,'('+x+')-0.55 mm',by if side<0 else '$BodyWidth/2-0.4 mm','$SolebarTop-0.9 mm'))
                pp.append(B.box('BangerStem'+bn,.7,.55,'$BangerDrop','('+x+')-0.35 mm',by,'$SolebarTop-$BangerDrop'))
                pp.append(B.box('BangerFoot'+bn,1.05,.75,.65,'('+x+')-0.525 mm',by if side<0 else '$BodyWidth/2+0.05 mm','$SolebarTop-$BangerDrop'))
        for j in (-2,-1,0,1,2):
            pp.append(B.box('SolebarGusset'+tag+str(j),.35,'$SolebarInset','$SolebarDepth',str(j)+'*$DoorPitch/1.15',y0,z))
        sh=[B.box('DeckSolebarClearance'+tag,frame_len+'+0.2 mm','$FloorWidth+2*$JointClearance','$DeckThickness+0.5 mm',
                  '-('+frame_len+')/2-.1 mm','-$FloorWidth/2-$JointClearance','$DeckHeight-$DeckThickness-$JointClearance')]
        for j in (-1,0,1):
            cy=str(side)+'*($FrameWidth/2-.7 mm)'
            sh.append(B.box('OutriggerSolebarClearance'+tag+str(j),3.9,3.3,1.9,str(j)+'*$DoorPitch-1.95 mm','('+cy+')-1.65 mm',frame_bottom+'-.15 mm'))
            fy=str(side)+'*($BetweenStanchions/2+$PostFootDepth/2)'
            sh.append(B.box('PostFootSolebarClearance'+tag+str(j),'$StanchionWidth+2*$PostFitClearance','$PostFootDepth+2*$PostFitClearance','$PostFootHeight+.5 mm',
                           str(j)+'*$DoorPitch-$StanchionWidth/2-$PostFitClearance','('+fy+')-$PostFootDepth/2-$PostFitClearance','$DeckHeight+$JointClearance-$PostFootHeight-$PostFitClearance'))
        for k in range(4):
            for j in (-1,1):
                x='('+str(k)+'-1.5)*$DoorPitch+('+str(j)+')*$DoorPanelWidth*.22'
                y=str(side)+'*($BodyWidth/2-$DoorThickness-.275 mm)'
                sh.append(B.box('DoorTongueSolebarSlot'+tag+str(k)+str(j),1.45,.95,3,'('+x+')-.725 mm','('+y+')-.475 mm','$FrameTop-.8 mm'))
        add('Solebar_'+tag,cut('CompleteSolebar'+tag,B.fuse('SolebarWithFittings'+tag,pp),sh),'resin','Open channel, eight door bangers and supported stiffeners',(0,side*20,-5),grey)
    for end in (-1,1):
        tag='A' if end<0 else 'B';x='-$FrameLength/2' if end<0 else '$FrameLength/2-$HeadstockThickness'
        pp=[B.box('HeadstockWeb'+tag,'$HeadstockThickness','$BodyWidth',3.2,x,'-$BodyWidth/2','$FrameTop-3.2 mm')]
        for zz in ('$FrameTop-3.2 mm','$FrameTop-0.35 mm'):
            pp.append(B.box('HeadstockLip'+tag+str(len(pp)),2.2,'$BodyWidth',.35,
                '-$FrameLength/2' if end<0 else '$FrameLength/2-2.2 mm','-$BodyWidth/2',zz))
        hh=[]
        for side in (-1,1):
            hh.append(B.cyl('BufferSpigotSocket'+tag+str(side),1.05,3.0,
                '-$FrameLength/2-0.5 mm' if end<0 else '$FrameLength/2-2.5 mm',str(side)+'*$BufferSpacing/2','$BufferHeight',(1,0,0)))
        hh.append(B.box('DrawHookSlot'+tag,3,1.0,1.6,'-$FrameLength/2-0.5 mm' if end<0 else '$FrameLength/2-2.5 mm',-.5,'$BufferHeight-0.8 mm'))
        hh.append(B.cyl('AirPortBore'+tag,.70,3.0,'-$FrameLength/2-.5 mm' if end<0 else '$FrameLength/2-2.5 mm','$AirPortY','$AirPortZ',(1,0,0)))
        for side in (-1,1):
            xx=str(end)+'*($EndPosition-$EndThickness-$EndTabDepth/2)'
            hh.append(B.box('HeadstockEndTongueRelief'+tag+str(side),'$EndTabDepth+2*$JointClearance','$EndTabWidth+2*$JointClearance',6,
                  '('+xx+')-$EndTabDepth/2-$JointClearance',str(side)+'*$EndTabY-$EndTabWidth/2-$JointClearance','$DeckHeight-$EndTabHeight-.2 mm'))
        add('Headstock_'+tag,cut('CompleteHeadstock'+tag,B.fuse('HeadstockBlank'+tag,pp),hh),'resin','Channel end beam, buffer seats and drawhook opening',(end*16,0,-4),red)
    # End panel master, with genuine circular top corners and open channel ribs.
    endplate=rounded_end(B,'SteelEndPanel')
    ep=[endplate]
    for sy in (-1,1):
        y=str(sy)+'*$EndPostY'
        ep.append(B.box('EndRibWeb'+str(sy),'$EndFrameRelief',.45,'$EndHeight-0.8 mm',0,'('+y+')-0.225 mm',.15))
        ep.append(B.box('EndRibCap'+str(sy),.28,1.35,'$EndHeight-0.8 mm','$EndFrameRelief-0.28 mm','('+y+')-0.675 mm',.15))
        ep.append(B.box('CornerPost'+str(sy),'$EndThickness+$EndFrameRelief',1.0,'$EndHeight-$EndCornerRadius',
                        '-$EndThickness',str(sy)+'*($BodyWidth/2-0.55 mm)-0.5 mm',0))
        ep.append(B.box('EndLocatingTongue'+str(sy),'$EndTabDepth','$EndTabWidth','$EndTabHeight+0.2 mm',
                        '-$EndThickness-$EndTabDepth',str(sy)+'*$EndTabY-$EndTabWidth/2','-$EndTabHeight'))
        ep.append(B.box('EndTongueRoot'+str(sy),'$EndTabDepth+$EndThickness',3.0,1.0,
                        '-$EndThickness-$EndTabDepth',str(sy)+'*$EndTabY-1.5 mm',0))
    ep.append(B.box('EndBottomAngle','$EndFrameRelief','$BodyWidth',.45,0,'-$BodyWidth/2',0))
    ep.append(B.box('EndTopCap','$EndThickness+$EndFrameRelief','$BodyWidth-2*$EndCornerRadius',.30,
                    '-$EndThickness','-$BodyWidth/2+$EndCornerRadius','$EndHeight-0.30 mm'))
    # Discrete rivet/bolt heads are supported relief, inferred spacing, not weathering.
    for sy in (-1,1):
        for i in range(5):
            ep.append(B.cyl('EndFastener'+str(sy)+str(i),.14,.16,'$EndFrameRelief-0.01 mm',str(sy)+'*$EndPostY',str(i)+'*($EndHeight-2 mm)/4+0.8 mm',(1,0,0)))
    endmaster=B.fuse('EndStructureBlank',ep)
    grabholes=[]
    for sy in (-1,1):
        for zz in (3.0,6.0):
            grabholes.append(B.cyl('EndHandholdBore'+str(sy)+str(zz),'$WireHoleDiameter/2',2.0,-1.0,str(sy)+'*$EndHandholdY',zz,(1,0,0)))
    endmaster=cut('EndStructureMaster',endmaster,grabholes)
    note(endmaster,'Evidence','BR OB001C overall height; preserved110711 end framing comparison. Sections, fastener count, joints and unobserved inner stiffening inferred.')
    for end in (-1,1):
        tag='A' if end<0 else 'B'
        ob=ins('EndDefinition'+tag,endmaster,[str(end)+'*$EndPosition',0,'$DeckHeight'],App.Rotation(V(0,0,1),180 if end<0 else 0))
        add('End_'+tag,ob,'resin','Separate rounded steel end with external channels and two concealed tongues',(end*22,0,18),red,master='EndStructureMaster')
    # Four equal-width master panels retain observed unequal fittings on110678.
    door_masters=[]
    for dk in range(4):
        prefix='Door'+str(dk+1)
        door=B.box(prefix+'TimberWeb','$DoorPanelWidth','$DoorThickness','$DoorHeight','-$DoorPanelWidth/2',0,0)
        grooves=[]
        for k in range(1,5):
            z=str(k)+'*$DoorHeight/5-$PlankGap/2'
            for side in (0,1):
                y='-$PlankGrooveDepth/2' if side==0 else '$DoorThickness-$PlankGrooveDepth'
                grooves.append(B.box(prefix+'PlankJoint'+str(k)+str(side),'$DoorPanelWidth+0.2 mm','$PlankGrooveDepth+0.04 mm','$PlankGap','-$DoorPanelWidth/2-0.1 mm',y,z))
        dp=[cut(prefix+'PlankJoints',door,grooves)]
        for j,f in enumerate(('$'+prefix+'HingeLeft','0.5','$'+prefix+'HingeRight')):
            x='('+f+'-0.5)*$DoorPanelWidth'
            dp.append(B.box(prefix+'OuterStrap'+str(j),'$StrapWidth','$StrapRelief+0.02 mm','$DoorHeight','('+x+')-$StrapWidth/2','$DoorThickness-0.02 mm',0))
            dp.append(B.box(prefix+'InnerStrap'+str(j),'$StrapWidth',.14,'$DoorHeight','('+x+')-$StrapWidth/2',-.12,0))
            if j!=1:
                dp.append(B.cyl(prefix+'FixedHinge'+str(j),'$DoorHingeDiameter/2',1.25,'('+x+')-0.625 mm','$DoorThickness+0.03 mm',.12,(1,0,0)))
            for k in range(5):
                dp.append(B.cyl(prefix+'Bolt'+str(j)+str(k),.115,.12,x,'$DoorThickness+$StrapRelief-0.01 mm','('+str(k)+'+0.5)*$DoorHeight/5',(0,1,0)))
        for j in (-1,1):
            x='($'+prefix+('StopLeft' if j<0 else 'StopRight')+'-0.5)*$DoorPanelWidth'
            dp.append(B.box(prefix+'SquareStop'+str(j),1.12,.55,1.02,'('+x+')-0.56 mm','$DoorThickness-0.01 mm','$DoorHeight*0.61'))
            cx=str(j)+'*($DoorPanelWidth/2-0.8 mm)'
            dp.append(B.box(prefix+'CatchPlate'+str(j),.72,.27,1.1,'('+cx+')-0.36 mm','$DoorThickness-0.01 mm','$DoorHeight-1.4 mm'))
            dp.append(B.cyl(prefix+'CatchPivot'+str(j),.20,.35,cx,'$DoorThickness+0.18 mm','$DoorHeight-0.85 mm',(0,1,0)))
            dp.append(B.box(prefix+'CatchHandle'+str(j),.30,.25,1.3,'('+cx+')-0.15 mm','$DoorThickness+0.25 mm','$DoorHeight-1.7 mm'))
        # Door tongues seat in the solebar upper lip; no floor capture.
        for j in (-1,1):
            cx=str(j)+'*$DoorPanelWidth*.30'
            disc=B.cyl(prefix+'ObservedCircularFitting'+str(j),.425,.13,cx,'$DoorThickness-.01 mm','$DoorHeight*.15',(0,1,0))
            centre=B.cyl(prefix+'CircularFittingCentre'+str(j),.13,.10,cx,'$DoorThickness+.06 mm','$DoorHeight*.15',(0,1,0))
            dp.append(B.cut(prefix+'CircularFittingRing'+str(j),disc,centre))
        for j in (-1,1):
            dp.append(B.box(prefix+'LocatingTongue'+str(j),1.15,.65,2.2,str(j)+'*$DoorPanelWidth*.22-0.575 mm',-.60,-2.10))
        master=B.fuse(prefix+'Master',dp)
        note(master,'DetailScope','Five shallow-jointed planks; two hinge straps and one plain central strip. Per-door hinge/stop fractions traced from110678. Static hinges; no artificial woodgrain.')
        door_masters.append(master)
    for side in (-1,1):
        tag='L' if side<0 else 'R'
        for k,master in enumerate(door_masters):
            xx='('+str(k)+'-1.5)*$DoorPitch';y=str(side)+'*($BodyWidth/2-$DoorThickness)'
            if side<0:
                reflected=B.add('Part::Mirroring','DoorMirroredL'+str(k+1));reflected.Source=master;reflected.Normal=V(0,1,0);reflected.Base=V(0,0,0)
                source=reflected
            else:source=master
            o=ins('DoorDefinition'+tag+str(k+1),source,[xx,y,'$DeckHeight+$JointClearance'])
            add('Door_'+tag+str(k+1),o,'resin','Five-plank equal-width dropside; two hinges with per-door traced fittings',(0,side*(23+3*k),10),grey,master=master.Name,paint='top_two_planks_red')
    # Intermediate post outer and inner pieces are replaceable static modules.
    outer=B.box('StanchionOuterBlank','$StanchionWidth','$StanchionDepth','$DoorHeight+0.3 mm','-$StanchionWidth/2',0,0)
    innerhole=B.box('StanchionSocket','$InnerStanchionWidth+2*$PostFitClearance','$InnerStanchionWidth+2*$PostFitClearance','$DoorHeight',
                     '-$InnerStanchionWidth/2-$PostFitClearance','($StanchionDepth-$InnerStanchionWidth)/2-$PostFitClearance',2.0)
    st=[B.cut('StanchionOuterHollowTop',outer,innerhole),B.box('StanchionFoot','$StanchionWidth','$PostFootDepth','$PostFootHeight+0.1 mm','-$StanchionWidth/2',0,'-$PostFootHeight')]
    for side in (-1,1):
        st.append(B.box('PostRetentionLug'+str(side),.30,.5,.65,str(side)+'*($StanchionWidth/2-.15 mm)-.15 mm','$StanchionDepth-0.1 mm','$DoorHeight-1.25 mm'))
    stm=B.fuse('OuterStanchionMaster',st)
    inner=B.box('InnerStanchionBlank','$InnerStanchionWidth','$InnerStanchionWidth','$EndHeight-$DoorHeight+2 mm',
                '-$InnerStanchionWidth/2',0,0)
    crown=B.box('StanchionLoopSeat','$StanchionCapWidth','$StanchionCapDepth',.6,'-$StanchionCapWidth/2','($InnerStanchionWidth-$StanchionCapDepth)/2','$EndHeight-$DoorHeight+1.4 mm')
    im=B.fuse('InnerWithLoopSeat',[inner,crown]);ih=[]
    for sy in (-1,1):
        ih.append(B.cyl('LiftingLoopDrill'+str(sy),'$WireHoleDiameter/2',1.0,sy*.5,'$InnerStanchionWidth/2','$EndHeight-$DoorHeight+1.2 mm'))
    im=cut('InnerStanchionMaster',im,ih)
    for side in (-1,1):
        tag='L' if side<0 else 'R'
        for j in (-1,0,1):
            y=str(side)+'*$BetweenStanchions/2'
            rot=App.Rotation(V(0,0,1),180 if side<0 else 0)
            o=ins('OuterPostDefinition'+tag+str(j+2),stm,[str(j)+'*$DoorPitch',y,'$DeckHeight'],rot)
            add('Post_Outer_'+tag+str(j+2),o,'resin','Replaceable telescopic-post outer section and retention lugs',(0,side*30,25),grey,master='OuterStanchionMaster')
            # Lowered inner head ends at door height. Extension raises it towards ends.
            z='$DeckHeight+2*$DoorHeight-$EndHeight-1 mm+$StanchionExtension'
            yy=str(side)+'*($BetweenStanchions/2+($StanchionDepth-$InnerStanchionWidth)/2)'
            o=ins('InnerPostDefinition'+tag+str(j+2),im,[str(j)+'*$DoorPitch',yy,z],rot)
            add('Post_Inner_'+tag+str(j+2),o,'resin','Static inner extension with brass-wire loop drilling',(0,side*35,39),dark,master='InnerStanchionMaster')
    # Complete empty deck. Actual bolster sockets, planking and four underside bosses.
    floor=B.box('DeckBlank','$FloorLength','$FloorWidth','$DeckThickness','-$FloorLength/2','-$FloorWidth/2','$DeckHeight-$DeckThickness')
    fh=[];fa=[floor]
    for end in (-1,1):
        for side in (-1,1):
            xx=str(end)+'*($EndPosition-$EndThickness-$EndTabDepth/2)'
            fh.append(B.box('DeckEndTongueRelief'+str(end)+str(side),'$EndTabDepth+2*$JointClearance','$EndTabWidth+2*$JointClearance',4,
                  '('+xx+')-$EndTabDepth/2-$JointClearance',str(side)+'*$EndTabY-$EndTabWidth/2-$JointClearance','$DeckHeight-2 mm'))
    for k in range(-31,32):
        x=str(k)+'*$FloorPlankPitch'
        fh.append(B.box('FloorTimberJoint'+str(k),'$PlankGap','$FloorWidth+0.1 mm','$FloorJointDepth+0.03 mm','('+x+')-$PlankGap/2','-$FloorWidth/2-0.05 mm','$DeckHeight-$FloorJointDepth'))
    for k in range(6):
        x='('+str(k)+'-2.5)*$BolsterPitch'
        fh.append(B.box('BolsterRecess'+str(k),'$BolsterWidth+2*$JointClearance','$BolsterLength+2*$JointClearance','$BolsterThickness+0.10 mm',
                       '('+x+')-$BolsterWidth/2-$JointClearance','-$BolsterLength/2-$JointClearance','$DeckHeight-$BolsterThickness'))
        # Small pivot cradles beyond timber ends, flush below deck surface.
        for sy in (-1,1):
            fa.append(B.box('BolsterPivotBlock'+str(k)+str(sy),2.0,.4,.55,'('+x+')-1 mm',str(sy)+'*($BolsterLength/2+.10 mm)-.2 mm','$DeckHeight-.55 mm'))
            fh.append(B.cyl('BolsterPivotSeat'+str(k)+str(sy),.34,.85,x,str(sy)+'*($BolsterLength/2-.1 mm)','$DeckHeight-$BolsterThickness+.42 mm',(0,sy,0)))
            open_y='$BolsterLength/2-.1 mm' if sy>0 else '-$BolsterLength/2-.75 mm'
            fh.append(B.box('BolsterLiftOutSlot'+str(k)+str(sy),.68,.85,'$BolsterThickness+.1 mm',
                           '('+x+')-.34 mm',open_y,'$DeckHeight-$BolsterThickness+.42 mm'))
    for sx in (-1,1):
        for sy in (-1,1):
            tag=str(sx)+str(sy);x=str(sx)+'*$DeckFixX';y=str(sy)+'*$DeckFixY'
            fa.append(B.cyl('DeckScrewBoss'+tag,1.7,1.15,x,y,'$DeckHeight-$DeckThickness-1.10 mm'))
            fh.append(B.cyl('DeckScrewPilot'+tag,'$DeckPilot/2',1.5,x,y,'$DeckHeight-$DeckThickness-1.2 mm'))
    for side in (-1,1):
        for j in (-1,0,1):
            x=str(j)+'*$DoorPitch';y=str(side)+'*($BetweenStanchions/2+$StanchionDepth/2)'
            fh.append(B.box('DeckPostRelief'+str(side)+str(j),'$StanchionWidth+2*$PostFitClearance',4,3,
                           '('+x+')-$StanchionWidth/2-$PostFitClearance','('+y+')-2 mm','$DeckHeight-2 mm'))
        for k in range(4):
            for j in (-1,1):
                x='('+str(k)+'-1.5)*$DoorPitch+('+str(j)+')*$DoorPanelWidth*.22'
                y=str(side)+'*($BodyWidth/2-$DoorThickness-.275 mm)'
                fh.append(B.box('DeckDoorTongueSocket'+str(side)+str(k)+str(j),1.45,.95,2.0,'('+x+')-.725 mm','('+y+')-.475 mm','$DeckHeight-1.5 mm'))
    floor=cut('InteriorDeck',B.fuse('DeckWithMountingBosses',fa),fh)
    add('Interior_Deck',floor,'resin','Transverse timber joints, six recessed turnover timbers, removable floor',(0,0,24),wood)
    # Separate turnover timbers. Rotation is supplied in an optional presentation.
    timber=B.box('TurnoverTimber','$BolsterWidth','$BolsterLength','$BolsterThickness','-$BolsterWidth/2','-$BolsterLength/2',0)
    bp=[timber]
    for sy in (-1,1):
        bp.append(B.cyl('BolsterPivotPin'+str(sy),.24,.34,0,str(sy)+'*$BolsterLength/2',.42,(0,sy,0)))
    bm=B.fuse('TurnoverBolsterMaster',bp)
    for k in range(6):
        o=ins('BolsterDefinition'+str(k+1),bm,['('+str(k)+'-2.5)*$BolsterPitch',0,'$DeckHeight-$BolsterThickness+$BolsterLift'])
        add('Bolster_'+str(k+1),o,'resin','Separate turnover timber; six stowed pieces form empty floor',(0,0,35),wood,master='TurnoverBolsterMaster')
    return parts

def build_coupons(B):
    """Eight bounded trials; connected solids, actual model parameter references."""
    out=[]
    def add(i,o,desc,process='resin'):
        out.append(dict(id=i,object=o,process=process,description=desc,explode=[0,0,0],color=[.32,.50,.60],coupon=True));return o
    # Bearing bores 2.00..2.20mm, all diametral, linked to published2mm bearing body.
    o=B.box('BearingCouponBlank',34,8,4,0,0,0);cuts=[]
    for k,diam in enumerate((2.00,2.05,2.10,2.15,2.20)):
        cuts.append(B.cyl('BearingTrialBore'+str(k),diam/2,2.4,4+k*6.3,4,1.7))
    o=B.cut('BearingSeatCoupon',o,B.fuse('BearingTrialBores',cuts))
    add('Coupon_Bearing_Seats',o,'Five blind bores:2.00,2.05,2.10,2.15,2.20mm diameters left-to-right; measure after cure.','fdm')
    o=B.box('JointCouponBlank',36,9,4,0,0,0);cuts=[]
    for k,gap in enumerate((.10,.15,.20)):
        cuts.append(B.box('EndSocketTrial'+str(k),'$EndTabDepth+'+str(2*gap)+' mm','$EndTabWidth+'+str(2*gap)+' mm',3.1,
                          3+k*11,2,1))
    add('Coupon_End_Joints',B.cut('EndJointCoupon',o,B.fuse('EndTrialSockets',cuts)),'End-tab socket gauge,0.10/0.15/0.20mm PER SIDE; use actual end tongue.','fdm')
    o=B.box('PostCouponBlank',31,9,4,0,0,0);cuts=[]
    for k,gap in enumerate((.10,.15,.20)):
        cuts.append(B.box('PostSocketTrial'+str(k),'$StanchionWidth+'+str(2*gap)+' mm','$PostFootDepth+'+str(2*gap)+' mm',3,
                         4+k*9,3,1.2))
    add('Coupon_Post_Joints',B.cut('PostJointCoupon',o,B.fuse('PostTrialSockets',cuts)),'Post sockets0.10/0.15/0.20mm PER SIDE; use actual outer-post foot.')
    o=B.box('DoorCouponBlank',31,9,3,0,0,0);cuts=[]
    for k,gap in enumerate((.10,.15,.20)):
        cuts.append(B.box('DoorSocketTrial'+str(k),1.15+2*gap,.65+2*gap,2.3,4+k*9,3,.8))
    add('Coupon_Door_Joints',B.cut('DoorJointCoupon',o,B.fuse('DoorTrialSockets',cuts)),'Door-tongue sockets0.10/0.15/0.20mm PER SIDE in both horizontal axes; use actual closed-door tongue.')
    bits=[B.box('ThinCouponBase',36,8,1.2,0,0,0)]
    for k,t in enumerate((.25,.30,.35,.40,.50,.65,.75)):
        bits.append(B.box('ThinWall'+str(k),4,t,5,1+k*5,2,1.1))
    add('Coupon_Thin_Sections',B.fuse('ThinSectionCoupon',bits),'Seven vertical fins0.25/0.30/0.35/0.40/0.50/0.65/0.75mm; handling test required.')
    o=B.box('WireCouponBase',30,8,3,0,0,0);cuts=[]
    for k in range(5):
        cuts.append(B.cyl('WireHole'+str(k),'$WireDiameter/2+'+str(k*.025)+' mm',3.2,3+k*5.5,4,-.1))
    add('Coupon_Wire_Fits',B.cut('WireFitCoupon',o,B.fuse('WireCouponHoles',cuts)),'Wire holes nominal plus0/0.05/0.10/0.15/0.20mm DIAMETRAL relief.')
    bits=[B.box('HingeCouponBase',30,8,1.2,0,0,0)]
    for k,diam in enumerate((.6,.7,.8,.9,1.0)):
        bits.append(B.box('HingeCouponStrap'+str(k),.5,3,1.0,3+k*5.4,2,1.1))
        bits.append(B.cyl('HingeKnuckleTrial'+str(k),diam/2,2,2+k*5.4,4,2.0,(1,0,0)))
    add('Coupon_Hinge_Detail',B.fuse('HingeDetailCoupon',bits),'Five supported static knuckles0.6..1.0mm diameter; no miniature motion claim.')
    o=B.box('BolsterCouponBase',30,10,2,0,0,0);cuts=[]
    for k,gap in enumerate((.10,.15,.20)):
        cuts.append(B.box('BolsterSocketTrial'+str(k),'$BolsterWidth+'+str(2*gap)+' mm',7,'$BolsterThickness+.1 mm',
                       3+k*9,1.5,'2 mm-$BolsterThickness'))
    add('Coupon_Bolster_Interfaces',B.cut('BolsterInterfaceCoupon',o,B.fuse('BolsterTrialSockets',cuts)),'Three bolster recess widths0.10/0.15/0.20mm PER SIDE; use actual bolster end.')
    return out
