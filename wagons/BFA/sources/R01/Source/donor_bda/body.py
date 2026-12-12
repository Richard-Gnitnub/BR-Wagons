"""BDA body, equipment and removable load, authored as stock FreeCAD features."""
import FreeCAD as App
import Part

V = App.Vector
PARAMETER_ROWS = [
    ('HeadstockLength',208,'BR BD006C + LTSV','52 ft. BR metric diagram rounds 15,849.6 to 15,850 mm'),
    ('BogieCentres',160,'BR BD006C + LTSV','12,192 mm or 40 ft between bogie centres'),
    ('BodyWidth',2584/76.2,'BR BD006C','2,584 mm maximum width on diagram, applied to nominal body'),
    ('DeckWidth','=BodyWidth-2.32 mm','Engineering','Plank deck between solebars'),
    ('DeckTop',1258/76.2,'BR BD006C','Rail-top to deck surface'),
    ('DeckThickness',1.22,'Engineering','Deck tile thickness including engraved joints'),
    ('DeckGrooveWidth',0.18,'Engineering','Width of engraved plank joints'),
    ('DeckGrooveDepth',0.21,'Engineering','Depth of engraved plank joints'),
    ('DeckTileGap',0.12,'Engineering','Total lengthwise seam gap between floor tiles'),
    ('BolsterCentreGap',2540/76.2,'BR BD006C','Middle three longitudinal gaps'),
    ('BolsterOuterGap',2565/76.2,'BR BD006C','Outer two longitudinal gaps'),
    ('BolsterWidth',4.1,'Photo estimate','Fore-aft width of each timber bolster'),
    ('BolsterLength','=BodyWidth-0.35 mm','Photo estimate','Bolster and carrier lateral length with model end allowance'),
    ('BolsterRise',(1626-1258)/76.2,'BR BD006C','Height of complete bolster assembly above deck'),
    ('BolsterCapRise',178/76.2,'BR BD006C','Timber cap height used above the mounting bed'),
    ('StakePitch',2286/76.2,'BR BD006C','Widest spacing shown for the interchangeable stanchions'),
    ('StakeDiameter',0.95,'Engineering','Peg diameter for removable stanchions'),
    ('StakeClearance',0.17,'Engineering','Total diametral pin/socket offset before finishing'),
    ('StakeRise','=2438 mm/76.2-DeckTop-BolsterRise-0.19 mm','BR BD006C','Set top above rail to 2,438 mm including model ferrule'),
    ('PivotSpigot',3.00,'Engineering','Body-side shoulder into Y25 core'),
    ('PivotPilot',1.35,'Engineering','Pilot for M1.6 screw. Establish diameter with coupon'),
    ('BufferProjection',520/76.2,'BR BD006C','Headstock face to outer buffer face'),
    ('BufferPitch',1714/76.2,'BR BD006C','Distance across opposing buffer centres'),
    ('BufferHeight',1060/76.2,'BR BD006C','Buffer centre above rail'),
    ('FaceWidth',457/76.2,'BR BD006C','Circular hydraulic buffer head diameter'),
    ('CouplerMouthOffset',7.30,'Engineering','Socket mouth ahead of headstock. Test 5.8 to 8.8'),
    ('CouplerPivotOffset',0.50,'Engineering','Mount axis ahead of headstock'),
    ('CouplerSocketTop',8.50,'NEM 362 target','Internal upper socket face above rail top'),
    ('CouplerSocketWidth',3.20,'Engineering','Nominal shank 3.1 plus 0.10 total clearance'),
    ('CouplerSocketHeight',1.85,'Engineering','Nominal shank 1.75 plus 0.10 total clearance'),
    ('CouplerPinBore',2.10,'Engineering','Swing-arm through clearance for 2.00 mm pin'),
    ('CouplerYawA','0 deg','Presentation','End A arm yaw, test ±35 degrees'),
    ('CouplerYawB','0 deg','Presentation','End B arm yaw, test ±35 degrees'),
    ('BogieYawA','0 deg','Presentation','End A bogie yaw, test ±12 degrees'),
    ('BogieYawB','0 deg','Presentation','End B bogie yaw, test ±12 degrees'),
    ('Explode',1.0,'Presentation mm','1 mm gives nominal explosion factor of one'),
]

