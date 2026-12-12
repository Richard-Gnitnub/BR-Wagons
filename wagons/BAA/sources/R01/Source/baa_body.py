"""BA002A body construction from wagon-specific evidence and OO interface dimensions."""
from native import driven_profile, xz_solid, yz_solid


def building_parameters():
    return [
        ('FrameLength', 160.0, 'LTSV lot family', '40 ft over headstock outer faces'),
        ('BogieCentres', 8000/76.2, 'LTSV BA002A', 'Metric design pivot centres'),
        ('BufferProjection', (13233-12192)/152.4, 'LTSV legacy family', 'Headstock face to buffer face, provisional on BA002A'),
        ('OverBuffers', '=FrameLength+2*BufferProjection', 'Derived', 'Straight model, buffer face to buffer face'),
        ('FrameWidth', 32.4, 'Engineering interpretation', 'Outer solebar width, unmeasured'),
        ('DeckHeight', 17.8, 'Engineering interpretation', 'Rail to deck crown, unmeasured'),
        ('DeckTop', '=DeckHeight-1.55 mm', 'Derived', 'Solebar upper face and deck support'),
        ('CentreBottom', 8.05, '900276 side-photo trace', 'Deep central solebar bottom, approximate'),
        ('BayBottom', 13.05, 'Engineering clearance', 'Over-bogie lower edge raised from approximately 11.2 mm in the side photo'),
        ('EndBottom', 10.65, 'Engineering interpretation', 'End solebar and headstock bottom, unmeasured'),
        ('SolebarWeb', 0.68, 'Manufacturing', 'Resin web thickness. Trial 0.60–0.85 mm'),
        ('FlangeWidth', 1.45, 'Engineering interpretation / manufacture', 'Solebar flange width'),
        ('FlangeThickness', 0.36, 'Manufacturing', 'Visible flange thickness'),
        ('HeadstockThickness', 1.20, 'Manufacturing', 'Headstock web thickness'),
        ('EndHeight', 17.90, '900276 side-photo trace', 'Approximate, from crown to highest visible load stop'),
        ('EndWidth', '=FrameWidth-1.5 mm', 'Engineering interpretation', 'Ends inset from solebars'),
        ('EndPlate', 0.72, 'Manufacturing', 'Visible resin end plate thickness'),
        ('EndNotchWidth', 4.4, 'Engineering interpretation', 'Central end opening, provisional'),
        ('EndLowerHeight', 5.65, 'Engineering interpretation', 'Continuous portion below central opening, provisional'),
        ('DeckRibWidth', 1.62, '900276 side-photo trace / manufacture', 'Approximate crosswise inverted U deck member width'),
        ('DeckPitch', '=(FrameLength-14.8 mm)/44', '900276 side-photo trace', '45 transverse members proposed from observed local 3.3 mm pitch'),
        ('DeckRibWall', 0.55, 'Manufacturing', 'Minimum supported resin rib wall and crown'),
        ('MeshInset', 0.17, 'Manufacturing', 'Etched mesh top below transverse rib crown'),
        ('MeshSideGap', 0.15, 'Manufacturing', 'Per-edge in-plane clearance on mesh tiles, 0.30 mm total'),
        ('BufferHeight', 1054/76.2, 'Railtrack GM/RC2509 fig B1.2', 'Rail to buffer centre'),
        ('BufferSpacing', 1727/76.2, 'Railtrack GM/RC2509 fig B1.2', 'Horizontal transverse centres'),
        ('BufferFaceDia', 6.0, 'Railtrack GM/RC2509 fig B1.2', '18 in round Oleo face'),
        ('CouplerPivot', '=FrameLength/2-3.5 mm', 'Manufacturing', 'Body mount centre per end'),
        ('CouplerTop', 8.5, 'NEM 362 starting datum', 'Top of the shank socket relative to rail'),
        ('CouplerMouth', '=FrameLength/2+2.89 mm', 'Manufacturing', '82.89 mm from wagon centre, plus 7.11 mm Kadee 17 candidate reach'),
        ('CouplerWall', 0.62, 'Manufacturing', 'PETG pocket wall thickness'),
        ('CouplerFit', 0.10, 'Manufacturing', 'Clearance per edge on nominal 3.2 × 1.75 mm shank'),
        ('BogieYawA', '0 deg', 'Presentation', 'Rotate bogie A about its body pivot'),
        ('BogieYawB', '0 deg', 'Presentation', 'Rotate bogie B about its body pivot'),
        ('CouplerYawA', '0 deg', 'Presentation', 'Swing coupler A about its mounting screw'),
        ('CouplerYawB', '0 deg', 'Presentation', 'Swing coupler B about its mounting screw'),
        ('LoadDiameter', 24.0, '900276 side-photo trace', 'Outer diameter of optional upright steel coil envelope'),
        ('LoadHeight', 18.0, '900276 side-photo trace', 'From deck crown, including dark outer wrap'),
        ('LoadCoilEye', 9.0, 'Engineering interpretation', 'Eye diameter, hidden in dated broadside image'),
        ('Explode', 18.0, 'Presentation', 'Scale linked separation without changing part geometry'),
    ]


