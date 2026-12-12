"""BR BBA R01 -- new native FBT6A bogie definitions.

All geometry is saved as ordinary FreeCAD sketches, primitives, extrusions,
sweeps, fillets and Boolean features.  This module is used only to regenerate
the document; neither it nor a Python feature proxy is required to edit it.

Coordinates: x longitudinal (positive towards the nearest wagon end), y
transverse, z above rail.  The parent assembly places this bogie at both pivots.
The wheel, bearing, screw and wire objects are bought-item envelopes, not prints.
"""
import math
import FreeCAD as App
import Part
import Sketcher
from native import note, hide

V = App.Vector


def parameter_rows():
    """Only bogie-specific driving values; root supplies scale/WB/wheel/pivot."""
    return [
        ('BogieWheelBackToBack', 14.4, 'PUBLISHED -- Dapol', '4A-003-002; maker tolerance +/-0.1 mm total.'),
        ('BogieWheelWidth', 2.5, 'PROVISIONAL', 'Bought wheel total axial envelope; actual wheel thickness must be measured.'),
        ('BogieFlangeDepth', 0.65, 'PROVISIONAL', 'Radial envelope beyond tread; measure bought Dapol flange.'),
        ('BogieFlangeThickness', 0.65, 'PROVISIONAL', 'Axial flange envelope; not a claimed Dapol profile drawing.'),
        ('BogieAxleLength', 26.0, 'PUBLISHED -- Dapol', 'Length over pinpoint ends, not bearing spacing.'),
        ('BogieAxleDiameter', 2.0, 'PROVISIONAL', 'Axle shaft envelope; Dapol product page does not state diameter.'),
        ('BogieAxlePointLength', 1.75, 'PROVISIONAL', 'Nominal 60-degree pinpoint envelope; actual bought profile must be measured.'),
        ('BearingBodyDiameter', 2.0, 'PUBLISHED -- MU23', '3SMR MU23 top-hat bearing nominal body diameter.'),
        ('BearingFlangeDiameter', 3.0, 'PUBLISHED -- MU23', '3SMR MU23 nominal flange diameter.'),
        ('BearingBodyLength', 2.5, 'PUBLISHED -- MU23', 'Supplier overall length; flange/body split remains provisional.'),
        ('BearingFlangeThickness', 0.25, 'PROVISIONAL', 'Included within nominal 2.5 mm overall length; measure sample.'),
        ('BearingConeDepth', 1.6, 'PROVISIONAL', 'Cup face to virtual pinpoint contact. Not supplied by maker; coupon required.'),
        ('BearingConeMouthRadius', 0.92, 'PROVISIONAL', 'Cup mouth envelope; measure purchased MU23. Not a supplier dimension.'),
        ('BearingSeatClearance', 0.10, 'PROVISIONAL', 'TOTAL diametral clearance, i.e. 0.05 mm per radial side.'),
        ('BogieCarrierInnerY', 11.45, 'ENGINEERING -- PROVISIONAL', 'Centreline to inner flange-seat face. Slide carrier/shim after measuring cup depth.'),
        ('BogieCarrierThickness', 3.0, 'ENGINEERING', 'Functional FDM carrier thickness across y.'),
        ('BogieCarrierSlotTravel', 1.2, 'ENGINEERING -- PROVISIONAL', 'TOTAL lateral adjustment travel; +/-0.6 mm each carrier.'),
        ('BogieCarrierLugThickness', 1.4, 'ENGINEERING', 'Removable carrier mounting lug thickness.'),
        ('BogieMountX', 4.0, 'ENGINEERING', 'Half longitudinal spacing of the carrier screws.'),
        ('BogieMountY', 9.7, 'ENGINEERING', 'Transverse screw centre, either side of centreline.'),
        ('BogieMountHole', 1.8, 'ENGINEERING -- PROVISIONAL', 'M1.6 clearance hole: 0.2 mm TOTAL diametral allowance.'),
        ('BogieSideFrameInnerY', 14.55, 'INFERRED / ENGINEERING', 'Cosmetic frame inner face; scaled BR journal centres and OO carrier packaging.'),
        ('BogieSideFrameThickness', 0.8, 'ENGINEERING', 'Visible resin frame thickness; back of recess retains 0.5 mm.'),
        ('BogieSideFrameRecess', 0.3, 'ENGINEERING', 'Depth from outer face; preserves a continuous load-free backing web.'),
        ('BogieSpringMajorRadius', 0.96, 'INFERRED', 'Cosmetic helical spring centreline radius; primary coil layout documented.'),
        ('BogieSpringWireRadius', 0.18, 'ENGINEERING -- PROVISIONAL', '0.36 mm diameter; supported cosmetic coil, coupon before printing.'),
        ('BogieSpringPitch', 0.60, 'INFERRED / ENGINEERING', 'Cosmetic helix pitch, clear gap 0.24 mm nominal.'),
        ('BogieSpringHeight', 3.0, 'INFERRED', 'Five turns; exact spring drawing has not been examined.'),
        ('BogieSpringOffsetX', 3.15, 'INFERRED', 'Spring centres either side of each axlebox.'),
        ('BogieSpringY', 15.05, 'INFERRED / ENGINEERING', 'Transverse spring centre; OO cosmetic packaging.'),
        ('BogieRotorRadius', 4.6, 'INFERRED', 'Cosmetic wheel-face brake disc radius, not a functional brake surface.'),
        ('BogieRotorThickness', 0.45, 'ENGINEERING', 'Stationary cosmetic disc with integrated support/calliper.'),
        ('BogieRotorGap', 0.45, 'ENGINEERING -- PROVISIONAL', 'Axial gap PER wheel face to stationary disc. Recheck measured wheel width.'),
        ('BogieRotorHoleRadius', 1.5, 'ENGINEERING', 'Axle clearance radius, nominal 0.5 mm radial gap to 2 mm axle.'),
        ('BogieBolsterLength', 10.8, 'ENGINEERING', 'FDM bolster longitudinal length, clear of wheel envelopes.'),
        ('BogieBolsterWidth', 22.4, 'ENGINEERING', 'FDM bolster transverse width.'),
        ('BogieBolsterThickness', 1.8, 'ENGINEERING', 'Bolster cross-member thickness below central pad.'),
        ('BogiePivotBore', 3.2, 'ENGINEERING -- PROVISIONAL', 'For 3 mm shoulder: 0.2 mm TOTAL diametral clearance.'),
        ('BogieSideBearerY', 8.0, 'ENGINEERING', 'Centreline to the two supporting pads.'),
        ('BogieSideBearerGap', 0.25, 'ENGINEERING -- PROVISIONAL', 'VERTICAL gap below body nominal pivot seating plane.'),
        ('BogieDetailPinDiameter', 0.8, 'ENGINEERING -- PROVISIONAL', 'Hidden resin location pins; matching holes add 0.2 mm total diameter.'),
        ('BogieHandwheelRadius', 2.65, 'INFERRED', 'Handbrake wheel radius from Craig side outline, compared with photos.'),
        ('BogieHandwheelOuterY', 16.5, 'INFERRED / ENGINEERING', 'Maximum half-width including handwheel face: bogie maximum 33 mm.'),
        ('BogieHandwheelBore', 1.0, 'ENGINEERING -- PROVISIONAL', '0.8 mm brass cross-shaft plus 0.2 mm TOTAL diametral allowance.'),
    ]