PALETTE = {
    'maroon': (0.37,0.175,0.153), 'truss': (0.135,0.139,0.135),
    'timber': (0.46,0.398,0.312), 'bolster': (0.38,0.233,0.194),
    'steel': (0.28,0.32,0.34), 'wheel': (0.255,0.25,0.235),
    'running': (0.57,0.58,0.56), 'cast': (0.19,0.18,0.16),
    'iron': (0.195,0.190,0.166), 'red': (0.57,0.245,0.160),
    'warning': (0.66,0.53,0.31), 'white': (0.78,0.73,0.61),
    'brass': (0.59,0.45,0.22), 'rubber': (0.125,0.124,0.118),
    'packing': (0.515,0.378,0.228), 'metal_load': (0.29,0.34,0.38),
    'straps': (0.17,0.18,0.19)
}


def component(obj, colour, process='RESIN', **options):
    return dict(object=obj, colour=colour, process=process, **options)


def compound(B, name, objects):
    obj = B.add('Part::Compound', name)
    obj.Links = objects
    return obj


def extruded(B, name, points, y, thick):
    # Native expression polygon in model coordinates. Direction is -Y.
    polygon = B.poly3(name+'Profile', [(x,y,z) for x,z in points])
    return B.extrude(name,polygon,(0,-1,0),thick)


def box(B, name, length, width, height, x, y, z):
    return B.box(name,length,width,height,x,y,z)


def endsign(end):
    return 1 if end == 'B' else -1


def structural_frame(B):
    d = []
    for index,y in enumerate((-9.0,6.9)):
        d.append(box(B,f'CentreRunner{index+1}','$HeadstockLength-3.3 mm',2.1,1.45,
                     '-$HeadstockLength/2+1.65 mm',y,'$DeckTop-$DeckThickness-1.45 mm'))
    for i,(x,width) in enumerate([(x,1.60) for x in (-57,-34,-11,11,34,57)]):
        d.append(box(B,f'CrossBearer{i+1}',width,'$DeckWidth-3 mm',1.45,
                     x-width/2,'-$DeckWidth/2+1.5 mm','$DeckTop-$DeckThickness-1.45 mm'))
    for end in ['A','B']:
        sign = endsign(end)
        x = f'{sign}*$BogieCentres/2'
        d.append(box(B,'PivotSaddle'+end,6.5,'$DeckWidth-3 mm',
                     '$DeckTop-$DeckThickness-$BogieSupportHeight', x+'-3.25 mm',
                     '-$DeckWidth/2+1.5 mm','$BogieSupportHeight'))
        d.append(B.cyl('Shoulder'+end,'$PivotSpigot/2',3.05,x,0,'$BogieSupportHeight-2.95 mm'))
        xend = '-$HeadstockLength/2+1.65 mm' if sign<0 else '$HeadstockLength/2-4.25 mm'
        d.append(box(B,'EndMountTie'+end,2.60,'$DeckWidth-2.4 mm',1.45,
                     xend,'-$DeckWidth/2+1.2 mm','$DeckTop-$DeckThickness-1.45 mm'))
    base=B.fuse('UnderframeFusion',d)
    bores=[]
    for end in ['A','B']:
        sign=endsign(end)
        bores.append(B.cyl('BodyPivotPilot'+end,'$PivotPilot/2',4.55,
                           f'{sign}*$BogieCentres/2',0,'$BogieSupportHeight-3.05 mm'))
    return B.cut('StructuralUnderframe',base,compound(B,'BodyPilotTools',bores))


def deck_tile(B, name, left, right, joints):
    tile=box(B,name+'Blank',f'({right})-({left})','$DeckWidth','$DeckThickness',
             left,'-$DeckWidth/2','$DeckTop-$DeckThickness')
    grooves=[]
    for i,(x,upper) in enumerate(joints):
        grooves.append(box(B,f'{name}Joint{i+1}','$DeckGrooveWidth','$DeckWidth/2+0.005 mm',
                           '$DeckGrooveDepth+0.02 mm',f'({x})-$DeckGrooveWidth/2',
                           '-0.002 mm' if upper else '-$DeckWidth/2-0.003 mm','$DeckTop-$DeckGrooveDepth'))
    return B.cut(name,tile,compound(B,name+'Joints',grooves))


