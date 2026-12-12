"""BDA fabricated Y25C model in millimetres, above the railhead.

The bogie is centred on the yaw axis. Native stock FreeCAD features carry
the critical dimensions. Analytic B-reps represent springs, the clasp brake
gear and small trim; those parts have live placements and can be replaced.
"""

from math import cos, pi, sin

import FreeCAD as App
import Part

from native import note, xz_solid

V = App.Vector
Y = V(0, 1, 0)
Z = V(0, 0, 1)

PARAMETER_ROWS = [
    ("BogieWheelbase", 1800 / 76.2, "BD006C Issue 1", "Axle centres on one bogie"),
    ("BogieSupportHeight", 12.25, "MODEL INTERFACE", "Running support top from railhead"),
    ("BogiePivotBore", 3.20, "MODEL INTERFACE", "Vertical yaw bore for 3.00 mm shoulder"),
    ("WheelTreadDiameter", 12.0, "BOUGHT PART CANDIDATE", "Nominal 3-hole tread. BD006C 920 mm scales to 12.073 mm"),
    ("AxlePointSpan", 26.0, "BOUGHT PART CANDIDATE", "Pinpoint axle end to end"),
    ("WheelBackToBack", 14.4, "FIT TRIAL", "Wheel inner faces, assumed model setting"),
    ("BearingBodyDiam", 2.0, "SUPPLIER", "MU23 brass top-hat cup body"),
    ("BearingFlangeDiam", 3.0, "SUPPLIER", "MU23 brass top-hat flange"),
    ("BearingSeatAllowance", 0.10, "FIT TRIAL", "Total diametral bore allowance"),
]

PARTS = {
    "Bolster": ("Y25C centre transom and pivot seat", "FDM", "print", 2),
    "CarrierL": ("Y25C bearing carrier, left", "FDM", "print", 2),
    "CarrierR": ("Y25C bearing carrier, right", "FDM", "print", 2),
    "SideframeL": ("Y25C welded plate sideframe, left", "RESIN", "print", 2),
    "SideframeR": ("Y25C welded plate sideframe, right", "RESIN", "print", 2),
    "EndTieA": ("Y25C end crossmember, A", "RESIN", "print", 2),
    "EndTieB": ("Y25C end crossmember, B", "RESIN", "print", 2),
    "SuspensionAL": ("Y25C axlebox and springs, A left", "RESIN", "print", 2),
    "SuspensionAR": ("Y25C axlebox and springs, A right", "RESIN", "print", 2),
    "SuspensionBL": ("Y25C axlebox and springs, B left", "RESIN", "print", 2),
    "SuspensionBR": ("Y25C axlebox and springs, B right", "RESIN", "print", 2),
    "BrakeA": ("Y25C clasp tread-brake furniture, axle A", "RESIN", "print", 2),
    "BrakeB": ("Y25C clasp tread-brake furniture, axle B", "RESIN", "print", 2),
    "WheelsetA": ("12 mm 3-hole commercial wheelset, A", "BOUGHT", "reference", 2),
    "WheelsetB": ("12 mm 3-hole commercial wheelset, B", "BOUGHT", "reference", 2),
    "BearingAL": ("MU23 top-hat cup, A left", "BRASS", "reference", 2),
    "BearingAR": ("MU23 top-hat cup, A right", "BRASS", "reference", 2),
    "BearingBL": ("MU23 top-hat cup, B left", "BRASS", "reference", 2),
    "BearingBR": ("MU23 top-hat cup, B right", "BRASS", "reference", 2),
}

WHEEL_Z = "$WheelTreadDiameter / 2"
CUP_MOUTH = "$AxlePointSpan / 2 - 1.53 mm"
CARRIER_Y0 = "$AxlePointSpan / 2 - 1.53 mm"
CARRIER_Y1 = "$AxlePointSpan / 2 + 1.38 mm"
SCREW_Y = 9.30


def _axis_prefix(sign, expression):
    return expression if sign > 0 else "-(" + expression + ")"


def _axle_x(sign, delta=0.0):
    return f"{sign} * $BogieWheelbase / 2 + {delta} mm"


def _end_x(sign, relative):
    return f"{sign} * ($BogieWheelbase / 2 + {relative} mm)"


def _box_slot(B, name, y, z0, length, height):
    """Transverse travel from two overlapping, round-ended vertical holes."""
    offset = length / 2 - 0.88
    side_a = B.cyl(name + "A", 0.88, height, 0, y - offset, z0)
    side_b = B.cyl(name + "B", 0.88, height, 0, y + offset, z0)
    bridge = B.box(name + "Bridge", 1.76, 2 * offset, height, -0.88, y - offset, z0)
    return B.fuse(name, [side_a, side_b, bridge])


