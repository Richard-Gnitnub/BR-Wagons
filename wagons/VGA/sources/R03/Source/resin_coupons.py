"""Native R03 comparison coupons; values below are trials, not printer limits.

All features use normal Part primitives, expressions and Booleans. The saved
FCStd therefore edits and recomputes without this construction module.
"""
from native import Builder, parameter, driven, note


def build_resin_coupons(doc, construction):
    controls = doc.addObject('App::DocumentObjectGroup', 'ResinCouponControls')
    controls.Label = '06 Resin comparison coupons - trial dimensions in mm'
    for name, value, desc in [
        ('BaseThickness', 1.4, 'Backing plate; keep rigid while testing fine surface relief.'),
        ('CellPitch', 4.0, 'Spacing of comparison cells, shared by both coupons.'),
        ('RibLength', 2.4, 'Short supported rib beneath each paired test head.'),
        ('GrooveDepth', .15, 'All engraved test grooves share this depth.'),
        ('ChannelProjection', .70, 'Two supported return walls stand this far above the plate.'),
        ('ChannelGap', 1.20, 'Clear channel width between the paired walls.'),
    ]:
        parameter(controls, name, value, desc)
    for i, value in enumerate([.15, .20, .25, .30]):
        parameter(controls, 'HeadDiameter' + str(i + 1), value,
                  'Diameter column ' + str(i + 1) + ', left to right viewed from the feature face. Trial only.')
    for i, value in enumerate([.06, .08, .10, .12]):
        parameter(controls, 'HeadRelief' + str(i + 1), value,
                  'Relief row ' + str(i + 1) + ', from the notched lower edge upwards. Trial only.')
    for i, (groove, wall) in enumerate(zip([.08, .12, .15, .20], [.15, .20, .25, .30])):
        parameter(controls, 'GrooveWidth' + str(i + 1), groove,
                  'Engraved groove row ' + str(i + 1) + '. Trial only; lower values are not used on the wagon.')
        parameter(controls, 'ChannelWall' + str(i + 1), wall,
                  'Supported channel wall row ' + str(i + 1) + '. Trial only.')
    driven(controls, 'RibWidth', 'Fit.RibWidth')
    driven(controls, 'RibProjection', 'BodyDetails.RibFaceProjection')
    note(controls, 'Purpose', 'Compare washed, cured and painted samples. These are geometric trials, not Form Studio 1 minimum-feature claims. Record material, layer height, orientation, support contacts, wash, cure and paint.')
    note(controls, 'Indexing', 'View feature face upwards, with the single square corner cut-out at lower left. Fastener diameter increases left to right; relief increases bottom to top. One to four shallow edge notches identify columns/rows. Groove coupon has grooves on the left and channels on the right.')
    b = Builder(doc, construction)
    p = 'ResinCouponControls.'
    span = '5*' + p + 'CellPitch'
    base = b.box('ResinFastenerBase', span, span, p + 'BaseThickness',
                 '-2.5*' + p + 'CellPitch', '-2.5*' + p + 'CellPitch', 0)
    details = [base]
    for row in range(4):
        for col in range(4):
            cx = f'({col}-1.5)*{p}CellPitch'
            cy = f'({row}-1.5)*{p}CellPitch'
            diam = p + 'HeadDiameter' + str(col + 1)
            relief = p + 'HeadRelief' + str(row + 1)
            details.append(b.box(f'ResinMatrixRib_{row}_{col}', p + 'RibWidth', p + 'RibLength',
                                 p + 'RibProjection+.03 mm',
                                 cx + '-' + p + 'RibWidth/2', cy + '-' + p + 'RibLength/2',
                                 p + 'BaseThickness-.03 mm'))
            for side in [-1, 1]:
                details.append(b.cyl(f'ResinMatrixHead_{row}_{col}_{"L" if side < 0 else "R"}',
                                     diam + '/2', relief + '+.03 mm',
                                     cx + f'+{side}*({p}RibWidth/2-({diam})/2-.02 mm)', cy,
                                     p + 'BaseThickness+' + p + 'RibProjection-.03 mm'))
    matrix = b.fuse('ResinFastenerUnmarked', details)
    cutters = [b.box('ResinFastenerOriginNotch', 1.2, 1.2, p + 'BaseThickness+.2 mm',
                     '-2.5*' + p + 'CellPitch-.1 mm', '-2.5*' + p + 'CellPitch-.1 mm', -.1)]
    # One to four fine notches on the lower and left edges index columns/rows.
    for i in range(4):
        for j in range(i + 1):
            index = f'({i}-1.5)*{p}CellPitch+({j}-{i}/2)*.55 mm'
            cutters.append(b.box(f'ResinFastenerColumnMark_{i}_{j}', .25, .65, .30,
                                 index + '-.125 mm', '-2.5*' + p + 'CellPitch-.05 mm',
                                 p + 'BaseThickness-.25 mm'))
            cutters.append(b.box(f'ResinFastenerRowMark_{i}_{j}', .65, .25, .30,
                                 '-2.5*' + p + 'CellPitch-.05 mm', index + '-.125 mm',
                                 p + 'BaseThickness-.25 mm'))
    matrix = b.cut('Resin_Fastener_Matrix', matrix, b.fuse('ResinFastenerIndexCutters', cutters))
    note(matrix, 'Use', 'Feature face up, square corner notch at lower left. Columns left-to-right diameters0.15/0.20/0.25/0.30 mm; rows bottom-to-top relief0.06/0.08/0.10/0.12 mm. Paired heads on actual-width supported ribs. Baseline wagon is column2, row3. Inspect after primer and paint.')
    base = b.box('ResinGrooveBase', '6*' + p + 'CellPitch', span, p + 'BaseThickness',
                 '-3*' + p + 'CellPitch', '-2.5*' + p + 'CellPitch', 0)
    walls = [base]
    cutters = [b.box('ResinGrooveOriginNotch', 1.2, 1.2, p + 'BaseThickness+.2 mm',
                     '-3*' + p + 'CellPitch-.1 mm', '-2.5*' + p + 'CellPitch-.1 mm', -.1)]
    for row in range(4):
        cy = f'({row}-1.5)*{p}CellPitch'
        gw = p + 'GrooveWidth' + str(row + 1)
        cw = p + 'ChannelWall' + str(row + 1)
        cutters.append(b.box(f'ResinGroove_{row}', '2*' + p + 'CellPitch', gw,
                             p + 'GrooveDepth+.05 mm', '-2.5*' + p + 'CellPitch',
                             cy + '-(' + gw + ')/2', p + 'BaseThickness-' + p + 'GrooveDepth'))
        for side in [-1, 1]:
            wall_y = cy + (f'-{p}ChannelGap/2-({cw})' if side < 0 else f'+{p}ChannelGap/2')
            walls.append(b.box(f'ResinChannel_{row}_{"L" if side < 0 else "R"}',
                               '2*' + p + 'CellPitch', cw, p + 'ChannelProjection+.03 mm',
                               '.5*' + p + 'CellPitch', wall_y, p + 'BaseThickness-.03 mm'))
        for j in range(row + 1):
            cutters.append(b.box(f'ResinGrooveRowMark_{row}_{j}', .65, .25, .30,
                                 '-3*' + p + 'CellPitch-.05 mm',
                                 cy + f'+({j}-{row}/2)*.55 mm-.125 mm', p + 'BaseThickness-.25 mm'))
    grooves = b.cut('Resin_Groove_Channel_Matrix', b.fuse('ResinGrooveUnmarked', walls),
                    b.fuse('ResinGrooveCutters', cutters))
    note(grooves, 'Use', 'Feature face up, square corner notch lower left. Rows bottom-to-top: left-hand groove widths0.08/0.12/0.15/0.20 mm, all0.15 mm deep; right-hand channel walls0.15/0.20/0.25/0.30 mm, all0.70 mm high. Inspect open grooves and intact walls after wash, cure and paint. Lowest values are test specimens, not qualified model details.')
    doc.recompute()
    return {matrix.Name: matrix, grooves.Name: grooves}