def solebar(B,end):
    # Repeated as 4 occurrences, mirrored about both wagon axes when installed.
    del end
    outside='$BodyWidth/2'
    y='$BodyWidth/2-0.75 mm'
    z='$DeckTop-3.4 mm'
    reach='$HeadstockLength/2-1.65 mm'
    members=[
        box(B,'SolebarWeb',reach,0.78,3.07,0,y,z),
        box(B,'SolebarLowerFlange',reach,1.14,0.37,0,'$BodyWidth/2-1.14 mm',z),
        box(B,'SolebarUpperFlange',reach,1.14,0.43,0,'$BodyWidth/2-1.14 mm','$DeckTop-0.44 mm'),
    ]
    for i,x in enumerate((4,14.86,24.7,44.58,60.8,74.3,87.1,97.45)):
        members.append(box(B,f'SolebarGusset{i+1}',0.68,0.32,2.42,x,'$BodyWidth/2-0.085 mm','$DeckTop-2.97 mm'))
        for j,dz in enumerate((2.51,1.49)):
            members.append(B.cyl(f'SolebarRivet{i+1}_{j+1}',0.15,0.16,x+0.34,
                                 '$BodyWidth/2+0.12 mm',f'$DeckTop-{dz} mm',(0,-1,0)))
    # The inward flange nests under the deck and supports a keyed glue joint.
    return B.fuse('SolebarHalf',members)


def truss(B, name, y, thickness, upper_depth=3.40):
    # A horizontal lower chord with tapered ends and clearance above the bogies.
    dz='$DeckTop'
    z=lambda value: f'{dz}-{value} mm'
    chord=[(0,4.36),(22.0,4.36),(59.0,z(3.72)),(58.70,z(3.41)),
           (21.84,4.98),(0,4.98)]
    upper=[(0,z(3.83)),(75.5,z(3.83)),(75.5,z(upper_depth)),(0,z(upper_depth))]
    legs=[
        [(21.62,4.75),(22.33,4.75),(22.33,z(3.66)),(21.62,z(3.66))],
    ]
    items=[extruded(B,name+'Lower',chord,y,thickness),
           extruded(B,name+'Upper',upper,y,thickness)]
    items.extend(extruded(B,name+'Web'+str(i+1),p,y,thickness) for i,p in enumerate(legs))
    raw=B.fuse(name+'Blank',items)
    route=B.cyl(name+'ShaftClearance',.37,35.5,46.16,-17.75,10.55,(0,1,0))
    return B.cut(name,raw,route)


def headstock(B):
    main=box(B,'HeadstockPlate',1.65,'$BodyWidth',4.45,
             '$HeadstockLength/2-1.65 mm','-$BodyWidth/2','$DeckTop-4.45 mm')
    pieces=[main,
            box(B,'BufferBeamCap',0.54,'$BodyWidth',0.40,
                '$HeadstockLength/2-0.53 mm','-$BodyWidth/2','$DeckTop-0.4 mm'),
            box(B,'DrawHookPack',0.33,3.8,2.28,
                '$HeadstockLength/2-0.02 mm',-1.9,'$BufferHeight-1.04 mm')]
    for s in (-1,1):
        for i,dx in enumerate((.9,2.8,5.25)):
            pieces.append(B.cyl(f'HeadstockBolt{s+2}_{i}',.17,.19,'$HeadstockLength/2-0.03 mm',
                                f'{s}*($BodyWidth/2-{dx} mm)','$DeckTop-0.88 mm',(1,0,0)))
    return B.fuse('Headstock',pieces)


def buffer(B):
    sleeve=B.cyl('BufferSleeve',1.48,2.7,'$HeadstockLength/2',0,'$BufferHeight',(1,0,0))
    shaft=B.cyl('BufferRam',0.82,'$BufferProjection-2.93 mm','$HeadstockLength/2+2.65 mm',0,'$BufferHeight',(1,0,0))
    rim=B.cyl('BufferBacking',1.36,.47,'$HeadstockLength/2+$BufferProjection-0.74 mm',0,'$BufferHeight',(1,0,0))
    face=B.cyl('CircularHydraulicBufferHead','$FaceWidth/2',.45,
               '$HeadstockLength/2+$BufferProjection-0.45 mm',0,'$BufferHeight',(1,0,0))
    shoe=box(B,'BufferFoot',.45,3.85,3.55,'$HeadstockLength/2',-1.925,'$BufferHeight-1.775 mm')
    return B.fuse('BufferUnit',[sleeve,shaft,rim,face,shoe])