def _bolster(B):
    cross = B.box("Y25Transom", 5.10, 21.00, 1.75, -2.55, -10.50, 9.45)
    seat = B.cyl("Y25CentrePad", 2.67, "$BogieSupportHeight - 11.1 mm", 0, 0, 11.1)
    guides = [
        B.box(f"Y25LugGuide{n}", .55, 2.20, .70, x, y, 8.84)
        for n, (x, y) in enumerate(((-3.05, -10.45), (2.50, -10.45), (-3.05, 8.25), (2.50, 8.25)))
    ]
    stack = B.fuse("Y25CentreStack", [cross, seat, *guides])
    swivel = B.cyl("Y25YawHole", "$BogiePivotBore / 2", "$BogieSupportHeight - 9.1 mm", 0, 0, 9.3)
    stack = B.cut("Y25CentreBored", stack, swivel)
    for s, code in ((-1, "R"), (1, "L")):
        pilot = B.cyl("Y25LugPilot" + code, 0.625, 1.97, 0, s * SCREW_Y, 9.33)
        stack = B.cut("Y25Bolster" + code, stack, pilot)
    note(stack, "Assembly", "Single FDM transom. 3 mm shoulder and retained axial movement set yaw, with M1.6 carrier screws accessed from below.")
    return stack


def _carrier(B, side, letter):
    name = "Y25Carrier" + letter
    y = CARRIER_Y0 if side > 0 else _axis_prefix(-1, CARRIER_Y1)
    spine_y = CARRIER_Y0 if side > 0 else "-13.16 mm"
    width = "2.91 mm"
    # End stocks are part of the bearing row, which detaches below the transom.
    # The long web runs upward behind the welded cosmetic sideframe.
    spine = B.box(name + "Spine", "$BogieWheelbase + 3.8 mm", "13.16 mm - (" + CARRIER_Y0 + ")", 1.87,
                  "-$BogieWheelbase / 2 - 1.9 mm", spine_y, "$WheelTreadDiameter / 2 + 1.50 mm")
    lug_y = 8.12 if side > 0 else -13.42
    lug = B.box(name + "Lug", 4.80, 5.30, 1.50, -2.40, lug_y, 7.95)
    carrier = B.fuse(name + "Unbored", [spine, lug] + [
        B.box(name + "SeatBlank" + code, 3.8, width, "3.52 mm", _axle_x(s, -1.9), y,
              "$WheelTreadDiameter / 2 - 1.8 mm")
        for s, code in ((-1, "A"), (1, "B"))
    ])
    for s, code in ((-1, "A"), (1, "B")):
        axle = _axle_x(s)
        facing = (0, side, 0)
        mouth = _axis_prefix(side, CUP_MOUTH + " - 0.05 mm")
        socket = B.cyl(name + "CupSocket" + code, "($BearingBodyDiam + $BearingSeatAllowance) / 2",
                       2.60, axle, mouth, WHEEL_Z, facing)
        rim = B.cyl(name + "CupRim" + code, "($BearingFlangeDiam + $BearingSeatAllowance) / 2",
                    0.35, axle, mouth, WHEEL_Z, facing)
        seat = B.fuse(name + "Clearance" + code, [socket, rim])
        carrier = B.cut(name + "Bored" + code, carrier, seat)
    slot = _box_slot(B, name + "ScrewSlot", side * SCREW_Y, 7.86, 2.56, 1.68)
    carrier = B.cut(name, carrier, slot)
    note(carrier, "Assembly", "MU23 top-hat cup inserted from the wheel side. Remove this bearing row downward/outward after releasing its M1.6 screw. Travel slot allows ±0.40 mm in Y before washers and finish.")
    return carrier


