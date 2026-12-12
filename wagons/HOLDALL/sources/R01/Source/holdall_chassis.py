"""Norsk Hydro Holdall R01: new native underframe and model interfaces.

All saved features are stock FreeCAD Part primitives, polygons and booleans.
Production-family photographs inform the tapered blue solebar and rectangular
buffers. Undimensioned equipment, brackets and their stations are explicitly
inferred. None of the donor vehicle solids is copied.

Source construction methods: VBB R02 / VBA R01; long-frame verification:
BR Ferry Van R01; live polygons / NEM interface method: VGA R03.
"""
import math
import FreeCAD as App
from native import note
V=App.Vector


def parameter_rows():
    return [
      ('FrameCentreGap',0.30,'MANUFACTURING','Total longitudinal gap between two FDM frame halves.'),
      ('FloorEndInset',1.4,'MANUFACTURING','Each floor end stops this far inside structural end face.'),
      ('FrameRibDepth',2.60,'MANUFACTURING','Hidden FDM longitudinal ribs below floor; provisional stiffness choice.'),
      ('FrameRibWidth',1.4,'MANUFACTURING','Two hidden longitudinal reinforcement webs at Y +/-6.'),
      ('SpliceLength',20.0,'MANUFACTURING','Each separate underfloor splice plate length; two plates, four M2 screws.'),
      ('SpliceWidth',4.8,'MANUFACTURING','Splice plate width, centred Y +/-6.'),
      ('SpliceThickness',1.5,'MANUFACTURING','Underfloor FDM plate; no physical strength qualification.'),
      ('SplicePegDia',3.2,'MANUFACTURING','Two annular alignment pegs per splice, outer diameter.'),
      ('SplicePegHeight',0.8,'MANUFACTURING','Peg penetration above plate seating face.'),
      ('SpliceBoltX',6.0,'MANUFACTURING','Four M2 splice bolt axes X +/-6, Y +/-6.'),
      ('M2Clearance',2.2,'MANUFACTURING','M2 through-hole diameter, 0.20 mm total diametral nominal clearance.'),
      ('M2NutAF',4.0,'HARDWARE NOMINAL','Nominal M2 hex nut AF; measure supplied nuts.'),
      ('M2NutHeight',1.6,'HARDWARE NOMINAL','Nominal M2 nut thickness, physical hardware unmeasured.'),
      ('M16Clearance',1.8,'MANUFACTURING','M1.6 clearance hole diameter;0.20 mm total diametral nominal clearance.'),
      ('M16NutAF',3.2,'HARDWARE NOMINAL','Nominal M1.6 hex nut AF; measure supplied nuts.'),
      ('PivotAxialPlay',0.15,'MANUFACTURING','Total vertical end play between bogie underside and retaining washer; no clamping.'),
      ('PivotShoulderDepth','=BogieBolsterDepth+PivotAxialPlay','DERIVED MANUFACTURING','Shoulder passes through bolster plus axial end play; retaining washer bears this shoulder.'),
      ('PivotWasherOD',5.0,'CANDIDATE HARDWARE','Bought M2 retaining washer outside diameter, not confirmed hardware.'),
      ('PivotWasherID',2.2,'CANDIDATE HARDWARE','Bought M2 retaining washer bore;0.20 mm nominal diametral screw clearance.'),
      ('PivotWasherThickness',0.3,'CANDIDATE HARDWARE','Thin bought retaining washer thickness; confirm actual product.'),
      ('PivotPadY',9.0,'MANUFACTURING','Negative-X bogie two support-pad centres Y +/-9.'),
      ('PivotPadRadius',1.2,'MANUFACTURING','Each negative-X lateral support-pad radius.'),
      ('PivotCentralRelief',0.05,'MANUFACTURING','Negative-X central seating face is this far above side-pad plane.'),
      ('SolebarWeb',0.55,'MANUFACTURING','Resin web; provisional visible section.'),
      ('SolebarFlange',0.35,'MANUFACTURING','Resin flange and supported stiffener thickness.'),
      ('SolebarCentralDepth',6.0,'PHOTO INFERENCE','Deep central solebar, estimated from010-8 in1990; not an ILE690 dimension.'),
      ('SolebarBogieDepth',2.5,'PHOTO INFERENCE','Shallower solebar over bogies, inferred section.'),
      ('SolebarDeepInset',30.0,'INFERENCE / MANUFACTURING','Deep solebar starts this far inboard from pivot; revised from15mm after600mm sweep. Visible geometry compromise pending originaldrawing.'),
      ('SolebarShallowInset',17.0,'INFERENCE / MANUFACTURING','Shallow solebar ends this far inboard from pivot; revised from4mm to clear inner leaf/frame sweep. Not independently photo-measured.'),
      ('BufferHeight',1040/76.2,'INFERENCE','Centre above rail; no original ILE690 measurement obtained.'),
      ('BufferSpacing',1750/76.2,'FAMILY / INFERENCE','Transverse buffer centres; must be checked against original drawing.'),
      ('BufferFaceWidth',8.0,'PHOTO INFERENCE','Rectangular buffer face width in OO; not measured on012-4.'),
      ('BufferFaceHeight',5.2,'PHOTO INFERENCE','Rectangular buffer face height in OO; not measured on012-4.'),
      ('BufferCornerRadius',0.55,'PHOTO / MANUFACTURING','Analytic rounded-corner radius.'),
      ('BufferFaceRadius',25.0,'ENGINEERING INFERENCE','Shallow spherical contact face, model radius, not prototype measurement.'),
      ('BufferPegDia',1.5,'MANUFACTURING','Integral locating peg diameter; headstock socket1.8 gives0.15 radial clearance.'),
      ('BufferPegDepth',0.8,'MANUFACTURING','Peg enters headstock; matching socket supplied in body module.'),
      ('AirPipeDiameter',0.50,'MODEL WIRE','Bought formed wire reference only; route is inferred.'),
      ('AirPipeBore',0.75,'MANUFACTURING','Pipe guide diameter:0.125 mm radial nominal allowance.'),
      ('HandbrakeDiameter',5.5,'PHOTO INFERENCE','Approximate white side handwheel diameter from010-8 image; estimated +/-0.8mm, not an independent measured dimension.'),
      ('HandbrakeHangerOutboard',0.8,'MANUFACTURING','Hanger only moves outboard0.8mm to clear intermediate bogie yaw; wheel datum unchanged. Hanger may extend about0.13mm beyond rim frontplane.'),
      ('HandbrakeHangerOffset',0.4,'MANUFACTURING','Support hanger only is displaced longitudinally towards centre by0.4mm to clear600mm bogie sweep; wheel and peg datum unchanged.'),
      ('HandbrakeRimRadius',0.15,'MANUFACTURING','Half-thickness of0.30x0.30mm annular rim section. Replaces unverified round section to avoid torus/spoke meshing crossings. Outside diameter unchanged; physical survival untested.'),
      ('HandbrakeX','=-BogieCentres/2+BogieWheelbase/2+8 mm','PHOTO INFERENCE','SideL only, approximately8mm towards wagon centre from inner axle of negative-X bogie.'),
      ('HandbrakeZ','=WheelDiameter/2+0.8 mm','PHOTO INFERENCE','Centre approximately0.8mm above nominal axle; image-based estimate.'),
      ('CouplingPivotInset',16.0,'MODEL INTERFACE','Swivel drawbar pivot behind headstock; not a prototype dimension.'),
      ('CouplingSetback',7.5,'MODEL INTERFACE','Buffer face to NEM socket mouth; chosen coupling unmeasured.'),
      ('CouplingCeiling',8.5,'NEM NOMINAL','Internal socket ceiling above railhead; not socket centre.'),
      ('CouplingWidth',3.2,'NEM NOMINAL','Internal width; print/hardware clip fit untested.'),
      ('CouplingHeight',1.75,'NEM NOMINAL','Internal socket height; print/hardware clip fit untested.'),
      ('CouplingLength',7.1,'NEM NOMINAL','Internal sleeve length.'),
      ('CouplingWall',0.8,'MANUFACTURING','FDM socket wall and roof thickness; trial.'),
      ('CouplingRootZ',9.7,'MANUFACTURING','Drawbar root underside above rail.'),
      ('CouplingRootThickness',1.5,'MANUFACTURING','Root plate thickness.'),
      ('CouplingAxialGap',0.15,'MANUFACTURING','Total vertical running gap between root top and chassis boss underside.'),
      ('CouplingYawA','0 deg','ASSEMBLY STATE','Signed yaw of negative-X drawbar; source part dimensions unchanged.'),
      ('CouplingYawB','0 deg','ASSEMBLY STATE','Signed yaw of positive-X drawbar; source part dimensions unchanged.'),
    ]