def bolster(B):
    # Timber floor and individual cross timbers join surface to surface.
    plank=box(B,'TimberBolsterBlank','$BolsterWidth','$BolsterLength','$BolsterCapRise',
              '-$BolsterWidth/2','-$BolsterLength/2','$BolsterRise-$BolsterCapRise')
    runner=box(B,'BolsterMountingRunner',2.2,'$BolsterLength-0.75 mm',
               '$BolsterRise-$BolsterCapRise+0.03 mm',-1.1,'-$BolsterLength/2+0.375 mm',0)
    seat=box(B,'BolsterDeckFlange',3.3,'$BolsterLength-0.50 mm',0.40,-1.65,
             '-$BolsterLength/2+0.25 mm',0)
    fittings=[plank,runner,seat]
    drills=[]
    stations=[0]+[side*dim/(2*76.2) for side in (-1,1) for dim in (736,1218,1574,1930)]
    stations+=['-$StakePitch/2','$StakePitch/2']
    for i,y in enumerate(stations):
        fittings.append(B.cyl(f'StakeFerrule{i}',0.80,0.31,0,y,'$BolsterRise-0.12 mm'))
        drills.append(B.cyl(f'StakeSocket{i}','($StakeDiameter+$StakeClearance)/2',
                            1.75,0,y,'$BolsterRise-1.49 mm'))
    for side in (-1,1):
        for j,x in enumerate((-1.46,1.46)):
            for k,dy in enumerate((1.10,3.35)):
                fittings.append(B.cyl(f'BolsterFastener{side+2}_{j}_{k}',.14,.10,x,
                                      f'{side}*($BolsterLength/2-{dy} mm)','$BolsterRise-0.01 mm'))
    solid=B.fuse('BolsterAndFerrules',fittings)
    return B.cut('TimberBolster',solid,compound(B,'StakeSocketTools',drills))


def stake(B):
    pin=B.cyl('StakePeg','$StakeDiameter/2',1.54,0,0,-1.46)
    post=extruded(B,'StakeUpright',[(-.67,0),(.67,0),(.57,'$StakeRise-.38 mm'),
                                    (.25,'$StakeRise'),(-.40,'$StakeRise'),(-.56,'$StakeRise-.35 mm')],.42,.84)
    toe=box(B,'StakeFoot',1.5,1.12,.34,-.75,-.56,0)
    lip=box(B,'StakeEdge',.25,.18,'$StakeRise-.45 mm',.32,.37,.23)
    return B.fuse('RemovableStanchion',[pin,post,toe,lip])


def end_equipment(B):
    hook = extruded(B,'DrawHook',[('$HeadstockLength/2+0.31 mm','$BufferHeight-0.45 mm'),
                           ('$HeadstockLength/2+1.41 mm','$BufferHeight-0.45 mm'),
                           ('$HeadstockLength/2+1.90 mm','$BufferHeight+0.05 mm'),
                           ('$HeadstockLength/2+1.74 mm','$BufferHeight+0.87 mm'),
                           ('$HeadstockLength/2+1.19 mm','$BufferHeight+0.78 mm'),
                           ('$HeadstockLength/2+1.34 mm','$BufferHeight+0.12 mm'),
                           ('$HeadstockLength/2+0.31 mm','$BufferHeight+0.20 mm')],.37,.74)
    # The hose is supplied as a wire bend reference. The pipe union is printable.
    hose_box=B.cyl('AirCockBoss',0.43,.49,'$HeadstockLength/2',4.8,'$BufferHeight-0.76 mm',(1,0,0))
    pipe=B.cyl('AirCockDrop',0.25,1.0,'$HeadstockLength/2+0.33 mm',4.8,'$BufferHeight-1.65 mm')
    air_cock=B.fuse('AirCock',[hose_box,pipe])
    hose=B.torus('AirHoseBend',0.70,0.13,'$HeadstockLength/2+0.85 mm',4.80,'$BufferHeight-2.11 mm',(0,1,0))
    hose.Angle3=190
    lamp=extruded(B,'LampIron',[('$HeadstockLength/2','$DeckTop-2.13 mm'),
                               ('$HeadstockLength/2+0.54 mm','$DeckTop-2.13 mm'),
                               ('$HeadstockLength/2+0.54 mm','$DeckTop-1.08 mm'),
                               ('$HeadstockLength/2+0.32 mm','$DeckTop-1.08 mm'),
                               ('$HeadstockLength/2+0.31 mm','$DeckTop-1.87 mm'),
                               ('$HeadstockLength/2','$DeckTop-1.87 mm')],-6.20,.63)
    return dict(draw_hook=component(hook,'iron',pattern='end',explode=(10,0,-2)),
                air_cock=component(air_cock,'red',pattern='end',explode=(9,0,-4)),
                hose_wire=component(hose,'rubber','WIRE',pattern='end',explode=(9,0,-5)),
                lamp_iron=component(lamp,'iron',pattern='end',explode=(13,0,1)))