def _coord_sketch(B, name, points, y):
    """Fully constrained native XZ sketch with live coordinate dimensions.

    Every segment endpoint has two dimensional constraints. Joined endpoints
    share the same expressions. This intentionally avoids redundant coincident
    constraints; the resulting wires remain exactly closed on recompute.
    """
    sk = B.add('Sketcher::SketchObject', name)
    sk.Placement = App.Placement(V(0, B.val(y), 0), App.Rotation(V(1, 0, 0), 90))
    B.ex(sk, 'Placement.Base.y', y)
    for k, (a, b) in enumerate(zip(points, points[1:] + points[:1])):
        gi = sk.addGeometry(Part.LineSegment(V(B.val(a[0]), B.val(a[1]), 0),
                                               V(B.val(b[0]), B.val(b[1]), 0)), False)
        for pi, point in [(1, a), (2, b)]:
            for axis, value in zip('XY', point):
                ci = sk.addConstraint(Sketcher.Constraint('Distance' + axis, gi, pi, B.val(value)))
                sk.renameConstraint(ci, 'E%dP%d%s' % (k, pi, axis))
                sk.setExpression('Constraints[%d]' % ci, B.expr(value))
    note(sk, 'Evidence', 'Craig 1999 BB001B side outline; coordinate tracing and OO construction adjustments. Not a bogie GA dimension drawing.')
    return sk


def _profile_solid(B, name, points, y, side, thickness):
    sk = _coord_sketch(B, name + '_Sketch', points, y)
    return B.extrude(name + '_Extrude', sk, (0, side, 0), thickness)


def _round_profile(B, name, base, radius):
    B.d.recompute()
    edges = []
    for i, edge in enumerate(base.Shape.Edges, 1):
        vv = edge.Vertexes
        if len(vv) == 2:
            d = vv[1].Point - vv[0].Point
            if abs(d.x) < 1.e-7 and abs(d.z) < 1.e-7 and abs(d.y) > 1.e-5:
                edges.append((i, B.val(radius), B.val(radius)))
    f = B.add('Part::Fillet', name)
    f.Base = base
    f.Edges = edges
    note(f, 'RadiusConvention', 'In-plane outline fillet. Native feature remains editable.')
    return f


def _slot(B, name, x, y, z, height):
    # Slot centres shift along y, giving the carrier a measured adjustment range.
    r = '$BogieMountHole/2'
    d = '$BogieCarrierSlotTravel/2'
    c1 = B.cyl(name + '_EndA', r, height, x, '(' + y + ')-(' + d + ')', z)
    c2 = B.cyl(name + '_EndB', r, height, x, '(' + y + ')+(' + d + ')', z)
    bridge = B.box(name + '_Bridge', '$BogieMountHole', '$BogieCarrierSlotTravel', height,
                   '(' + x + ')-$BogieMountHole/2', '(' + y + ')-$BogieCarrierSlotTravel/2', z)
    return B.fuse(name, [c1, c2, bridge])