def build(B):
    parts=[]
    def ex(v):return B.expr(v)
    def add(ident,obj,process,desc,off=(0,0,0),**extra):
        note(obj,'Provenance','NEW geometry. Construction methods adapted from VBB R02, VBA R01, VGA R03 and BR Ferry Van R01; no unchanged donor vehicle solid.')
        note(obj,'ManufacturingStatus','Digital candidate. Hardware dimensions, print process and physical fit remain untested.')
        parts.append(dict(id=ident,object=obj,process=process,description=desc,explode=list(off),**extra))
        return obj
    def cut(n,a,tools):return B.cut(n,a,B.fuse(n+'Tools',tools)) if tools else a
    def poly(n,pts,vec,depth):return B.extrude(n,B.poly3(n+'Profile',pts),vec,depth)
    def hexhole(n,x,y,z,af,height):
        rad='('+ex(af)+')/sqrt(3)'
        pts=[]
        for j in range(6):
            an=math.pi/6+j*math.pi/3
            pts.append(('('+ex(x)+')+('+rad+')*'+str(math.cos(an)),
                        '('+ex(y)+')+('+rad+')*'+str(math.sin(an)),z))
        return poly(n,pts,(0,0,1),height)
    top='$FloorHeight';fb='$FloorHeight-$FloorThickness'
    halfend='$FrameLength/2-$FloorEndInset'
    mid='$FrameCentreGap/2'
    half_length='('+halfend+')-('+mid+')'
    pipe_y=3.8;pipe_z='('+fb+')-1.45 mm'
    # Only the frame is structural FDM. Resin solebars and equipment are separate.
    for sign,tag in [(-1,'A'),(1,'B')]:
        x0='-('+halfend+')' if sign<0 else mid
        pp=[B.box('FrameHalfBlank'+tag,half_length,'$FloorWidth','$FloorThickness',x0,'-$FloorWidth/2',fb)];tt=[]
        # End and hood screws enter from below. Their actual hardware is separate.
        for frac in (0.25,0.40):
            xx=str(sign*frac)+'*$FrameLength'
            for sy in (-1,1):
                yy=str(sy)+'*($FloorWidth/2-1.8 mm)'
                tt.append(B.cyl('HoodMountHole'+tag+str(frac).replace('.','')+str(sy),'$M16Clearance/2','$FloorThickness+0.4 mm',xx,yy,fb+'-0.2 mm'))
        for sy in (-1,1):
            tt.append(B.cyl('EndLugHole'+tag+str(sy),'$M16Clearance/2','$FloorThickness+0.4 mm',str(sign)+'*($FrameLength/2-3.2 mm)',str(sy*9),fb+'-0.2 mm'))
        # Two longitudinal stringers; central rebate receives independent splice.
        ribstart='-('+halfend+')' if sign<0 else '$SpliceLength/2+$JointClearance'
        riblen='('+halfend+')-$SpliceLength/2-$JointClearance'
        for sy in (-1,1):
            pp.append(B.box('FrameStringer'+tag+str(sy),riblen,'$FrameRibWidth','$FrameRibDepth+0.02 mm',ribstart,str(sy*6)+' mm-$FrameRibWidth/2',fb+'-$FrameRibDepth'))
        # Three transverse supports per half. Their exact prototype stations are unknown.
        for j,frac in enumerate((0.17,0.31,0.47)):
            xx=str(sign*frac)+'*$FrameLength'
            pp.append(B.box('FrameCrossmember'+tag+str(j),1.1,'$FloorWidth-2.5 mm',2.0,xx+'-0.55 mm','-$FloorWidth/2+1.25 mm',fb+'-1.98 mm'))
            tt.append(B.cyl('CrossmemberAirPass'+tag+str(j),'$AirPipeBore/2',1.5,xx+'-0.75 mm',pipe_y,pipe_z,(1,0,0)))
        # Four central joint screws with matching peg recesses and top-open nut pockets.
        for sy in (-1,1):
            xx=str(sign)+'*$SpliceBoltX';yy=sy*6
            pp.append(B.cyl('SpliceNutBoss'+tag+str(sy),3.0,2.05,xx,yy,top+'-0.05 mm'))
            tt += [B.cyl('SpliceBoltClear'+tag+str(sy),'$M2Clearance/2','$FloorThickness+2.5 mm',xx,yy,fb+'-0.2 mm'),
                   B.cyl('SplicePegSocket'+tag+str(sy),'$SplicePegDia/2+$JointClearance','$SplicePegHeight+0.07 mm',xx,yy,fb+'-0.02 mm'),
                   hexhole('SpliceNutPocket'+tag+str(sy),xx,yy,top+'+0.1 mm','$M2NutAF+2*$JointClearance',2.2)]
        # Pivot arrangement: one two-pad support, one centre support. Shoulder locates only.
        px=str(sign)+'*$BogieCentres/2'
        seat='$PivotHeight+$PivotCentralRelief' if sign<0 else '$PivotHeight'
        pp += [B.cyl('BogieBoss'+tag,3.3,'$FloorHeight+2 mm-('+seat+')',px,0,seat),
               B.cyl('BogieShoulder'+tag,'$PivotDia/2','('+seat+')-$PivotHeight+$PivotShoulderDepth+0.02 mm',px,0,'$PivotHeight-$PivotShoulderDepth')]
        if sign<0:
            for sy in (-1,1):
                pp.append(B.cyl('BogieLateralPad'+tag+str(sy),'$PivotPadRadius','('+fb+')-$PivotHeight+0.02 mm',px,str(sy)+'*$PivotPadY','$PivotHeight'))
        tt += [B.cyl('BogiePivotBolt'+tag,'$M2Clearance/2','$FloorHeight+2.5 mm-$PivotHeight+$PivotShoulderDepth',px,0,'$PivotHeight-$PivotShoulderDepth-0.1 mm'),
               hexhole('BogiePivotNutPocket'+tag,px,0,top+'+0.1 mm','$M2NutAF+2*$JointClearance',2.2)]
        # Drawbar pivot is accessible from below, nut accessed after hood removal.
        cx=str(sign)+'*($FrameLength/2-$CouplingPivotInset)'
        cz='$CouplingRootZ+$CouplingRootThickness+$CouplingAxialGap'
        pp.append(B.cyl('CouplingMountBoss'+tag,2.8,'$FloorHeight+2 mm-('+cz+')',cx,0,cz))
        tt += [B.cyl('CouplingBoltHole'+tag,'$M2Clearance/2','$FloorHeight+2.6 mm-('+cz+')',cx,0,cz+'-0.2 mm'),
               hexhole('CouplingNutPocket'+tag,cx,0,top+'+0.1 mm','$M2NutAF+2*$JointClearance',2.2)]
        # Pipe clips remain open to the ends. Different stations avoid the removable brake pack.
        stations=(-70,-30) if sign<0 else (55,75)
        for j,xx in enumerate(stations):
            pp.append(B.cyl('AirGuideRing'+tag+str(j),.75,1.4,xx-.7,pipe_y,pipe_z,(1,0,0)))
            pp.append(B.box('AirGuideNeck'+tag+str(j),1.4,1.1,1.3,xx-.7,pipe_y-.55,pipe_z+'+0.2 mm'))
            tt.append(B.cyl('AirGuideBore'+tag+str(j),'$AirPipeBore/2',1.8,xx-.9,pipe_y,pipe_z,(1,0,0)))
        if sign>0:
            tt.append(B.cyl('AirEquipmentFloorFix','$M16Clearance/2','$FloorThickness+0.4 mm',36,0,fb+'-0.2 mm'))
        floor=cut('StructuralFloor'+tag,B.fuse('FrameHalfUnbored'+tag,pp),tt)
        note(floor,'JointContract','Centre0.30 total gap; two separate20x4.8x1.5 splice plates. FourM2 screws with annular locating pegs,0.15radial socket gap. Allhardwarefits provisional.')
        note(floor,'BogieContract','Top-of-bogie plane13.2 by livePivotHeight. NegativeXtwo-pad support atY+/-9, centralface+0.05; positiveXcentralonly. Shoulder3mm,bore3.2mm;0.20diametral. Shoulderpassesbolsterplus0.15totalaxialplay,washerbearsitsend. FDMannularshoulderwall0.40requirescoupon; physicalroll/yaw fit NOT RUN.')
        add('10_Frame_'+tag,floor,'fdm','split structural floor with pivots, concealed reinforcement and service holes',(sign*9,0,-12))
    # Two discrete positive-retention splice plates.
    for sy,tag in [(-1,'L'),(1,'R')]:
        yy=sy*6
        p=[B.box('SplicePlateBlank'+tag,'$SpliceLength','$SpliceWidth','$SpliceThickness','-$SpliceLength/2',str(yy)+' mm-$SpliceWidth/2',fb+'-$SpliceThickness')];holes=[]
        for sign in (-1,1):
            xx=str(sign)+'*$SpliceBoltX'
            p.append(B.cyl('SplicePeg'+tag+str(sign),'$SplicePegDia/2','$SplicePegHeight+0.02 mm',xx,yy,fb+'-0.02 mm'))
            holes.append(B.cyl('SpliceClearance'+tag+str(sign),'$M2Clearance/2','$SpliceThickness+$SplicePegHeight+0.4 mm',xx,yy,fb+'-$SpliceThickness-0.2 mm'))
        if sy>0:
            holes.append(B.cyl('SpliceAirChannelR','$AirPipeBore/2','$SpliceLength+0.4 mm','-$SpliceLength/2-0.2 mm',pipe_y,pipe_z,(1,0,0)))
        add('11_Splice_'+tag,cut('SplicePlate'+tag,B.fuse('SplicePlateWithPegs'+tag,p),holes),'fdm','two-bolt plate with annular alignment pegs',(0,sy*10,-22))
    # Visible four-part solebars; their form is a family-photo interpretation.
    for side,st in [(-1,'L'),(1,'R')]:
        inner='$BodyWidth/2-0.75 mm';outer='$BodyWidth/2-0.20 mm'
        for sign,tag in [(-1,'A'),(1,'B')]:
            xa='-$FrameLength/2+$FloorEndInset' if sign<0 else mid
            xb='-('+mid+')' if sign<0 else '$FrameLength/2-$FloorEndInset'
            deep='('+fb+')-$SolebarCentralDepth';shallow='('+fb+')-$SolebarBogieDepth'
            p0='$BogieCentres/2-$SolebarDeepInset';p1='$BogieCentres/2-$SolebarShallowInset'
            bottom=[(xa,shallow),('-('+p1+')',shallow),('-('+p0+')',deep),(xb,deep)] if sign<0 else [(xa,deep),(p0,deep),(p1,shallow),(xb,shallow)]
            yi='-('+outer+')' if side<0 else inner
            pp=[poly('SolebarWeb'+st+tag,[(x,yi,z) for x,z in bottom]+[(xb,yi,fb),(xa,yi,fb)],(0,1,0),'$SolebarWeb')]
            flangeyi='-('+outer+')' if side<0 else '$BodyWidth/2-1.85 mm'
            flange_w=1.65
            pp.append(B.box('SolebarTopFlange'+st+tag,'('+xb+')-('+xa+')',flange_w,'$SolebarFlange',xa,flangeyi,fb+'-$SolebarFlange'))
            bp=bottom+[(x,'('+z+')+$SolebarFlange') for x,z in reversed(bottom)]
            pp.append(poly('SolebarBottomFlange'+st+tag,[(x,flangeyi,z) for x,z in bp],(0,1,0),flange_w))
            for j,xf in enumerate((0.08,0.17,0.27)):
                x=str(sign*xf)+'*$FrameLength'
                pp.append(B.box('SolebarStiffener'+st+tag+str(j),'$SolebarFlange',flange_w,'$SolebarCentralDepth',x,flangeyi,deep))
            # A broad inboard bonding face touches the underside of the floor at Z=fb.
            for j,xf in enumerate((0.20,0.43)):
                x=str(sign*xf)+'*$FrameLength'
                yi2='-$FloorWidth/2' if side<0 else '$FloorWidth/2-1.0 mm'
                reach='$BodyWidth/2-0.20 mm-$FloorWidth/2+1 mm'
                yy='-($BodyWidth/2-0.20 mm)' if side<0 else yi2
                pp.append(B.box('SolebarBondTab'+st+tag+str(j),3.0,reach,.5,x+'-1.5 mm',yy,fb+'-0.5 mm'))
            sole=B.fuse('SolebarUnbored'+st+tag,pp)
            if side<0 and sign<0:
                bores=[B.cyl('HandbrakePegBore'+str(j),.40,.95,'$HandbrakeX','-($BodyWidth/2-0.20 mm)-0.15 mm',z,(0,1,0)) for j,z in enumerate((13.4,14.6))]
                sole=cut('Solebar'+st+tag,sole,bores)
            note(sole,'Evidence','Tapered deep-middle blue underframe visible on comparator010-8,13October1990. Sections, inner flanges, stations and opposite-side details inferred; not manufacturer drawing dimensions. Deep/shallow insets30/17mm replace15/4mm after bogie sweep; visible photo-sensitive engineering compromise, not a verifiedprototype detail.')
            add('12_Solebar_'+st+'_'+tag,sole,'resin','blue tapered solebar half; visible web and supported flanges',(sign*7,side*13,-5))
    # Four new rectangular, rounded-corner buffer heads with true spherical faces.
    for sign,et in [(-1,'A'),(1,'B')]:
        for side,st in [(-1,'L'),(1,'R')]:
            tag=et+st;y=str(side)+'*$BufferSpacing/2';z='$BufferHeight'
            xf=str(sign)+'*$FrameLength/2';face=str(sign)+'*($FrameLength/2+$BufferProjection)'
            p=[B.cyl('BufferPeg'+tag,'$BufferPegDia/2','$BufferPegDepth+0.02 mm',xf,y,z,(-sign,0,0)),
               B.cyl('BufferBase'+tag,1.9,.40,xf,y,z,(sign,0,0)),
               B.cyl('BufferBarrel'+tag,1.5,'$BufferProjection-2.0 mm',str(sign)+'*($FrameLength/2+0.35 mm)',y,z,(sign,0,0)),
               B.cyl('BufferCollar'+tag,1.65,.6,str(sign)+'*($FrameLength/2+$BufferProjection-2.0 mm)',y,z,(sign,0,0)),
               B.cyl('BufferStem'+tag,.9,1.5,str(sign)+'*($FrameLength/2+$BufferProjection-2.0 mm)',y,z,(sign,0,0))]
            xbase='('+face+')-0.72 mm' if sign>0 else '('+face+')-0.04 mm'
            hparts=[B.box('BufferHeadCoreY'+tag,.76,'$BufferFaceWidth-2*$BufferCornerRadius','$BufferFaceHeight',xbase,'('+y+')-$BufferFaceWidth/2+$BufferCornerRadius',z+'-$BufferFaceHeight/2'),
                    B.box('BufferHeadCoreZ'+tag,.76,'$BufferFaceWidth','$BufferFaceHeight-2*$BufferCornerRadius',xbase,'('+y+')-$BufferFaceWidth/2',z+'-$BufferFaceHeight/2+$BufferCornerRadius')]
            for sy in (-1,1):
                for sz in (-1,1):
                    hparts.append(B.cyl('BufferCorner'+tag+str(sy)+str(sz),'$BufferCornerRadius',.76,xbase,'('+y+')+'+str(sy)+'*($BufferFaceWidth/2-$BufferCornerRadius)',z+'+'+str(sz)+'*($BufferFaceHeight/2-$BufferCornerRadius)',(1,0,0)))
            sph=B.add('Part::Sphere','BufferFaceSphere'+tag);B.ex(sph,'Radius','$BufferFaceRadius');B.ex(sph,'Placement.Base.x','('+face+')-'+str(sign)+'*$BufferFaceRadius');B.ex(sph,'Placement.Base.y',y);B.ex(sph,'Placement.Base.z',z)
            p.append(B.common('BufferConvexHead'+tag,B.fuse('BufferRoundedHeadBlank'+tag,hparts),sph))
            ob=B.fuse('Buffer'+tag,p)
            note(ob,'Evidence','Rectangular buffer appearance from010-8 comparator. Face8.0x5.2mm, section, projection and shallow convexity remain inferred. Peg is model joint, not prototype detail.')
            add('13_Buffer_'+tag,ob,'resin','separate rectangular buffer, rounded corners and analytic convex face',(sign*17,side*7,0))
    # Removable equipment assembly; no borrowed British two-axle brake equipment.
    ep=[B.box('AirEquipmentPlate',28,7,.8,10,-3.5,fb+'-0.8 mm'),
        B.cyl('AirReservoir',2.2,14,11,-1.1,11.5,(1,0,0)),
        B.cyl('AirBrakeCylinder',1.55,5.5,27,1.0,12.0,(1,0,0)),
        B.box('DistributorBlock',3,2.8,2.4,18,0.5,13.0)]
    for j,x in enumerate((12,22)):
        ep.append(B.box('AirReservoirBracket'+str(j),.75,4.7,'('+fb+')-11.4 mm',x,-3.45,11.4))
    ep.append(B.box('BrakeCylinderHanger',1.0,2.4,'('+fb+')-12.0 mm',29,0,12.0))
    ep.append(B.cyl('EquipmentNutBoss',2.6,3.4,36,0,fb+'-3.4 mm'))
    eh=[B.cyl('EquipmentFixClear','$M16Clearance/2',3.8,36,0,fb+'-3.6 mm'),hexhole('EquipmentNutPocket',36,0,fb+'-3.45 mm','$M16NutAF+2*$JointClearance',1.45)]
    equipment=cut('AirEquipment',B.fuse('AirEquipmentSolid',ep),eh)
    note(equipment,'Evidence','Air-brake system representation only. Reservoir, cylinder, distributor, bracket sections and exact stations inferred. Not a claim of measured original brake layout or active service condition.')
    note(equipment,'Removal','OneM1.6x6 trial screw fromfloorabove into bottom-open captive nut; remove after hood. Keep wiring flexible/removable. Hardware and strength NOT RUN.')
    add('14_AirEquipment',equipment,'resin','removable inferred air-brake reservoir/cylinder/distributor module',(0,0,-25))
    # The small white side wheel is distinct from the yellow end hood controls.
    # It is modelled once on the photographed side. No unseen counterpart is invented.
    hby='-$BodyWidth/2-0.92 mm';face='-($BodyWidth/2-0.20 mm)'
    rim=B.cut('HandbrakeRim',B.cyl('HandbrakeRimOuter','$HandbrakeDiameter/2','2*$HandbrakeRimRadius','$HandbrakeX','('+hby+')-$HandbrakeRimRadius','$HandbrakeZ',(0,1,0)),
              B.cyl('HandbrakeRimInner','$HandbrakeDiameter/2-2*$HandbrakeRimRadius','2*$HandbrakeRimRadius+0.2 mm','$HandbrakeX','('+hby+')-$HandbrakeRimRadius-0.1 mm','$HandbrakeZ',(0,1,0)))
    hp=[rim,
        B.cyl('HandbrakeHub',.45,1.12,'$HandbrakeX',hby,'$HandbrakeZ',(0,1,0)),
        B.box('HandbrakeHanger',1.20,.60,'15.0 mm-$HandbrakeZ','$HandbrakeX-0.60 mm+$HandbrakeHangerOffset','('+face+')-0.60 mm-$HandbrakeHangerOutboard','$HandbrakeZ')]
    for j,ang in enumerate((0,120,240)):
        a=math.radians(ang);u=math.sin(a);v=math.cos(a)
        rr='($HandbrakeDiameter/2-$HandbrakeRimRadius)';pts=[]
        for along,side in [(0,-1),(1,-1),(1,1),(0,1)]:
            pts.append(('$HandbrakeX+'+str(u*along)+'*'+rr+'+'+str(v*side*.15)+' mm',
                        '('+hby+')-0.15 mm',
                        '$HandbrakeZ+'+str(v*along)+'*'+rr+'-'+str(u*side*.15)+' mm'))
        hp.append(poly('HandbrakeSpoke'+str(j),pts,(0,1,0),.30))
    for j,z in enumerate((13.4,14.6)):
        hp.append(B.cyl('HandbrakeMountPeg'+str(j),.30,'0.60 mm+$HandbrakeHangerOutboard','$HandbrakeX','('+face+')-$HandbrakeHangerOutboard-0.05 mm',z,(0,1,0)))
    hand=B.fuse('SideHandbrakeWheel',hp)
    note(hand,'Evidence','Small white three-spoke wheel on photographedSideL of010-8 comparator. Approximate vertical rim image diameter40px; local axle-centre-to-lower-tread estimate~44px gives about5.5mm using12mm model tread. This is a perspective-sensitive calibration, not an independent measurement. Adopted diameter5.5+/-0.8mm; location and bracket inferred for012-4. Rim andspokes use0.30x0.30mm rectangularsection as manufacturinginterpretation; unverifiedroundsections caused crossing meshfacets and an extendedBRep invalidcurve-on-surface result at the hanger junction and was replaced in nativegeometry, without meshrepair.')
    note(hand,'Service','Separate replacement fitting, two0.60mm pegs in0.80mm through-bores:0.10mm radial gap. Mount peg centresZ13.4/14.6; hanger top15.0. Hanger-only offsetX+0.4/Youtboard0.8mm and longerpegs resolve full yaw sweep; visibleengineering adjustment. Light reversible retention trial or brass replacement. At tight curves the moving bogie may approach this evidenced position; retain separate sweep result.')
    add('16_Handbrake_L',hand,'resin','white three-spoke handbrake wheel on photographed side only',(0,-14,-4))
    # Swivel NEM model coupling provisions; prototype screw-coupling detail is separate.
    for sign,tag in [(-1,'A'),(1,'B')]:
        mouth='$CouplingPivotInset+$BufferProjection-$CouplingSetback'
        rear='('+mouth+')-$CouplingLength'
        rootz='$CouplingRootZ';rtop='$CouplingRootZ+$CouplingRootThickness'
        sbot='$CouplingCeiling-$CouplingHeight-$CouplingWall'
        raw=[B.cyl('DrawbarRoot'+tag,2.8,'$CouplingRootThickness',0,0,rootz),
             B.box('DrawbarArm'+tag,'('+rear+')+0.9 mm',3.5,'$CouplingRootThickness',0,-1.75,rootz),
             B.box('DrawbarDrop'+tag,1.1,'$CouplingWidth+2*$CouplingWall','('+rtop+')-('+sbot+')','('+rear+')-0.05 mm','-$CouplingWidth/2-$CouplingWall',sbot),
             B.box('NEMOuter'+tag,'$CouplingLength','$CouplingWidth+2*$CouplingWall','$CouplingHeight+2*$CouplingWall',rear,'-$CouplingWidth/2-$CouplingWall',sbot)]
        holes=[B.cyl('DrawbarPivotHole'+tag,'$M2Clearance/2','$CouplingRootThickness+0.4 mm',0,0,rootz+'-0.2 mm'),
               B.box('NEMCavity'+tag,'$CouplingLength+0.4 mm','$CouplingWidth','$CouplingHeight','('+rear+')-0.2 mm','-$CouplingWidth/2','$CouplingCeiling-$CouplingHeight')]
        ob=cut('SwivelNEMDrawbar'+tag,B.fuse('NEMDrawbarBlank'+tag,raw),holes)
        B.ex(ob,'Placement.Base.x',str(sign)+'*($FrameLength/2-$CouplingPivotInset)')
        ob.Placement.Rotation=App.Rotation(V(0,0,1),180 if sign<0 else 0)
        B.ex(ob,'Placement.Rotation.Angle','$CouplingYaw'+tag+(' + 180 deg' if sign<0 else ''))
        note(ob,'Interface','Optional model NEM362-sized open sleeve; no chosen coupling head is included. Width3.2,height1.75,length7.1,ceiling8.5; physical clip, retention and coupled swing NOT RUN. Root held byM2x10 trial screw and top-open chassis nut.')
        note(ob,'SourcePlacement','Native final-feature placement carries live CouplingYaw; it is a rigid articulation state, not a shape deformation. Explosion remains separate presentation only.')
        add('15_NEM_Drawbar_'+tag,ob,'fdm','swivel NEM coupling provision; chosen clip and running capability untested',(sign*20,0,-15))
    # Bought metal retention washers: contact shoulder, leave total axial play.
    for sign,tag in [(-1,'A'),(1,'B')]:
        wx=str(sign)+'*$BogieCentres/2';wz='$PivotHeight-$PivotShoulderDepth-$PivotWasherThickness'
        washer=B.cut('BogieRetentionWasher'+tag,
                     B.cyl('WasherBlank'+tag,'$PivotWasherOD/2','$PivotWasherThickness',wx,0,wz),
                     B.cyl('WasherBore'+tag,'$PivotWasherID/2','$PivotWasherThickness+0.2 mm',wx,0,'('+wz+')-0.1 mm'))
        note(washer,'Service','Bought hardware reference only. Nominal5mmOD/2.2mmID/0.3mmthick;confirmactualwasher. Top bears shoulder,0.15mm below bogie underside. M2x10 screwcandidate; do not remove running play.')
        add('REF_BogieWasher_'+tag,washer,'metal','bought M2 retaining washer, candidate dimensions',(0,0,-14),reference=True)
    # Bought-wire reference. Separate from physical print exports.
    pipe=B.cyl('AirThroughPipeReference','$AirPipeDiameter/2','$FrameLength-2*$FloorEndInset','-$FrameLength/2+$FloorEndInset',pipe_y,pipe_z,(1,0,0))
    note(pipe,'Evidence','Provisional continuous air-pipe route. No vacuum system inferred. Use metalwire/flexibleendhoses; complete valves/branches unverified.')
    add('REF_AirPipe',pipe,'metal','bought-wire reference; inferred air line route',(0,0,-8),reference=True)
    # The structural coupon is cut from actual centre-joint geometry.
    for tag in ['A','B']:
        source=next(c['object'] for c in parts if c['id']=='10_Frame_'+tag)
        clip=B.box('JointCouponRange'+tag,22,12,12,-11,-12,fb+'-4 mm')
        cp=B.common('JointCoupon'+tag,source,clip)
        add('91_JointCoupon_'+tag,cp,'fdm','actual left splice/floor section for M2 and peg-fit trial',(0,0,0),coupon=True)
    source=next(c['object'] for c in parts if c['id']=='10_Frame_A')
    clip=B.box('PivotCouponRange',16,26,12,'-$BogieCentres/2-8 mm',-13,'$PivotHeight-$PivotShoulderDepth-0.5 mm')
    cp=B.common('PivotRetentionCoupon',source,clip)
    note(cp,'Trial','Actual shoulder, two-pad support and captive nut region. Check0.40mmradialshoulderwallstrength,washerseat,screwtorqueandrunningplay before printing the full frame.')
    add('92_PivotRetentionCoupon',cp,'fdm','actual two-pad pivot section for washer, shoulder and captive-nut trial',(0,0,0),coupon=True)
    return parts


