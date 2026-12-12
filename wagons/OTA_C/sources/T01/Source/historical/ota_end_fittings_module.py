"""Native hydraulic-buffer exteriors and static screw-coupling details.

BR OT001C fixes the buffer head diameter, centre height/spacing and projection.
Housing and coupling proportions are adjustable photographic interpretations,
not recovered component drawings. These are rigid display parts: no working
hydraulics, drawgear, articulation or coupling compatibility is claimed.

Call register_end_fittings_parameters(ctx), then build_end_fittings(ctx).
The latter returns {'parts': [...], 'buffers': [...], 'couplings': [...]}.
No mesh proxies or custom regeneration objects are used.
"""


def register_end_fittings_parameters(ctx):
    parameter = ctx['parameter']
    known = ctx.get('rows', {})
    definitions = [
        ('PrototypeBufferProjection', '520 mm', 'BR OT001C: headstock to buffer face', False),
        ('PrototypeBufferHeadDiameter', '457 mm', 'BR OT001C: hydraulic buffer head diameter', False),
        ('BufferProjection', '=PrototypeBufferProjection / Scale', 'Exact diagram projection at model scale', True),
        ('BufferHeadRadius', '=PrototypeBufferHeadDiameter / (2 * Scale)', 'Exact diagram head radius at model scale', True),
        ('BufferPlateWidth', '4.4 mm', 'Photo-led mounting plate; model dimension, not an engineering measurement', False),
        ('BufferPlateHeight', '4 mm', 'Photo-led mounting plate height; within the reserved apron pad', False),
        ('BufferPlateThickness', '0.3 mm', 'Printed mounting plate thickness', False),
        ('BufferPlateCorner', '0.3 mm', 'Small clipped mounting-plate corners', False),
        ('BufferMountBoltAF', '0.45 mm', 'Visible four-bolt pattern; enlarged model bolt heads', False),
        ('BufferMountBoltDepth', '0.18 mm', 'Printed bolt-head relief', False),
        ('BufferMountBoltY', '1.55 mm', 'Photo-led lateral bolt offset', False),
        ('BufferMountBoltZ', '1.35 mm', 'Photo-led vertical bolt offset', False),
        ('BufferHousingBaseRadius', '1.75 mm', 'Photo-led hydraulic housing base radius', False),
        ('BufferHousingRadius', '1.55 mm', 'Photo-led main housing radius', False),
        ('BufferGlandRadius', '1.18 mm', 'Photo-led front housing/gland radius', False),
        ('BufferShankRadius', '0.85 mm', 'Photo-led exposed plunger radius', False),
        ('BufferHeadThickness', '0.4 mm', 'Printed head back-to-centre thickness', False),
        ('BufferHeadDome', '0.14 mm', 'Shallow convex face; maximum projection stays dimensioned', False),
        ('BufferPegDiameter', '0.8 mm', 'Locating peg only; 0.2 mm diametral clearance in the existing 1 mm pilot', False),
        ('BufferPegDepth', '0.5 mm', 'Shallow locating peg; no new working mechanical interface', False),
        ('CouplingPlateWidth', '2.0 mm', 'Static drawhook mounting plate; photo-led model dimension', False),
        ('CouplingPlateHeight', '1.8 mm', 'Static drawhook mounting plate height', False),
        ('CouplingPlateThickness', '0.3 mm', 'Printed mounting pad; glue to the apron face', False),
        ('CouplingHookThickness', '0.7 mm', 'Fine-print interpretation of the visible drawhook', False),
        ('CouplingLoopDepth', '0.5 mm', 'Rigid loop depth along wagon; non-working display detail', False),
        ('CouplingLoopWall', '0.4 mm', 'Fine-print link wall; no strength or coupling test claimed', False),
        ('CouplingUpperLoopHalfWidth', '0.75 mm', 'Photo-led upper shackle width', False),
        ('CouplingUpperLoopHalfHeight', '1.95 mm', 'Photo-led upper shackle height', False),
        ('CouplingLowerLoopHalfWidth', '0.8 mm', 'Photo-led lower coupling link width', False),
        ('CouplingLowerLoopHalfHeight', '1.7 mm', 'Photo-led lower coupling link height', False),
        ('CouplingLinkPlane', '1.05 mm', 'Static links lie outside the mounting face', False),
        ('CouplingScrewRadius', '0.20 mm', 'Static screw shaft; thread geometry not invented', False),
    ]
    for alias, value, note, formula in definitions:
        if alias not in known:
            parameter(alias, value, note, formula)