def _spring(B, name, x, y):
    z = '$WheelDiameter/2-2.1 mm'
    h = B.add('Part::Helix', name + '_Helix')
    for prop, val in [('Radius', '$BogieSpringMajorRadius'), ('Pitch', '$BogieSpringPitch'),
                      ('Height', '$BogieSpringHeight'), ('Placement.Base.x', x),
                      ('Placement.Base.y', y), ('Placement.Base.z', z)]:
        B.ex(h, prop, val)
    sk = B.add('Sketcher::SketchObject', name + '_WireSection')
    sk.Placement = App.Placement(V(), App.Rotation(V(1, 0, 0), 90))
    B.ex(sk, 'Placement.Base.x', '(' + x + ')+$BogieSpringMajorRadius')
    B.ex(sk, 'Placement.Base.y', y)
    B.ex(sk, 'Placement.Base.z', z)
    gi = sk.addGeometry(Part.Circle(V(0, 0, 0), V(0, 0, 1), B.val('$BogieSpringWireRadius')), False)
    sk.addConstraint(Sketcher.Constraint('Coincident', gi, 3, -1, 1))
    ci = sk.addConstraint(Sketcher.Constraint('Radius', gi, B.val('$BogieSpringWireRadius')))
    sk.setExpression('Constraints[%d]' % ci, B.expr('$BogieSpringWireRadius'))
    sw = B.add('Part::Sweep', name + '_NativeSweep')
    sw.Sections = [sk]
    sw.Spine = (h, ['Edge1'])
    sw.Solid = True
    sw.Frenet = True
    note(sw, 'Function', 'Supported cosmetic primary coil; not working suspension.')
    return sw