def _sideframe(B, sign, letter):
    name = "Y25WeldedSide" + letter
    # Fabricated top web, inclined centre knee, axlebox reveals and gussets.
    # The half-bogie profile keys to the wheelbase; the plate thicknesses are model dimensions.
    outline = [
        (_end_x(-1, 8.1), 11.37), (_end_x(1, 8.1), 11.37),
        (_end_x(1, 8.1), 7.68), (_end_x(1, 7.0), 7.34),
        (_end_x(1, 2.35), 8.14), (_end_x(1, -2.7), 8.14),
        (4.15, 6.55), (-4.15, 6.55),
        (_end_x(-1, -2.7), 8.14), (_end_x(-1, 2.35), 8.14),
        (_end_x(-1, 7.0), 7.34), (_end_x(-1, 8.1), 7.68),
    ]
    outer = 14.22 if sign > 0 else -13.42
    side = xz_solid(B, name + "Web", outline, outer, 0.80)
    windows = [
        [(_end_x(s, 6.86), 10.17), (_end_x(s, 3.07), 10.17),
         (_end_x(s, 2.82), 8.72), (_end_x(s, 6.86), 8.21)]
        for s in (-1, 1)
    ]
    windows += [
        [(2.95, 10.22), (_end_x(1, -3.45), 10.22), (_end_x(1, -4.14), 8.81), (3.81, 7.68)],
        [(-2.95, 10.22), (_end_x(-1, -3.45), 10.22), (_end_x(-1, -4.14), 8.81), (-3.81, 7.68)],
    ]
    for number, points in enumerate(windows, start=1):
        window = xz_solid(B, name + f"Window{number}", points, outer + 0.11, 1.02)
        side = B.cut(name + f"Opened{number}", side, window)
    y = 13.27 if sign > 0 else -14.38
    flange = B.box(name + "TopFlange", "$BogieWheelbase + 16.42 mm", 1.11, 0.43,
                   "-$BogieWheelbase / 2 - 8.21 mm", y, 11.28)
    brace = B.box(name + "CentreFlange", 8.48, 1.11, 0.39, -4.24, y, 6.45)
    side = B.fuse(name, [side, flange, brace])
    note(side, "Assembly", "Glued and aligned to its own removable FDM bearing row. Thin top ties remain a separable cosmetic fit.")
    return side


def _end_tie(B, sign, label):
    name = "Y25EndTie" + label
    tie = B.box(name + "Beam", 0.83, 26.67, 1.12, _axle_x(sign, sign * 7.65 - .415), -13.335, 9.95)
    # Small end plate feet tuck behind the spring beam end posts.
    feet = [
        B.box(name + suffix, 1.45, 1.01, 1.72, _axle_x(sign, sign * 7.52 - .725), y, 9.78)
        for y, suffix in ((12.26, "L"), (-13.27, "R"))
    ]
    tie = B.fuse(name, [tie, *feet])
    note(tie, "Assembly", "Fine cosmetic end tie. Locate at either end and bond one end only if required so both bearing rows remain serviceable.")
    return tie


def _fused(shapes):
    return shapes[0].multiFuse(shapes[1:]).removeSplitter()


def _mirror_y(shape, side):
    if side > 0:
        return shape
    return shape.mirror(V(0, 0, 0), Y)


def _bar(a, b, r):
    start, end = V(*a), V(*b)
    axis = end - start
    return Part.makeCylinder(r, axis.Length, start, axis)


def _suspension_shape(side, axle_end):
    # Mirrored axleboxes: press-on face, circular hub and lid, paired coil
    # packs and an outer Lenoir link. Separation remains legible in resin.
    axlebox = Part.makeBox(2.96, .38, 2.68, V(-1.48, 14.34, -1.36))
    journal = Part.makeCylinder(1.18, .68, V(0, 14.58, 0), Y)
    lid = Part.makeCylinder(.88, .21, V(0, 15.19, 0), Y)
    parts = [axlebox, journal, lid]
    for x in (-1.02, 1.02):
        for z in (-.89, .89):
            parts.append(Part.makeCylinder(.17, .19, V(x, 14.62, z), Y))
    for x in (-2.33, 2.33):
        parts.extend([
            Part.makeBox(1.91, 1.63, .32, V(x - .955, 13.62, -1.02)),
            Part.makeBox(2.02, 1.55, .24, V(x - 1.01, 13.68, 1.87)),
            Part.makeCylinder(.67, 2.78, V(x, 14.35, -.86), Z),
        ])
        for turn in range(5):
            parts.append(Part.makeTorus(.73, .16, V(x, 14.35, -.60 + .51 * turn), Z))
    # Integrate both spring seats with the axlebox, and model a raised
    # inclined link sitting beside the axlebox instead of burying it.
    parts.append(Part.makeBox(4.30, .55, .34, V(-2.15, 14.27, -.98)))
    x = axle_end * 1.96
    parts.append(_bar((x, 14.85, -.73), (x + axle_end * .44, 14.85, 1.55), .19))
    piece = _fused(parts)
    # Internal rebates clear the moving carrier and end of the brass cup.
    bearing_row = Part.makeBox(3.84, 1.50, 3.54, V(-1.92, 12.90, -1.81))
    joint = Part.makeBox(6.80, .84, .35, V(-3.40, 13.42, 1.91))
    return _mirror_y(piece.cut(bearing_row).cut(joint).removeSplitter(), side)