def brakes(B):
    lever_shapes=[
        extruded(B,'LeverBar',[(45.7,10.26),(46.00,10.85),(56.9,8.98),(57.35,8.53),
                               (57.01,8.27),(55.9,8.54)],'$BodyWidth/2+0.25 mm',.38),
        B.cyl('LeverBoss',.65,.48,46.16,'$BodyWidth/2+0.42 mm',10.55,(0,-1,0)),
        box(B,'LeverEndGrip',1.47,.55,.44,56.0,'$BodyWidth/2-.13 mm',8.28),
    ]
    lever=B.fuse('HandBrakeLever',lever_shapes)
    # Keep the ratchet slot physically open.
    quadrant=B.cut('BrakeLeverGuide',
                    box(B,'GuideOutline',1.27,.66,'$DeckTop-11.93 mm',53.56,'$BodyWidth/2-0.54 mm',8.53),
                    box(B,'GuideSlot',.53,1.06,3.81,53.93,'$BodyWidth/2-0.75 mm',8.91))
    links=[
        B.cyl('BrakeCrossShaft',.28,'$BodyWidth+0.12 mm',46.16,'-$BodyWidth/2-.06 mm',10.55,(0,1,0)),
        B.cyl('BrakeLongRod',.26,66.6,-20.0,0.62,10.82,(1,0,0)),
        B.cyl('BrakeLongRodB',.20,55.6,-64.7,-0.86,12.05,(1,0,0)),
        box(B,'BrakeCrankPivot',1.6,1.1,1.1,39.8,.37,10.44),
        box(B,'BrakeCrankTie',3.1,2.2,.42,-9.4,-1.12,10.67),
    ]
    # Reservoir has end rings and two hangers to its concealed floor mount.
    reservoir=[B.cyl('ReservoirShell',1.76,12.1,-29.4,3.88,12.1,(1,0,0))]
    for i,x in enumerate((-28.75,-19.2)):
        reservoir.append(B.cyl(f'ReservoirBand{i}',1.87,.58,x,3.88,12.1,(1,0,0)))
        reservoir.append(box(B,f'ReservoirHanger{i}',.55,2.4,
                             '$DeckTop-$DeckThickness-13.62 mm',x,2.68,13.62))
    cylinder=[B.cyl('BrakeCylinderCase',2.02,4.0,-5.6,-3.8,12.3,(1,0,0)),
              B.cyl('CylinderEndFlange',2.14,.42,-1.9,-3.8,12.3,(1,0,0)),
              B.cyl('CylinderPiston',.40,4.26,-1.81,-3.8,12.3,(1,0,0)),
              box(B,'CylinderSupport',2.58,2.2,'$DeckTop-$DeckThickness-14.02 mm',-5.0,-4.9,14.02)]
    lever_unit=B.fuse('HandBrakeLeverAndGuide',[lever,quadrant])
    return dict(handbrake_lever=component(lever_unit,'warning',pattern='mirror_side',explode=(1,12,-4)),
                brake_rods=component(compound(B,'BrakeRigging',[*links]),'iron','WIRE',explode=(0,0,-9)),
                air_reservoir=component(B.fuse('AirReservoir',reservoir),'truss',explode=(0,3,-9)),
                brake_cylinder=component(B.fuse('AirBrakeCylinder',cylinder),'cast',explode=(0,-4,-10)))


def mirror(B, name, obj, normal):
    copied=B.add('Part::Mirroring',name)
    copied.Source=obj
    copied.Normal=V(*normal)
    copied.Base=V(0,0,0)
    return copied