def apply_resin_orientations(parts, coupons, printing):
    """Reviewable starting rotations only; they do not generate support trees."""
    for name, obj in parts.items():
        if name.startswith('Panel_'):
            rotation = [90 if 'Right' in name else -90, -25, 0]
            use = 'Outer panel face upwards, long axis tilted25 degrees; place support contacts on the inside and concealed edges. Check panel straightness after cure.'
        elif name == 'Fixed_Roof':
            rotation = [0, -30, 0]
            use = 'Outer crown upwards, long axis tilted30 degrees; support the hidden underside and edges. Inspect eave/key access and cupping in PreForm.'
        elif name.startswith('End_') or name.startswith('Buffer_'):
            end_a = name.endswith('A') if name.startswith('End_') else '_A_' in name
            rotation = [0, -65 if end_a else 65, 0]
            use = 'Exposed end or buffer face upwards with a25-degree face tilt. Support concealed back faces; keep contacts away from bores, heads and fine channels.'
        elif name.startswith('suspension_'):
            rotation = [90 if name.endswith('R') else -90, -20, 0]
            use = 'Axlebox detail face upwards, length tilted20 degrees. Support the inboard/back structure; keep bearing bores and locating faces clear and accessible for washing.'
        elif name == 'chassis':
            rotation = [180, -25, 0]
            use = 'Hidden deck top faces down at25 degrees, underframe detail faces up. Support deck edges and structure without contacting interfaces.'
        elif name == 'ballast_well':
            rotation = [0, -25, 0]
            use = 'Open-through ballast ring tilted25 degrees. No integral floor: the separate chassis supplies the floor only after assembly. Keep both opening faces accessible.'
        elif name == 'ballast_cover' or 'drawbar' in name:
            rotation = [180, -25, 0]
            use = 'Concealed lid top or socket ceiling towards the support side at25 degrees. Inspect socket access, support removal and clear locating faces.'
        else:
            rotation = [0, -25, 0]
            use = 'Retainer tilted25 degrees; support concealed underside. Ream and verify mounting clearance after cure.'
        printing(obj, rotation, 'R03 Form Studio 1 candidate orientation. ' + use + ' Final support design and process validation require PreForm and a physical print.')
    for name, obj in coupons.items():
        if name in ('Fit_Rib_Runner_Detail', 'Fit_Panel_Foot'):
            rotation = [90, -25, 0]
        elif name == 'Fit_Roof_Key':
            rotation = [0, -30, 0]
        elif name == 'Fit_Roof_Socket':
            rotation = [0, -65, 0]
        elif name in ('Fit_Deck_Edge', 'Fit_NEM_Socket'):
            rotation = [180, -25, 0]
        else:
            rotation = [0, -25, 0]
        printing(obj, rotation, 'R03 resin trial orientation; support the backing or concealed face, keeping tested details/interfaces free of support contacts. Use the same resin, layer profile, wash, cure and paint as the intended wagon.')
