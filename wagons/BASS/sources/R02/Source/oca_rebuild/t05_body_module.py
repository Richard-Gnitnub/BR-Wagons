"""Native OCA-derived Bass R02 closed body with photograph-led side relief.

The loading aperture dimensions locate the stanchion bays. They are deliberately
separate from the closed door leaf extents and the source-led physical post size.
All outputs are native FreeCAD features; no source mesh is imported into the CAD.
"""

SIDE_PARAMETER_OVERRIDES = (
    'BodyInsideWidth', 'DoorWallThickness', 'BodySkinOuterY',
    'BodySideProjection', 'BodyHingeProjection')


def register_body_parameters(ctx):
    parameter, rows = ctx['parameter'], ctx['rows']
    def add(alias, value, note, formula=False):
        if alias not in rows:
            parameter(alias, value, note, formula)
        elif alias in SIDE_PARAMETER_OVERRIDES:
            row = rows[alias]
            ctx['sheet'].set('B' + str(row), str(value))
            ctx['sheet'].set('C' + str(row), note)
    add('PrototypeBodyInsideWidth', '2435 mm', 'BR OC001A: width between closed doors')
    add('PrototypeStanchionInsideWidth', '2339 mm', 'BR OC001A: width between inward stanchion faces')
    add('PrototypeBodyInsideLength', '10438 mm', 'BR OC001A: inside length')
    add('PrototypeBodyTop', '2203 mm', 'BR OC001A: top rail height above rail')
    add('PrototypeDoorApertureOuter', '3595 mm', 'BR OC001A: each outer loading aperture; not closed leaf width')
    add('PrototypeDoorApertureMiddle', '2718 mm', 'BR OC001A: middle loading aperture; not closed leaf width')
    add('BodyOverallWidth', '=PrototypeBodyWidth / Scale', 'Maximum body and side-rail envelope', True)
    add('BodyInsideWidth', '=PrototypeBodyInsideWidth / Scale', 'Prototype nominal inner sheet datum; the model wall thickens inward from a separately estimated outer sheet datum', True)
    add('BodyStanchionInsideWidth', '=PrototypeStanchionInsideWidth / Scale', 'Inward post faces', True)
    add('BodyInsideLength', '=PrototypeBodyInsideLength / Scale', 'Inside end-wall faces above the floor', True)
    add('BodyTop', '=PrototypeBodyTop / Scale', 'Top of body rail, including all connected fittings', True)
    add('BodyDoorApertureOuter', '=PrototypeDoorApertureOuter / Scale', 'Drawing outer aperture datum', True)
    add('BodyDoorApertureMiddle', '=PrototypeDoorApertureMiddle / Scale', 'Drawing middle aperture datum', True)
    add('BodyStanchionBayWidth', '=(BodyInsideLength - 2 * BodyDoorApertureOuter - BodyDoorApertureMiddle) / 2', 'Drawing space between aperture dimension lines; not physical post width', True)
    add('BodyStanchionCentreX', '=(BodyDoorApertureMiddle + BodyStanchionBayWidth) / 2', 'Centres of the two post bays on each side', True)
    add('BodyStanchionWidth', '1.5 mm', 'Physical narrow post width from supplied mesh; editable source-led detail')
    add('BodyStanchionInnerY', '=BodyStanchionInsideWidth / 2', 'Positive side inward post face', True)
    add('BodyDoorSeam', '0.08 mm', 'Model assembly seam at each closed leaf end')
    add('DoorWallThickness', '0.5 mm', 'Model adaptation: door skin thickens inward; exterior sheet datum remains fixed')
    add('EndWallThickness', '0.6 mm', 'Model adaptation: end wall thickness')
    add('BodyDoorBottom', '=FloorTop - 0.4 mm', 'Source-led lower door rail datum', True)
    add('BodySheetAllowance', '0.10 mm', 'Estimated 7.62 mm prototype-equivalent sheet allowance; not a measured steel gauge')
    add('BodySkinOuterY', '=BodyInsideWidth / 2 + BodySheetAllowance', 'Outward sheet datum independent of manufacturing wall thickness', True)
    add('BodyPrintedInnerY', '=BodySkinOuterY - DoorWallThickness', 'Inward face of resin wall; narrower than prototype nominal interior', True)
    add('BodySideProjection', '=BodyOverallWidth / 2 - BodySkinOuterY', 'Full exterior channel/rail depth within drawing maximum width', True)
    add('BodyFloorRebateTop', '=FloorTop + 0.05 mm', 'Local inward-wall rebate clears the preserved floor and retains its 0.10 mm edge clearance', True)
    add('BodyTopRailFold', '0.30 mm', 'Model thickness of photographed folded top rail; exact steel section unmeasured')
    add('BodyTopRailHeight', '1.6 mm', 'Source side top rail height')
    add('BodyLowerRailHeight', '0.8 mm', 'Source lower door rail height')
    add('BodyRailRadius', '0.1 mm', 'Source top rail corner radius; native curved sketch')
    add('BodyRibWidth', '1.6 mm', 'Source open channel overall width along wagon')
    add('BodyRibLeg', '0.3 mm', 'Source open channel leg thickness')
    add('BodyRibTopChamfer', '0.40 mm', 'Photo-led mitred upper channel tips; drop and run are estimated')
    add('BodyEdgeRibInset', '2.25 mm', 'Source-led channel centre inset; closed leaf adapted to drawing')
    add('BodyPostFlange', '0.3 mm', 'Model/source-led narrow channel flange thickness')
    add('BodyPostWeb', '0.5 mm', 'Model connecting web thickness')
    add('BodyHingeWidth', '1 mm', 'Source lower hinge/strap silhouette width; non-working detail')
    add('BodyHingeDrop', '1.7 mm', 'Source-led hinge relief below lower door edge')
    add('BodyHingeHeight', '3 mm', 'Source hinge/strap visible height')
    add('BodyHingeProjection', '=BodySideProjection - 0.02 mm', 'Upper hinge strap projection from outer sheet to accepted outer tail face', True)
    add('BodyHingeBarrelDiameter', '0.65 mm', 'Visible OCA family-photo hinge eye/barrel interpretation, adjusted for resin; not an exact measured dimension')
    add('BodyHingePinDiameter', '0.32 mm', 'Visible hinge pin interpretation, adjusted for resin; non-working detail, not an exact measured dimension')
    add('BodyHingePivotRise', '1.05 mm', 'Estimated upper hinge pivot height above lower door edge')
    add('BodyCatchCollarDiameter', '0.84 mm', 'RAIB Fig 4 collar form; inferred model diameter')
    add('BodyCatchPinDiameter', '0.45 mm', 'RAIB Fig 4 upper securing pin; inferred model diameter')
    add('BodyCatchCutback', '1.2 mm', 'Source/photo-led interruption in the outer top rail at each pin')
    add('BodyCatchProjection', '=BodySideProjection * 0.94', 'Pin relief kept within overall width', True)
    add('BodyChainMajor', '0.60 mm', 'Oval chain relief overall length; practical model estimate')
    add('BodyChainMinor', '0.36 mm', 'Oval chain relief overall width; practical model estimate')
    add('BodyChainStock', '0.12 mm', 'Supported embossed chain border; requires resin detail coupon, not a free chain')
    add('BodyChainRelief', '0.18 mm', 'Supported chain extrusion depth, including 0.03 mm embedding')
    add('BodyReceiverWidth', '2.10 mm', 'Estimated lower post receiver face width from OCA family photograph')
    add('BodyReceiverHeight', '1.30 mm', 'Estimated lower post receiver face height; preserved post station and inner interfaces')
    add('BodyReceiverDrop', '1.20 mm', 'Estimated receiver centre below floor')
    add('BodyReceiverFixingDiameter', '0.28 mm', 'Non-working visible fixing-head relief; model estimate')
    add('BodyEndUprightY', '6.15 mm', 'Supplied mesh end upright centre; source-led detail')
    add('BodyEndUprightWidth', '2.1 mm', 'Supplied mesh end upright channel width')
    add('BodyEndUprightLeg', '0.3 mm', 'Source end upright channel legs')
    add('BodyEndProjection', '0.75 mm', 'End stiffener projection; source form compressed for model')
    add('BodyEndTopRailHeight', '0.7 mm', 'Source end top rail height')
    add('BodyEndCornerWidth', '2.5 mm', 'Source-led end corner post width across wagon')
    add('BodyEndToeHeight', '1.7 mm', 'Source sloping end upright toe height')
    add('BodyMiddleLeafWidth', '=2 * (BodyStanchionCentreX - BodyStanchionWidth / 2 - BodyDoorSeam)', 'Physical closed middle leaf; distinct from loading aperture', True)
    add('BodyOuterLeafWidth', '=BodyInsideLength / 2 - BodyStanchionCentreX - BodyStanchionWidth / 2 - 2 * BodyDoorSeam', 'Physical closed outer leaf', True)


