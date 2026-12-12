"""Native OTA 112380 superstructure: OT001C dimensions and photographic forms.

Only documented dimensions are treated as exact. Stakes, sockets, end shoulder
height and winch component dimensions are editable photo/diagram estimates.
The two complete ends consume the passed original headstocks exactly once.
"""
import math

STAKE_STATIONS = (-4550, -3550, -1850, -850, 0, 850, 1850, 3550, 4550)
WINCH_STATIONS = ((0, -1), (1, 1), (2, -1), (3, 1),
                  (5, -1), (6, 1), (7, -1), (8, 1))


def register_ota_parameters(ctx):
    add_parameter, known = ctx['parameter'], ctx['rows']
    def add(alias, value, note, formula=False):
        if alias not in known:
            add_parameter(alias, value, note, formula)
    values = [
        ('PrototypeOTAEndTop', '3658 mm', 'OT001C dimension: maximum end height above rail', False),
        ('PrototypeOTAEndWidth', '2435 mm', 'OT001C explicitly OVER BODY END; not overall wagon width', False),
        ('PrototypeOTAEndTopFlat', '1524 mm', 'OT001C dimension: flat width between upper shoulder corners', False),
        ('PrototypeOTAOverallWidth', '2621 mm', 'OT001C maximum wagon envelope; used at socket outer faces', False),
        ('PrototypeOCARetainedEndTop', '2203 mm', 'Retained OCA lower end/top-rail joint, separate from OTA extension', False),
        ('PrototypeOTAEndShoulder', '3000 mm', 'Undimensioned shoulder height estimated from OT001C and 112380 photographs', False),
        ('PrototypeOTAStakeTop', '3150 mm', 'Undimensioned stake head height estimated from OT001C; about 3.1-3.2 m', False),
        ('PrototypeOTAWinchOffset', '300 mm', 'Undimensioned diagram-traced offset beside selected sockets', False),
        ('OTAEndTop', '=PrototypeOTAEndTop / Scale', 'Total end height, rail-top datum', True),
        ('OTAEndWidth', '=PrototypeOTAEndWidth / Scale', 'Maximum width of end body above bufferbeam', True),
        ('OTAEndTopFlat', '=PrototypeOTAEndTopFlat / Scale', 'End top flat width', True),
        ('OTAOverallWidth', '=PrototypeOTAOverallWidth / Scale', 'Maximum socket/side-furniture width', True),
        ('OCARetainedEndTop', '=PrototypeOCARetainedEndTop / Scale', 'Retained lower-end division, not stretched with OTA height', True),
        ('OTAEndShoulder', '=PrototypeOTAEndShoulder / Scale', 'Editable traced shoulder datum', True),
        ('OTAStakeTop', '=PrototypeOTAStakeTop / Scale', 'Editable stake head datum', True),
        ('OTAWinchOffset', '=PrototypeOTAWinchOffset / Scale', 'Offset from selected stake centre, along wagon', True),
        ('OTAEndWallThickness', '0.6 mm', 'Model end skin thickness, not a measured steel gauge', False),
        ('OTAEndFrameDepth', '0.75 mm', 'Raised outside end framing; source/photo-led model depth', False),
        ('OTAEndFrameBand', '0.65 mm', 'Top and shoulder frame face band; inferred', False),
        ('OTAEndCornerWidth', '2.1 mm', 'Broad lower corner posts, narrowed within 2435 mm end width', False),
        ('OTAEndIntermediateY', '6.15 mm', 'Retained source-led OCA intermediate upright centre', False),
        ('OTAEndIntermediateWidth', '2.1 mm', 'Raised intermediate channel width; source-led', False),
        ('OTAEndChannelLeg', '0.3 mm', 'Model end channel leg/front web thickness', False),
        ('OTAEndJointRailHeight', '0.6 mm', 'Visible retained OCA top-rail joint height', False),
        ('OTAEndCoreOverlap', '0.02 mm', 'Concealed overlap for solid print cores in sealed upper channels', False),
        ('OTAStakeWidth', '1.2 mm', 'Inferred model stake section along wagon; no taper', False),
        ('OTAStakeDepth', '0.9 mm', 'Inferred/model-adapted stake section across wagon', False),
        ('OTAStakeHeadRadius', '0.08 mm', 'Small corner easing at the otherwise flat stake head', False),
        ('OTAStakeSocketClearance', '0.10 mm', 'Total model clearance around the separate stake; print fit untested', False),
        ('OTASocketWidth', '1.9 mm', 'Model socket outside width: 0.30 mm walls around the default pocket', False),
        ('OTASocketHeight', '3.8 mm', 'Socket above finished floor; photograph-led estimate', False),
        ('OTASocketOuterY', '=OTAOverallWidth / 2', 'Socket front sets the diagram maximum width', True),
        ('OTASocketDepth', '1.6 mm', 'Model depth gives 0.30 mm transverse walls; OTA floor gets local socket recesses', False),
        ('OTASocketInnerY', '=OTASocketOuterY - OTASocketDepth', 'Socket rear face; local floor relief required at each station', True),
        ('OTASideRailInnerY', '=BodyInsideWidth / 2 - 0.06 mm', 'Continuous side rail stays outside the plain floor edge', True),
        ('OTASocketWallY', '=(OTASocketDepth - OTAStakeDepth - OTAStakeSocketClearance) / 2', 'Actual transverse socket wall; 0.30 mm at defaults', True),
        ('OTASocketWallX', '=(OTASocketWidth - OTAStakeWidth - OTAStakeSocketClearance) / 2', 'Actual longitudinal socket wall; 0.30 mm at defaults', True),
        ('OTAStakeY', '=(OTASocketInnerY + OTASocketOuterY) / 2', 'Stake/pocket transverse centre', True),
        ('OTAStakeBottom', '=FloorTop + 0.30 mm', 'Separate stake rests 0.10 mm above pocket bottom', True),
        ('OTASocketFloor', '0.2 mm', 'Pocket floor above main timber datum; model construction', False),
        ('OTAGussetRun', '3.0 mm', 'Photographic estimate: approximately245mm prototype run, regularised to3.0mm model; uncertainty about0.5mm', False),
        ('OTAGussetThickness', '0.3 mm', 'Visible triangular cheek thickness; model choice', False),
        ('OTASideRailGap', '0.04 mm', 'Model seating clearance above structural deck', False),
        ('OTAWinchRadius', '0.38 mm', 'Thin strap drum radius; inferred photographic detail', False),
        ('OTAWinchLength', '1.4 mm', 'Thin longitudinal drum length; inferred', False),
        ('OTAWinchFlangeRadius', '0.48 mm', 'Ratchet/flange outside radius; inferred', False),
        ('OTAWinchFlangeThickness', '0.2 mm', 'Thin flange relief adapted to the 0.2 mm nozzle profile', False),
        ('OTAWinchGuideWidth', '0.6 mm', 'Guide face width; leaves 0.20 mm side strips around its slot', False),
        ('OTAWinchGuideSlotWidth', '0.2 mm', 'Open strap-guide slot width; decorative model feature', False),
        ('OTAWinchGuideDepth', '0.2 mm', 'Guide plate depth for the 0.2 mm nozzle profile', False),
        ('OTAWinchGuideHeight', '1.0 mm', 'Model guide height gives 0.20 mm material above its slot', False),
        ('OTAWinchGuideWall', '=(OTAWinchGuideWidth - OTAWinchGuideSlotWidth) / 2', 'Actual guide side strip; 0.20 mm at defaults', True),
    ]
    for item in values:
        add(*item)
    for index, station in enumerate(STAKE_STATIONS, 1):
        add('OTAStakeX%02d' % index, '=%d mm / Scale' % station,
            'OT001C stake centre from the dimension chain', True)