def build_end_fittings(ctx):
    import math
    import FreeCAD as App
    import Part
    import Sketcher

    required = ('doc', 'sheet', 'P', 'expr', 'profile_pad', 'traced_pad',
                'cylinder', 'fuse', 'cut', 'hide')
    missing = [key for key in required if key not in ctx]
    if missing:
        raise ValueError('OTA end-fitting helpers missing: ' + ', '.join(missing))
    doc, sheet = ctx['doc'], ctx['sheet']
    P, expr, profile_pad, traced_pad, cylinder, fuse, cut, hide = (
        ctx[key] for key in ('P', 'expr', 'profile_pad', 'traced_pad',
                            'cylinder', 'fuse', 'cut', 'hide'))
    register_end_fittings_parameters(ctx)
    doc.recompute()

    def val(expression):
        result = sheet.evalExpression(expression)
        return float(result.Value if hasattr(result, 'Value') else result)

    if val(P('BufferPegDiameter')) >= val(P('BufferPilotDiameter')):
        raise ValueError('Buffer locating peg must clear the existing buffer pilot.')

    end_rotation = App.Rotation(App.Vector(0, 1, 0), App.Vector(0, 0, 1),
                                App.Vector(1, 0, 0), 'ZXY')
    xface = P('FrameLength') + '/2'
    by = P('BufferSpacing') + '/2'
    bz = P('BufferHeight')

    def annotated(obj, text):
        obj.addProperty('App::PropertyString', 'Provenance', 'Reference')
        obj.Provenance = text
        obj.addProperty('App::PropertyBool', 'StaticDisplayPart', 'Reference')
        obj.StaticDisplayPart = True
        obj.addProperty('App::PropertyBool', 'PhysicalTested', 'Reference')
        obj.PhysicalTested = False

    def polygon_plate(name, ycentre, zcentre, width, height, thickness):
        half_w, half_h = '(' + width + ')/2', '(' + height + ')/2'
        corner = P('BufferPlateCorner')
        points = [
            ('-' + half_w + ' + ' + corner, '-' + half_h),
            (half_w + ' - ' + corner, '-' + half_h),
            (half_w, '-' + half_h + ' + ' + corner),
            (half_w, half_h + ' - ' + corner),
            (half_w + ' - ' + corner, half_h),
            ('-' + half_w + ' + ' + corner, half_h),
            ('-' + half_w, half_h + ' - ' + corner),
            ('-' + half_w, '-' + half_h + ' + ' + corner),
        ]
        return profile_pad(name,
                           [('100 mm + (' + y + ')', '100 mm + (' + z + ')')
                            for y, z in points],
                           [xface, '(' + ycentre + ') - 100 mm',
                            '(' + zcentre + ') - 100 mm'],
                           end_rotation, thickness)

    def revolved_profile(name, segments, position):
        """Constrained line/Bezier half-profile revolved about its native H axis."""
        body = doc.addObject('PartDesign::Body', name + 'Body')
        sketch = doc.addObject('Sketcher::SketchObject', name + 'Profile')
        body.addObject(sketch)

        def constrain_point(geometry, point_index, point, prefix):
            for axis, dimension, expression in (
                    ('X', 'DistanceX', point[0]), ('Y', 'DistanceY', point[1])):
                number = val(expression)
                if abs(number) < 1e-12:
                    # Axis endpoints are genuinely fixed to the sketch axis,
                    # avoiding an invalid zero-valued length constraint.
                    axis_geometry = -2 if axis == 'X' else -1
                    sketch.addConstraint(Sketcher.Constraint('PointOnObject', geometry,
                                                              point_index, axis_geometry))
                else:
                    constraint = sketch.addConstraint(
                        Sketcher.Constraint(dimension, geometry, point_index, number))
                    alias = prefix + axis
                    sketch.renameConstraint(constraint, alias)
                    expr(sketch, 'Constraints.' + alias, expression)

        for index, segment in enumerate(segments):
            points = [App.Vector(val(u), val(r), 0) for u, r in segment]
            if len(segment) == 2:
                geometry = sketch.addGeometry(Part.LineSegment(*points), False)
                for point_index, point in enumerate(segment, 1):
                    constrain_point(geometry, point_index, point,
                                    'S' + str(index) + 'P' + str(point_index))
            else:
                degree = len(segment) - 1
                curve = Part.BSplineCurve()
                curve.buildFromPolesMultsKnots(points, [degree + 1, degree + 1],
                                               [0.0, 1.0], False, degree)
                geometry = sketch.addGeometry(curve, False)
                for point_index, (point, vector) in enumerate(zip(segment, points)):
                    control = sketch.addGeometry(Part.Circle(vector, App.Vector(0, 0, 1), 1), True)
                    sketch.addConstraint(Sketcher.Constraint(
                        'InternalAlignment:Sketcher::BSplineControlPoint',
                        control, 3, geometry, point_index))
                    sketch.addConstraint(Sketcher.Constraint('Radius', control, 1.0))
                    constrain_point(control, 3, point,
                                    'S' + str(index) + 'P' + str(point_index))
        for prop, expression in zip(('Placement.Base.x', 'Placement.Base.y',
                                      'Placement.Base.z'), position):
            expr(sketch, prop, expression)
        revolution = body.newObject('PartDesign::Revolution', name + 'Revolution')
        revolution.Profile = sketch
        revolution.ReferenceAxis = (sketch, ['H_Axis'])
        revolution.Angle = 360
        revolution.Refine = True
        body.Tip = revolution
        doc.recompute()
        hide(sketch)
        hide(body)
        return body

    # The rigid exterior includes separate housing shoulders, exposed shank,
    # a thin rim and a gently convex head. Only the outer envelope is exact.
    projection = P('BufferProjection')
    plate = P('BufferPlateThickness')
    head_r = P('BufferHeadRadius')
    profile = [
        (plate + ' * 0.8', '0 mm'),
        (plate + ' * 0.8', P('BufferHousingBaseRadius')),
        (plate + ' + 0.35 mm', P('BufferHousingBaseRadius')),
        (plate + ' + 0.55 mm', P('BufferHousingRadius')),
        (projection + ' - 3.25 mm', P('BufferHousingRadius')),
        (projection + ' - 2.90 mm', P('BufferGlandRadius')),
        (projection + ' - 2.55 mm', P('BufferGlandRadius')),
        (projection + ' - 2.55 mm', P('BufferShankRadius')),
        (projection + ' - ' + P('BufferHeadThickness'), P('BufferShankRadius')),
        (projection + ' - ' + P('BufferHeadThickness'), head_r + ' - 0.12 mm'),
        (projection + ' - ' + P('BufferHeadDome') + ' - 0.08 mm', head_r),
        (projection + ' - ' + P('BufferHeadDome'), head_r),
    ]
    segments = [[profile[index], profile[index + 1]]
                for index in range(len(profile) - 1)]
    segments.append([profile[-1],
                     (projection, head_r + ' * 0.65'), (projection, '0 mm')])
    segments.append([(projection, '0 mm'), profile[0]])
    buffer_exterior = revolved_profile('HydraulicBufferExterior', segments, [xface, by, bz])
    mounting_plate = polygon_plate('HydraulicBufferMount', by, bz,
                                   P('BufferPlateWidth'), P('BufferPlateHeight'), plate)
    buffer_parts = [buffer_exterior, mounting_plate]
    for ysign in (-1, 1):
        for zsign in (-1, 1):
            tag = ('M' if ysign < 0 else 'P') + ('M' if zsign < 0 else 'P')
            bolt = doc.addObject('Part::Prism', 'BufferMountBolt' + tag)
            bolt.Polygon = 6
            bolt.Placement.Rotation = App.Rotation(App.Vector(0, 0, 1), App.Vector(1, 0, 0))
            for prop, expression in (
                    ('Circumradius', P('BufferMountBoltAF') + '/sqrt(3)'),
                    ('Height', P('BufferMountBoltDepth')),
                    ('Placement.Base.x', xface + ' + ' + plate + ' - 0.02 mm'),
                    ('Placement.Base.y', by + ' + ' + str(ysign) + ' * ' + P('BufferMountBoltY')),
                    ('Placement.Base.z', bz + ' + ' + str(zsign) + ' * ' + P('BufferMountBoltZ'))):
                expr(bolt, prop, expression)
            hide(bolt)
            buffer_parts.append(bolt)
    buffer_parts.append(cylinder('BufferLocationPeg', P('BufferPegDiameter') + '/2',
                                 P('BufferPegDepth') + ' + 0.05 mm',
                                 xface + ' - ' + P('BufferPegDepth'), by, bz, 'x'))
    br = fuse('BufferBRight', buffer_parts)
    br.Label = 'Hydraulic buffer — B right; static detailed exterior'
    annotated(br, 'BR OT001C: 457 mm head, 520 mm projection, 1060 mm height, '
                  '1714 mm spacing. Housing and mount proportions are photo-led; '
                  'the 0.8 mm locating peg clears the existing 1 mm pilot.')

    def mirror(name, source, normal, label):
        obj = doc.addObject('Part::Mirroring', name)
        obj.Source = source
        obj.Normal = App.Vector(*normal)
        obj.Base = App.Vector(0, 0, 0)
        obj.Label = label
        hide(obj)
        return obj

    bl = mirror('BufferBLeft', br, (0, 1, 0), 'Hydraulic buffer — B left')
    ar = mirror('BufferARight', br, (1, 0, 0), 'Hydraulic buffer — A right')
    al = mirror('BufferALeft', bl, (1, 0, 0), 'Hydraulic buffer — A left')
    buffers = [al, ar, bl, br]

    # Static screw-coupling silhouette follows the clear OCA 112240 end photo:
    # open J-shaped drawhook, upper shackle, short screw/handle and lower link.
    # The original OT001C sheet specifies B.R. screw couplings. Small overlaps
    # join the photographed forms into one printable display part.
    coupling_plate = polygon_plate('ScrewCouplingMount', '0 mm', bz,
                                    P('CouplingPlateWidth'), P('CouplingPlateHeight'),
                                    P('CouplingPlateThickness'))
    hook_segments = [
        [(0.22, 0.55), (1.05, 0.55)],
        [(1.05, 0.55), (1.10, -0.05), (1.50, 0.00)],
        [(1.50, 0.00), (2.05, 0.05), (2.15, 1.40)],
        [(2.15, 1.40), (2.50, 1.25), (2.55, 0.25)],
        [(2.55, 0.25), (2.55, -0.80), (1.65, -1.00)],
        [(1.65, -1.00), (1.05, -1.05), (0.80, -0.40)],
        [(0.80, -0.40), (0.22, -0.40)],
        [(0.22, -0.40), (0.22, 0.55)],
    ]
    hook = traced_pad('DisplayDrawhook',
                      [[(f'100 mm + {u} mm', f'100 mm + {z} mm') for u, z in segment]
                       for segment in hook_segments],
                      [xface + ' - 100 mm', P('CouplingHookThickness') + '/2', bz + ' - 100 mm'],
                      App.Rotation(App.Vector(1, 0, 0), 90), P('CouplingHookThickness'))

    def rounded_loop(name, half_width, half_height, zcentre):
        """Two native rounded profiles leave an open, rigid shackle."""
        def rounded_profile(suffix, w, h, xoffset, depth):
            radius = '0.48 mm' if suffix == 'Outside' else '0.20 mm'
            k = 0.5522847498
            # Eight segments, including four cubic quarter-round corners.
            pts = [
                [('0 mm - (' + w + ') + ' + radius, h), ('(' + w + ') - ' + radius, h)],
                [('(' + w + ') - ' + radius, h),
                 ('(' + w + ') - ' + radius + f' * {1-k}', h),
                 (w, '(' + h + ') - ' + radius + f' * {1-k}'), (w, '(' + h + ') - ' + radius)],
                [(w, '(' + h + ') - ' + radius), (w, '-(' + h + ') + ' + radius)],
                [(w, '-(' + h + ') + ' + radius),
                 (w, '-(' + h + ') + ' + radius + f' * {1-k}'),
                 ('(' + w + ') - ' + radius + f' * {1-k}', '-(' + h + ')'),
                 ('(' + w + ') - ' + radius, '-(' + h + ')')],
                [('(' + w + ') - ' + radius, '-(' + h + ')'),
                 ('-(' + w + ') + ' + radius, '-(' + h + ')')],
                [('-(' + w + ') + ' + radius, '-(' + h + ')'),
                 ('-(' + w + ') + ' + radius + f' * {1-k}', '-(' + h + ')'),
                 ('-(' + w + ')', '-(' + h + ') + ' + radius + f' * {1-k}'),
                 ('-(' + w + ')', '-(' + h + ') + ' + radius)],
                [('-(' + w + ')', '-(' + h + ') + ' + radius),
                 ('-(' + w + ')', '(' + h + ') - ' + radius)],
                [('-(' + w + ')', '(' + h + ') - ' + radius),
                 ('-(' + w + ')', '(' + h + ') - ' + radius + f' * {1-k}'),
                 ('-(' + w + ') + ' + radius + f' * {1-k}', h),
                 ('-(' + w + ') + ' + radius, h)],
            ]
            return traced_pad(name + suffix,
                              [[('100 mm + (' + y + ')', '100 mm + (' + z + ')')
                                for y, z in segment] for segment in pts],
                              [xface + ' + ' + xoffset, '-100 mm', '(' + zcentre + ') - 100 mm'],
                              end_rotation, depth)
        outside = rounded_profile('Outside', half_width, half_height,
                                   P('CouplingLinkPlane'), P('CouplingLoopDepth'))
        inside = rounded_profile('Inside', '(' + half_width + ') - ' + P('CouplingLoopWall'),
                                  '(' + half_height + ') - ' + P('CouplingLoopWall'),
                                  P('CouplingLinkPlane') + ' - 0.1 mm',
                                  P('CouplingLoopDepth') + ' + 0.2 mm')
        return cut(name, outside, [inside])

    upper_loop = rounded_loop('DisplayUpperShackle', P('CouplingUpperLoopHalfWidth'),
                               P('CouplingUpperLoopHalfHeight'), bz + ' - 2.0 mm')
    lower_loop = rounded_loop('DisplayLowerLink', P('CouplingLowerLoopHalfWidth'),
                               P('CouplingLowerLoopHalfHeight'), bz + ' - 7.0 mm')
    screw_x = xface + ' + ' + P('CouplingLinkPlane') + ' + ' + P('CouplingLoopDepth') + '/2'
    coupling_parts = [coupling_plate, hook, upper_loop, lower_loop]
    coupling_parts.append(cylinder('DisplayCouplingScrew', P('CouplingScrewRadius'), '2.6 mm',
                                    screw_x, '0 mm', bz + ' - 5.75 mm'))
    for index, drop in enumerate((3.65, 5.5)):
        coupling_parts.append(cylinder('DisplayCouplingCrossPin' + str(index), '0.32 mm',
                                        '1.65 mm', screw_x, '-0.825 mm',
                                        bz + f' - {drop} mm', 'y'))
        nut = doc.addObject('Part::Prism', 'DisplayCouplingNut' + str(index))
        nut.Polygon = 6
        for prop, expression in (
                ('Circumradius', '0.75 mm/sqrt(3)'), ('Height', '0.55 mm'),
                ('Placement.Base.x', screw_x), ('Placement.Base.y', '0 mm'),
                ('Placement.Base.z', bz + f' - {drop + 0.275} mm')):
            expr(nut, prop, expression)
        coupling_parts.append(nut)
        hide(nut)
    coupling_parts.append(cylinder('DisplayCouplingHandle', '0.16 mm', '1.45 mm',
                                    screw_x, '-0.2 mm', bz + ' - 4.7 mm', 'y'))
    coupling_parts.append(cylinder('DisplayCouplingHandleWeight', '0.25 mm', '0.5 mm',
                                    screw_x, '1.25 mm', bz + ' - 4.95 mm'))
    coupling_b = fuse('DisplayScrewCouplingB', coupling_parts)
    coupling_b.Label = 'Static screw coupling and drawhook — end B'
    annotated(coupling_b, 'OT001C specifies B.R. screw couplings. Shape follows the clear '
                          'OCA 112240 end photograph; dimensions are model approximations. '
                          'Rigid joined display representation, not working train couplings. '
                          'Glue mounting pad to the apron; no hidden fit or strength claim.')
    coupling_a = mirror('DisplayScrewCouplingA', coupling_b, (1, 0, 0),
                         'Static screw coupling and drawhook — end A')
    couplings = [coupling_a, coupling_b]
    doc.recompute()
    for obj in buffers + couplings:
        if obj.Shape.isNull() or not obj.Shape.isValid() or len(obj.Shape.Solids) != 1:
            raise ValueError('End fitting must be one valid solid: ' + obj.Name)
        hide(obj)
    return {'parts': buffers + couplings, 'buffers': buffers, 'couplings': couplings}
