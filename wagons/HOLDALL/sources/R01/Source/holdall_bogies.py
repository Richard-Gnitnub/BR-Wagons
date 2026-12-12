"""Native, editable bogie components for Norsk Hydro Holdall R01.

The saved model uses stock FreeCAD primitives, booleans and App::Links only.
No custom FeaturePython proxy is installed. The photographed leaf-spring
arrangement is represented; a precise DB bogie subtype has NOT been established.
Hidden brake rigging and all bought-hardware seating dimensions are provisional.
"""
import math
import FreeCAD as App
from native import note


def parameter_rows():
    return [
        ('BogieYawA','0 deg','ASSEMBLY STATE','Negative-X bogie yaw about its pivot; native links move together, dimensions unchanged'),
        ('BogieYawB','0 deg','ASSEMBLY STATE','Positive-X bogie yaw about its pivot; native links move together, dimensions unchanged'),
        ('BearingMouthSpacing',22.0,'M - PROVISIONAL','Total distance between inward bearing mouth planes; actual bought cups unmeasured'),
        ('BearingBodyDiameter',2.0,'M - PROVISIONAL','Assumed brass cup body outside diameter; measure actual 4M63 before printing'),
        ('BearingBodyDepth',2.4,'M - PROVISIONAL','Assumed total cup body length, including flange region'),
        ('BearingFlangeDiameter',3.2,'M - PROVISIONAL','Assumed brass cup flange diameter'),
        ('BearingFlangeThickness',0.4,'M - PROVISIONAL','Assumed cup flange thickness'),
        ('BearingBoreAllowance',0.15,'M - PROVISIONAL','DIAMETRAL clearance added to assumed cup body and flange outside diameter'),
        ('BearingDepthAllowance',0.15,'M - PROVISIONAL','TOTAL axial allowance in blind bearing pocket'),
        ('BearingConeDepth',2.05,'M - PROVISIONAL','Illustrative cup apex depth, gives nominal 0.10mm total axle endplay; not hardware measurement'),
        ('BogieCarrierOuterY',14.0,'M - DESIGN','Positive bearing-carrier outside datum, negative side linked by 180 degree rotation'),
        ('BogieCarrierRailZ',7.1,'M - DESIGN','Functional carrier horizontal rail lower surface'),
        ('BogieCarrierRailHeight',2.0,'M - DESIGN','Functional carrier rail thickness'),
        ('BogieCarrierFootZ',9.0,'M - DESIGN','Carrier fixing-foot lower datum'),
        ('BogieMountX',3.4,'M - DESIGN','Two M1.6 carrier axes each side; moved inboard to retain walls around nuts and clear wheels'),
        ('BogieMountY',10.2,'M - DESIGN','Carrier fixing axes y plus/minus this value'),
        ('BogieMountHoleDia',1.8,'M - PROVISIONAL','M1.6 screw clearance; DIAMETRAL allowance 0.2mm'),
        ('BogieNutAF',3.2,'BOUGHT NOMINAL','M1.6 nut across flats; pocket adds 2xJointClearance TOTAL'),
        ('BogieNutDepth',1.4,'M - PROVISIONAL','M1.6 nut recess depth from underside of carrier fixing foot'),
        ('BogieBolsterDepth',2.2,'M - DESIGN','Bolster top is PivotHeight; carrier foot height derives from its underside, preserving the joint'),
        ('BogieSideframeGap',0.20,'M - DESIGN','TOTAL lateral gap between functional carrier and decorative resin sideframe'),
        ('BogieSideframeThickness',1.0,'M - DESIGN','Visible sideframe nominal web thickness'),
        ('BogieSideframeBottom',3.3,'I - PHOTO / M','Inferred lower sideframe datum, adjusted for robust model web'),
        ('BogieFrameLength',3340/76.2,'I - COMPARATIVE DRAWING','Overall frame length inferred from inspected DB665 family drawing; exact Holdall subtype unverified'),
        ('BogieFrameTop',11.5,'I - PHOTO / M','Upper central sideframe face; inferred from leaf-sprung production photographs'),
        ('BogieSpringCrown',12.2,'I - PHOTO / M','Highest leaf surface above rail; inferred photo detail'),
        ('BogieLeafThickness',0.22,'M - PROVISIONAL','Local curved leaf thickness, coupon required'),
        ('BogieSpringRadius',16.0,'I - PHOTO / M','Shallow analytic leaf curvature giving roughly1200mm family leaf span; not an original Holdall dimension'),
        ('BogieSpringLeafStep',0.25,'M - DESIGN','Radial step per leaf; 0.03mm nominal separation before centre clamp'),
        ('BogieDecorPinDia',0.8,'M - DESIGN','Decorative sideframe locator diameter'),
        ('BogieDecorPinAllowance',0.2,'M - PROVISIONAL','DIAMETRAL locator-hole allowance; optional adhesive retains cosmetic part'),
        ('BrakeTreadGap',0.45,'M - DESIGN','RADIAL gap between nominal tread and inferred brake-shoe inner surface'),
        ('BrakeBeamOffset',1.35,'M - DESIGN','Brake beam beyond nominal wheel tread radius; clears assumed flange envelope'),
        ('WheelTyreWidth',2.5,'M - PROVISIONAL','Nominal bought wheel envelope width; measure selected wheelset'),
        ('WheelBackToBack',14.5,'M - PROVISIONAL','TOTAL distance between nominal wheel back planes; check gauge and chosen wheels'),
        ('WheelFlangeHeight',0.6,'M - PROVISIONAL','RADIAL flange extension below nominal tread; conservative envelope'),
        ('WheelFlangeThickness',0.45,'M - PROVISIONAL','Axial flange-envelope thickness'),
    ]