def build_ota_superstructure(ctx, headstocks):
    """Build native ends, 18 separate stakes and two socket/winch assemblies."""
    App, doc = ctx['App'], ctx['doc']
    P, expr = ctx['P'], ctx['expr']
    box, cylinder, fuse, cut = (ctx[key] for key in ('box', 'cylinder', 'fuse', 'cut'))
    profile_pad, traced_pad, hide = (ctx[key] for key in ('profile_pad', 'traced_pad', 'hide'))
    register_ota_parameters(ctx)
    doc.recompute()
    if isinstance(headstocks, dict):
        head_a, head_b = headstocks['A'], headstocks['B']
    else:
        head_a, head_b = headstocks
    side_rot = App.Rotation(App.Vector(1, 0, 0), 90)
    end_rot = App.Rotation(App.Vector(0, 1, 0), App.Vector(0, 0, 1),
                           App.Vector(1, 0, 0), 'ZXY')

    def union(name, parts):
        obj = fuse(name, parts); obj.Refine = False
        return obj

    def subtract(name, base, tools):
        obj = cut(name, base, tools); obj.Refine = False
        if hasattr(obj.Tool, 'Refine'):
            obj.Tool.Refine = False
        return obj

    def mirror(name, source, normal):
        obj = doc.addObject('Part::Mirroring', name)
        obj.Source = source; obj.Normal = App.Vector(*normal)
        obj.Base = App.Vector(0, 0, 0); hide(obj)
        return obj

    def translated_link(name, source, x):
        obj = doc.addObject('App::Link', name)
        obj.setLink(source); obj.LinkTransform = True
        expr(obj, 'LinkPlacement.Base.x', x)
        hide(obj)
        return obj

    def note(obj, text):
        if 'ModellingNote' not in obj.PropertiesList:
            obj.addProperty('App::PropertyString', 'ModellingNote', 'Provenance')
        obj.ModellingNote = text

    def side_pad(name, points, outer_y, depth):
        return profile_pad(name,
            [('100 mm + (' + x + ')', z) for x, z in points],
            ['-100 mm', outer_y, '0 mm'], side_rot, depth)

    def end_pad(name, points, x, depth):
        return profile_pad(name,
            [('100 mm + (' + y + ')', z) for y, z in points],
            [x, '-100 mm', '0 mm'], end_rot, depth)

    floor = P('FloorTop')
    outer_y, inner_y = P('OTASocketOuterY'), P('OTASocketInnerY')
    stake_y = P('OTAStakeY')
    rail_inner_y = P('OTASideRailInnerY')

    # A parallel-sided steel stake with only its small top corners eased.
    xlo = '100 mm - ' + P('OTAStakeWidth') + ' / 2'
    xhi = '100 mm + ' + P('OTAStakeWidth') + ' / 2'
    z0, z1, radius = P('OTAStakeBottom'), P('OTAStakeTop'), P('OTAStakeHeadRadius')
    stake_segments = [
        [(xlo, z0), (xhi, z0)], [(xhi, z0), (xhi, z1 + ' - ' + radius)],
        [(xhi, z1 + ' - ' + radius), (xhi, z1), (xhi + ' - ' + radius, z1)],
        [(xhi + ' - ' + radius, z1), (xlo + ' + ' + radius, z1)],
        [(xlo + ' + ' + radius, z1), (xlo, z1), (xlo, z1 + ' - ' + radius)],
        [(xlo, z1 + ' - ' + radius), (xlo, z0)]]
    stake_master = traced_pad('OTAStakeMaster', stake_segments,
        ['-100 mm', stake_y + ' + ' + P('OTAStakeDepth') + ' / 2', '0 mm'],
        side_rot, P('OTAStakeDepth'))
    note(stake_master, 'Straight rectangular steel stake following 112380 photographs. Section, head easing and height are editable estimates; Model represents the full nine-position OT001C arrangement; the loaded photograph does not independently expose every far-side stake.')

    # A rectangular socket and two thin triangular welded cheeks. The open
    # pocket is a model assembly feature, with explicit untested clearance.
    socket_blank = box('OTASocketBlank', P('OTASocketWidth'), P('OTASocketDepth'),
        P('OTASocketHeight') + ' + 0.02 mm', '-' + P('OTASocketWidth') + ' / 2',
        inner_y, floor + ' - 0.02 mm')
    socket_pocket = box('OTASocketStakePocket', P('OTAStakeWidth') + ' + ' + P('OTAStakeSocketClearance'),
        P('OTAStakeDepth') + ' + ' + P('OTAStakeSocketClearance'),
        P('OTASocketHeight') + ' + 0.2 mm',
        '-(' + P('OTAStakeWidth') + ' + ' + P('OTAStakeSocketClearance') + ') / 2',
        stake_y + ' - (' + P('OTAStakeDepth') + ' + ' + P('OTAStakeSocketClearance') + ') / 2',
        floor + ' + ' + P('OTASocketFloor'))
    socket = subtract('OTASocketOpenCup', socket_blank, [socket_pocket])
    socket_parts = [socket]
    for sign in (-1, 1):
        root_x = P('OTASocketWidth') + ' / 2 - 0.04 mm'
        toe_x = P('OTASocketWidth') + ' / 2 + ' + P('OTAGussetRun')
        points = [(str(sign) + ' * (' + root_x + ')', floor + ' - 0.02 mm'),
                  (str(sign) + ' * (' + toe_x + ')', floor + ' - 0.02 mm'),
                  (str(sign) + ' * (' + root_x + ')', floor + ' + ' + P('OTASocketHeight') + ' * 0.78')]
        socket_parts.append(side_pad('OTASocketGusset' + ('A' if sign < 0 else 'B'),
            points, outer_y, P('OTAGussetThickness')))
    socket_master = union('OTASocketMaster', socket_parts)
    note(socket_master, 'Wide socket and triangular side braces from OT001C and same-wagon empty photograph. Detailed sizes and 0.10 mm total stake clearance are model estimates.')

    # Thin strap drum with end flange, toothed ratchet, through shaft and an
    # open guide plate. Its axis runs along the wagon, as the reference shows.
    drum_y = outer_y + ' - ' + P('OTAWinchFlangeRadius')
    drum_z = floor + ' + 0.30 mm'
    half_length = P('OTAWinchLength') + ' / 2'
    winch_parts = [
        cylinder('OTAWinchDrum', P('OTAWinchRadius'), P('OTAWinchLength'),
                 '-' + half_length, drum_y, drum_z, 'x'),
        cylinder('OTAWinchPlainFlange', P('OTAWinchFlangeRadius'), P('OTAWinchFlangeThickness'),
                 half_length + ' - 0.02 mm', drum_y, drum_z, 'x'),
        cylinder('OTAWinchShaft', '0.13 mm', P('OTAWinchLength') + ' + 0.5 mm',
                 '-' + half_length + ' - 0.25 mm', drum_y, drum_z, 'x'),
        box('OTAWinchFoot', P('OTAWinchLength') + ' + 0.4 mm',
            '(' + drum_y + ') - ' + rail_inner_y + ' + 0.15 mm', '0.16 mm',
            '-' + half_length + ' - 0.2 mm', rail_inner_y, floor + ' - 0.10 mm')]
    teeth = []
    for index in range(24):
        angle = index * math.pi / 12
        rad = P('OTAWinchFlangeRadius') + (' * 0.78' if index % 2 else '')
        teeth.append(('(' + drum_y + ') + (' + rad + ') * %.12g' % math.cos(angle),
                      '(' + drum_z + ') + (' + rad + ') * %.12g' % math.sin(angle)))
    winch_parts.append(end_pad('OTAWinchRatchet', teeth,
        '-' + half_length + ' - ' + P('OTAWinchFlangeThickness') + ' + 0.02 mm',
        P('OTAWinchFlangeThickness')))
    for sign in (-1, 1):
        xx = str(sign) + ' * (' + half_length + ' + 0.08 mm) - 0.1 mm'
        winch_parts.append(box('OTAWinchBearingCheek' + ('A' if sign < 0 else 'B'),
            '0.2 mm', '(' + drum_y + ') - ' + rail_inner_y + ' + 0.15 mm',
            '0.6 mm', xx, rail_inner_y, floor + ' - 0.08 mm'))
    guide = box('OTAWinchGuideBlank', P('OTAWinchGuideWidth'),
        P('OTAWinchGuideDepth'), P('OTAWinchGuideHeight'),
        '-' + P('OTAWinchGuideWidth') + ' / 2',
        '(' + drum_y + ') - 0.40 mm', floor + ' + 0.05 mm')
    guide_hole = box('OTAWinchGuideSlot', P('OTAWinchGuideSlotWidth'), '0.4 mm', '0.25 mm',
        '-' + P('OTAWinchGuideSlotWidth') + ' / 2',
        '(' + drum_y + ') - 0.5 mm', floor + ' + 0.60 mm')
    winch_parts.append(subtract('OTAWinchOpenGuide', guide, [guide_hole]))
    winch_master = union('OTAWinchMaster', winch_parts)
    note(winch_master, 'Photo-led thin strap winch: longitudinal drum, thin flange/ratchet, shaft, cheeks and slotted guide. Dimensions are inferred; this is connected display geometry, not an operable mechanism.')

    rail_bottom = P('StructuralDeckTop') + ' + ' + P('OTASideRailGap')
    rail = box('OTASideRailRight', P('BodyInsideLength') + ' - 0.2 mm',
        outer_y + ' - ' + rail_inner_y, floor + ' - (' + rail_bottom + ')',
        '-' + P('BodyInsideLength') + ' / 2 + 0.1 mm', rail_inner_y, rail_bottom)
    right_furniture_parts, right_stakes, right_sockets, right_winches = [rail], [], [], []
    for index in range(1, 10):
        station = P('OTAStakeX%02d' % index)
        stake = translated_link('OTAStakeRight%02d' % index, stake_master, station)
        socket_instance = translated_link('OTASocketRight%02d' % index, socket_master, station)
        right_stakes.append(stake); right_sockets.append(socket_instance)
        right_furniture_parts.append(socket_instance)
    for index, (station_index, side) in enumerate(WINCH_STATIONS, 1):
        station = P('OTAStakeX%02d' % (station_index + 1)) + ' + ' + str(side) + ' * ' + P('OTAWinchOffset')
        winch = translated_link('OTAWinchRight%02d' % index, winch_master, station)
        right_winches.append(winch); right_furniture_parts.append(winch)
    furniture_right = union('OTASideFurnitureRight', right_furniture_parts)
    furniture_left = mirror('OTASideFurnitureLeft', furniture_right, (0, 1, 0))
    left_stakes = [mirror('OTAStakeLeft%02d' % index, obj, (0, 1, 0))
                   for index, obj in enumerate(right_stakes, 1)]
    left_sockets = [mirror('OTASocketLeft%02d' % index, obj, (0, 1, 0))
                    for index, obj in enumerate(right_sockets, 1)]
    left_winches = [mirror('OTAWinchLeft%02d' % index, obj, (0, 1, 0))
                    for index, obj in enumerate(right_winches, 1)]
    note(furniture_right, 'Connected blue side rail, nine braced sockets and eight thin strap winches. Native source features remain individually editable. Rail seating gap and clearances are model adaptations.')

    # The original lower end is retained below its visible rail joint. The OTA
    # extension is a distinct six-sided panel, with two continuing channels and
    # raised perimeter framing. 2435 is the end body width, not the wider beam.
    end_inner = P('BodyInsideLength') + ' / 2'
    end_outer = '(' + end_inner + ') + ' + P('OTAEndWallThickness')
    end_front = '(' + end_outer + ') + ' + P('OTAEndFrameDepth')
    eh, flat = P('OTAEndWidth') + ' / 2', P('OTAEndTopFlat') + ' / 2'
    retained, end_top, shoulder = P('OCARetainedEndTop'), P('OTAEndTop'), P('OTAEndShoulder')
    end_parts = [box('OTARetainedEndPanel', P('OTAEndWallThickness'), P('OTAEndWidth'),
        retained + ' - ' + P('HeadstockBottom'), end_inner, '-' + eh, P('HeadstockBottom'))]
    extension_outline = [('-' + eh, retained + ' - 0.05 mm'),
                         (eh, retained + ' - 0.05 mm'), (eh, shoulder),
                         (flat, end_top), ('-' + flat, end_top), ('-' + eh, shoulder)]
    end_parts.append(end_pad('OTAEndExtensionPanel', extension_outline,
        end_inner, P('OTAEndWallThickness')))
    joint_z = retained + ' - ' + P('OTAEndJointRailHeight') + ' / 2'
    end_parts.append(box('OTARetainedEndJointRail', P('OTAEndFrameDepth') + ' + 0.04 mm',
        P('OTAEndWidth'), P('OTAEndJointRailHeight'), end_outer + ' - 0.04 mm', '-' + eh, joint_z))
    end_parts.append(box('OTAEndTopCap', P('OTAEndFrameDepth') + ' + 0.04 mm',
        P('OTAEndTopFlat'), P('OTAEndFrameBand'), end_outer + ' - 0.04 mm',
        '-' + flat, end_top + ' - ' + P('OTAEndFrameBand')))
    for sign in (-1, 1):
        tag = 'L' if sign < 0 else 'R'
        corner_y = '-' + eh if sign < 0 else eh + ' - ' + P('OTAEndCornerWidth')
        end_parts.append(box('OTAEndCornerPost' + tag, P('OTAEndFrameDepth') + ' + 0.04 mm',
            P('OTAEndCornerWidth'), shoulder + ' - ' + P('HeadstockBottom'),
            end_outer + ' - 0.04 mm', corner_y, P('HeadstockBottom')))
        # The visible sloping frame follows the panel's original shoulder.
        left_points = [('-' + eh, shoulder), ('-' + flat, end_top),
                       ('-' + flat + ' + ' + P('OTAEndFrameBand'), end_top + ' - ' + P('OTAEndFrameBand')),
                       ('-' + eh + ' + ' + P('OTAEndFrameBand'), shoulder + ' - 0.3 mm')]
        slope = left_points if sign < 0 else [('-(' + y + ')', z) for y, z in reversed(left_points)]
        end_parts.append(end_pad('OTAEndShoulderFrame' + tag, slope,
            end_outer + ' - 0.04 mm', P('OTAEndFrameDepth') + ' + 0.04 mm'))
        centre_y = str(sign) + ' * ' + P('OTAEndIntermediateY')
        lower = floor + ' - 2.2 mm'
        width = P('OTAEndIntermediateWidth')
        leg = P('OTAEndChannelLeg')
        for edge in (0, 1):
            yy = '(' + centre_y + ') - ' + width + ' / 2'
            if edge:
                yy += ' + ' + width + ' - ' + leg
            end_parts.append(box('OTAEndUprightLeg' + tag + str(edge),
                P('OTAEndFrameDepth') + ' + 0.04 mm', leg, end_top + ' - (' + lower + ')',
                end_outer + ' - 0.04 mm', yy, lower))
        end_parts.append(box('OTAEndUprightFace' + tag, leg, width,
            end_top + ' - (' + lower + ')', end_front + ' - ' + leg,
            '(' + centre_y + ') - ' + width + ' / 2', lower))
        # The upper channel is closed by the retained joint rail, the new top
        # cap and its rear panel. Fill only that inaccessible interior for
        # manufacture; retain all visible faces and the open lower channel.
        overlap = P('OTAEndCoreOverlap')
        core_bottom = retained + ' + ' + P('OTAEndJointRailHeight') + ' / 2'
        core_top = end_top + ' - ' + P('OTAEndFrameBand')
        core = box('OTAEndUpperChannelCore' + tag,
            P('OTAEndFrameDepth') + ' - ' + leg + ' + 2 * ' + overlap,
            width + ' - 2 * ' + leg + ' + 2 * ' + overlap,
            '(' + core_top + ') - (' + core_bottom + ') + 2 * ' + overlap,
            end_outer + ' - ' + overlap,
            '(' + centre_y + ') - ' + width + ' / 2 + ' + leg + ' - ' + overlap,
            '(' + core_bottom + ') - ' + overlap)
        core.Label = 'Solid upper channel core ' + tag + ' — manufacturing adaptation'
        note(core, 'Fills the sealed 0.45 by 1.50 mm upper-channel interior between retained joint rail and top cap. This removes an inaccessible print void without changing any visible surface or the open lower channel/toe. Dimensions follow wall, channel, joint and top aliases.')
        end_parts.append(core)
        # Retained OCA sloping toes below the front channel face.
        for edge in (0, 1):
            yy = '(' + centre_y + ') - ' + width + ' / 2'
            if edge:
                yy += ' + ' + width + ' - ' + leg
            toe = [(end_outer + ' - 0.04 mm', '(' + lower + ') - 1.7 mm'),
                   (end_front, lower), (end_front, '(' + lower + ') + 0.1 mm'),
                   (end_outer + ' - 0.04 mm', '(' + lower + ') + 0.1 mm')]
            end_parts.append(side_pad('OTAEndRetainedToe' + tag + str(edge), toe,
                '(' + yy + ') + ' + leg, leg))
    positive_end = union('OTAEndSuperstructureB', end_parts)
    negative_end = mirror('OTAEndSuperstructureA', positive_end, (1, 0, 0))
    ends = []
    for sign, tag, structure, headstock in [(-1, 'A', negative_end, head_a),
                                          (1, 'B', positive_end, head_b)]:
        blank = union('OTAEnd' + tag + 'Blank', [structure, headstock])
        tools = []
        notch_x = end_inner + ' - 0.05 mm' if sign > 0 else '-' + P('FrameLength') + ' / 2 - 0.04 mm'
        tools.append(box('OTAEnd' + tag + 'DeckRelief',
            '(' + P('FrameLength') + ' - ' + P('BodyInsideLength') + ') / 2 + 0.09 mm',
            P('StructuralDeckWidth') + ' + 0.08 mm',
            P('StructuralDeckTop') + ' - ' + P('DeckUnderside') + ' + 0.04 mm',
            notch_x, '-' + P('StructuralDeckWidth') + ' / 2 - 0.04 mm', P('DeckUnderside')))
        relief_depth = '(' + end_front + ') - ' + P('FrameLength') + ' / 2 + 0.1 mm'
        relief_x = P('FrameLength') + ' / 2' if sign > 0 else '-(' + end_front + ') - 0.1 mm'
        for side in (-1, 1):
            cy = str(side) + ' * ' + P('BufferSpacing') + ' / 2'
            tools.append(box('OTAEnd' + tag + 'BufferMountRecess' + str(side).replace('-', 'M'),
                relief_depth, '4.5 mm', '4.1 mm', relief_x,
                '(' + cy + ') - 2.25 mm', P('BufferHeight') + ' - 2.05 mm'))
            drill_x = end_inner + ' - ' + P('BondingLedgeWidth') if sign > 0 else '-(' + end_front + ') - 0.1 mm'
            tools.append(cylinder('OTAEnd' + tag + 'BufferPilot' + str(side).replace('-', 'M'),
                P('BufferPilotDiameter') + ' / 2', P('BondingLedgeWidth') + ' + ' + P('OTAEndWallThickness') + ' + ' + P('OTAEndFrameDepth') + ' + 0.2 mm',
                drill_x, cy, P('BufferHeight'), 'x'))
        tools.append(box('OTAEnd' + tag + 'DrawhookMountRecess', relief_depth,
            '2.4 mm', '2.6 mm', relief_x, '-1.2 mm', P('BufferHeight') + ' - 1.3 mm'))
        result = subtract('OTAEnd' + tag, blank, tools)
        note(result, 'Complete end including original headstock. Lower OCA end and visible joint remain distinct from the OTA extension. Upper end envelope follows OT001C; shoulder/framing sections are photo-led estimates. Local buffer/drawhook recesses expose the original beam plane and are model assembly adaptations.')
        ends.append(result)
    stakes = left_stakes + right_stakes
    sockets = left_sockets + right_sockets
    winches = left_winches + right_winches
    furniture = [furniture_left, furniture_right]
    parts = ends + furniture + stakes
    doc.recompute()
    for obj in parts + sockets + winches + [stake_master, socket_master, winch_master]:
        hide(obj)
    metadata = {
        'prototype': 'OTA 112380, Thames Board blue, Taynuilt 30 August 1987',
        'diagram': 'BR OT001C Issue 1, Lot 4014; exact dimension chain and 16 winches',
        'stake_station_prototype_mm': list(STAKE_STATIONS),
        'stake_count': 18, 'socket_count': 18, 'winch_count': 16,
        'winch_station_prototype_mm': [STAKE_STATIONS[index] + sign * 300 for index, sign in WINCH_STATIONS],
        'model_estimates': 'Stake section/head height, shoulder height, socket/gusset dimensions, winch dimensions and small winch offset are editable inferred sizes. Separate stake clearances and side-rail seating gap are untested model choices.',
        'end_datums': '2435 mm is over end body; 2621 mm is overall across socket furniture; retained headstocks remain 2570 mm wide below the body. Do not equate these widths.',
        'end_join': 'Original OCA lower panel and rail joint retained at 2203/Scale. Two upper channels continue to 3658/Scale. Each printed end includes its original headstock once.',
        'floor': 'No unverified raised bolster beams added. Continuous rails and winch feet stay outside the floor; each wider socket needs its own local OTA floor-edge recess.',
        'part_strategy': 'Two complete ends; two connected blue socket/gusset/winch side assemblies; eighteen separate steel stakes. All native source features and linked instances remain editable.',
        'guide_default_minimum_sections_mm': {'face_width': 0.60, 'slot_width': 0.20,
            'side_strips': 0.20, 'top_bridge': 0.20, 'plate_depth': 0.20,
            'note': 'The guide is 1.00 mm tall, starting 0.05 mm above the floor; its 0.25 mm slot starts at floor+0.60 mm. Small supported relief remains a print-sensitive feature.'},
        'socket_default_walls_mm': {'along_x': 0.30, 'across_y': 0.30, 'cup_bottom': 0.22},
        'upper_end_channel_cores': {
            'count_per_end': 2, 'nominal_interior_section_mm': [0.45, 1.50],
            'native_features': ['OTAEndUpperChannelCoreL', 'OTAEndUpperChannelCoreR'],
            'purpose': 'Manufacturing adaptation: fill the sealed upper interiors between original joint and new cap; visible end surfaces and lower open channels/toes remain unchanged.',
            'parameter_following': 'Wall position, frame depth, channel leg/width, original joint rail and OTA top/cap aliases.'}}
    return {'ends': ends, 'stakes': stakes, 'sockets': sockets, 'winches': winches,
            'side_furniture': furniture, 'parts': parts, 'metadata': metadata,
            'parameters_notes': metadata}