def _placed_feature(B, name, shape, x, z):
    obj = B.add("Part::Feature", name)
    obj.Shape = shape
    B.ex(obj, "Placement.Base.x", x)
    B.ex(obj, "Placement.Base.z", z)
    return obj


def _clasp_shape(tread):
    pieces = []
    # 950544 comparative evidence supports two shoes per wheel. The
    # offsets preserve a static modelling gap from the wheelflange.
    for direction in (-1, 1):
        x = direction * (tread / 2 + .67)
        beam = Part.makeBox(.57, 24.77, .62, V(x + (-.57 if direction < 0 else 0), -12.385, .46))
        items = [beam]
        for side in (-1, 1):
            yy = side * 8.74
            # Curved tread-facing surface with a 0.25 mm assumed gap.
            shoe = Part.makeBox(.88, 1.34, 2.35,
                                V(x + (-.88 if direction < 0 else 0), yy - .67, -.97))
            keepout = Part.makeCylinder(tread / 2 + .25, 1.40, V(0, yy - .70, 0), Y)
            shoe = shoe.cut(keepout)
            holder = Part.makeBox(.53, 1.62, 1.20,
                                  V(x + (-1.23 if direction < 0 else .70), yy - .81, .26))
            items.extend([shoe, holder])
            hanger_tip = (x + direction * .38, side * 10.58, .83)
            hanger_top = (x + direction * .83, side * 11.08, 3.58)
            items.append(_bar(hanger_tip, hanger_top, .24))
            items.append(Part.makeCylinder(.32, .64, V(hanger_top[0], hanger_top[1] - .32, 3.54), Y))
            items.append(_bar((x + direction * .12, side * 6.70, .67),
                              (x + direction * .61, side * 6.70, 2.5), .18))
        pieces.append(_fused(items))
    # Longitudinal tractive linkage under the axle. Crossheads are separate
    # below the wheels; the beam-to-shoe and hanger overlaps are intentional.
    pieces.append(_bar((-(tread / 2 + .92), 0, .65), (tread / 2 + .92, 0, .65), .25))
    # Lift the connecting rod over the axle, geometrically separate later if a
    # working wheelset uses a larger shaft than the reference.
    pieces[-1].translate(V(0, 0, 1.02))
    for direction in (-1, 1):
        x = direction * (tread / 2 + .92)
        pieces.append(_bar((x, 0, .76), (x, 0, 1.74), .25))
    return _fused(pieces)


def _cone(B, name, r1, r2, h, x, y, z, axis=(0, 1, 0)):
    obj = B.add("Part::Cone", name)
    obj.Placement = App.Placement(V(), App.Rotation(Z, V(*axis)))
    for key, value in (
        ("Radius1", r1), ("Radius2", r2), ("Height", h),
        ("Placement.Base.x", x), ("Placement.Base.y", y), ("Placement.Base.z", z),
    ):
        B.ex(obj, key, value)
    return obj


def _wheelset(B, sign, label):
    prefix = "Y25Wheelset" + label
    x = _axle_x(sign)
    axle = [
        B.cyl(prefix + "Axle", 0.94, "$AxlePointSpan - 3.4 mm", x,
              "-$AxlePointSpan / 2 + 1.7 mm", WHEEL_Z, (0, 1, 0))
    ]
    for side, orient in ((-1, "R"), (1, "L")):
        name = prefix + orient
        axis = (0, side, 0)
        pos = lambda delta: _axis_prefix(side, f"$WheelBackToBack / 2 + {delta} mm")
        axle.append(_cone(B, name + "Point", .94, .025, 1.75, x,
                         _axis_prefix(side, "$AxlePointSpan / 2 - 1.75 mm"), WHEEL_Z, axis))
        blank = _cone(B, name + "Tread", "$WheelTreadDiameter / 2 + 0.05 mm",
                     "$WheelTreadDiameter / 2 - 0.06 mm", 1.92, x, pos(.53), WHEEL_Z, axis)
        flange = _cone(B, name + "Flange", "$WheelTreadDiameter / 2 + 0.58 mm",
                      "$WheelTreadDiameter / 2 + 0.43 mm", .57, x, pos(0), WHEEL_Z, axis)
        wheel = B.fuse(name + "Blank", [blank, flange])
        recess = B.cyl(name + "RimRecess", "$WheelTreadDiameter / 2 - 0.52 mm", .37,
                       x, pos(2.13), WHEEL_Z, axis)
        wheel = B.cut(name + "Dished", wheel, recess)
        for hole in range(3):
            angle = 2 * pi * hole / 3
            drill = B.cyl(name + f"Hole{hole}", 1.18, 2.55,
                          _axle_x(sign, 3.14 * cos(angle)), pos(-.05),
                          f"$WheelTreadDiameter / 2 + {3.14 * sin(angle)} mm", axis)
            wheel = B.cut(name + f"Drilled{hole}", wheel, drill)
        axle.append(wheel)
        axle.append(B.cyl(name + "Hub", 1.64, 2.60, x, pos(-.05), WHEEL_Z, axis))
    obj = B.fuse(prefix, axle)
    note(obj, "Manufacture", "Commercial 12 mm tread 3-hole, 26 mm pinpoint axle reference. Flanges, holes, web and pinpoints represent assumed geometry. Use a bought insulating metal wheelset.")
    return obj