def coupling(B):
    x='$HeadstockLength/2+$CouplerPivotOffset'
    mouth='$HeadstockLength/2+$CouplerMouthOffset'
    top='$CouplerSocketTop'
    mast_blanks=[
        box(B,'CouplerMastUpright',3.37,4.6,f'$DeckTop-4.45 mm-({top}+0.85 mm)',
            f'({x})-2.00 mm',-2.3,f'{top}+0.85 mm'),
        box(B,'CouplerAttachmentFlange',3.9,7.2,.72,f'({x})-2.23 mm',-3.6,'$DeckTop-5.17 mm'),
    ]
    mast=B.cut('CouplerMast',B.fuse('CouplerMastBlank',mast_blanks),
               B.cyl('CouplerRetainerPilot',.85,3.40,x,0,f'{top}+0.82 mm'))
    sleeve_z=f'{top}-$CouplerSocketHeight-0.68 mm'
    sleeve_h='$CouplerSocketHeight+1.33 mm'
    sleeve_w='$CouplerSocketWidth+1.22 mm'
    sleeve=box(B,'CouplerPocketBlank',7.05,sleeve_w,sleeve_h,
               f'({mouth})-7.05 mm',f'-({sleeve_w})/2',sleeve_z)
    socket=box(B,'NEM362SocketTool',7.08,'$CouplerSocketWidth','$CouplerSocketHeight',
               f'({mouth})-7.06 mm','-$CouplerSocketWidth/2',f'{top}-$CouplerSocketHeight')
    pocket=B.cut('NEM362Pocket',sleeve,socket)
    lug=B.cyl('CouplerSwingLug',2.08,1.34,x,0,f'{top}-0.70 mm')
    link=box(B,'CouplerSwingWeb',f'({mouth})-({x})-0.40 mm',
             2.82,.64,x,-1.41,sleeve_z)
    riser=box(B,'CouplerRiser',2.72,2.85,2.49,f'({x})-0.52 mm',-1.425,sleeve_z)
    arm=B.fuse('CouplerArmBlank',[pocket,lug,link,riser])
    # Cut after the swing-arm fusion to keep the full socket interior clear.
    arm=B.cut('CouplerSocketOpen',arm,socket)
    arm=B.cut('CouplerSwingArm',arm,
              B.cyl('CouplerPinTool','$CouplerPinBore/2',5,x,0,f'{sleeve_z}-0.1 mm'))
    return {
        'coupler_mast':component(mast,'truss','FDM',pattern='end',explode=(9,0,-11)),
        'nem_swing_arm':component(arm,'truss','FDM',pattern='coupler',explode=(18,0,-12)),
    }


def add_coupons(B):
    block=box(B,'InterfaceCouponBase',25,10,3,0,0,0)
    bores=[]
    for index,diam in enumerate(('($StakeDiameter+$StakeClearance)/2-0.06 mm',
                                 '($StakeDiameter+$StakeClearance)/2',
                                 '($StakeDiameter+$StakeClearance)/2+0.06 mm',
                                 '$PivotPilot/2','$PivotSpigot/2+0.05 mm','$PivotSpigot/2+0.10 mm')):
        bores.append(B.cyl(f'InterfaceTrialBore{index}',diam,3.2,2.5+4*index,5,-.1))
    plate=B.cut('InterfaceCouponPlate',block,compound(B,'InterfaceTrialTools',bores))
    nem=box(B,'NEMCouponBase',12,18,3.7,0,0,0)
    tools=[]
    for index,gap in enumerate((-.10,0,.10)):
        tools.append(box(B,f'NEMTrialSocket{index}',12.2,
                         f'$CouplerSocketWidth+({gap} mm)',f'$CouplerSocketHeight+({gap} mm)',
                         -.1,f'{3+6*index} mm-($CouplerSocketWidth+({gap} mm))/2',.73))
    nem=B.cut('NEMCouplingCoupon',nem,compound(B,'NEMTrialTools',tools))
    return dict(interface_coupon=component(plate,'cast','FDM',pattern='coupon'),
                socket_coupon=component(nem,'cast','FDM',pattern='coupon'))