def record(items, name, obj, material, *, copies=None, offset=(0, 0, 0), coupon=False, provenance='New'):
    items[name] = {
        'object': obj,
        'material': material,
        'copies': copies or [(0, 0, 0)],
        'explode': offset,
        'coupon': coupon,
        'provenance': provenance,
    }


def mirrored_x(profile):
    return [(f'-({x})' if isinstance(x, str) else -x, z) for x, z in reversed(profile)]


def build_frame(B):
    parts = {}
    half = '$FrameLength/2'
    # A shallow section crosses each bogie. The deeper central portion and both
    # ends remain visible below the continuous upper flange.
    transition = [
        (0, '$CentreBottom'), (25.5, '$CentreBottom'), (32.0, '$BayBottom'),
        (73.8, '$BayBottom'), (77.3, '$EndBottom'), (half, '$EndBottom'),
    ]
    edge = mirrored_x(transition[1:]) + transition
    upper = [(f'-({half})', '$DeckTop'), (half, '$DeckTop')]
    web_outline = edge + list(reversed(upper))
    for label, y_outer, y_flange in (
        ('Left', '$FrameWidth/2', '$FrameWidth/2-$FlangeWidth'),
        ('Right', '-$FrameWidth/2+$SolebarWeb', '-$FrameWidth/2'),
    ):
        web = xz_solid(B, label+'SolebarWeb', web_outline, y_outer, '$SolebarWeb')
        top = B.box(label+'TopFlange', '$FrameLength', '$FlangeWidth', '$FlangeThickness',
                    f'-({half})', y_flange, '$DeckTop-$FlangeThickness')
        lower_inside = [(x, f'{z}+$FlangeThickness') for x, z in reversed(edge)]
        lower_outer = '$FrameWidth/2' if label == 'Left' else '-$FrameWidth/2+$FlangeWidth'
        bottom = xz_solid(B, label+'LowerFlange', edge+lower_inside, lower_outer, '$FlangeWidth')
        # Side detail sits on the web outer face with a shallow overlap for a
        # connected resin part. Pads below the deck support small section ribs.
        details = [web, top, bottom]
        for i, x in enumerate((-77.6, -70, -33.6, -24.5, 24.5, 33.5, 70, 77.6), 1):
            z0 = 13.42 if abs(x) in (70, 33.6, 33.5) else (11.8 if abs(x) > 70 else 9.36)
            y0 = '$FrameWidth/2-0.05 mm' if label == 'Left' else '-$FrameWidth/2-0.20 mm'
            details.append(B.box(label+f'WebStiffener{i}', .58, .25,
                                 f'$DeckTop-{z0} mm-0.32 mm', x, y0, z0))
        record(parts, f'solebar_{label.lower()}', B.fuse(label+'Solebar', details),
               'frame_black', offset=(0, 11 if label == 'Left' else -11, -4))

    # PETG ladder fastens to the bogies independently of the cosmetic webs.
    # The central plate is local to each pivot and the central span stays open.
    core = []
    for side in (-1, 1):
        y = side*6.15-1.25
        core.append(B.box(f'LongitudinalTie{side+1}', '$FrameLength-3 mm', 2.5,
                          1.55, '-$FrameLength/2+1.5 mm', y, '$DeckTop-1.55 mm'))
    for i, x in enumerate((-72.0, -32.5, 0, 32.5, 72.0), 1):
        core.append(B.box(f'CrossTie{i}', 2.8, '$FrameWidth-2*$FlangeWidth-0.10 mm', 1.6,
                          x-1.4, '-$FrameWidth/2+$FlangeWidth+0.05 mm', '$DeckTop-1.62 mm'))
    for sign, tag in ((-1,'A'), (1,'B')):
        xp = f'{sign}*$BogieCentres/2'
        core.append(B.box(f'{tag}PivotCrossmember', 7.2, 16.8, '$DeckTop-$BogiePivotZ',
                          f'{xp}-3.6 mm', -8.4, '$BogiePivotZ'))
        core.append(B.cyl(f'{tag}PivotSeat', 3.1, '$DeckTop-$BogiePivotZ', xp, 0, '$BogiePivotZ'))
    frame = B.fuse('LadderCoreUnbored', core)
    for sign, tag in ((-1,'A'), (1,'B')):
        xp = f'{sign}*$BogieCentres/2'
        drill = B.cyl(f'{tag}PivotPilot', '$PivotPilotDia/2', '$DeckTop-$BogiePivotZ+0.6 mm',
                      xp, 0, '$BogiePivotZ-0.3 mm')
        shoulder_recess = B.cyl(f'{tag}ShoulderCounterbore', 1.61, .47, xp, 0, '$BogiePivotZ-0.27 mm')
        frame = B.cut(f'LadderCoreBored{tag}', frame, B.fuse(f'{tag}BogieFixingTools',[drill,shoulder_recess]))
    record(parts, 'ladder_core', frame, 'fdm_black', offset=(0,0,-11), provenance='New ladder. BBA removable pivot concept modified')
    return parts