def materials_notes():
    return {
      'frame_splices':'Four M2 x6 socket-cap screws and four M2 nuts, trial lengths; check head, engagement and torque on coupon.',
      'bogie_retention':'Two M2 screws with thin washers and M2 captive nuts. M2 x10 candidate with washer5.0mmOD/2.2mmID/0.3mmthick; measure actual stack and nut engagement before fixing final length. Shoulder reaches below bolster by0.15mm total axialplay. Never clamp away running play.',
      'coupling_retention':'Two M2 x10 screws and M2 nuts are dimensional candidates; chosen NEM coupling clips and swing remain untested.',
      'hood_and_ends':'Twelve M1.6 fixing positions:8 hood feet plus4 end lugs. Root body module defines nuts and engagement; screws enter frombelow.',
      'brake_module':'One M1.6 x6 screw and nut candidate, accessed through removable hood.',
      'pipe':'0.50mm brass/nickel-silver wire;0.75mm guide bores imply0.125mm radial nominal gap. Form hose ends from flexible material.',
      'materials':'FDM concealed frame/splices/drawbars:unfilledPLA X1C trial. Visible solebars/buffers/equipment:FormStudio1 resin trial. Adhesive and paint compatibility unqualified.',
      'fits':'JointClearance0.15 is per-side; splice peg/socket gap0.15radial; centre gap0.30total; pivot3.0/3.2 gives0.20diametral; M2/M1.6 holes nominaldiametral+0.20. No global shrink scale.'}