def _cone(B,name,r1,r2,height,x,y,z,axis=(0,0,1)):
    o=B.add('Part::Cone',name)
    o.Placement=App.Placement(App.Vector(),App.Rotation(App.Vector(0,0,1),App.Vector(*axis)))
    for k,v in [('Radius1',r1),('Radius2',r2),('Height',height),
                ('Placement.Base.x',x),('Placement.Base.y',y),('Placement.Base.z',z)]:
        if isinstance(v,str): B.ex(o,k,v)
        elif k.startswith('Placement'): setattr(o.Placement.Base,k[-1],v)
        else: setattr(o,k,v)
    return o


def _hex_prism(B,name,af,height,x,y,z):
    # Native prism has a live circumradius and placement, not a frozen polygon.
    o=B.add('Part::Prism',name);o.Polygon=6
    B.ex(o,'Circumradius','('+af+')/sqrt(3)')
    for k,v in [('Height',height),('Placement.Base.x',x),('Placement.Base.y',y),('Placement.Base.z',z)]:
        if isinstance(v,str): B.ex(o,k,v)
        elif k.startswith('Placement'): setattr(o.Placement.Base,k[-1],v)
        else:setattr(o,k,v)
    return o


def _leaf(B,name,axle_x,index):
    radius='$BogieSpringRadius-'+str(index)+'*$BogieSpringLeafStep'
    start=62+index*1.5; span=56-index*3.0
    z='$BogieSpringCrown-$BogieSpringRadius'
    y='$BogieCarrierOuterY+$BogieSideframeGap+$BogieSideframeThickness+0.25 mm'
    outer=B.cyl(name+'_Outer',radius,0.9,axle_x,y,z,(0,-1,0))
    inner=B.cyl(name+'_Inner','('+radius+')-$BogieLeafThickness',1.3,axle_x,
                '('+y+')+0.2 mm',z,(0,-1,0))
    rot=App.Rotation(App.Vector(0,0,1),App.Vector(0,-1,0)).multiply(App.Rotation(App.Vector(0,0,1),start))
    outer.Placement.Rotation=rot;inner.Placement.Rotation=rot
    outer.Angle=span;inner.Angle=span
    return B.cut(name,outer,inner)