def build_ends(B):
    parts = {}
    for sign, tag in ((-1,'A'), (1,'B')):
        x_edge = f'{sign}*$FrameLength/2'
        xs = f'{x_edge}-$HeadstockThickness' if sign > 0 else x_edge
        headstock = B.box(tag+'HeadstockBlank', '$HeadstockThickness', '$FrameWidth-2*$FlangeWidth-0.04 mm',
                          '$DeckTop-$EndBottom', xs, '-$FrameWidth/2+$FlangeWidth+0.02 mm', '$EndBottom')
        pins = [B.cyl(tag+f'BufferBore{i}', .97, '$HeadstockThickness+0.3 mm',
                      f'{xs}-0.15 mm', f'{ys}*$BufferSpacing/2', '$BufferHeight', (1,0,0))
                for i, ys in enumerate((-1,1),1)]
        for i, pin in enumerate(pins,1):
            headstock = B.cut(tag+f'HeadstockDrilled{i}', headstock, pin)
        # Short beam returns locate the end against the two frame ties.
        returns = [headstock]
        for i,y in enumerate((-7.2,6.2),1):
            xx = f'{x_edge}-1.39 mm' if sign > 0 else f'{x_edge}+0.98 mm'
            returns.append(B.box(tag+f'HeadstockReturn{i}', .41, 1, 1.6, xx, y, '$DeckTop-1.6 mm'))
        record(parts, 'headstock_'+tag.lower(), B.fuse(tag+'Headstock',returns), 'red_end', offset=(sign*7,0,0))
        face_x = f'{x_edge}-0.55 mm' if sign > 0 else f'{x_edge}+0.55 mm-$EndPlate'
        edge, notch = '$EndWidth/2', '$EndNotchWidth/2'
        p = [(f'-({edge})', '$DeckTop'), (edge, '$DeckTop'), (edge, '$DeckHeight+$EndHeight-1.55 mm'),
             ('$EndWidth/2-1.6 mm', '$DeckHeight+$EndHeight'), (notch, '$DeckHeight+$EndHeight'),
             (notch, '$DeckHeight+$EndLowerHeight'), (f'-({notch})', '$DeckHeight+$EndLowerHeight'),
             (f'-({notch})', '$DeckHeight+$EndHeight'), ('-$EndWidth/2+1.6 mm', '$DeckHeight+$EndHeight'),
             (f'-({edge})', '$DeckHeight+$EndHeight-1.55 mm')]
        loadstop = yz_solid(B, tag+'PressedLoadStop', p, face_x, '$EndPlate')
        arr = [loadstop]
        xref = f'{face_x}+$EndPlate-0.08 mm' if sign > 0 else f'{face_x}-2.30 mm'
        for i,y in enumerate((-11.1,-4.1,4.1,11.1),1):
            # Graduated foot, tapered web and separate cap returns are one resin casting.
            d = [(0,'$DeckTop'), (2.35,'$DeckTop'), (0.87,'$DeckHeight+$EndHeight-0.4 mm'), (0,'$DeckHeight+$EndHeight-0.4 mm')]
            if sign > 0:
                rib = [(f'{xref}+{x} mm', z) for x,z in d]
            else:
                rib = [(f'{xref}+{2.35-x} mm', z) for x,z in reversed(d)]
            arr.append(xz_solid(B, tag+f'EndTaper{i}', rib, y+.78, 1.56))
        for i,y in enumerate((-1,1),1):
            yy = '-$EndWidth/2+1.4 mm' if y < 0 else '$EndNotchWidth/2-0.05 mm'
            xcap = f'{face_x}-0.40 mm'
            arr.append(B.box(tag+f'StopCap{i}', '$EndPlate+0.8 mm', '($EndWidth-$EndNotchWidth)/2-1.35 mm',
                             .34, xcap, yy, '$DeckHeight+$EndHeight-0.27 mm'))
        record(parts, 'load_end_'+tag.lower(), B.fuse(tag+'LoadStop',arr), 'red_end', offset=(sign*9,0,13))

    for sign, tag in ((-1,'A'), (1,'B')):
        for ys,label in ((-1,'Right'),(1,'Left')):
            y = f'{ys}*$BufferSpacing/2'
            xs = f'{sign}*$FrameLength/2'
            outside = (sign,0,0)
            n = tag+label
            plateau = B.cyl(n+'BufferRearPin', .89, 1.18, f'{xs}+{sign}*0.13 mm', y, '$BufferHeight', (-sign,0,0))
            flange = B.cyl(n+'BufferFlange', 1.88, .64, xs, y, '$BufferHeight', outside)
            body = B.cyl(n+'BufferBody', 1.43, 2.55, f'{xs}+{sign}*0.57 mm', y, '$BufferHeight', outside)
            rod = B.cyl(n+'BufferRod', .81, '$BufferProjection-3.08 mm', f'{xs}+{sign}*2.98 mm', y, '$BufferHeight', outside)
            plate = B.cyl(n+'BufferFace', '$BufferFaceDia/2', .50,
                          f'{xs}+{sign}*($BufferProjection-0.50 mm)', y, '$BufferHeight', outside)
            back = B.cyl(n+'BufferFaceBack', 1.25, .42,
                         f'{xs}+{sign}*($BufferProjection-0.81 mm)', y, '$BufferHeight', outside)
            record(parts, 'buffer_'+n.lower(), B.fuse(n+'Buffer',[plateau, flange, body, rod, plate, back]),
                   'buffer_steel', offset=(sign*16,ys*3,0), provenance='New body and face. BBA removable buffer concept modified')
    return parts