def build_bogie(B):
    components = []

    def add(identifier, obj, process, description, explode, colour, reference=False):
        obj.Label = identifier.replace('_', ' ')
        note(obj, 'ComponentID', identifier)
        note(obj, 'ManufacturingProcess', process)
        note(obj, 'EngineeringDescription', description)
        note(obj, 'PrototypeBasis', 'New FBT6A reconstruction. BR BB001B Issue 2, Craig BB001B 1999; no WU83 donor geometry.')
        note(obj, 'PhysicalVerification', 'NOT RUN')
        if reference:
            note(obj, 'ReferenceOnly', 'Bought-item envelope. Do not print as running hardware.')
        try:
            obj.ViewObject.ShapeColor = tuple(colour)
            obj.ViewObject.LineColor = (0.12, 0.12, 0.12)
            obj.ViewObject.Deviation = 0.05
            obj.ViewObject.AngularDeflection = 10.0
        except Exception:
            pass
        components.append(dict(id=identifier, object=obj, process=process,
                               description=description, explode=list(explode),
                               colour=list(colour), group='Bogies', reference=reference))
        return obj

    dark = (0.18, 0.20, 0.21)
    carrier_colour = (0.23, 0.25, 0.26)
    metal = (0.48, 0.50, 0.52)
    brass = (0.66, 0.49, 0.22)
    az = '$WheelDiameter/2'
    plate_bottom = '$PivotSeatZ-1.4 mm-$BogieBolsterThickness'
    plate_top = '$PivotSeatZ-1.4 mm'
    lug_bottom = '(' + plate_bottom + ')-$BogieCarrierLugThickness'

    # Central cross bolster, independent of removable bearing side carriers.
    bplate = B.box('FBT6_BolsterPlate', '$BogieBolsterLength', '$BogieBolsterWidth',
                   '$BogieBolsterThickness', '-$BogieBolsterLength/2',
                   '-$BogieBolsterWidth/2', plate_bottom)
    pad = B.cyl('FBT6_CentrePad', 4.0, 1.4, 0, 0, plate_top)
    pads = [pad]
    for side in [-1, 1]:
        pads.append(B.cyl('FBT6_SideBearerPad_' + str(side).replace('-', 'N'), 1.7,
                          '1.4 mm-$BogieSideBearerGap', 0,
                          str(side) + '*$BogieSideBearerY', plate_top))
    bolster = B.fuse('FBT6_BolsterBlank', [bplate] + pads)
    holes = [B.cyl('FBT6_PivotBoreTool', '$BogiePivotBore/2', 10, 0, 0, '$PivotSeatZ-6 mm')]
    for side in [-1, 1]:
        for k in [-1, 1]:
            name = 'FBT6_Mount_' + ('L' if side < 0 else 'R') + ('F' if k > 0 else 'B')
            holes.append(B.cyl(name + '_Tool', '$BogieMountHole/2', 8,
                               str(k) + '*$BogieMountX', str(side) + '*$BogieMountY',
                               '$PivotSeatZ-6 mm'))
            nut = B.add('Part::Prism', name + '_NutTrapTool')
            nut.Polygon = 6
            nut.Circumradius = 1.85
            nut.Height = 1.3
            for prop, value in [('Placement.Base.x', str(k) + '*$BogieMountX'),
                                ('Placement.Base.y', str(side) + '*$BogieMountY'),
                                ('Placement.Base.z', plate_top + '-1.15 mm')]:
                B.ex(nut, prop, value)
            holes.append(nut)
    bolster = B.cut('FBT6_Bolster', bolster, B.fuse('FBT6_BolsterHoleTools', holes))
    add('FBT6_Bolster', bolster, 'FDM PETG or dimensionally stable tough resin',
        'Removable cross bolster. M1.6 carrier screws with captive hex nuts; 3.2 mm centre bore for a 3 mm shoulder. Side-bearer tops sit 0.25 mm below pivot plane.',
        (0, 0, 12), carrier_colour)

    for side in [-1, 1]:
        tag = 'L' if side < 0 else 'R'
        sy = lambda expr: str(side) + '*(' + expr + ')'
        # Carriers contain the bearing seats; cosmetics never carry axle loads.
        y0 = '$BogieCarrierInnerY' if side > 0 else '-$BogieCarrierInnerY-$BogieCarrierThickness'
        beam = B.box('FBT6_' + tag + '_CarrierBeam', '$BogieWheelbase+5.2 mm',
                     '$BogieCarrierThickness', 3.2,
                     '-$BogieWheelbase/2-2.6 mm', y0, '$WheelDiameter/2+2.0 mm')
        blanks = [beam]
        cuts = []
        for end in [-1, 1]:
            x = str(end) + '*$BogieWheelbase/2'
            name = 'FBT6_' + tag + ('A' if end < 0 else 'B')
            blanks.append(B.cyl(name + '_BearingBoss', 2.25, '$BogieCarrierThickness', x,
                                sy('$BogieCarrierInnerY'), az, (0, side, 0)))
            # Continuous web joins circular bearing boss to the upper carrier.
            blanks.append(B.box(name + '_BearingWeb', 4.5, '$BogieCarrierThickness', 2.1,
                                '(' + x + ')-2.25 mm', y0, az))
            cuts.append(B.cyl(name + '_BearingBoreTool', '($BearingBodyDiameter+$BearingSeatClearance)/2',
                              '$BogieCarrierThickness+1 mm', x,
                              sy('$BogieCarrierInnerY-0.5 mm'), az, (0, side, 0)))
            cuts.append(B.cyl(name + '_BearingFlangeRecessTool',
                              '($BearingFlangeDiameter+$BearingSeatClearance)/2',
                              '$BearingFlangeThickness+0.05 mm', x,
                              sy('$BogieCarrierInnerY'), az, (0, side, 0)))
            cuts.append(B.cyl(name + '_RotorLocationTool',
                              '($BogieDetailPinDiameter+0.2 mm)/2', 1.5, x,
                              sy('$BogieCarrierInnerY-0.1 mm'), '$WheelDiameter/2+4.6 mm',
                              (0, side, 0)))
            # Cosmetic axlebox backing plate sits in this outer relief, with
            # 0.05 mm lateral and 0.15 mm edge clearance. It is not load bearing.
            relief_y = '$BogieSideFrameInnerY-0.55 mm' if side > 0 else '-$BogieSideFrameInnerY-0.5 mm'
            cuts.append(B.box(name + '_AxleboxBackRelief', 9.2, 1.05, 6.2,
                              '(' + x + ')-4.6 mm', relief_y, '$WheelDiameter/2-2.35 mm'))
        for k in [-1, 1]:
            x = str(k) + '*$BogieMountX'
            # Inner lug meets the underside of the bolster; an elongated hole
            # permits lateral seating adjustment without bending a resin frame.
            ly = '$BogieMountY-1.8 mm' if side > 0 else '-$BogieCarrierInnerY-0.2 mm'
            lw = '$BogieCarrierInnerY-$BogieMountY+2.0 mm'
            blanks.append(B.box('FBT6_' + tag + '_CarrierLug_' + str(k).replace('-', 'N'),
                                3.8, lw, '$BogieCarrierLugThickness',
                                '(' + x + ')-1.9 mm', ly, lug_bottom))
            cuts.append(_slot(B, 'FBT6_' + tag + '_AdjustSlot_' + str(k).replace('-', 'N'),
                              x, sy('$BogieMountY'), '(' + lug_bottom + ')-0.2 mm',
                              '$BogieCarrierLugThickness+0.4 mm'))
        # Two cosmetic frame locating-pin bores, accessible with the carrier off.
        for k in [-1, 1]:
            cuts.append(B.cyl('FBT6_' + tag + '_FramePinTool_' + str(k).replace('-', 'N'),
                              '($BogieDetailPinDiameter+0.2 mm)/2', 2.5,
                              str(k) + '*6 mm',
                              sy('$BogieCarrierInnerY+$BogieCarrierThickness-2 mm'),
                              '$WheelDiameter/2+3.4 mm', (0, side, 0)))
        carrier = B.cut('FBT6_' + tag + '_BearingCarrier',
                        B.fuse('FBT6_' + tag + '_CarrierBlank', blanks),
                        B.fuse('FBT6_' + tag + '_CarrierTools', cuts))
        add('FBT6_' + tag + '_BearingCarrier', carrier, 'FDM PETG; finish bearing seats with a reamer',
            'Removable lateral bearing carrier. MU23 cup-seat dimensions are nominal; cone depth and running fit remain provisional. Slots allow +/-0.6 mm transverse adjustment.',
            (0, side * 18, 0), carrier_colour)

        # The characteristic FBT6 waisted side frame, traced from Craig's side
        # elevation and made with a fully dimensioned native closed sketch.
        pts = [
            ('-$BogieWheelbase/2-9.2 mm', '$WheelDiameter/2+3.1 mm'),
            ('-$BogieWheelbase/2-8.4 mm', '$WheelDiameter/2+4.2 mm'),
            ('-$BogieWheelbase/2-2.0 mm', '$WheelDiameter/2+6.8 mm'),
            ('-$BogieWheelbase/2+1.5 mm', '$WheelDiameter/2+6.8 mm'),
            ('-$BogieWheelbase/2+7.4 mm', '$WheelDiameter/2+5.6 mm'),
            ('$BogieWheelbase/2-7.4 mm', '$WheelDiameter/2+5.6 mm'),
            ('$BogieWheelbase/2-1.5 mm', '$WheelDiameter/2+6.8 mm'),
            ('$BogieWheelbase/2+2.0 mm', '$WheelDiameter/2+6.8 mm'),
            ('$BogieWheelbase/2+8.4 mm', '$WheelDiameter/2+4.2 mm'),
            ('$BogieWheelbase/2+9.2 mm', '$WheelDiameter/2+3.1 mm'),
            ('$BogieWheelbase/2+9.2 mm', '$WheelDiameter/2+2.4 mm'),
            ('$BogieWheelbase/2-1.2 mm', '$WheelDiameter/2+2.4 mm'),
            ('$BogieWheelbase/2-7.4 mm', '$WheelDiameter/2+0.4 mm'),
            (0, '$WheelDiameter/2-0.6 mm'),
            ('-$BogieWheelbase/2+7.4 mm', '$WheelDiameter/2+0.4 mm'),
            ('-$BogieWheelbase/2+1.2 mm', '$WheelDiameter/2+2.4 mm'),
            ('-$BogieWheelbase/2-9.2 mm', '$WheelDiameter/2+2.4 mm'),
        ]
        frame = _profile_solid(B, 'FBT6_' + tag + '_FrameOutline', pts,
                               sy('$BogieSideFrameInnerY'), side, '$BogieSideFrameThickness')
        frame = _round_profile(B, 'FBT6_' + tag + '_FrameOutlineRounds', frame, 0.25)
        recess_pts = [
            ('-$BogieWheelbase*0.27', '$WheelDiameter/2+4.8 mm'),
            ('$BogieWheelbase*0.27', '$WheelDiameter/2+4.8 mm'),
            ('$BogieWheelbase*0.20', '$WheelDiameter/2+3.1 mm'),
            (0, '$WheelDiameter/2+1.5 mm'),
            ('-$BogieWheelbase*0.20', '$WheelDiameter/2+3.1 mm'),
        ]
        recess = _profile_solid(B, 'FBT6_' + tag + '_FrameRecess', recess_pts,
                               sy('$BogieSideFrameInnerY+$BogieSideFrameThickness-$BogieSideFrameRecess'),
                               side, '$BogieSideFrameRecess+0.1 mm')
        frame = B.cut('FBT6_' + tag + '_RecessedSideframe', frame, recess)
        detail = [frame]
        # Recess webs and strengthening flanges; individually native features.
        for k in [-2, -1, 0, 1, 2]:
            x = k * 2.2
            y = '$BogieSideFrameInnerY+$BogieSideFrameThickness-$BogieSideFrameRecess'
            yy = y if side > 0 else '-(' + y + ')-$BogieSideFrameRecess'
            detail.append(B.box('FBT6_' + tag + '_RecessRib_' + str(k).replace('-', 'N'),
                                0.45, '$BogieSideFrameRecess', 3.55, x - 0.225, yy,
                                '$WheelDiameter/2+1.45 mm'))
        for k in [-1, 1]:
            detail.append(B.cyl('FBT6_' + tag + '_FramePin_' + str(k).replace('-', 'N'),
                                '$BogieDetailPinDiameter/2', 1.8, str(k) + '*6 mm',
                                sy('$BogieSideFrameInnerY'), '$WheelDiameter/2+3.4 mm', (0, -side, 0)))
        # Outward handbrake shaft support belongs only to this end of the bogie.
        brake_x = '$BogieWheelbase/2+7.6 mm'
        br_pts = [('$BogieWheelbase/2+5.8 mm', '$WheelDiameter/2+3.3 mm'),
                  ('$BogieWheelbase/2+8.4 mm', '$WheelDiameter/2+3.3 mm'),
                  ('$BogieWheelbase/2+8.0 mm', '$WheelDiameter/2+0.4 mm'),
                  ('$BogieWheelbase/2+6.2 mm', '$WheelDiameter/2+0.4 mm')]
        br = _profile_solid(B, 'FBT6_' + tag + '_HandbrakeBracket', br_pts,
                            sy('$BogieSideFrameInnerY'), side, '$BogieSideFrameThickness')
        detail.append(br)
        frame = B.fuse('FBT6_' + tag + '_SideframeDetailed', detail)
        tools = [B.cyl('FBT6_' + tag + '_HandbrakeShaftTool', 0.55, 3.0, brake_x,
                       sy('$BogieSideFrameInnerY-1 mm'), '$WheelDiameter/2+1.4 mm', (0, side, 0))]
        # Small axlebox assemblies locate onto the back of the cosmetic frame.
        for end in [-1, 1]:
            for dx in [-1.2, 1.2]:
                tools.append(B.cyl('FBT6_' + tag + '_AxleboxPinTool_' + str(end).replace('-', 'N') + '_' + str(dx).replace('-', 'N').replace('.', '_'),
                                   0.50, 0.75, str(end) + '*$BogieWheelbase/2+' + str(dx) + ' mm',
                                   sy('$BogieSideFrameInnerY-0.1 mm'), '$WheelDiameter/2+3.4 mm', (0, side, 0)))
        frame = B.cut('FBT6_' + tag + '_Sideframe', frame, B.fuse('FBT6_' + tag + '_FrameSmallBores', tools))
        add('FBT6_' + tag + '_Sideframe', frame, 'Form Studio 1 resin',
            'Native waisted frame with tapered ends, recessed centre, ribs, handbrake bracket and hidden locating pins. Fine profile follows the inspected Craig drawing; exact section gauges are inferred.',
            (0, side * 32, 5), dark)

        for end in [-1, 1]:
            et = 'A' if end < 0 else 'B'
            tag2 = tag + et
            x = str(end) + '*$BogieWheelbase/2'
            # The bearing box and two coils form one repairable decorative part.
            y = '$BogieSideFrameInnerY-0.50 mm' if side > 0 else '-$BogieSideFrameInnerY+0.05 mm'
            backs = [B.box('FBT6_' + tag2 + '_AxleboxBack', 8.9, 0.45, 5.8,
                           '(' + x + ')-4.45 mm', y, '$WheelDiameter/2-2.2 mm')]
            by = '$BogieSideFrameInnerY-0.10 mm' if side > 0 else '-$BogieSideFrameInnerY-1.40 mm'
            backs.append(B.box('FBT6_' + tag2 + '_AxleboxShell', 3.6, 1.5, 3.6,
                               '(' + x + ')-1.8 mm', by, '$WheelDiameter/2-1.8 mm'))
            backs.append(B.cyl('FBT6_' + tag2 + '_AxleboxCap', 1.45, 0.45, x,
                               sy('$BogieSideFrameInnerY+1.20 mm'), az, (0, side, 0)))
            backs.append(B.cyl('FBT6_' + tag2 + '_AxleboxCapBoss', 0.75, 0.2, x,
                               sy('$BogieSideFrameInnerY+1.60 mm'), az, (0, side, 0)))
            for sx in [-1, 1]:
                springx = '(' + x + ')+' + str(sx) + '*$BogieSpringOffsetX'
                springy = sy('$BogieSpringY')
                backs.append(_spring(B, 'FBT6_' + tag2 + '_Spring_' + str(sx).replace('-', 'N'), springx, springy))
                for capid, zz in [('Bottom', '$WheelDiameter/2-2.3 mm'),
                                  ('Top', '$WheelDiameter/2-2.1 mm+$BogieSpringHeight-0.1 mm')]:
                    backs.append(B.cyl('FBT6_' + tag2 + '_' + capid + 'SpringSeat_' + str(sx).replace('-', 'N'),
                                       1.25, 0.45, springx, springy, zz))
            for dx in [-1.2, 1.2]:
                backs.append(B.cyl('FBT6_' + tag2 + '_AxleboxPin_' + str(dx).replace('-', 'N').replace('.', '_'),
                                   0.4, 0.65, '(' + x + ')+' + str(dx) + ' mm',
                                   sy('$BogieSideFrameInnerY-0.05 mm'), '$WheelDiameter/2+3.4 mm', (0, side, 0)))
            box = B.fuse('FBT6_' + tag2 + '_AxleboxAndCoils', backs)
            add('FBT6_' + tag2 + '_AxleboxAndCoils', box, 'Form Studio 1 tough detail resin',
                'Replaceable cosmetic roller axlebox with paired native helical coils and hidden backing web. Coil wire 0.36 mm; not working suspension. Backplate/pins are model manufacturing additions.',
                (end * 3, side * 45, -3), dark)

            # Fixed cosmetic rotor rings deliberately do not rub the bought
            # wheel. On the real wagon the wheel-face rotor rotates with it.
            ry = '$BogieWheelBackToBack/2+$BogieWheelWidth+$BogieRotorGap'
            ring = B.cyl('FBT6_' + tag2 + '_DiscBlank', '$BogieRotorRadius', '$BogieRotorThickness',
                          x, sy(ry), az, (0, side, 0))
            hole = B.cyl('FBT6_' + tag2 + '_DiscCentreTool', '$BogieRotorHoleRadius',
                          '$BogieRotorThickness+0.4 mm', x, sy('(' + ry + ')-0.2 mm'), az, (0, side, 0))
            ring = B.cut('FBT6_' + tag2 + '_DiscAnnulus', ring, hole)
            yy = ry if side > 0 else '-(' + ry + ')-0.9 mm'
            parts = [ring, B.box('FBT6_' + tag2 + '_CalliperBody', 4.2, 0.9, 1.7,
                                 '(' + x + ')-2.1 mm', yy, '$WheelDiameter/2+3.7 mm')]
            ly = '(' + ry + ')+$BogieRotorThickness/2' if side > 0 else '-$BogieCarrierInnerY'
            parts.append(B.box('FBT6_' + tag2 + '_DiscMountArm', 1.4,
                               '$BogieCarrierInnerY-((' + ry + ')+$BogieRotorThickness/2)', 0.75,
                               '(' + x + ')-0.7 mm', ly, '$WheelDiameter/2+4.25 mm'))
            parts.append(B.cyl('FBT6_' + tag2 + '_DiscMountPin', '$BogieDetailPinDiameter/2', 1.2,
                               x, sy('$BogieCarrierInnerY'), '$WheelDiameter/2+4.6 mm', (0, side, 0)))
            for k in range(8):
                angle = k * math.pi / 4
                bx = '(' + x + ')+' + str(3.8 * math.cos(angle)) + ' mm'
                bz = '$WheelDiameter/2+' + str(3.8 * math.sin(angle)) + ' mm'
                parts.append(B.cyl('FBT6_' + tag2 + '_DiscBolt_' + str(k), 0.23, 0.15, bx,
                                   sy('(' + ry + ')+$BogieRotorThickness-0.02 mm'), bz, (0, side, 0)))
            rotor = B.fuse('FBT6_' + tag2 + '_DiscAndCalliper', parts)
            note(rotor, 'ModelCompromise', 'Stationary cosmetic disc representation, supported by hidden calliper arm; prototype wheel-face brake disc rotates. Maintain stated wheel-face gap.')
            add('FBT6_' + tag2 + '_DiscAndCalliper', rotor, 'Form Studio 1 resin',
                'Air-disc brake cosmetic assembly, four per bogie. Native annular disc, bolt heads, calliper and removable carrier pin. A provisional 0.45 mm axial gap separates each from its metal wheel.',
                (0, side * 10, -5), metal)

            # Bought MU23 cup: an explicit reference envelope records which
            # dimensions remain unverified instead of pretending a sample fit.
            bearingbody = B.cyl('FBT6_' + tag2 + '_MU23Body', '$BearingBodyDiameter/2',
                                 '$BearingBodyLength-$BearingFlangeThickness', x,
                                 sy('$BogieCarrierInnerY+$BearingFlangeThickness'), az, (0, side, 0))
            flange = B.cyl('FBT6_' + tag2 + '_MU23Flange', '$BearingFlangeDiameter/2',
                           '$BearingFlangeThickness', x, sy('$BogieCarrierInnerY'), az, (0, side, 0))
            cupblank = B.fuse('FBT6_' + tag2 + '_MU23Blank', [bearingbody, flange])
            cone = B.add('Part::Cone', 'FBT6_' + tag2 + '_MU23ConeTool')
            cone.Placement = App.Placement(V(), App.Rotation(V(0, 0, 1), V(0, side, 0)))
            for prop, value in [('Radius1', '$BearingConeMouthRadius'), ('Radius2', 0.001), ('Height', '$BearingConeDepth'),
                                ('Placement.Base.x', x), ('Placement.Base.y', sy('$BogieCarrierInnerY')),
                                ('Placement.Base.z', az)]:
                if isinstance(value, str):
                    B.ex(cone, prop, value)
                else:
                    setattr(cone, prop, value)
            cup = B.cut('FBT6_' + tag2 + '_MU23Reference', cupblank, cone)
            add('FBT6_' + tag2 + '_MU23Reference', cup, 'BOUGHT -- 3SMR MU23 brass top-hat cup',
                'Nominal body 2 mm, flange 3 mm, total length 2.5 mm. Flange thickness and cone depth are provisional. Axial fit must be set with a real wheelset and coupon.',
                (0, side * 23, -3), brass, True)

        # Solid white handwheel, as depicted by the dated drawing/photos.
        hx = '$BogieWheelbase/2+7.6 mm'
        hy = '$BogieHandwheelOuterY-0.45 mm'
        hw = B.cyl('FBT6_' + tag + '_HandwheelPlate', '$BogieHandwheelRadius', 0.45,
                    hx, sy(hy), '$WheelDiameter/2+1.4 mm', (0, side, 0))
        hub = B.cyl('FBT6_' + tag + '_HandwheelHub', 0.8, 0.35,
                     hx, sy('$BogieHandwheelOuterY-0.65 mm'), '$WheelDiameter/2+1.4 mm', (0, side, 0))
        hw = B.fuse('FBT6_' + tag + '_HandwheelBlank', [hw, hub])
        tool = B.cyl('FBT6_' + tag + '_HandwheelBoreTool', '$BogieHandwheelBore/2', 1.5,
                     hx, sy('$BogieHandwheelOuterY-1 mm'), '$WheelDiameter/2+1.4 mm', (0, side, 0))
        hw = B.cut('FBT6_' + tag + '_Handwheel', hw, tool)
        add('FBT6_' + tag + '_Handwheel', hw, 'Form Studio 1 resin; white finish',
            'Separate handbrake wheel on bought 0.8 mm brass cross-shaft. 1 mm bore has 0.2 mm total diametral allowance, provisional.',
            (8, side * 53, 0), (0.83, 0.83, 0.80))

        # M1.6 screw envelopes illustrate access from underneath, not taps in
        # brittle cosmetic resin. Nuts are bought parts, seated in native traps.
        for k in [-1, 1]:
            name = 'FBT6_' + tag + '_CarrierScrew_' + ('F' if k > 0 else 'B')
            x = str(k) + '*$BogieMountX'
            y = sy('$BogieMountY')
            shaft = B.cyl(name + '_Shaft', 0.8, 3.5, x, y, '(' + lug_bottom + ')-0.2 mm')
            head = B.cyl(name + '_Head', 1.4, 0.9, x, y, '(' + lug_bottom + ')-0.9 mm')
            screw = B.fuse(name, [shaft, head])
            add(name, screw, 'BOUGHT -- M1.6 screw and nut; final length on fit trial',
                'Nominal M1.6 hardware envelope. Tool access is from below; this geometry does not certify a purchased screw head dimension.',
                (0, 0, -12), metal, True)

    # Outward air-brake mechanism and transverse support. Its internal geometry
    # is reconstructed, kept separate so better evidence can replace it.
    bx = '$BogieWheelbase/2+7.7 mm'
    beam = B.box('FBT6_BrakeTransom', 2.4, '$BogieSideFrameInnerY*2', 0.9,
                 '(' + bx + ')-1.2 mm', '-$BogieSideFrameInnerY', '$WheelDiameter/2+3.0 mm')
    cyl = B.cyl('FBT6_BrakeActuatorBarrel', 1.65, 4.2,
                '$BogieWheelbase/2+4.4 mm', 0, '$WheelDiameter/2+1.1 mm', (1, 0, 0))
    bracket = B.box('FBT6_BrakeActuatorSaddle', 3.0, 3.2, 1.3,
                    '$BogieWheelbase/2+5 mm', -1.6, '$WheelDiameter/2+2.0 mm')
    mechanism = B.fuse('FBT6_BrakeActuatorAndTransomBlank', [beam, cyl, bracket])
    shaft_relief = B.cyl('FBT6_BrakeActuatorShaftRelief', 0.55, 7.0,
                         '$BogieWheelbase/2+7.6 mm', -3.5, '$WheelDiameter/2+1.4 mm', (0, 1, 0))
    mechanism = B.cut('FBT6_BrakeActuatorAndTransom', mechanism, shaft_relief)
    add('FBT6_BrakeActuatorAndTransom', mechanism, 'Form Studio 1 resin',
        'Separate outboard brake transom and actuator reconstruction. Exact actuator dimensions/orientation remain inferred; replaceable independently when detail photographs become available.',
        (15, 0, -4), dark)
    shaft = B.cyl('FBT6_HandbrakeCrossShaft', 0.4, '$BogieHandwheelOuterY*2-0.25 mm',
                  '$BogieWheelbase/2+7.6 mm', '-$BogieHandwheelOuterY+0.125 mm',
                  '$WheelDiameter/2+1.4 mm', (0, 1, 0))
    add('FBT6_HandbrakeCrossShaft', shaft, 'BOUGHT -- straight 0.8 mm brass wire',
        'Cut to trial length, deburr, thread through both support brackets and handwheels. Brass replaces a fragile long printed cross-shaft.',
        (8, 0, -8), brass, True)

    # Two Dapol bought wheelset envelopes. Flanges lie below the z=0 railhead;
    # their assumed width/profile is deliberately recorded as provisional.
    for end in [-1, 1]:
        et = 'A' if end < 0 else 'B'
        x = str(end) + '*$BogieWheelbase/2'
        shaft = B.cyl('FBT6_' + et + '_AxleShaft', '$BogieAxleDiameter/2',
                      '$BogieAxleLength-2*$BogieAxlePointLength', x,
                      '-$BogieAxleLength/2+$BogieAxlePointLength', az, (0, 1, 0))
        parts = [shaft]
        for side in [-1, 1]:
            tag = et + ('L' if side < 0 else 'R')
            cone = B.add('Part::Cone', 'FBT6_' + tag + '_AxlePinpoint')
            cone.Placement = App.Placement(V(), App.Rotation(V(0, 0, 1), V(0, side, 0)))
            for prop, value in [('Radius1', '$BogieAxleDiameter/2'), ('Radius2', 0.001), ('Height', '$BogieAxlePointLength'),
                                ('Placement.Base.x', x), ('Placement.Base.y', str(side) + '*($BogieAxleLength/2-$BogieAxlePointLength)'),
                                ('Placement.Base.z', az)]:
                if isinstance(value, str):
                    B.ex(cone, prop, value)
                else:
                    setattr(cone, prop, value)
            parts.append(cone)
            yy = str(side) + '*$BogieWheelBackToBack/2'
            parts.append(B.cyl('FBT6_' + tag + '_WheelTread', '$WheelDiameter/2', '$BogieWheelWidth',
                               x, yy, az, (0, side, 0)))
            parts.append(B.cyl('FBT6_' + tag + '_WheelFlange', '$WheelDiameter/2+$BogieFlangeDepth',
                               '$BogieFlangeThickness', x, yy, az, (0, side, 0)))
        wheelset = B.fuse('FBT6_' + et + '_DapolWheelsetReference', parts)
        add('FBT6_' + et + '_DapolWheelsetReference', wheelset, 'BOUGHT -- Dapol 4A-003-002',
            'Published: 12.5 mm tread, 26 mm pinpoints, 14.4 +/-0.1 mm back-to-back. Tread width, flange and axle-shaft profile remain envelope assumptions; actual wheels require measurement.',
            (end * 4, 0, -14), metal, True)

    B.d.recompute()
    for obj in B.d.Objects:
        if obj.TypeId == 'Sketcher::SketchObject' and obj.Name.startswith('FBT6_'):
            if not obj.FullyConstrained:
                raise RuntimeError('FBT6 native sketch not fully constrained: ' + obj.Name)
    return components