def build_body(ctx, doors_only=False):
    """Return six closed doors, four posts and two headstock-integrated ends."""
    App, doc = ctx['App'], ctx['doc']
    P, expr = ctx['P'], ctx['expr']
    box, cylinder = ctx['box'], ctx['cylinder']
    fuse, cut, hide = ctx['fuse'], ctx['cut'], ctx['hide']
    profile_pad, traced_pad = ctx['profile_pad'], ctx['traced_pad']
    side_rotation = App.Rotation(App.Vector(1, 0, 0), 90)
    end_rotation = App.Rotation(App.Vector(0, 1, 0), App.Vector(0, 0, 1),
                                App.Vector(1, 0, 0), 'ZXY')

    def final_fuse(name, shapes):
        obj = fuse(name, shapes)
        obj.Refine = False
        return obj

    def mirror(name, source, axis):
        obj = doc.addObject('Part::Mirroring', name)
        obj.Source = source
        obj.Normal = App.Vector(*axis)
        obj.Base = App.Vector(0, 0, 0)
        hide(obj)
        return obj

    def add_note(obj, note):
        if 'ModellingNote' not in obj.PropertiesList:
            obj.addProperty('App::PropertyString', 'ModellingNote', 'Reference')
        obj.ModellingNote = note
        return obj

    def side_profile(name, points, outer, depth):
        return profile_pad(name,
            [('100 mm + (' + x + ')', z) for x, z in points],
            ['-100 mm', outer, '0 mm'], side_rotation, depth)

    def yz_profile(name, points, x, width):
        return profile_pad(name,
            [('100 mm + (' + y + ')', z) for y, z in points],
            [x, '-100 mm', '0 mm'], end_rotation, width)

    def rail(name, x, length, y0, y1, z0, z1, radius):
        """Source rounded upper corners, constrained native spline outline."""
        lo, hi = '100 mm + (' + y0 + ')', '100 mm + (' + y1 + ')'
        hm, lm = '(' + hi + ') - (' + radius + ')', '(' + lo + ') + (' + radius + ')'
        zm = '(' + z1 + ') - (' + radius + ')'
        segs = [[(lo, z0), (hi, z0)], [(hi, z0), (hi, zm)],
                [(hi, zm), (hi, z1), (hm, z1)], [(hm, z1), (lm, z1)],
                [(lm, z1), (lo, z1), (lo, zm)], [(lo, zm), (lo, z0)]]
        return traced_pad(name, segs, [x, '-100 mm', '0 mm'],
                          end_rotation, length)

    skin_y = P('BodySkinOuterY')
    maximum_y = P('BodyOverallWidth') + ' / 2'
    door_bottom, top = P('BodyDoorBottom'), P('BodyTop')
    seam = P('BodyDoorSeam')
    post = P('BodyStanchionCentreX')
    post_half = P('BodyStanchionWidth') + ' / 2'

    def make_door(name, start, width):
        end = '(' + start + ') + (' + width + ')'
        skin = box(name + 'SkinBlank', width, P('DoorWallThickness'),
            top + ' - ' + door_bottom, start, P('BodyPrintedInnerY'), door_bottom)
        # Preserve the accepted lift-out floor. The rebate lies within the
        # continuous lower rail; it does not leave a free 0.10 mm wall edge.
        rebate = box(name + 'FloorRebate', '(' + width + ') + 0.04 mm',
            P('BodyInsideWidth') + ' / 2 - ' + P('BodyPrintedInnerY') + ' + 0.02 mm',
            P('BodyFloorRebateTop') + ' - ' + door_bottom + ' + 0.02 mm',
            '(' + start + ') - 0.02 mm', P('BodyPrintedInnerY') + ' - 0.02 mm',
            door_bottom + ' - 0.02 mm')
        skin = cut(name + 'Skin', skin, [rebate])
        skin.Refine = False
        parts = [skin]
        # Folded L section: broad outer skirt and horizontal top return, with
        # the underside cavity left open. The envelope and 1.6 mm height stay.
        lo = '100 mm + ' + P('BodyPrintedInnerY')
        hi = '100 mm + ' + maximum_y
        fold = P('BodyTopRailFold')
        radius = P('BodyRailRadius')
        zbase = top + ' - ' + P('BodyTopRailHeight')
        segs = [
            [(lo, top + ' - ' + fold), ('(' + hi + ') - ' + fold, top + ' - ' + fold)],
            [('(' + hi + ') - ' + fold, top + ' - ' + fold), ('(' + hi + ') - ' + fold, zbase)],
            [('(' + hi + ') - ' + fold, zbase), (hi, zbase)],
            [(hi, zbase), (hi, top + ' - ' + radius)],
            [(hi, top + ' - ' + radius), (hi, top), ('(' + hi + ') - ' + radius, top)],
            [('(' + hi + ') - ' + radius, top), ('(' + lo + ') + ' + radius, top)],
            [('(' + lo + ') + ' + radius, top), (lo, top), (lo, top + ' - ' + radius)],
            [(lo, top + ' - ' + radius), (lo, top + ' - ' + fold)]]
        top_rail = traced_pad(name + 'TopRail', segs,
            [start, '-100 mm', '0 mm'], end_rotation, width)
        corner_tools = []
        for edge, xx in [('A', '(' + start + ') - 0.02 mm'),
                         ('B', '(' + end + ') - ' + P('BodyCatchCutback'))]:
            corner_tools.append(box(name + 'RailCornerCut' + edge,
                P('BodyCatchCutback') + ' + 0.02 mm', P('BodySideProjection') + ' + 0.1 mm',
                P('BodyTopRailHeight') + ' + 0.04 mm', xx, skin_y + ' + 0.02 mm',
                top + ' - ' + P('BodyTopRailHeight') + ' - 0.02 mm'))
        top_rail = cut(name + 'InterruptedTopRail', top_rail, corner_tools)
        top_rail.Refine = False
        parts.append(top_rail)
        parts.append(rail(name + 'LowerRail', start, width,
            skin_y + ' - 0.04 mm', maximum_y,
            door_bottom, door_bottom + ' + ' + P('BodyLowerRailHeight'), '0.05 mm'))
        centres = ['(' + start + ') + ' + P('BodyEdgeRibInset'),
                   '(' + start + ') + (' + width + ') / 2',
                   '(' + end + ') - ' + P('BodyEdgeRibInset')]
        for index, centre in enumerate(centres, 1):
            tag = name + 'Rib' + str(index)
            for side in (0, 1):
                xx = '(' + centre + ') - ' + P('BodyRibWidth') + ' / 2'
                if side:
                    xx += ' + ' + P('BodyRibWidth') + ' - ' + P('BodyRibLeg')
                zlow_leg = door_bottom + ' + 0.6 mm'
                zhigh_leg = top + ' - ' + P('BodyTopRailHeight') + ' + 0.2 mm'
                chamfer = P('BodyRibTopChamfer')
                leg_profile = [(skin_y + ' - 0.04 mm', zlow_leg),
                    (maximum_y, zlow_leg), (maximum_y, zhigh_leg + ' - ' + chamfer),
                    (maximum_y + ' - ' + chamfer, zhigh_leg),
                    (skin_y + ' - 0.04 mm', zhigh_leg)]
                parts.append(yz_profile(tag + ('LegA' if side == 0 else 'LegB'),
                    leg_profile, xx, P('BodyRibLeg')))
            # Photo-led rounded link and visible eye/pin, not a working hinge.
            # The thin lower strap still clears the inherited solebar flange.
            lower_y = maximum_y + ' - 0.20 mm'
            outer_y = skin_y + ' + ' + P('BodyHingeProjection')
            upper_y = skin_y + ' - 0.04 mm'
            zlow = door_bottom + ' - ' + P('BodyHingeDrop')
            zhi = '(' + zlow + ') + ' + P('BodyHingeHeight')
            half_h = P('BodyHingeWidth') + ' / 2'
            xleft = '100 mm + (' + centre + ') - ' + half_h
            xright = '100 mm + (' + centre + ') + ' + half_h
            xc = '100 mm + (' + centre + ')'
            segs = [[(xleft, '(' + zlow + ') + ' + half_h), (xleft, '(' + zhi + ') - ' + half_h)],
                    [(xleft, '(' + zhi + ') - ' + half_h), (xleft, zhi), (xc, zhi)],
                    [(xc, zhi), (xright, zhi), (xright, '(' + zhi + ') - ' + half_h)],
                    [(xright, '(' + zhi + ') - ' + half_h), (xright, '(' + zlow + ') + ' + half_h)],
                    [(xright, '(' + zlow + ') + ' + half_h), (xright, zlow), (xc, zlow)],
                    [(xc, zlow), (xleft, zlow), (xleft, '(' + zlow + ') + ' + half_h)]]
            parts.append(traced_pad(tag + 'HingeStrap', segs,
                ['-100 mm', outer_y, '0 mm'], side_rotation,
                '(' + outer_y + ') - (' + lower_y + ')'))
            parts.append(box(tag + 'HingeRoot', P('BodyHingeWidth'),
                '(' + outer_y + ') - (' + upper_y + ')', '0.65 mm',
                '(' + centre + ') - ' + half_h, upper_y, door_bottom + ' + 0.55 mm'))
            pivot_z = door_bottom + ' + ' + P('BodyHingePivotRise')
            pivot_y = maximum_y + ' - ' + P('BodyHingeBarrelDiameter') + ' / 2'
            barrel_length = P('BodyRibWidth') + ' - 0.10 mm'
            barrel_x = '(' + centre + ') - (' + barrel_length + ') / 2'
            barrel = cylinder(tag + 'HingeEyeBlank', P('BodyHingeBarrelDiameter') + ' / 2',
                barrel_length, barrel_x, pivot_y, pivot_z, 'x')
            # Non-working resin joint: the pin deliberately overlaps the bore
            # by 0.01 mm radially. Positive clearance here would leave a sealed
            # microscopic resin pocket after union with the root and rib legs.
            eye_hole = cylinder(tag + 'HingeEyeBore', P('BodyHingePinDiameter') + ' / 2 - 0.01 mm',
                '(' + barrel_length + ') + 0.04 mm', '(' + barrel_x + ') - 0.02 mm', pivot_y, pivot_z, 'x')
            eye = cut(tag + 'HingeEye', barrel, [eye_hole]); eye.Refine = False
            parts.append(eye)
            parts.append(cylinder(tag + 'HingePin', P('BodyHingePinDiameter') + ' / 2',
                P('BodyRibWidth') + ' + 0.25 mm',
                '(' + centre + ') - (' + P('BodyRibWidth') + ' + 0.25 mm) / 2', pivot_y, pivot_z, 'x'))
            parts.append(cylinder(tag + 'LowerHingeHead', '0.25 mm', '0.20 mm',
                centre, lower_y, '(' + zlow + ') + 0.45 mm', 'y'))
            # Keeper ties the open channel together; its recessed front face
            # leaves the two channel legs readable in side and oblique views.
            parts.append(box(tag + 'Keeper', P('BodyRibWidth'),
                P('BodySideProjection') + ' * 0.62 + 0.04 mm', '0.3 mm',
                '(' + centre + ') - ' + P('BodyRibWidth') + ' / 2',
                skin_y + ' - 0.04 mm', door_bottom + ' + 2.7 mm'))
        for edge, xx, direction in [('A', '(' + start + ') + 0.60 mm', 1),
                                   ('B', '(' + end + ') - 0.60 mm', -1)]:
            pin_z = top + ' - 0.6 mm'
            collar = cylinder(name + 'CatchCollarBlank' + edge,
                P('BodyCatchCollarDiameter') + ' / 2',
                P('BodySideProjection') + ' * 0.78 + 0.04 mm',
                xx, skin_y + ' - 0.04 mm', pin_z, 'y')
            collar_hole = cylinder(name + 'CatchCollarHole' + edge,
                P('BodyCatchPinDiameter') + ' / 2 + 0.05 mm',
                P('BodySideProjection') + ' + 0.16 mm',
                xx, skin_y + ' - 0.08 mm', pin_z, 'y')
            collar = cut(name + 'CatchCollar' + edge, collar, [collar_hole])
            collar.Refine = False
            parts.append(collar)
            parts.append(cylinder(name + 'CatchPin' + edge,
                P('BodyCatchPinDiameter') + ' / 2',
                P('BodyCatchProjection') + ' + 0.04 mm',
                xx, skin_y + ' - 0.04 mm', pin_z, 'y'))
            # RAIB Fig 4: an open U from securing pin to the leaf's edge-rib
            # anchor. These oval native extrusions remain supported relief.
            import math
            anchor_span = P('BodyEdgeRibInset') + ' - ' + P('BodyRibWidth') + ' / 2 + ' + P('BodyRibLeg') + ' / 2 - 0.60 mm'
            anchor_x = '(' + xx + ') + ' + str(direction) + ' * (' + anchor_span + ')'
            parts.append(cylinder(name + 'ChainAnchor' + edge, '0.22 mm',
                P('BodySideProjection') + ' * 0.45 + 0.04 mm',
                anchor_x, skin_y + ' - 0.04 mm', top + ' - 1.55 mm', 'y'))
            links = [(0.00, 1.25), (0.01, 1.65), (0.08, 2.03),
                     (0.21, 2.38), (0.45, 2.66), (0.72, 2.64),
                     (0.91, 2.36), (1.00, 2.00), (1.00, 1.66)]
            for index, (along, drop) in enumerate(links, 1):
                previous = links[max(0, index - 2)]
                following = links[min(len(links) - 1, index)]
                angle = math.degrees(math.atan2(-(following[1] - previous[1]),
                                               direction * (following[0] - previous[0])))
                tag = name + 'Chain' + edge + str(index)
                solids = []
                for inner_link in (False, True):
                    suffix = 'Opening' if inner_link else 'Outside'
                    ellipse = doc.addObject('Part::Ellipse', tag + suffix + 'Ellipse')
                    ellipse.Placement.Rotation = side_rotation.multiply(App.Rotation(App.Vector(0, 0, 1), angle))
                    deduction = ' - ' + P('BodyChainStock') if inner_link else ''
                    expr(ellipse, 'MajorRadius', P('BodyChainMajor') + ' / 2' + deduction)
                    expr(ellipse, 'MinorRadius', P('BodyChainMinor') + ' / 2' + deduction)
                    expr(ellipse, 'Placement.Base.x', '(' + xx + ') + ' + str(direction * along) + ' * (' + anchor_span + ')')
                    expr(ellipse, 'Placement.Base.y', skin_y + ' + ' + P('BodyChainRelief') + (' - 0.01 mm' if inner_link else ' - 0.03 mm'))
                    expr(ellipse, 'Placement.Base.z', top + ' - ' + str(drop) + ' mm')
                    extrusion = doc.addObject('Part::Extrusion', tag + suffix)
                    extrusion.Base = ellipse; extrusion.Dir = App.Vector(0, -1, 0)
                    extrusion.Solid = True
                    expr(extrusion, 'LengthFwd', P('BodyChainRelief') + (' + 0.04 mm' if inner_link else ''))
                    hide(ellipse); hide(extrusion); solids.append(extrusion)
                ring = cut(tag, solids[0], [solids[1]]); ring.Refine = False
                parts.append(ring)
        result = final_fuse(name, parts)
        result.Label = name.replace('BodyDoor', 'Closed door — ')
        add_note(result, 'R02: drawing envelope retained; estimated outward sheet datum with manufacturing wall thickened inward and a local floor rebate. Open channels have photo-led mitred tips; top rail is folded L-section. Hinge eyes/pins and oval U-chain relief follow family-photo forms with explicitly estimated model dimensions. These are non-working details; print the detail coupon first.')
        return result

    right_b = make_door('BodyDoorRightB', '-' + post + ' + ' + post_half + ' + ' + seam,
                        P('BodyMiddleLeafWidth'))
    right_c = make_door('BodyDoorRightC', post + ' + ' + post_half + ' + ' + seam,
                        P('BodyOuterLeafWidth'))
    right_a = mirror('BodyDoorRightA', right_c, (1, 0, 0))
    right_a.Label = 'Closed door — RightA'
    left_a = mirror('BodyDoorLeftA', right_a, (0, 1, 0))
    left_b = mirror('BodyDoorLeftB', right_b, (0, 1, 0))
    left_c = mirror('BodyDoorLeftC', right_c, (0, 1, 0))
    doors = [left_a, left_b, left_c, right_a, right_b, right_c]

    if doors_only:
        doc.recompute()
        return {'doors': doors, 'parts': doors, 'stanchions': [], 'ends': []}

    # Narrow physical post, distinct from the 265 mm drawing aperture bay.
    # Its lower outboard blade clears the deck and inherited 16.6 mm flange.
    px = post + ' - ' + post_half
    pz = P('StructuralDeckTop') + ' + 0.02 mm'
    height = top + ' - (' + pz + ')'
    inner = P('BodyStanchionInnerY')
    flange = P('BodyPostFlange')
    post_shapes = [
        box('BodyPostInnerFlange', P('BodyStanchionWidth'), flange, height, px, inner, pz),
        box('BodyPostOuterFlange', P('BodyStanchionWidth'), flange, height, px,
            maximum_y + ' - ' + flange, pz),
        box('BodyPostWeb', P('BodyPostWeb'), maximum_y + ' - ' + inner, height,
            post + ' - ' + P('BodyPostWeb') + ' / 2', inner, pz),
        box('BodyPostLowerBlade', P('BodyStanchionWidth'), maximum_y + ' - 16.65 mm',
            P('StructuralDeckTop') + ' + 0.2 mm - (' + P('FloorTop') + ' - 3.1 mm)',
            px, '16.65 mm', P('FloorTop') + ' - 3.1 mm')]
    post_rb = final_fuse('BodyStanchionRightB', post_shapes)
    add_note(post_rb, 'Physical source-led 1.5 mm channel post within a 265 mm prototype bay. The thin lower blade is a model clearance relief outside the inherited solebar.')
    post_ra = mirror('BodyStanchionRightA', post_rb, (1, 0, 0))
    post_la = mirror('BodyStanchionLeftA', post_ra, (0, 1, 0))
    post_lb = mirror('BodyStanchionLeftB', post_rb, (0, 1, 0))
    stanchions = [post_la, post_lb, post_ra, post_rb]

    # End wall and source-led channel stiffeners are one removable assembly
    # with the actual existing headstock, retaining its pilots and bonding ledge.
    end_inner = P('BodyInsideLength') + ' / 2'
    end_outer = '(' + end_inner + ') + ' + P('EndWallThickness')
    end_front = '(' + end_outer + ') + ' + P('BodyEndProjection')
    end_top_base = top + ' - ' + P('BodyEndTopRailHeight')
    end_bottom = P('HeadstockBottom')
    end_width = P('BodyInsideWidth') + ' + 2 * ' + P('DoorWallThickness')
    end_shapes = [box('BodyEndWallPositive', P('EndWallThickness'), end_width,
        top + ' - ' + end_bottom, end_inner, '-(' + end_width + ') / 2', end_bottom)]
    # The end cap has a shallower outer skirt than the long side rail.
    cap_profile = [('100 mm + (' + end_inner + ')', end_top_base),
                   ('100 mm + (' + end_front + ')', end_top_base),
                   ('100 mm + (' + end_front + ')', top + ' - 0.1 mm'),
                   ('100 mm + (' + end_front + ') - 0.1 mm', top),
                   ('100 mm + (' + end_inner + ') + 0.1 mm', top),
                   ('100 mm + (' + end_inner + ')', top + ' - 0.1 mm')]
    end_shapes.append(profile_pad('BodyEndTopRailPositive', cap_profile,
        ['-100 mm', maximum_y, '0 mm'], side_rotation, P('BodyOverallWidth')))
    for sign in (-1, 1):
        tag = 'N' if sign < 0 else 'P'
        yc = str(sign) + ' * ' + P('BodyEndUprightY')
        # Source front web and two longer toes form an open end channel.
        low = P('FloorTop') + ' - 2.2 mm'
        toe = '(' + low + ') - ' + P('BodyEndToeHeight')
        end_shapes.append(box('BodyEndUprightWeb' + tag, P('BodyEndProjection') + ' + 0.04 mm',
            P('BodyEndUprightWidth'), end_top_base + ' - (' + low + ')',
            end_outer + ' - 0.04 mm', '(' + yc + ') - ' + P('BodyEndUprightWidth') + ' / 2', low))
        for edge in (0, 1):
            yy = '(' + yc + ') - ' + P('BodyEndUprightWidth') + ' / 2'
            if edge:
                yy += ' + ' + P('BodyEndUprightWidth') + ' - ' + P('BodyEndUprightLeg')
            # A sloping toe, as present in the source, joins the end apron.
            points = [(end_outer + ' - 0.04 mm', toe),
                      (end_front, low), (end_front, end_top_base),
                      (end_outer + ' - 0.04 mm', end_top_base)]
            end_shapes.append(side_profile('BodyEndUprightToe' + tag + str(edge), points,
                '(' + yy + ') + ' + P('BodyEndUprightLeg'), P('BodyEndUprightLeg')))
        # Chamfered plan of the corner post is native and fully constrained.
        y0 = maximum_y + ' - ' + P('BodyEndCornerWidth')
        y1 = maximum_y
        points = [(end_outer + ' - 0.04 mm', y0),
                  (end_front, '(' + y0 + ') + 0.2 mm'),
                  (end_front, '(' + y1 + ') - 0.2 mm'),
                  (end_outer + ' - 0.04 mm', y1)]
        if sign < 0:
            points = [(x, '-(' + y + ')') for x, y in reversed(points)]
        points = [('100 mm + (' + x + ')', '100 mm + (' + y + ')') for x, y in points]
        end_shapes.append(profile_pad('BodyEndCorner' + tag, points,
            ['-100 mm', '-100 mm', end_bottom], App.Rotation(),
            end_top_base + ' - ' + end_bottom))
    superstructure_b = final_fuse('BodyEndSuperstructureB', end_shapes)
    superstructure_a = mirror('BodyEndSuperstructureA', superstructure_b, (1, 0, 0))
    ends = []
    for sign, tag, superstructure, headstock in [
            (-1, 'A', superstructure_a, ctx['headstock_a']),
            (1, 'B', superstructure_b, ctx['headstock_b'])]:
        blank = final_fuse('BodyEnd' + tag + 'Blank', [superstructure, headstock])
        tools = []
        # The inherited frame is slightly longer than the drawing inside body
        # length; relieve only the local deck interface, keeping the correct
        # inside end planes above the floor and the actual headstock below.
        notch_x = end_inner + ' - 0.05 mm' if sign > 0 else '-' + P('FrameLength') + ' / 2 - 0.04 mm'
        tools.append(box('BodyEnd' + tag + 'DeckRelief',
            '(' + P('FrameLength') + ' - ' + P('BodyInsideLength') + ') / 2 + 0.09 mm',
            P('StructuralDeckWidth') + ' + 0.08 mm',
            P('StructuralDeckTop') + ' - ' + P('DeckUnderside') + ' + 0.04 mm',
            notch_x, '-' + P('StructuralDeckWidth') + ' / 2 - 0.04 mm', P('DeckUnderside')))
        for side in (-1, 1):
            xx = end_inner + ' - ' + P('BondingLedgeWidth') if sign > 0 else '-(' + end_front + ') - 0.1 mm'
            tools.append(cylinder('BodyEnd' + tag + 'BufferPilot' + ('L' if side < 0 else 'R'),
                P('BufferPilotDiameter') + ' / 2',
                P('BondingLedgeWidth') + ' + ' + P('EndWallThickness') + ' + ' + P('BodyEndProjection') + ' + 0.2 mm',
                xx, str(side) + ' * ' + P('BufferSpacing') + ' / 2', P('BufferHeight'), 'x'))
        result = cut('BodyEnd' + tag, blank, tools)
        result.Refine = False
        if hasattr(result.Tool, 'Refine'):
            result.Tool.Refine = False
        result.Label = 'Body end ' + tag + ' — integrated original headstock and pilots'
        add_note(result, 'BR inside end datum; source-led end channels and corner posts. Includes the existing T04 headstock as a native union. Buffer pilots retain T04 centres and are re-drilled through the new apron. Local deck relief is a model assembly adaptation.')
        ends.append(result)
    doc.recompute()
    parts = doors + stanchions + ends
    for obj in parts:
        hide(obj)
    return {'doors': doors, 'stanchions': stanchions, 'ends': ends, 'parts': parts,
            'parameters_notes': {
                'drawing_datums': 'BR OC001A: 2570 overall width; 2435 between doors; 2339 between stanchions; 10438 inside length; 2203 top height; 1298 floor height; apertures 3595 / 2718 / 3595 mm.',
                'closed_leaves': 'Closed leaves extend through the dimensional bay to 0.08 mm seams at the physical 1.5 mm posts. They are not asserted to equal the loading aperture widths.',
                'source_detail': 'R02 side channels retain the established stations and widths, with photo-led depth, mitred tips, folded top rail, rounded hinge links/eyes and oval U-chain relief. End geometry remains inherited.',
                'model_adaptations': '0.5 mm door wall thickened inward from an estimated sheet datum; local floor rebate; 0.6 mm accepted end wall; thin lower post/hinge tails outside the inherited solebar flange; connected non-working catch and chain relief; end/deck clearance notch.'}}