def build_deck(B):
    parts = {}
    # The open deck uses individual inverted U beams and separate mesh tiles.
    # Repeated beams/tiles share a single native definition in every arrangement.
    width = '$FrameWidth-0.20 mm'
    top = B.box('DeckRibCrown', '$DeckRibWidth', width, '$DeckRibWall',
                '-$DeckRibWidth/2', f'-({width})/2', '$DeckHeight-$DeckRibWall')
    ends = [top]
    for sign, tag in ((-1,'Front'), (1,'Rear')):
        x = '-$DeckRibWidth/2' if sign < 0 else '$DeckRibWidth/2-$DeckRibWall'
        ends.append(B.box('DeckRib'+tag, '$DeckRibWall', width, '$DeckHeight-$DeckTop-$DeckRibWall+0.10 mm',
                          x, f'-({width})/2', '$DeckTop'))
    positions = [(f'{i}*$DeckPitch',0,0) for i in range(-22,23)]
    record(parts, 'deck_rib', B.fuse('InvertedUDeckRib',ends), 'deck_steel', copies=positions, offset=(0,0,18))
    mesh_tile_length = '$DeckPitch-$DeckRibWidth-2*$MeshSideGap'
    mesh_width = '$FrameWidth-2.4 mm-2*$MeshSideGap'
    # The stocked etched mesh supplies the physical pitch/strand section.
    # Rendered strands are a modelled interpretation of its open construction.
    mesh = []
    for i in range(24):
        y = f'-({mesh_width})/2+({i}/23)*(({mesh_width})-0.20 mm)'
        mesh.append(B.box(f'MeshLongitudinal{i+1}', mesh_tile_length, .20, .10, f'-({mesh_tile_length})/2', y, '$DeckHeight-$MeshInset-0.10 mm'))
    for i in range(2):
        x = f'-({mesh_tile_length})/2+({i}/1)*(({mesh_tile_length})-0.20 mm)'
        mesh.append(B.box(f'MeshTransverse{i+1}', .20, mesh_width, .09, x, f'-({mesh_width})/2', '$DeckHeight-$MeshInset-0.18 mm'))
    record(parts, 'etched_deck_mesh', B.fuse('OpenEtchedDeckTile',mesh), 'mesh',
           copies=[(f'({i}+0.5)*$DeckPitch',0,0) for i in range(-22,22)], offset=(0,0,10),
           provenance='New BAA tile. BBA etched mesh method modified with 0.15 mm gap per edge')
    for sign, tag in ((-1,'A'), (1,'B')):
        length = '$FrameLength/2-22*$DeckPitch-$DeckRibWidth/2-3.5 mm'
        x = '22*$DeckPitch+$DeckRibWidth/2' if sign > 0 else '-$FrameLength/2+3.5 mm'
        endplate=B.box(tag+'DeckLanding', length, '$FrameWidth-1.1 mm', .50, x, '-$FrameWidth/2+0.55 mm', '$DeckHeight-0.50 mm')
        record(parts, 'end_landing_'+tag.lower(), endplate, 'deck_steel', offset=(sign*4,0,18))
    # Positive ledges sit below the mesh. They do not block the open underframe.
    for sign, tag in ((-1,'right'), (1,'left')):
        y = '-$FrameWidth/2+0.75 mm' if sign < 0 else '$FrameWidth/2-1.56 mm'
        ledge = B.box('MeshSeat'+tag.title(), mesh_tile_length, .81, '$DeckHeight-$DeckTop-$MeshInset-0.18 mm',
                      f'-({mesh_tile_length})/2', y, '$DeckTop')
        record(parts, 'mesh_seat_'+tag, ledge, 'frame_black', copies=[(f'({i}+0.5)*$DeckPitch',0,0) for i in range(-22,22)], offset=(0,sign*12,4))
    return parts


