"""Native, independent FBT6A bearing and pivot fit coupons.

All dimensions are model millimetres. These pieces are engineering test fixtures,
not prototype components. They use the same nominal bought hardware and saved
spreadsheet aliases as the wagon. Printing and measuring them is NOT RUN.
"""
import FreeCAD as App
from native import note


def parameter_rows():
    return [
        ('CouponFixtureAxleZ', 9.0, 'ENGINEERING', 'Bearing test fixture axle height above its bottom datum; 12.5 mm wheels clear 2 mm base by 0.75 mm.'),
        ('CouponFixturePilot', 1.3, 'PROVISIONAL', 'M1.6 self-tapped fixture pilot diameter; measure material and drill if needed.'),
        ('CouponPivotNominal', 3.0, 'ENGINEERING', 'Nominal shoulder diameter shared with running pivot; compare with actual measured shoulder.'),
    ]


def build_coupons(B):
    components = []

    def add(identifier, obj, process, description, explode=(0, 0, 0)):
        note(obj, 'CouponPurpose', description)
        note(obj, 'VerificationStatus', 'Physical printing, measurement and fit tests NOT RUN')
        note(obj, 'FitConvention', 'Quoted clearances are TOTAL diametral or TOTAL end float unless explicitly described otherwise.')
        components.append(dict(id=identifier, object=obj, process=process,
                               description=description, explode=list(explode),
                               colour=[0.28, 0.47, 0.57],
                               group='Verification geometry', reference=False,
                               coupon=True))
        return obj

    # Native Y-axis bearing seats reproduce the actual 3 mm carrier wall.
    # Cup flange recesses start at the labelled (-Y) face. Export rotates this
    # matrix -90 degrees about X so the bearing axis is vertical; the matching
    # carrier exports likewise present their cup openings upwards.
    seat_blank = B.box('CouponBearingWeb', 31, '$BogieCarrierThickness', 8,
                       -15.5, 0, 1.5)
    seat_base = B.box('CouponBearingFoot', 31, 8, 1.5, -15.5, -2, 0)
    seat_tools = []
    dots = []
    for i, clearance in enumerate([0.0, 0.05, 0.10, 0.15]):
        x = -11.25 + i * 7.5
        seat_tools.append(B.cyl('CouponBearingBodyTool%d' % i,
                               '($BearingBodyDiameter+%.3f mm)/2' % clearance,
                               '$BogieCarrierThickness+1 mm', x, -0.5, 6.0,
                               (0, 1, 0)))
        seat_tools.append(B.cyl('CouponBearingFlangeTool%d' % i,
                               '($BearingFlangeDiameter+%.3f mm)/2' % clearance,
                               '$BearingFlangeThickness+0.05 mm', x, 0, 6.0,
                               (0, 1, 0)))
        # One to four raised pips identify bores without a font dependency.
        for j in range(i + 1):
            dots.append(B.cyl('CouponBearingCode%d_%d' % (i, j), .24, .25,
                              x + (j - i / 2.0) * .85, -1.0, 1.45))
    seat = B.cut('CouponBearingSeatMatrix',
                 B.fuse('CouponBearingBlank', [seat_blank, seat_base] + dots),
                 B.fuse('CouponBearingTools', seat_tools))
    add('Coupon_Bearing_Seat_Matrix', seat, 'FDM Bambu X1C candidate PETG; rotate X -90 degrees for vertical bearing axis, matching carrier finish',
        'Four MU23 test seats, pip codes1/2/3/4 = 0.00/0.05/0.10/0.15 mm TOTAL diametral allowance on body and flange. Radial allowance is half each figure. Baseline wagon uses code3. Native Y-axis bores and 3 mm wall reproduce functional carrier; export rotation makes the bearing axis vertical. Flange recess depth = nominal flange plus0.05 mm AXIAL clearance. Test actual cup, do not force it.')

    # A one-axle bench fixture exposes both cups, wheel faces and both pinpoint
    # ends. Two screwed carriers slide independently by +/-0.6 mm. It measures
    # an actual wheelset/cup pair without springing decorative resin sideframes.
    fixture = B.box('CouponWheelFixturePlate', 15, 36, 2, -7.5, -18, 0)
    pilots = []
    for side in [-1, 1]:
        for sign in [-1, 1]:
            pilots.append(B.cyl('CouponFixturePilot_%s_%s' % (side, sign),
                                '$CouponFixturePilot/2', 3, sign * 4.5,
                                side * 15.5, -0.5))
    fixture = B.cut('CouponWheelFixtureBase', fixture,
                    B.fuse('CouponWheelFixturePilots', pilots))
    add('Coupon_Wheelset_Fixture_Base', fixture, 'FDM Bambu X1C PETG; broad bottom on bed',
        'Open one-axle bench fixture for two MU23 cups, one Dapol26 mm axle and four M1.6 screws. Fit carriers, measure actual cup cone depth and use slots to set free rotation with controlled TOTAL end float; suggested target0.10 mm remains provisional. Wheel/cup/screw hardware is bought separately. Pilot holes1.30 mm are provisional.')

    for side in [-1, 1]:
        tag = 'L' if side < 0 else 'R'
        outer = '$BogieCarrierInnerY' if side > 0 else '-$BogieCarrierInnerY-$BogieCarrierThickness'
        wall = B.box('CouponFixture%sWall' % tag, 6, '$BogieCarrierThickness',
                     '$CouponFixtureAxleZ-0.9 mm', -3, outer, 3.4)
        foot_y = '$BogieCarrierInnerY-0.4 mm' if side > 0 else '-$BogieCarrierInnerY-6.15 mm'
        foot = B.box('CouponFixture%sFoot' % tag, 13, 6.55, 1.4,
                     -6.5, foot_y, 2.0)
        holes = [B.cyl('CouponFixture%sSeatTool' % tag,
                       '($BearingBodyDiameter+$BearingSeatClearance)/2',
                       '$BogieCarrierThickness+1 mm', 0,
                       '%s*($BogieCarrierInnerY-0.5 mm)' % side,
                       '$CouponFixtureAxleZ', (0, side, 0)),
                 B.cyl('CouponFixture%sFlangeTool' % tag,
                       '($BearingFlangeDiameter+$BearingSeatClearance)/2',
                       '$BearingFlangeThickness+0.05 mm', 0,
                       '%s*$BogieCarrierInnerY' % side,
                       '$CouponFixtureAxleZ', (0, side, 0))]
        for sign in [-1, 1]:
            n = 'CouponFixture%sSlot%s' % (tag, sign)
            x = sign * 4.5
            y = side * 15.5
            radius = '$BogieMountHole/2'
            c1 = B.cyl(n+'EndA', radius, 2.0, x,
                       '%.3f mm-$BogieCarrierSlotTravel/2' % y, 1.8)
            c2 = B.cyl(n+'EndB', radius, 2.0, x,
                       '%.3f mm+$BogieCarrierSlotTravel/2' % y, 1.8)
            bridge = B.box(n+'Bridge', '$BogieMountHole',
                           '$BogieCarrierSlotTravel', 2.0,
                           '%.3f mm-$BogieMountHole/2' % x,
                           '%.3f mm-$BogieCarrierSlotTravel/2' % y, 1.8)
            holes.append(B.fuse(n, [c1, c2, bridge]))
        carrier = B.cut('CouponWheelFixture%sCarrier' % tag,
                        B.fuse('CouponFixture%sBlank' % tag, [wall, foot]),
                        B.fuse('CouponFixture%sTools' % tag, holes))
        add('Coupon_Wheelset_Fixture_'+tag+'_Carrier', carrier,
            'FDM Bambu X1C candidate PETG; rotate X +90 degrees for L or -90 degrees for R, bearing axis vertical as wagon carrier exports',
            'Removable '+tag+' fixture carrier. Bearing body/flange clearance0.10 mm TOTAL diameter;0.05 mm radial. Screw slots allow1.20 mm TOTAL travel, +/-0.60 mm for each carrier. Measure cup seating with flange seated; free rotation and end float tests remain NOT RUN.',
            (0, side*10, 4))

    # Actual pivot section, varied only by diametral fit. Numbered pips remain
    # below the test pad surface and therefore do not affect the bearing test.
    plate = B.box('CouponPivotBase', 40, 11, '$BogieBolsterThickness', -20, -5.5, 0)
    pucks = [plate]
    bores = []
    for i, clearance in enumerate([0.05, 0.10, 0.20, 0.30]):
        x = -15 + i*10
        pucks.append(B.cyl('CouponPivotPad%d' % i, 4,
                           1.4, x, 0, '$BogieBolsterThickness'))
        bores.append(B.cyl('CouponPivotTool%d' % i,
                           '($CouponPivotNominal+%.3f mm)/2' % clearance,
                           '$BogieBolsterThickness+2 mm', x, 0, -0.2))
        for j in range(i+1):
            pucks.append(B.cyl('CouponPivotCode%d_%d' % (i, j), .24, .25,
                               x + (j-i/2.0)*.85, -4.8,
                               '$BogieBolsterThickness-0.05 mm'))
    pivot = B.cut('CouponPivotFitMatrix',
                  B.fuse('CouponPivotMatrixBlank', pucks),
                  B.fuse('CouponPivotMatrixBores', bores))
    add('Coupon_Pivot_Fit_Matrix', pivot, 'FDM Bambu X1C PETG; base face on bed; use actual shoulder material',
        'Four3 mm shoulder test bores. Pip codes1/2/3/4 = 3.05/3.10/3.20/3.30 mm bores, giving0.05/0.10/0.20/0.30 mm TOTAL diametral clearance, half radially. Baseline wagon uses code3. Each test pad matches bolster1.8+1.4=3.2 mm axial thickness. Test actual measured shoulder, rotation, rocking and washer end float after printing.')

    B.d.recompute()
    return components