def build_post_receivers(ctx, post_roots=None):
    """Add bounded receiver relief while retaining original post history.

    The single constructed positive-X/positive-Y post drives the other three
    native mirrors. Its old feature list is retained as AcceptedCore and the
    existing public root becomes a native union with the new small fittings.
    """
    doc, P = ctx['doc'], ctx['P']
    box, cylinder, fuse, hide = ctx['box'], ctx['cylinder'], ctx['fuse'], ctx['hide']
    post = doc.getObject('BodyStanchionRightB')
    if post is None or post.TypeId != 'Part::MultiFuse':
        raise ValueError('Expected original native BodyStanchionRightB MultiFuse')
    if doc.getObject('BodyStanchionRightBAcceptedCore'):
        raise ValueError('R02 receiver relief already exists')
    core = fuse('BodyStanchionRightBAcceptedCore', list(post.Shapes))
    core.Refine = False
    core.Label = 'Accepted T05 post core — retained native history'
    maximum_y = P('BodyOverallWidth') + ' / 2'
    cx = P('BodyStanchionCentreX')
    cz = P('FloorTop') + ' - ' + P('BodyReceiverDrop')
    plate = box('BodyPostReceiverFace', P('BodyReceiverWidth'),
        maximum_y + ' - 0.03 mm - 16.65 mm', P('BodyReceiverHeight'),
        cx + ' - ' + P('BodyReceiverWidth') + ' / 2', '16.65 mm',
        cz + ' - ' + P('BodyReceiverHeight') + ' / 2')
    details = [plate]
    for sign, tag in [(-1, 'A'), (1, 'B')]:
        details.append(cylinder('BodyPostReceiverFixing' + tag,
            P('BodyReceiverFixingDiameter') + ' / 2', '0.08 mm',
            cx + ' + ' + str(sign) + ' * (' + P('BodyReceiverWidth') + ' / 2 - 0.17 mm)',
            maximum_y + ' - 0.08 mm', cz, 'y'))
    post.Shapes = [core] + details
    post.Refine = False
    post.ModellingNote = ('Accepted native post core and all station/inner-interface datums retained. '
        'R02 lower receiver face and fixing heads follow visible OCA family-photo forms; '
        '2.10 x 1.30 mm face and 0.28 mm fixing heads are resin-adjusted model estimates. '
        'Receiver relief stays outside Y16.65 and inside the accepted overall width; '
        'hidden retention mechanism is not reconstructed.')
    for obj in [core] + details:
        hide(obj)
    doc.recompute()
    return [doc.getObject(n) for n in ['BodyStanchionLeftA', 'BodyStanchionLeftB',
                                     'BodyStanchionRightA', 'BodyStanchionRightB']]
