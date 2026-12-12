"""Native, removable timber-floor insert for the OCA OTA T01 body.

Register body parameters first, then call register_floor_parameters(ctx).
The parent builder owns StructuralDeckTop = FloorTop - FloorInsertThickness
and the structural deck; this module builds only its loose, unglued insert.
build_floor(ctx) returns one native PartDesign Body. Its constrained outline,
Pocket and LinearPattern remain editable without this Python file installed.

The plank direction and spacing follow the supplied model, not a verified
prototype floor survey. No underside locating ribs or adhesive are required.
"""


def register_floor_parameters(ctx):
    """Add floor-only aliases without replacing existing parent parameters."""
    parameter = ctx['parameter']
    known = ctx.get('rows', {})
    definitions = [
        ('FloorInsertThickness', '0.6 mm',
         'OTA T01 loose insert thickness; model manufacturing choice', False),
        ('FloorEdgeClearance', '0.1 mm',
         'Per-edge clearance to the retained deck edge and end walls; trial fit', False),
        ('FloorSocketClearance', '0.1 mm',
         'Per-face clearance to the eighteen OTA stake sockets', False),
        ('FloorInsertLength', '=BodyInsideLength - 2 * FloorEdgeClearance',
         'Insert length between the end walls, with clearance', True),
        ('FloorInsertWidth', '=BodyInsideWidth - 2 * FloorEdgeClearance',
         'Insert width of retained timber floor; inferred from OCA interior', True),
        ('FloorPlankPitch', '3 mm',
         'Approximate spacing from the supplied model; prototype spacing unverified', False),
        ('FloorGrooveWidth', '0.2 mm',
         'Trial printable seam width; not a prototype timber joint measurement', False),
        ('FloorGrooveDepth', '0.12 mm',
         'Shallow decorative seam; leaves a continuous insert below', False),
        ('FloorPlankAngle', '0 deg',
         '0 deg gives transverse planks; 90 deg gives longitudinal planks; orientation unverified', False),
        ('FloorGrooveCount',
         '=max(2; floor((abs(cos(FloorPlankAngle)) * FloorInsertLength + '
         'abs(sin(FloorPlankAngle)) * FloorInsertWidth) / FloorPlankPitch))',
         'Native pattern occurrence count, recalculated from pitch and direction', True),
        ('FloorGrooveToolSpan',
         '=abs(sin(FloorPlankAngle)) * FloorInsertLength + '
         'abs(cos(FloorPlankAngle)) * FloorInsertWidth + 2 mm',
         'Full seam span across the insert, including safe cutter overrun', True),
    ]
    for alias, value, note, formula in definitions:
        if alias not in known:
            parameter(alias, value, note, formula)


