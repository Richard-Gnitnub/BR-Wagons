"""Native fixed sideframes for the OCA T04 trial.

The supplied PJD1974 Underframe.stl supplies the channel, rib, cleat and
horn/hanger shapes. It is a model reference, not a prototype engineering
drawing. Main wagon datums remain those in the parent Parameters sheet.

Call build_frame_details(globals()) from the T04 builder after its native
feature helpers exist. The function returns [SolebarLeft, SolebarRight].
The returned objects include their FIXED horn plates and hanger brackets.
They contain no mesh, frozen BRep or custom regeneration proxy.
"""


def build_frame_details(ctx):
    import math
    import FreeCAD as App

    required = ('doc', 'sheet', 'parameter', 'P', 'expr', 'profile_pad',
                'traced_pad', 'box', 'cylinder', 'hexnut', 'fuse', 'cut', 'hide')
    missing = [name for name in required if name not in ctx]
    if missing:
        raise ValueError('T04 frame helpers missing: ' + ', '.join(missing))
    doc, sheet = ctx['doc'], ctx['sheet']
    parameter, P, expr = ctx['parameter'], ctx['P'], ctx['expr']
    profile_pad, traced_pad = ctx['profile_pad'], ctx['traced_pad']
    box, cylinder, hexnut = ctx['box'], ctx['cylinder'], ctx['hexnut']
    fuse, cut, hide = ctx['fuse'], ctx['cut'], ctx['hide']

    definitions = [
        ('T04FrameWebInnerY', '15.05 mm', 'T04 running-clearance adaptation; source channel is narrower', False),
        ('T04FrameWebThickness', '0.6 mm', 'Trial printed web; source solid web is not a prototype section dimension', False),
        ('T04FrameFlangeOuterY', '16.6 mm', 'Adapted channel outside; within the 33.727 mm body envelope', False),
        ('T04FrameLipThickness', '0.4 mm', 'FDM adaptation of the source 0.30 mm channel lips', False),
        ('T04FrameDepth', '3.7 mm', 'Depth measured from the supplied model, not the prototype', False),
        ('T04FrameDeepBottom', '=DeckUnderside - T04FrameDepth', 'Source channel depth applied below the T04 deck', True),
        ('T04FrameRaisedBottom', '13.1 mm', 'Axle-bay height adapted for the T04 mechanism', False),
        ('T04FrameReliefHalf', '11.25 mm', 'Axle-bay half-length traced from the supplied model', False),
        ('T04FrameRampRun', '=T04FrameRaisedBottom - T04FrameDeepBottom', 'Preserves approximately 45-degree lower channel transitions', True),
        ('T04FrameRibThickness', '0.4 mm', 'FDM adaptation of source 0.30 mm vertical stiffeners', False),
        ('T04FrameHornUpperHalf', '7.3 mm', 'Source horn-plate outer top offset from the axle', False),
        ('T04FrameHornFootHalf', '3.5 mm', 'Source horn-plate foot offset from the axle', False),
        ('T04FrameHornTop', '10.8 mm', 'Lower fixed W-plate top; places the visible plate behind the spring', False),
        ('T04FrameHornBraceThickness', '0.6 mm', 'Hidden horizontal brace below the carrier; model mechanism addition', False),
        ('T04FrameHornPostInnerX', '12.0 mm', 'Hidden post starts outside the moving links and carrier', False),
        ('T04FrameHornPostWidth', '0.6 mm', 'Slim hidden post; model mechanism addition', False),
        ('T04FrameKeeperThickness', '0.6 mm', 'Trial printed keeper; its top uses HornKeeperTop for roll clearance', False),
        ('T04FrameGuideDepth', '0.2 mm', 'Visible folded-guide relief; source-led outline with trial print depth', False),
        ('T04FrameHangerInnerY', '11.5 mm', 'Fixed brackets sit behind the separate moving link cheeks', False),
        ('T04FrameHangerDepth', '0.7 mm', 'Adapted fixed bracket thickness; outer face at Y12.2', False),
        ('T04FrameHangerTop', '=T04FrameRaisedBottom + 0.4 mm', 'Upper fixed hanger shape remains independent of the lower W plate', True),
        ('T04FrameHangerArmBottom', '14.05 mm', 'Hidden transverse joining arms clear the carrier at full rock', False),
        ('T04FrameHangerArmTop', '=DeckUnderside - T04FrameLipThickness', 'Joins the fixed channel below the top flange', True),
        ('T04FrameLowerPinX', '10.4 mm', 'Source lower link pivot offset from the axle', False),
        ('T04FrameLowerPinZ', '=AxleHeight + SpringTipRise - 2.5 mm * sqrt(3) / 2', 'Matches the moving module: source 2.5 mm pin pitch at 60 degrees', True),
        ('T04FrameCleatWidth', '0.8 mm', 'Short folded cleat width measured from the source model', False),
        ('T04FrameMountOffsetX', '=SideframeMountX', 'Two removable sideframe mounts per side; model mechanism addition', True),
        ('T04FrameMountY', '=SideframeMountY', 'Hidden mount screw centre across the wagon', True),
        ('T04FrameMountLength', '5.2 mm', 'Mount boss length along the wagon', False),
        ('T04FrameMountWidth', '4.4 mm', 'Mount boss reaches Y15.3 to overlap the channel web', False),
        ('T04FrameMountBottom', '=SideframeMountBottom', 'Hidden boss lower face; upper face meets DeckUnderside', True),
        ('T04FrameMountHole', '=HolderScrewClearance', 'M1.6 mounting screw clearance; hand-finish for the printed fit', True),
        ('T04FrameMountNutAF', '=HolderNutAF', 'Trial captive pocket for the mounting M1.6 nut', True),
        ('T04FrameMountNutBottom', '=SideframeNutBottom', 'Inboard nut-entry pocket lower face', True),
        ('T04FrameMountNutDepth', '=SideframeNutDepth', 'Nut pocket reaches Z13.9; model mechanism addition', True),
        ('T04FrameMountNutEntryWidth', '=NutEntryWidth', 'Inboard entry clears the hexagon across its X corners', True),
    ]
    known = ctx.get('rows', {})
    for alias, value, note, formula in definitions:
        if alias not in known:
            parameter(alias, value, note, formula)
    doc.recompute()

    def value(expression):
        result = sheet.evalExpression(expression)
        return float(result.Value if hasattr(result, 'Value') else result)

    # The W plates now sit behind the leaves. Their upper connection deliberately
    # routes outside the axle mechanism instead of following the channel web.
    if value(P('HornOpening')) < 5.6 - 1e-6:
        raise ValueError('T04 requires HornOpening >= 5.6 mm.')
    if value(P('HornKeeperTop')) > 2.9 + 1e-6:
        raise ValueError('T04 requires HornKeeperTop <= 2.9 mm for rocking clearance.')

    def mm(number):
        return f'{number:.8g} mm' if isinstance(number, (int, float)) else number

    def plus_x(x):
        return '100 mm + (' + mm(x) + ')'

    side_rotation = App.Rotation(App.Vector(1, 0, 0), 90)
    end_rotation = App.Rotation(App.Vector(0, 1, 0), App.Vector(0, 0, 1),
                                App.Vector(1, 0, 0), 'ZXY')
    web_inner = P('T04FrameWebInnerY')
    web_outer = web_inner + ' + ' + P('T04FrameWebThickness')
    flange_outer = P('T04FrameFlangeOuterY')
    flange_depth = flange_outer + ' - (' + web_inner + ')'
    top = P('DeckUnderside')
    lip = P('T04FrameLipThickness')
    inner_top = top + ' - ' + lip
    deep = P('T04FrameDeepBottom')
    raised = P('T04FrameRaisedBottom')
    half = P('T04FrameReliefHalf')
    ramp = P('T04FrameRampRun')
    start = '-' + P('FrameLength') + '/2 + ' + P('HeadstockThickness') + ' + ' + P('FrameJointGap')
    end = P('FrameLength') + '/2 - ' + P('HeadstockThickness') + ' - ' + P('FrameJointGap')
    pieces = []

    def side_pad(name, points, centre='0 mm', outer=None, depth=None):
        return profile_pad('T04Frame' + name,
                           [(plus_x(x), mm(z)) for x, z in points],
                           ['(' + centre + ') - 100 mm', outer or web_outer, '0 mm'],
                           side_rotation, depth or P('T04FrameWebThickness'))

    # A true open channel: recessed vertical web and separate top/lower lips.
    lower = [(start, deep)]
    for sign in (-1, 1):
        centre = str(sign) + ' * ' + P('Wheelbase') + '/2'
        lower.extend([
            ('(' + centre + ') - ' + half + ' - ' + ramp, deep),
            ('(' + centre + ') - ' + half, raised),
            ('(' + centre + ') + ' + half, raised),
            ('(' + centre + ') + ' + half + ' + ' + ramp, deep),
        ])
    lower.append((end, deep))
    pieces.append(side_pad('ChannelWeb', lower + [(end, top), (start, top)]))
    pieces.append(side_pad('TopFlange', [(start, inner_top), (end, inner_top),
                                       (end, top), (start, top)],
                           outer=flange_outer, depth=flange_depth))
    lower_lip = lower + [(x, '(' + z + ') + ' + lip) for x, z in reversed(lower)]
    pieces.append(side_pad('LowerFlange', lower_lip, outer=flange_outer, depth=flange_depth))

    # Source ribs occupy the open channel. Axle-local positions follow the
    # wheelbase; the intermediate positions retain the uploaded model's layout.
    ribs = [(mm(x), deep) for x in (-19.35, -8.35, 0, 8.35, 19.35)]
    for sign in (-1, 1):
        centre = str(sign) + ' * ' + P('Wheelbase') + '/2'
        for local in (-16.62426, 16.62426):
            ribs.append(('(' + centre + ') + ' + mm(local), deep))
        for local in (-8.55, -1.85, 1.85, 8.55):
            ribs.append(('(' + centre + ') + ' + mm(local), raised))
    for index, (x, bottom) in enumerate(ribs):
        x0 = '(' + x + ') - ' + P('T04FrameRibThickness') + '/2'
        x1 = '(' + x + ') + ' + P('T04FrameRibThickness') + '/2'
        pieces.append(side_pad('VerticalRib' + str(index + 1),
                               [(x0, '(' + bottom + ') + ' + lip),
                                (x1, '(' + bottom + ') + ' + lip),
                                (x1, inner_top), (x0, inner_top)],
                               outer=flange_outer,
                               depth=flange_outer + ' - (' + web_outer + ') + 0.2 mm'))

    # Chevron stiffeners above each change in channel depth.
    for axle_sign in (-1, 1):
        centre = str(axle_sign) + ' * ' + P('Wheelbase') + '/2'
        for end_sign in (-1, 1):
            label = ('A' if axle_sign < 0 else 'B') + ('M' if end_sign < 0 else 'P')
            x0 = half
            x1 = half + ' + (' + inner_top + ') - (' + raised + ' + ' + lip + ')'
            width = P('T04FrameRibThickness')
            raw = [(x0 + ' - ' + width + '/2', raised + ' + ' + lip),
                   (x1 + ' - ' + width + '/2', inner_top),
                   (x1 + ' + ' + width + '/2', inner_top),
                   (x0 + ' + ' + width + '/2', raised + ' + ' + lip)]
            points = [(str(end_sign) + ' * (' + x + ')', z) for x, z in raw]
            pieces.append(side_pad('Chevron' + label, points, centre,
                                   outer=flange_outer,
                                   depth=flange_outer + ' - (' + web_outer + ') + 0.2 mm'))

    # Small folded cleats: five-point source cross-section, not plain blocks.
    cleats = [mm(x) for x in (-22.25, -16.75, 0, 16.75, 22.25)]
    cleats += ['-' + P('FrameLength') + '/2 + 3.27 mm',
               P('FrameLength') + '/2 - 3.27 mm',
               '-' + P('Wheelbase') + '/2 - 2.95 mm',
               P('Wheelbase') + '/2 + 2.95 mm']
    cleat_section = [
        (web_outer, top + ' - 1.5 mm'),
        (web_outer + ' + 0.3 mm', top + ' - 1.5 mm'),
        (flange_outer, top + ' - 0.8 mm'),
        (flange_outer, inner_top),
        (web_outer, inner_top),
    ]
    for index, x in enumerate(cleats):
        pieces.append(profile_pad('T04FrameFoldedCleat' + str(index + 1),
                                  [(plus_x(y), z) for y, z in cleat_section],
                                  ['(' + x + ') - ' + P('T04FrameCleatWidth') + '/2', '-100 mm', '0 mm'],
                                  end_rotation, P('T04FrameCleatWidth')))

    # Fixed W/horn plates. The supplied model's +/-7.3 to +/-3.5 outline is
    # retained below the spring; its centre opening and keeper are adaptations.
    for axle_sign in (-1, 1):
        centre = str(axle_sign) + ' * ' + P('Wheelbase') + '/2'
        axle_label = 'A' if axle_sign < 0 else 'B'
        horn_outer = P('HornRearY') + ' + ' + P('HornPlateDepth')
        horn_depth = P('HornPlateDepth')
        keeper_bottom = P('HornKeeperTop') + ' - ' + P('T04FrameKeeperThickness')
        for end_sign in (-1, 1):
            label = axle_label + ('M' if end_sign < 0 else 'P')
            horn = [(P('HornOpening') + '/2', P('T04FrameHornTop')),
                    (P('T04FrameHornUpperHalf'), P('T04FrameHornTop')),
                    (P('T04FrameHornFootHalf'), keeper_bottom),
                    (P('HornOpening') + '/2', keeper_bottom)]
            pieces.append(side_pad('FixedHorn' + label,
                                   [(str(end_sign) + ' * (' + x + ')', z) for x, z in horn],
                                   centre, horn_outer, horn_depth))
            brace_bottom = P('T04FrameHornTop') + ' - ' + P('T04FrameHornBraceThickness')
            post_inner = P('T04FrameHornPostInnerX')
            post_outer = post_inner + ' + ' + P('T04FrameHornPostWidth')
            brace = [(P('T04FrameHornUpperHalf') + ' - 0.7 mm', brace_bottom),
                     (post_outer, brace_bottom), (post_outer, P('T04FrameHornTop')),
                     (P('T04FrameHornUpperHalf') + ' - 0.7 mm', P('T04FrameHornTop'))]
            pieces.append(side_pad('HiddenHornBrace' + label,
                                   [(str(end_sign) + ' * (' + x + ')', z) for x, z in brace],
                                   centre, horn_outer, horn_depth))
            post = [(post_inner, brace_bottom), (post_outer, brace_bottom),
                    (post_outer, P('T04FrameHangerArmTop')),
                    (post_inner, P('T04FrameHangerArmTop'))]
            pieces.append(side_pad('HiddenHornPost' + label,
                                   [(str(end_sign) + ' * (' + x + ')', z) for x, z in post],
                                   centre, horn_outer, horn_depth))
            horn_arm = [(post_inner, P('HornRearY')), (post_outer, P('HornRearY')),
                        (post_outer, web_outer), (post_inner, web_outer)]
            pieces.append(profile_pad('T04FrameTransverseHornArm' + label,
                                      [(plus_x(str(end_sign) + ' * (' + x + ')'), plus_x(y)) for x, y in horn_arm],
                                      ['(' + centre + ') - 100 mm', '-100 mm', P('T04FrameHangerArmBottom')],
                                      App.Rotation(), P('T04FrameHangerArmTop') + ' - ' + P('T04FrameHangerArmBottom')))
            guide = [(P('HornOpening') + '/2', P('AxleHeight') + ' - 1.2 mm'),
                     (P('HornOpening') + '/2 + 0.35 mm', P('AxleHeight') + ' - 1.0 mm'),
                     (P('HornOpening') + '/2 + 0.35 mm', P('AxleHeight') + ' + 1.0 mm'),
                     (P('HornOpening') + '/2', P('AxleHeight') + ' + 1.2 mm')]
            pieces.append(side_pad('FoldedHornGuide' + label,
                                   [(str(end_sign) + ' * (' + x + ')', z) for x, z in guide],
                                   centre, horn_outer + ' + ' + P('T04FrameGuideDepth'),
                                   P('T04FrameGuideDepth') + ' + 0.05 mm'))

            # The fixed descending bracket uses the source's stepped toe.
            # Its hidden neck/arm locates it inboard of the moving link pair.
            pin_z = P('T04FrameLowerPinZ')
            bracket = [(10.95, P('T04FrameHangerTop')),
                       (13.05, deep), (11.45, pin_z + ' - 0.5134 mm'),
                       (9.45, pin_z + ' - 0.5134 mm'),
                       (9.45, pin_z + ' + 0.6866 mm'),
                       (10.95, pin_z + ' + 0.6866 mm')]
            fixed_outer = P('T04FrameHangerInnerY') + ' + ' + P('T04FrameHangerDepth')
            pieces.append(side_pad('FixedHanger' + label,
                                   [(mm(end_sign * x), z) for x, z in bracket],
                                   centre, fixed_outer, P('T04FrameHangerDepth')))
            neck = [(10.95, P('T04FrameHangerTop') + ' - 0.7 mm'),
                    (12.6, P('T04FrameHangerTop') + ' - 0.7 mm'),
                    (12.6, P('T04FrameHangerArmTop')),
                    (10.95, P('T04FrameHangerArmTop'))]
            pieces.append(side_pad('HangerNeck' + label,
                                   [(mm(end_sign * x), z) for x, z in neck],
                                   centre, fixed_outer, P('T04FrameHangerDepth')))
            # Keep the transverse arm beyond the moving links during a vertical
            # sideframe drop, as well as in the assembled position.
            arm = [(end_sign * 12.0, P('T04FrameHangerInnerY')),
                   (end_sign * 12.6, P('T04FrameHangerInnerY')),
                   (end_sign * 12.6, web_outer), (end_sign * 12.0, web_outer)]
            pieces.append(profile_pad('T04FrameTransverseHangerArm' + label,
                                      [(plus_x(x), plus_x(y)) for x, y in arm],
                                      ['(' + centre + ') - 100 mm', '-100 mm', P('T04FrameHangerArmBottom')],
                                      App.Rotation(), P('T04FrameHangerArmTop') + ' - ' + P('T04FrameHangerArmBottom')))
            pieces.append(cylinder('T04FrameFixedPivotBoss' + label, '0.38 mm', '0.25 mm',
                                   '(' + centre + ') + ' + str(end_sign) + ' * ' + P('T04FrameLowerPinX'),
                                   fixed_outer + ' - 0.1 mm', pin_z, 'y'))

        pieces.append(side_pad('FixedKeeper' + axle_label,
                               [('-' + P('T04FrameHornFootHalf'), keeper_bottom),
                                (P('T04FrameHornFootHalf'), keeper_bottom),
                                (P('T04FrameHornFootHalf'), P('HornKeeperTop')),
                                ('-' + P('T04FrameHornFootHalf'), P('HornKeeperTop'))],
                               centre, horn_outer, horn_depth))

    # Removable sideframe mounts. Their inboard nut entries remain accessible
    # when the sideframes are dropped; these are hidden model mechanism parts.
    for sign in (-1, 1):
        label = 'M' if sign < 0 else 'P'
        mount_x = str(sign) + ' * ' + P('T04FrameMountOffsetX')
        mount_y = P('T04FrameMountY')
        mount_depth = P('T04FrameMountWidth')
        mount_outer = mount_y + ' + ' + mount_depth + '/2'
        mount_inner = mount_y + ' - ' + mount_depth + '/2'
        mount_half = P('T04FrameMountLength') + '/2'
        mount = side_pad('MountBossBlank' + label,
                         [('-' + mount_half, P('T04FrameMountBottom')),
                          (mount_half, P('T04FrameMountBottom')),
                          (mount_half, top), ('-' + mount_half, top)],
                         mount_x, mount_outer, mount_depth)
        hole = cylinder('T04FrameMountThroughHole' + label, P('T04FrameMountHole') + '/2',
                        top + ' - ' + P('T04FrameMountBottom') + ' + 0.2 mm',
                        mount_x, mount_y, P('T04FrameMountBottom') + ' - 0.1 mm')
        nut = hexnut('T04FrameMountNutPocket' + label, mount_x, mount_y,
                     P('T04FrameMountNutBottom'), P('T04FrameMountNutDepth'),
                     P('T04FrameMountNutAF'))
        nut.Placement.Rotation = App.Rotation()
        entry = box('T04FrameMountNutEntry' + label, P('T04FrameMountNutEntryWidth'),
                    mount_depth + '/2 + 0.1 mm', P('T04FrameMountNutDepth'),
                    '(' + mount_x + ') - ' + P('T04FrameMountNutEntryWidth') + '/2',
                    mount_inner + ' - 0.1 mm', P('T04FrameMountNutBottom'))
        pieces.append(cut('T04FrameMountBoss' + label, mount, [hole, nut, entry]))

    # The uploaded frame has a small oval plate near one end. No unreadable
    # lettering is invented. Four native cubic curves form its smooth outline.
    k = 0.5522847498
    a, b = 1.65, 0.85
    oval = [[(a, 0), (a, k*b), (k*a, b), (0, b)],
            [(0, b), (-k*a, b), (-a, k*b), (-a, 0)],
            [(-a, 0), (-a, -k*b), (-k*a, -b), (0, -b)],
            [(0, -b), (k*a, -b), (a, -k*b), (a, 0)]]
    oval_segments = [[(plus_x(x), top + ' - 1.85 mm + ' + mm(z)) for x, z in segment]
                     for segment in oval]
    pieces.append(traced_pad('T04FrameOvalPlate', oval_segments,
                             [P('FrameLength') + '/2 - 8.72 mm - 100 mm',
                              web_outer + ' + 0.25 mm', '0 mm'],
                             side_rotation, '0.30 mm'))

    right = fuse('SolebarRight', pieces)
    right.Label = '05 Fixed channel sideframe — right; source-led native detail'
    right.addProperty('App::PropertyString', 'ShapeReference', 'Provenance')
    right.ShapeReference = 'User-supplied PJD1974 Underframe.stl: channel, ribs, cleats, horn and hanger silhouettes.'
    right.addProperty('App::PropertyString', 'ModelAdaptations', 'Provenance')
    right.ModelAdaptations = ('Channel width, 0.4 mm lips/ribs, 5.6 mm horn opening and lowered keeper '
                              'accommodate T04 printing and the rocker. Hidden horn braces, outer posts, '
                              'transverse arms and two captive-nut mounting bosses per side are model '
                              'mechanism additions, not claims about the prototype frame.')
    across_y = doc.addObject('Part::Mirroring', 'T04FrameLeftMirrorY')
    across_y.Source = right
    across_y.Normal = App.Vector(0, 1, 0)
    across_y.Base = App.Vector(0, 0, 0)
    left = doc.addObject('Part::Mirroring', 'SolebarLeft')
    left.Source = across_y
    left.Normal = App.Vector(1, 0, 0)
    left.Base = App.Vector(0, 0, 0)
    left.Label = '05 Fixed channel sideframe — left; rotated counterpart'
    hide(across_y)
    doc.recompute()
    for part in (left, right):
        if part.Shape.isNull() or not part.Shape.isValid() or len(part.Shape.Solids) != 1:
            raise ValueError('T04 frame must form one valid fused solid: ' + part.Name)
        hide(part)
    return [left, right]