def _cup(B, axle_end, side, label):
    name = "Y25Bearing" + label
    x = _axle_x(axle_end)
    axis = (0, side, 0)
    mouth = _axis_prefix(side, CUP_MOUTH)
    stem_y = _axis_prefix(side, CUP_MOUTH + " + 0.24 mm")
    stem = B.cyl(name + "Stem", "$BearingBodyDiam / 2", 2.26, x, stem_y, WHEEL_Z, axis)
    flange = B.cyl(name + "Flange", "$BearingFlangeDiam / 2", .25, x, mouth, WHEEL_Z, axis)
    blank = B.fuse(name + "Blank", [stem, flange])
    cone = _cone(B, name + "PinpointCone", .91, .02, 1.62, x,
                 _axis_prefix(side, CUP_MOUTH + " - 0.02 mm"), WHEEL_Z, axis)
    cup = B.cut(name, blank, cone)
    note(cup, "Manufacture", "Bought MU23 brass top-hat pinpoint bearing. The nominal cone shape and 0.25 mm flange thickness are fit-trial assumptions.")
    return cup


def build_native(B):
    """Create one native bogie definition. Link it twice with a 180° end rotation."""
    items = {"Bolster": _bolster(B)}
    for sign, name in ((-1, "R"), (1, "L")):
        items["Carrier" + name] = _carrier(B, sign, name)
        items["Sideframe" + name] = _sideframe(B, sign, name)
    for end, name in ((-1, "A"), (1, "B")):
        items["EndTie" + name] = _end_tie(B, end, name)
        items["Wheelset" + name] = _wheelset(B, end, name)
        brake = _clasp_shape(B.val("$WheelTreadDiameter"))
        obj = _placed_feature(B, "Y25Brake" + name, brake, _axle_x(end), WHEEL_Z)
        note(obj, "Source", "Clasp brake shape derived independently from late Y25 tread-brake comparative evidence. Fixed analytic geometry; axle centre placement is live.")
        items["Brake" + name] = obj
        for side, side_name in ((-1, "R"), (1, "L")):
            label = name + side_name
            shape = _suspension_shape(side, end)
            items["Suspension" + label] = _placed_feature(B, "Y25Suspension" + label, shape, _axle_x(end), WHEEL_Z)
            items["Bearing" + label] = _cup(B, end, side, label)
    for key, obj in items.items():
        label, material, role, count = PARTS[key]
        obj.Label = label
        note(obj, "ManufacturingRoute", material + " " + role)
        note(obj, "WagonQuantity", str(count))
    return items


def coupon_shapes():
    """Nominal coupon geometry. Print bearing bores upright like the carriers."""
    bearing = Part.makeBox(27., 6.4, 3.4, V(0, 0, 0))
    pivot = Part.makeBox(27., 7.4, 2.1, V(0, 0, 0))
    for index, clearance in enumerate((0.00, 0.05, 0.10, 0.15)):
        x = 3.75 + 6.50 * index
        bearing = bearing.cut(Part.makeCylinder((2.00 + clearance) / 2, 2.60, V(x, 3.2, 3.4), -Z))
        bearing = bearing.cut(Part.makeCylinder((3.00 + clearance) / 2, .30, V(x, 3.2, 3.4), -Z))
        pivot = pivot.cut(Part.makeCylinder((3.00 + (0.05, 0.10, 0.20, 0.30)[index]) / 2,
                                            2.5, V(x, 4.35, -.2), Z))
        for mark in range(index + 1):
            location = x + (mark - index / 2) * .65
            bearing = bearing.fuse(Part.makeCylinder(.22, .25, V(location, .75, 3.36), Z))
            pivot = pivot.fuse(Part.makeCylinder(.22, .25, V(location, .88, 2.06), Z))
    return {"BearingSeatMatrix": bearing.removeSplitter(), "PivotBoreMatrix": pivot.removeSplitter()}