def build_equipment(B):
    parts = {}
    for side in (-1,1):
        y = '-$FrameWidth/2-0.85 mm' if side < 0 else '$FrameWidth/2+0.03 mm'
        n=f'StakeSocket{side+2}'
        block = B.box(n+'Blank', 1.42, .82, 1.42, -.71, y, '$DeckTop-1.67 mm')
        hole = B.cyl(n+'Bore', .30, 1.62, 0, f'{y}+0.42 mm', '$DeckTop-1.77 mm')
        block = B.cut(n,block,hole)
        sites = [(-61.5,0,0),(-45.0,0,0),(-28.5,0,0),(-12.0,0,0),(12.0,0,0),(28.5,0,0),(45.0,0,0),(61.5,0,0)]
        lower = 'right' if side < 0 else 'left'
        record(parts, 'stake_socket_'+lower, block, 'etch_detail', copies=sites,
               offset=(0,side*16,1), provenance='New removable fittings at inferred sites')
        # Continuous solebar number panel is separate and remains blank in CAD.
        panel_x = 1.0 if side > 0 else -7.57
        panel_y = '$FrameWidth/2' if side > 0 else '-$FrameWidth/2-0.19 mm'
        panel = B.box(f'NumberPanel{side+2}', 7.84, .19, 4.0, panel_x, panel_y, 9.10)
        record(parts, 'register_panel_'+('left' if side > 0 else 'right'), panel, 'frame_black', offset=(0,side*17,0))
    # Reservoirs, valves and train pipe use distinct native solids and an open
    # ladder around them. Side-specific offsets keep the functional asymmetry.
    barrel = B.cyl('AirReservoirCylinder', 1.92, 10.45, -13.5, 3.7, 11.75, (1,0,0))
    tank = [barrel]
    for i,x in enumerate((-13.7,-4.1),1):
        tank.append(B.cyl(f'ReservoirEnd{i}', 1.78, 1.32, x, 3.7, 11.75, (1,0,0)))
    for i,x in enumerate((-11.5,-6.0),1):
        tank.append(B.cyl(f'ReservoirBand{i}', 2.03, .45, x, 3.7, 11.75, (1,0,0)))
        tank.append(B.box(f'ReservoirHanger{i}', .52, 1.1, 1.31, x, 3.15, 13.32))
    record(parts,'air_reservoir', B.fuse('AirReservoir',tank), 'dark_steel', offset=(-3,2,-15))
    valve = [B.box('DistributorCasting', 3.15, 2.25, 2.3, 6.2, -5.6, 12.2),
             B.cyl('DistributorFlange', 1.12, .75, 6.55, -4.43, 13.39, (-1,0,0)),
             B.cyl('DistributorEndPlug', .48, 1.12, 9.12, -4.5, 13.31, (1,0,0))]
    record(parts,'air_distributor', B.fuse('AirDistributor',valve), 'dark_steel', offset=(3,-3,-15))
    pipe = B.cyl('MainTrainPipe', .26, '$FrameLength-16 mm', '-$FrameLength/2+8 mm', 10.15, 14.05, (1,0,0))
    record(parts,'train_pipe_wire', pipe, 'wire', offset=(0,5,-13))
    pipe_join = B.cyl('ReservoirPipeWire', .22, 8.62, -2.77, 3.7, 11.75, (1,0,0))
    record(parts,'reservoir_pipe_wire', pipe_join, 'wire', offset=(-2,5,-17))

    for sign,tag in ((-1,'A'),(1,'B')):
        px = f'{sign}*$CouplerPivot'
        x_edge = f'{sign}*$FrameLength/2'
        y = sign*6.65
        hose_x = f'{x_edge}+{sign}*0.6 mm'
        hose = [B.cyl(tag+'HoseCock', .54, .78, x_edge, y, 12.0, (sign,0,0)),
                B.cyl(tag+'AirHoseRun', .27, 2.61, hose_x, y, 12.0, (0,0,-1)),
                B.cyl(tag+'HoseEnd', .39, .7, hose_x, y, 9.40, (0,0,-1))]
        record(parts,'end_air_hose_'+tag.lower(), B.fuse(tag+'AirHose',hose), 'rubber', offset=(sign*8,0,-4))
        drawgear = B.box(tag+'DrawgearPlate', .70, 2.75, 2.58,
                        f'{x_edge}+0.02 mm' if sign > 0 else f'{x_edge}-0.72 mm', -1.375, '$BufferHeight-1.29 mm')
        record(parts,'drawgear_plate_'+tag.lower(),drawgear,'dark_steel',offset=(sign*10,0,-2))
        hook_profile = [(0.72,-.52),(2.79,-.65),(3.49,-.31),(3.72,.25),
                        (3.59,.78),(3.06,1.01),(2.62,.93),(2.56,.57),
                        (2.97,.61),(3.11,.34),(2.94,.10),(2.58,.04),(0.72,.35)]
        outline = [(f'{x_edge}+({sign*distance} mm)',f'$BufferHeight+({height} mm)')
                   for distance,height in (hook_profile if sign>0 else reversed(hook_profile))]
        hook = xz_solid(B, tag+'ScrewCouplingDrawHook', outline, .49, .98)
        record(parts,'screw_coupling_hook_'+tag.lower(),hook,'dark_steel',offset=(sign*14,0,-2),
               provenance='New representative OP13-era drawhook shape from BAA family arrangement; contour inferred')


        # Fixed central carrier, suspended between the wheels. Open bore keeps
        # the retaining screw accessible with the wagon turned over.
        fixed = [B.cyl(tag+'SwingMountBoss', 2.12, 3.83, px, 0, 10.10),
                 B.box(tag+'SwingMountBridge', 4.4, 13.0, .75, f'{px}-2.2 mm', -6.5, '$DeckTop-2.40 mm'),
                 B.box(tag+'SwingMountTower', 3.9, 4.4, '$DeckTop-11.60 mm', f'{px}-1.95 mm', -2.2, 11.6)]
        pivot = B.cyl(tag+'SwingMountPilot', .80, 5.00, px, 0, 10.02)
        bracket = B.cut(tag+'CouplerHanger',B.fuse(tag+'SwingMountBlank',fixed),pivot)
        record(parts,'coupler_hanger_'+tag.lower(),bracket,'fdm_black',offset=(sign*5,0,-8))
        # The screw head sits above the shank. A tool slot through the bottom
        # reaches the screw after drawing the bought coupling out of its socket.
        mouth = f'{sign}*$CouplerMouth'
        pout = f'{mouth}-7.75 mm' if sign > 0 else mouth
        pocket_width = '3.2 mm+2*$CouplerFit+2*$CouplerWall'
        pocket_z = '$CouplerTop-1.75 mm-$CouplerFit-$CouplerWall'
        bracket_body = [B.cyl(tag+'SwingEye', 2.15, 1.03, px, 0, 9.03),
                        B.box(tag+'SwingArmStem', 3.12, 2.2, .75, f'{px}-0.62 mm' if sign > 0 else f'{px}-2.50 mm', -1.1, 8.91),
                        B.box(tag+'NEM362Housing', 7.75, pocket_width,
                              '1.75 mm+2*$CouplerFit+2*$CouplerWall', pout,
                              f'-({pocket_width})/2', pocket_z)]
        arm = B.cut(tag+'BoredSwingArm',B.fuse(tag+'SwingArmBlank',bracket_body),
                    B.cyl(tag+'SwingScrewClearance', .92, 1.59, px, 0, 8.92))
        socket = B.box(tag+'ShankSocketTool', 7.25, '3.2 mm+2*$CouplerFit',
                       '1.75 mm+2*$CouplerFit', f'{mouth}-7.10 mm' if sign > 0 else f'{mouth}-0.15 mm',
                       '-1.6 mm-$CouplerFit', '$CouplerTop-1.75 mm-$CouplerFit')
        screw_access = B.cyl(tag+'SwingServiceTool',1.62,3.10,px,0,5.95)
        # Clip both rear outside corners. Keep the shank rails at full width
        # beyond the lead-in to the rear; the relief buys transverse yaw margin.
        reliefs = [socket,screw_access]
        rear = f'{mouth}-{sign}*7.75 mm'
        for ysign,side_tag in ((-1,'R'),(1,'L')):
            corners=[]
            for longitudinal,transverse in ((-.2,1.35),(.86,2.35),(.86,2.9),(-.2,2.9)):
                corners.append((f'{rear}+({sign*longitudinal} mm)',ysign*transverse))
            clip = driven_profile(B,tag+'PocketReliefProfile'+side_tag,corners,(0,0,5.75))
            reliefs.append(B.extrude(tag+'PocketRelief'+side_tag,clip,(0,0,1),3.5))
        arm = B.cut(tag+'RemovableCouplerArm',arm,B.fuse(tag+'CouplingHousingTools',reliefs))
        record(parts,'swing_arm_'+tag.lower(),arm,'fdm_black',offset=(sign*8,0,-13),
               provenance='New raised pivot arm and socket. BBA NEM interface modified')
        parts['swing_arm_'+tag.lower()]['yaw'] = tag
        retainer = B.fuse(tag+'CouplerScrew',[
            B.cyl(tag+'CouplerScrewHead',1.48,.38,px,0,8.64),
            B.cyl(tag+'CouplerScrewShank',.76,3.65,px,0,8.99)])
        record(parts,'coupler_screw_'+tag.lower(),retainer,'bought',offset=(sign*8,0,-17))

        xb = f'{sign}*$BogieCentres/2'
        pivot_bore = B.cyl(tag+'ShoulderBushBlank', 1.5, 3.42, xb, 0, '$BogiePivotZ-3.30 mm')
        pilot = B.cyl(tag+'ShoulderBushBore', 1.04, 3.57, xb, 0, '$BogiePivotZ-3.35 mm')
        bush = B.cut(tag+'BogieShoulderBush', pivot_bore, pilot)
        record(parts,'pivot_shoulder_'+tag.lower(),bush,'bought',offset=(sign*2,0,-8))
        screw = B.fuse(tag+'BogiePivotScrew', [B.cyl(tag+'BogieScrewHead', 2.05, .75, xb, 0,'$BogiePivotZ-4.21 mm'),
                                               B.cyl(tag+'BogieScrewThread', 1.0, 5.35, xb, 0,'$BogiePivotZ-3.51 mm')])
        record(parts,'pivot_screw_'+tag.lower(),screw,'bought',offset=(sign*2,0,-27))
    return parts