def _physical(B,definition,pid,bogie,process,description,local_x=0,local_y=0,
              rotate=False,explode=(0,0,0),reference=False,coupon=False):
    o=B.link(pid,definition,rotation=App.Rotation(App.Vector(0,0,1),180 if rotate else 0))
    centre='-$BogieCentres/2' if bogie=='A' else '$BogieCentres/2'
    ex=str(local_x)+' mm' if not isinstance(local_x,str) else local_x
    ey=str(local_y)+' mm' if not isinstance(local_y,str) else local_y
    yaw='$BogieYaw'+bogie
    B.ex(o,'LinkPlacement.Base.x','('+centre+')+('+ex+')*cos('+yaw+')-('+ey+')*sin('+yaw+')')
    B.ex(o,'LinkPlacement.Base.y','('+ex+')*sin('+yaw+')+('+ey+')*cos('+yaw+')')
    B.ex(o,'LinkPlacement.Rotation.Angle',yaw+(' + 180 deg' if rotate else ''))
    note(o,'Evidence','Visible leaf-spring family form from comparative production photographs. Exact bogie subtype and hidden brake layout unresolved.')
    note(o,'Service','Remove two M1.6 screws on one side to withdraw its bearing carrier and release wheelsets. Cosmetic resin frame is a separate locator-mounted part.')
    return dict(id=pid,object=o,process=process,description=description,
                explode=explode,reference=reference,coupon=coupon,bogie=bogie,
                definition=definition.Name,provenance='NEW; no donor geometry reused')