def load(B):
    # Rolled channel sections with a single lifting unit on two timber chocks.
    # The stack and straps are separate display finishes. LoadPack is the
    # combined printable pack. Straps remain a separately applied finishing part.
    height=1.56
    length=140
    base_z=.99
    channels=[]
    for row in range(2):
        for column in range(5):
            y=-7.85+3.14*column
            z=base_z+row*1.48
            stem=box(B,f'ChannelWeb{row}_{column}',length,0.40,height,-length/2,y,z)
            flange=[]
            for side in range(2):
                flap_y=y if row==0 else y-2.73
                flange.append(box(B,f'ChannelFlange{row}_{column}_{side}',length,3.15,.34,
                                  -length/2,flap_y,z+(height-.34)*side))
            channels.extend([stem,*flange])
    timber=[]
    for i,side in enumerate((-1,1)):
        x=f'{side}*1.5*$BolsterCentreGap'
        timber.append(box(B,'LoadPacking'+str(i+1),3.05,20.2,1.09,f'{x}-1.525 mm',-10.1,0))
    straps=[]
    for i,x in enumerate((-39.5,39.5)):
        straps.append(box(B,'SteelBindingBand'+str(i+1),.63,18.96,.22,x,-10.76,3.93))
        for side,y in enumerate((-10.76,7.98)):
            straps.append(box(B,f'BandTurn{i}_{side}',.63,.22,2.74,x,y,1.33))
    a=B.fuse('SteelChannelBundle',channels)
    b=compound(B,'TimberPacking',timber)
    c=compound(B,'BindingBands',straps)
    # Connected via each chock and the webs of the channel stack.
    pack=B.fuse('RemovableSteelLoad', [a,*timber])
    return dict(steel_bundle=component(a,'metal_load','DISPLAY',pattern='load'),
                pack_chocks=component(b,'packing','DISPLAY',pattern='load'),
                binding_bands=component(c,'straps','FOIL',pattern='load'),
                steel_load_pack=component(pack,'metal_load','RESIN',pattern='print_only'))


def body_components(B):
    parts=dict(underframe=component(structural_frame(B),'truss','FDM',explode=(0,0,-5)))
    segs=[
        ('deck_left','-$HeadstockLength/2+1.65 mm','-34.70 mm-$DeckTileGap/2',-101, -35),
        ('deck_centre','-34.70 mm+$DeckTileGap/2','34.70 mm-$DeckTileGap/2',-33, 34),
        ('deck_right','34.70 mm+$DeckTileGap/2','$HeadstockLength/2-1.65 mm',35, 102),
    ]
    special=[sign*x for sign in (-1,1) for x in (16.667,50.,83.661)]
    for index,(key,left,right,a,b) in enumerate(segs):
        joints=[]
        for half in (0,1):
            for i in range(24):
                x=a+0.95+i*2.96+0.37*half
                if x<b-0.35 and all(abs(x-s)>1.94 for s in special):
                    joints.append((f'{x:.5f} mm',bool(half)))
        parts[key]=component(deck_tile(B,f'DeckTile{index+1}',left,right,joints),'timber',
                             explode=((index-1)*8,0,7))
    s=solebar(B,'B')
    t=truss(B,'OuterTruss','$BodyWidth/2-0.96 mm',.60)
    inner=truss(B,'InnerTruss','7.17 mm',.61,2.67)
    for key,obj,colour,ext in [('solebar',s,'maroon',12),('outer_truss',t,'truss',10),
                                ('inner_truss',inner,'iron',5)]:
        parts[key+'_half']=component(obj,colour,pattern='diagonal',explode=(5,ext,-1 if key=='solebar' else -5))
        reflected=mirror(B,obj.Name+'Handed',obj,(0,1,0))
        parts[key+'_half_handed']=component(reflected,colour,pattern='diagonal',explode=(5,-ext,-1 if key=='solebar' else -5))
    parts['headstock']=component(headstock(B),'maroon',pattern='end',explode=(11,0,0))
    parts['buffer']=component(buffer(B),'iron',pattern='buffer',explode=(16,6,1))
    parts['bolster']=component(bolster(B),'bolster',pattern='bolster',explode=(0,0,13))
    from winch import build_winch
    parts['load_winch']=component(build_winch(B),'iron',pattern='winch',explode=(0,8,-2),
                                  evidence='BD006C Issue 1 specifies twelve load-tensioning winches. Local geometry inferred.')
    parts['stanchion']=component(stake(B),'iron',pattern='stake',explode=(0,0,19))
    parts.update(end_equipment(B))
    parts.update(brakes(B))
    for key in ('handbrake_lever',):
        row=parts[key]
        row['pattern']='one'
        x,y,z=row['explode']
        parts[key+'_opposite']=component(mirror(B,row['object'].Name+'Opposite',row['object'],(0,1,0)),
                                           row['colour'],explode=(x,-y,z))
    parts.update(coupling(B))
    parts.update(add_coupons(B))
    parts.update(load(B))
    return parts