def build_coupons(B):
    parts = {}
    strip = B.box('MeshFitCouponBase', 29, 10, 1.6, -14.5, -5, 0)
    labels = (.10, .15, .20)
    for i, gap in enumerate(labels):
        span = 7.0+2*gap
        tool = B.box(f'MeshCouponPocket{i+1}',span,7,.65, -13.5+9.2*i,-3.5,1.05)
        strip = B.cut(f'MeshCouponPassed{i+1}',strip,tool)
    record(parts,'etched_mesh_fit_coupon',strip,'deck_steel',coupon=True)
    blank = B.box('SwivelFitCouponBase',27,10,3,-13.5,-5,0)
    for i,d in enumerate((3.10,3.20,3.30,2.05,2.16,2.25),1):
        hole=B.cyl(f'SwivelBearingCouponTool{i}',d/2,3.4,(i-3.5)*4.15,0,-.2)
        blank=B.cut(f'SwivelBearingCouponCut{i}',blank,hole)
    record(parts,'swivel_bearing_fit_coupon',blank,'fdm_black',coupon=True)
    blank = B.box('CouplingFitCouponBase', 19, 10, 4, -9.5, 0, 0)
    for i,gap in enumerate((.07,.10,.15),1):
        opening = B.box(f'CouplingCouponTool{i}',3.2+gap*2,7.3,1.75+gap*2, (i-2)*5.75-(1.6+gap),-.15,.85)
        blank = B.cut(f'CouplingFitCouponCut{i}',blank,opening)
    record(parts,'nem_shank_fit_coupon',blank,'fdm_black',coupon=True)
    wall = B.box('FineSectionCouponBase',17,8,1,0,0,0)
    ribs = [B.box(f'FineWallCouponRib{i}',t,6,2.75,i*3,1,.90) for i,t in enumerate((.36,.55,.68,.72),1)]
    record(parts,'resin_web_and_flange_coupon',B.fuse('FineSectionCoupon',[wall]+ribs),'frame_black',coupon=True)
    return parts


def build_load(B):
    """One inspectable transport envelope, linked at the three visible stations."""
    shell = B.cyl('SteelCoilOuter', '$LoadDiameter/2', '$LoadHeight', 0, 0, '$DeckHeight')
    rings = [shell]
    for i,(z,thickness) in enumerate((('0.56*$LoadHeight',.43),('0.96*$LoadHeight',.38)),1):
        rings.append(B.cyl(f'CoilAppearanceBand{i}', '$LoadDiameter/2+0.105 mm', thickness,
                           0, 0, f'$DeckHeight+({z})'))
    bore = B.cyl('SteelCoilEyeTool', '$LoadCoilEye/2', '$LoadHeight+0.5 mm', 0, 0, '$DeckHeight-0.25 mm')
    coil = B.cut('ObservedSteelCoilEnvelope',B.fuse('SteelCoilAndBands',rings),bore)
    parts = {}
    record(parts,'removable_steel_coil',coil,'steel_coil', copies=[(-55,0,0),(-4,0,0),(52,0,0)],
           provenance='New removable envelope. Silhouette and positions from dated image; bore and transverse centres inferred')
    return parts