def build_floor(ctx):
    """Build the notched floor, its native seam pocket and linear pattern."""
    import FreeCAD as App
    import Part
    import Sketcher

    required = ('doc', 'sheet', 'P', 'expr', 'profile_pad', 'hide')
    missing = [name for name in required if name not in ctx]
    if missing:
        raise ValueError('OTA T01 floor helpers missing: ' + ', '.join(missing))
    doc, sheet = ctx['doc'], ctx['sheet']
    P, expr, profile_pad, hide = (ctx[name] for name in
                                ('P', 'expr', 'profile_pad', 'hide'))
    register_floor_parameters(ctx)
    doc.recompute()

    def value(alias):
        quantity = sheet.evalExpression(P(alias))
        return float(quantity.Value if hasattr(quantity, 'Value') else quantity)

    if value('FloorGrooveDepth') >= value('FloorInsertThickness'):
        raise ValueError('FloorGrooveDepth must be less than FloorInsertThickness.')
    if value('FloorGrooveWidth') >= value('FloorPlankPitch'):
        raise ValueError('FloorGrooveWidth must be less than FloorPlankPitch.')
    if min(value('FloorInsertLength'), value('FloorInsertWidth')) <= 0:
        raise ValueError('The floor insert must have positive length and width.')

    length_half = P('FloorInsertLength') + '/2'
    width_half = P('FloorInsertWidth') + '/2'
    # OT001C conversion: local notches clear the eighteen actual OTA socket
    # brackets. These replace, rather than reuse, the four old OCA post cuts.
    half_socket = P('OTASocketWidth') + '/2 + ' + P('FloorSocketClearance')
    relief_y = P('OTASocketInnerY') + ' - ' + P('FloorSocketClearance')
    outline = [('-(' + length_half + ')', '-(' + width_half + ')')]
    for i in range(1, 10):
        centre = P('OTAStakeX%02d' % i)
        left, right = centre + ' - (' + half_socket + ')', centre + ' + (' + half_socket + ')'
        outline += [(left, '-(' + width_half + ')'), (left, '-(' + relief_y + ')'),
                    (right, '-(' + relief_y + ')'), (right, '-(' + width_half + ')')]
    outline += [(length_half, '-(' + width_half + ')'), (length_half, width_half)]
    for i in range(9, 0, -1):
        centre = P('OTAStakeX%02d' % i)
        left, right = centre + ' - (' + half_socket + ')', centre + ' + (' + half_socket + ')'
        outline += [(right, width_half), (right, relief_y), (left, relief_y), (left, width_half)]
    outline.append(('-(' + length_half + ')', width_half))
    body = profile_pad(
        'TimberFloorInsert',
        [('100 mm + (' + x + ')', '100 mm + (' + y + ')') for x, y in outline],
        ['-100 mm', '-100 mm', P('FloorTop') + ' - ' + P('FloorInsertThickness')],
        App.Rotation(), P('FloorInsertThickness'))
    base_pad = body.Tip

    # One native pocket supplies the repeated seam. Its local horizontal
    # axis also drives the pattern, so the editable angle rotates both.
    groove_sketch = doc.addObject('Sketcher::SketchObject', 'FloorFirstGrooveOutline')
    body.addObject(groove_sketch)
    groove_points = [
        ('-' + P('FloorGrooveWidth') + '/2', '-' + P('FloorGrooveToolSpan') + '/2'),
        (P('FloorGrooveWidth') + '/2', '-' + P('FloorGrooveToolSpan') + '/2'),
        (P('FloorGrooveWidth') + '/2', P('FloorGrooveToolSpan') + '/2'),
        ('-' + P('FloorGrooveWidth') + '/2', P('FloorGrooveToolSpan') + '/2'),
    ]
    initial = [App.Vector(-0.1, -20, 0), App.Vector(0.1, -20, 0),
               App.Vector(0.1, 20, 0), App.Vector(-0.1, 20, 0)]
    for index in range(4):
        groove_sketch.addGeometry(Part.LineSegment(initial[index], initial[(index + 1) % 4]), False)
    for index in range(4):
        groove_sketch.addConstraint(Sketcher.Constraint('Coincident', index, 2,
                                                       (index + 1) % 4, 1))
    for index, point in enumerate(groove_points):
        for coordinate, dimension, initial_value, expression in (
                ('X', 'DistanceX', initial[index].x, point[0]),
                ('Y', 'DistanceY', initial[index].y, point[1])):
            constraint = groove_sketch.addConstraint(
                Sketcher.Constraint(dimension, index, 1, initial_value))
            alias = 'V' + str(index) + coordinate
            groove_sketch.renameConstraint(constraint, alias)
            expr(groove_sketch, 'Constraints.' + alias, expression)
    first_distance = '-(' + P('FloorGrooveCount') + ' - 1) * ' + P('FloorPlankPitch') + '/2'
    expr(groove_sketch, 'Placement.Base.x', '(' + first_distance + ') * cos(' + P('FloorPlankAngle') + ')')
    expr(groove_sketch, 'Placement.Base.y', '(' + first_distance + ') * sin(' + P('FloorPlankAngle') + ')')
    expr(groove_sketch, 'Placement.Base.z', P('FloorTop'))
    groove_sketch.Placement.Rotation = App.Rotation(App.Vector(0, 0, 1), 0)
    expr(groove_sketch, 'Placement.Rotation.Angle', P('FloorPlankAngle'))

    pocket = body.newObject('PartDesign::Pocket', 'FloorFirstGroove')
    pocket.Profile = groove_sketch
    expr(pocket, 'Length', P('FloorGrooveDepth'))
    pocket.Refine = True
    doc.recompute()

    pattern = body.newObject('PartDesign::LinearPattern', 'FloorPlankGrooves')
    pattern.Originals = [pocket]
    pattern.Direction = (groove_sketch, ['H_Axis'])
    expr(pattern, 'Length', '(' + P('FloorGrooveCount') + ' - 1) * ' + P('FloorPlankPitch'))
    expr(pattern, 'Occurrences', P('FloorGrooveCount'))
    pattern.Reversed = False
    pattern.Refine = True
    body.Tip = pattern
    doc.recompute()
    hide(base_pad)
    hide(groove_sketch)
    hide(pocket)
    hide(body)

    body.Label = 'OTA T01 removable timber-floor insert — lift out for fixing access'
    body.addProperty('App::PropertyString', 'SourceNotes', 'Provenance')
    body.SourceNotes = ('BR OT001C gives 10438 mm inside length and 1288 mm floor height. '
                        'Transverse plank direction and approximately 3 mm pitch follow the '
                        'supplied model; their prototype accuracy remains unverified.')
    body.addProperty('App::PropertyString', 'AssemblyNotes', 'Provenance')
    body.AssemblyNotes = ('Loose lift-out OTA insert with eighteen socket recesses and no obsolete OCA post reliefs. Do not glue over '
                          'the structural deck or its fixings. No underside locator ribs. '
                          'Wall, edge and seam dimensions require a print check.')
    body.addProperty('App::PropertyBool', 'PhysicalTested', 'Provenance')
    body.PhysicalTested = False
    if body.Shape.isNull() or not body.Shape.isValid() or len(body.Shape.Solids) != 1:
        raise ValueError('OTA T01 timber floor must form one valid native solid.')
    return body