def build(B):
    parts=[]
    # Centre bolster and fixing arms. Their shared top is the chassis ride-height datum.
    pieces=[B.box('BG_BolsterCentre',13.6,24,'$BogieBolsterDepth',-6.8,-12,
                  '$PivotHeight-$BogieBolsterDepth')]
    bolster=B.fuse('BG_BolsterBlank',pieces)
    cuts=[B.cyl('BG_PivotClearance','($PivotDia+$PivotClearance)/2',7,0,0,'$PivotHeight-5 mm')]
    for sx in [-1,1]:
        for sy in [-1,1]:
            cuts.append(B.cyl('BG_CarrierScrew_%s_%s'%(sx,sy),'$BogieMountHoleDia/2',7,
                              str(sx)+'*$BogieMountX',str(sy)+'*$BogieMountY','$PivotHeight-5 mm'))
    bolster=B.cut('BG_Bolster',bolster,B.fuse('BG_BolsterHoles',cuts))
    note(bolster,'Interface','Chassis pivots seat at PivotHeight; bore has PivotClearance DIAMETRAL allowance. Chassis A two side pads and B central pad provide three-point body support.')

    # One functional bearing carrier, used four times by linked physical instances.
    width='$BogieCarrierOuterY-$BearingMouthSpacing/2'
    pieces=[B.box('BG_CarrierRail','$BogieWheelbase+8 mm',width,'$BogieCarrierRailHeight',
                  '-$BogieWheelbase/2-4 mm','$BearingMouthSpacing/2','$BogieCarrierRailZ')]
    cuts=[]
    for sx in [-1,1]:
        ax=str(sx)+'*$BogieWheelbase/2'
        pieces.append(B.box('BG_CarrierBearingBoss_'+str(sx),4.0,width,5.7,
                            '('+ax+')-2 mm','$BearingMouthSpacing/2','$WheelDiameter/2-2.7 mm'))
        cuts.append(B.cyl('BG_CupBodyPocket_'+str(sx),'($BearingBodyDiameter+$BearingBoreAllowance)/2',
                          '$BearingBodyDepth+$BearingDepthAllowance+0.1 mm',ax,
                          '$BearingMouthSpacing/2-0.1 mm','$WheelDiameter/2',(0,1,0)))
        cuts.append(B.cyl('BG_CupFlangePocket_'+str(sx),'($BearingFlangeDiameter+$BearingBoreAllowance)/2',
                          '$BearingFlangeThickness+$BearingDepthAllowance+0.1 mm',ax,
                          '$BearingMouthSpacing/2-0.1 mm','$WheelDiameter/2',(0,1,0)))
        cuts.append(B.cyl('BG_WheelFootClearance_'+str(sx),'$WheelDiameter/2+0.45 mm',
                          2.2,ax,8.1,'$WheelDiameter/2',(0,1,0)))
        x=str(sx)+'*$BogieMountX'
        pieces.append(B.box('BG_CarrierFoot_'+str(sx),5.0,'$BogieCarrierOuterY-8.0 mm',
                            '$PivotHeight-$BogieBolsterDepth-$BogieCarrierFootZ','('+x+')-2.5 mm',8.0,'$BogieCarrierFootZ'))
        cuts.append(B.cyl('BG_CarrierMountHole_'+str(sx),'$BogieMountHoleDia/2',6,x,'$BogieMountY',7.0))
        cuts.append(_hex_prism(B,'BG_CarrierNutRecess_'+str(sx),
                               '$BogieNutAF+2*$JointClearance','$BogieNutDepth+0.1 mm',
                               x,'$BogieMountY','$BogieCarrierFootZ-0.1 mm'))
        cuts.append(B.cyl('BG_DecorSocket_'+str(sx),'($BogieDecorPinDia+$BogieDecorPinAllowance)/2',
                          1.2,sx*1.3,'$BogieCarrierOuterY-1.0 mm',8.2,(0,1,0)))
    cuts.append(B.cyl('BG_BrakeLocatorSocket',0.5,1.4,0,
                      '$BearingMouthSpacing/2+0.7 mm','$BogieCarrierRailZ-0.1 mm'))
    carrier=B.cut('BG_BearingCarrier',B.fuse('BG_CarrierBlank',pieces),B.fuse('BG_CarrierPockets',cuts))
    note(carrier,'Hardware','Assumed Gibson 4M63 cup dimensions are provisional. 0.15mm DIAMETRAL pocket allowance, 0.15mm TOTAL depth allowance. No physical fit claim.')

    # Decorative separate resin sideframe. Six analytic curved leaves per axlebox.
    y='$BogieCarrierOuterY+$BogieSideframeGap'
    # Broad bowed lower frame and tapered centre/outer towers follow the
    # photographed leaf-sprung family rather than a rectangular generic frame.
    # The DB665 drawing supplies a comparative3340mm length, not a subtype claim.
    outline=[('-$BogieFrameLength/2',9.0),('-$BogieFrameLength/2+1.5 mm',5.5),
             ('-$BogieWheelbase/2',3.3),(0,3.7),('$BogieWheelbase/2',3.3),
             ('$BogieFrameLength/2-1.5 mm',5.5),('$BogieFrameLength/2',9.0),
             ('$BogieFrameLength/2-1.4 mm',9.5),('$BogieFrameLength/2-2.5 mm',6.5),
             ('$BogieWheelbase/2',4.5),(0,4.8),('-$BogieWheelbase/2',4.5),
             ('-$BogieFrameLength/2+2.5 mm',6.5),('-$BogieFrameLength/2+1.4 mm',9.5)]
    profile=B.poly3('BG_BowedFrameProfile',[(x,y,z) for x,z in outline])
    pieces=[B.extrude('BG_BowedFrameWeb',profile,(0,1,0),'$BogieSideframeThickness'),
            B.box('BG_SideframeCentreWeb',4.6,'$BogieSideframeThickness','$BogieFrameTop-3.7 mm',-2.3,y,3.7)]
    for sx in [-1,1]:
        ax=str(sx)+'*$BogieWheelbase/2'
        pieces.append(B.box('BG_AxleboxWeb_'+str(sx),2.5,'$BogieSideframeThickness+0.35 mm',5.4,
                            '('+ax+')-1.25 mm',y,3.8))
        pieces.append(B.cyl('BG_AxleboxBody_'+str(sx),1.8,1.25,ax,y,'$WheelDiameter/2',(0,1,0)))
        pieces.append(B.cyl('BG_AxleboxLid_'+str(sx),1.55,0.45,ax,
                            '('+y+')+1.15 mm','$WheelDiameter/2',(0,1,0)))
        pieces.append(B.box('BG_SpringClamp_'+str(sx),0.8,1.0,'$BogieSpringCrown-7.5 mm',
                            '('+ax+')-0.4 mm','('+y+')+0.25 mm',7.5))
        for i in range(6):pieces.append(_leaf(B,'BG_Leaf_%s_%s'%(sx,i),ax,i))
        for side in [-1,1]:
            hx='('+ax+')'+(' +7.2 mm' if side>0 else ' -7.2 mm')
            # Slanted links with a reinforced back, joined to a tapered bracket.
            lower='('+hx+')'+(' -0.7 mm' if side>0 else ' +0.7 mm')
            pts=[('('+hx+')-0.65 mm',y,10.6),('('+hx+')+0.65 mm',y,10.6),
                 ('('+lower+')+0.65 mm',y,6.2),('('+lower+')-0.65 mm',y,6.2)]
            linkprof=B.poly3('BG_HangerProfile_%s_%s'%(sx,side),pts)
            pieces.append(B.extrude('BG_Hanger_%s_%s'%(sx,side),linkprof,(0,1,0),'$BogieSideframeThickness'))
            bracket=[('('+hx+')-1.1 mm',y,6.5),('('+hx+')+1.1 mm',y,6.5),
                     (str(sx*1.9)+' mm' if side==-sx else str(sx)+'*($BogieFrameLength/2-1.1 mm)',y,10.7)]
            bp=B.poly3('BG_HangerBracketProfile_%s_%s'%(sx,side),bracket)
            pieces.append(B.extrude('BG_HangerBracket_%s_%s'%(sx,side),bp,(0,1,0),'$BogieSideframeThickness'))
            pieces.append(B.cyl('BG_HangerBolt_%s_%s'%(sx,side),0.27,0.35,hx,
                                '('+y+')+0.9 mm',8.5,(0,1,0)))
        pieces.append(B.cyl('BG_DecorLocator_'+str(sx),'$BogieDecorPinDia/2',1.25,
                            sx*1.3,'$BogieCarrierOuterY-0.95 mm',8.2,(0,1,0)))
    sideframe=B.fuse('BG_LeafSpringSideframe',pieces)
    note(sideframe,'DetailScope','Photographed link suspension with leaf packs and round axlebox covers. Number of model leaves, spring curvature, hanger dimensions and hidden webs inferred. DB661/665 subtype NOT verified.')
    note(sideframe,'Manufacturing','Resin cosmetic part, 0.22mm leaves bridged by central clamp; fragile features require coupon. Attach by locators plus reversible adhesive, not a load-bearing axle support.')

    # Inferred removable clasp-brake representation; isolated from bearing structure.
    pieces=[]
    for sy in [-1,1]:
        pieces.append(B.cyl('BG_BrakeLongRod_'+str(sy),0.35,
                            '$BogieWheelbase+$WheelDiameter+3 mm',
                            '-$BogieWheelbase/2-$WheelDiameter/2-1.5 mm',sy*5.5,4.1,(1,0,0)))
    pieces.append(B.box('BG_BrakeCentralCrossTie',0.8,'$BearingMouthSpacing+1.4 mm',0.8,-0.4,
                        '-$BearingMouthSpacing/2-0.7 mm',4.3))
    for sy in [-1,1]:
        py=str(sy)+'*($BearingMouthSpacing/2+0.7 mm)'
        pieces.append(B.cyl('BG_BrakeMountStem_'+str(sy),0.65,'$BogieCarrierRailZ-4.7 mm',0,py,4.7))
        pieces.append(B.cyl('BG_BrakeMountPin_'+str(sy),0.4,1.2,0,py,'$BogieCarrierRailZ-0.1 mm'))
    for sx in [-1,1]:
        ax=str(sx)+'*$BogieWheelbase/2'
        for end in [-1,1]:
            bx='('+ax+')'+('+' if end>0 else '-')+'($WheelDiameter/2+$BrakeBeamOffset)'
            pieces.append(B.box('BG_BrakeCrossBeam_%s_%s'%(sx,end),0.65,18.4,0.9,
                                '('+bx+')-0.325 mm',-9.2,4.2))
            for sy in [-1,1]:
                # A genuine cylindrical inner face controls tread clearance.
                x='('+ax+')'+('+$WheelDiameter/2-0.2 mm' if end>0 else '-$WheelDiameter/2-1.5 mm')
                yy='$WheelBackToBack/2+0.85 mm' if sy>0 else '-$WheelBackToBack/2-$WheelTyreWidth+0.25 mm'
                shoe=B.box('BG_BrakeShoeBlank_%s_%s_%s'%(sx,end,sy),1.7,1.4,3.0,x,yy,4.5)
                trim=B.cyl('BG_BrakeShoeCurve_%s_%s_%s'%(sx,end,sy),
                            '$WheelDiameter/2+$BrakeTreadGap',3.0,ax,
                            '('+yy+')-0.3 mm','$WheelDiameter/2',(0,1,0))
                pieces.append(B.cut('BG_BrakeShoe_%s_%s_%s'%(sx,end,sy),shoe,trim))
    brakes=B.fuse('BG_BrakeRigging',pieces)
    note(brakes,'Evidence','ENGINEERING INFERENCE: comparative photos do not reveal full clasp brake and pullrod layout. Separate replaceable part; not claimed as a verified E690 brake drawing.')

    # Bought wheelset envelope. The cone shape is illustrative, never exported as print stock.
    pieces=[B.cyl('BG_AxleShaft','$AxleDiameter/2','$AxleLength-4 mm',0,
                  '-$AxleLength/2+2 mm','$WheelDiameter/2',(0,1,0)),
            _cone(B,'BG_AxlePointP','$AxleDiameter/2',0.0,2,0,'$AxleLength/2-2 mm','$WheelDiameter/2',(0,1,0)),
            _cone(B,'BG_AxlePointN','$AxleDiameter/2',0.0,2,0,'-$AxleLength/2+2 mm','$WheelDiameter/2',(0,-1,0))]
    for sy in [-1,1]:
        yy='$WheelBackToBack/2' if sy>0 else '-$WheelBackToBack/2-$WheelTyreWidth'
        pieces.append(B.cyl('BG_WheelTread_'+str(sy),'$WheelDiameter/2','$WheelTyreWidth',0,yy,'$WheelDiameter/2',(0,1,0)))
        fy='$WheelBackToBack/2' if sy>0 else '-$WheelBackToBack/2-$WheelFlangeThickness'
        pieces.append(B.cyl('BG_WheelFlange_'+str(sy),'$WheelDiameter/2+$WheelFlangeHeight',
                            '$WheelFlangeThickness',0,fy,'$WheelDiameter/2',(0,1,0)))
    wheelset=B.fuse('BG_BoughtWheelsetEnvelope',pieces)
    note(wheelset,'Specification','Alan Gibson 4009 candidate: nominal12mm plain disc,26mm steel pinpoint axle,2mm shaft. Flange and tyre shapes are assumed envelopes; ideal sharp cone tips are a provisional reference approximation, not measured hardware. Buy and measure. Not a printable part.')
    cupbody=B.cyl('BG_BoughtCupBody','$BearingBodyDiameter/2','$BearingBodyDepth',0,
                  '$BearingMouthSpacing/2','$WheelDiameter/2',(0,1,0))
    cupflange=B.cyl('BG_BoughtCupFlange','$BearingFlangeDiameter/2','$BearingFlangeThickness',0,
                    '$BearingMouthSpacing/2','$WheelDiameter/2',(0,1,0))
    cupvoid=_cone(B,'BG_CupCone',1.02,0.0,'$BearingConeDepth+0.01 mm',0,
                  '$BearingMouthSpacing/2-0.01 mm','$WheelDiameter/2',(0,1,0))
    cup=B.cut('BG_BoughtBearingEnvelope',B.fuse('BG_CupBlank',[cupbody,cupflange]),cupvoid)
    note(cup,'Specification','Gibson4M63 brass pinpoint cup candidate; catalogue does not publish envelope dimensions. Entire cup geometry, including ideal sharp internal cone apex, is provisional. Cone cutter starts0.01mm before the mouth and extends0.01mm beyond BearingConeDepth so its apex remains at the defined depth from the mouth. Not a printable part.')

    for bogie in ['A','B']:
        parts.append(_physical(B,bolster,'Bogie'+bogie+'_Bolster',bogie,'fdm',
                    'Functional centre bolster, pivot bore and carrier screw clearances',explode=(0,0,-18)))
        for sy,s in [(-1,'L'),(1,'R')]:
            parts.append(_physical(B,carrier,'Bogie'+bogie+'_BearingCarrier_'+s,bogie,'fdm',
                        'Removable bearing carrier with two blind cup seats and M1.6 nut recesses',
                        rotate=sy<0,explode=(0,sy*18,-21)))
            parts.append(_physical(B,sideframe,'Bogie'+bogie+'_LeafSideframe_'+s,bogie,'resin',
                        'Separate cosmetic leaf-spring frame and axlebox lids',rotate=sy<0,explode=(0,sy*30,-21)))
        parts.append(_physical(B,brakes,'Bogie'+bogie+'_BrakeRigging',bogie,'resin',
                    'Removable inferred clasp-brake, cross-beam and pullrod assembly',explode=(0,0,-35)))
        for sx,an in [(-1,'1'),(1,'2')]:
            ax=str(sx)+'*$BogieWheelbase/2'
            parts.append(_physical(B,wheelset,'Bogie'+bogie+'_BoughtWheelset_'+an,bogie,'bought',
                        'Bought12mm plain disc/26mm axle wheelset envelope',local_x=ax,reference=True,explode=(0,0,-45)))
            for sy,s in [(-1,'L'),(1,'R')]:
                parts.append(_physical(B,cup,'Bogie'+bogie+'_BoughtBearing_'+an+s,bogie,'bought',
                            'Unmeasured brass pinpoint bearing candidate envelope',local_x=ax,rotate=sy<0,
                            reference=True,explode=(0,sy*15,-45)))

    # Fit ladder controls the allowance explicitly. It does not prove a fit digitally.
    block=B.box('BG_BearingCouponBlank',36,10,5,-18,-5,0)
    holes=[]
    for i in range(6):
        holes.append(B.cyl('BG_BearingCouponHole_'+str(i),
                          '($BearingBodyDiameter+'+str(i*0.05)+' mm)/2',6,-14+i*5.6,0,-0.5))
    coupon=B.cut('BG_BearingFitCoupon',block,B.fuse('BG_BearingCouponHoles',holes))
    note(coupon,'CouponMap','Left to right DIAMETRAL allowance relative to BearingBodyDiameter:0.00,0.05,0.10,0.15,0.20,0.25mm. Drill/ream only after recording as-printed results.')
    parts.append(dict(id='Coupon_BogieBearingFit',object=coupon,process='fdm',
                      description='Six-hole bearing fit ladder: total diametral allowance0 to0.25mm',
                      explode=(0,0,0),coupon=True,reference=False,provenance='NEW'))
    B.d.recompute()
    return parts
