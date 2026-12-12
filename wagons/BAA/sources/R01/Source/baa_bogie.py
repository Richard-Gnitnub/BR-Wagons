"""Native FBT6 bogie for the BAA with integral, editable FreeCAD features.

Bogie datum sits on the track centreline at railhead height. Local +X is
outboard. The BBA donor provides the bought hardware convention and adjustable
carrier principle. The cosmetic FBT6 profile is reconstructed separately.
"""
from math import cos, hypot, pi, sin, sqrt

import FreeCAD as App
import Part
import Sketcher
from native import driven_profile, note


AXLE_Z = "$AxleHeight"
AXLE_LENGTH = 26.0
AXLE_SHAFT_RADIUS = 1.0
POINT_LENGTH = 1.75
WHEEL_WIDTH = 2.5
FLANGE_DEPTH = 0.65
FLANGE_THICKNESS = 0.65
CUP_BODY_DIA = 2.0
CUP_FLANGE_DIA = 3.0
CUP_OVERALL_LENGTH = 2.5
CUP_FLANGE_THICKNESS = 0.25
CUP_CONE_DEPTH = 1.6
CUP_CONE_MOUTH_RADIUS = 0.92
CARRIER_THICKNESS = 3.0
CENTRE_BORE = 3.2
BEARING_CLEARANCE = 0.16
SLIDE_TRAVEL = 1.2
MOUNT_CLEARANCE = 1.8
NUT_ACROSS_FLATS = 3.30
NUT_RECESS_DEPTH = 1.17
BRAKE_SHAFT_OFFSET = 7.85
RESIN = "Resin"
FDM = "FDM"
BOUGHT = "Bought"


def x_at(end, offset=0.0):
    return f"{end}*$BogieWheelbase/2+({offset} mm)"


def z_at(offset):
    return f"$AxleHeight+({offset} mm)"


def y_at(side, value):
    return f"{side}*({value})"


def cone(B, name, radius, length, x, y, z, side):
    feature = B.add("Part::Cone", name)
    feature.Radius1 = radius
    feature.Radius2 = 0.001
    feature.Height = length
    feature.Placement = App.Placement(App.Vector(), App.Rotation(App.Vector(0, 0, 1), App.Vector(0, side, 0)))
    for axis, value in zip("xyz", (x, y, z)):
        B.ex(feature, "Placement.Base." + axis, value)
    return feature


def profile(B, name, points, y, side, thickness):
    sketch = driven_profile(B, name + "_Outline", points, (0, y, 0), App.Rotation(App.Vector(1, 0, 0), 90))
    return B.extrude(name, sketch, (0, side, 0), thickness)


def localisation_slot(B, name, x, y, z, height):
    radius = MOUNT_CLEARANCE / 2
    left = f"({y})-{SLIDE_TRAVEL/2} mm"
    right = f"({y})+{SLIDE_TRAVEL/2} mm"
    return B.fuse(name, [B.cyl(name + "_Left", radius, height, x, left, z),
                         B.cyl(name + "_Right", radius, height, x, right, z),
                         B.box(name + "_Bridge", MOUNT_CLEARANCE, SLIDE_TRAVEL, height,
                               f"({x})-{radius} mm", left, z)])


def wheelset(B, name, x):
    shaft = B.cyl(name + "_Axle", AXLE_SHAFT_RADIUS, AXLE_LENGTH - 2 * POINT_LENGTH,
                  x, -AXLE_LENGTH / 2 + POINT_LENGTH, AXLE_Z, (0, 1, 0))
    parts = [shaft]
    for side, tag in [(-1, "L"), (1, "R")]:
        label = name + "_" + tag
        parts.append(cone(B, label + "Point", AXLE_SHAFT_RADIUS, POINT_LENGTH, x,
                          side * (AXLE_LENGTH / 2 - POINT_LENGTH), AXLE_Z, side))
        y = y_at(side, "$BackToBack/2")
        parts.extend([B.cyl(label + "Tyre", "$WheelDia/2", WHEEL_WIDTH, x, y, AXLE_Z, (0, side, 0)),
                      B.cyl(label + "Flange", f"$WheelDia/2+{FLANGE_DEPTH} mm", FLANGE_THICKNESS,
                            x, y, AXLE_Z, (0, side, 0))])
    feature = B.fuse(name, parts)
    note(feature, "Hardware", "Dapol 4A-003-002. Published 12.5 mm tread, 26 mm pinpoints and 14.4 ±0.1 mm back-to-back. Other profile dimensions remain unmeasured envelopes.")
    note(feature, "Reuse", "Reused unchanged engineering representation from BR BBA R01 with equivalent native primitives; bought running hardware.")
    return feature


def bearing(B, name, x, side):
    flange = B.cyl(name + "_Flange", CUP_FLANGE_DIA / 2, CUP_FLANGE_THICKNESS,
                   x, y_at(side, "$BearingY"), AXLE_Z, (0, side, 0))
    body = B.cyl(name + "_Body", CUP_BODY_DIA / 2, CUP_OVERALL_LENGTH - CUP_FLANGE_THICKNESS,
                 x, y_at(side, f"$BearingY+{CUP_FLANGE_THICKNESS} mm"), AXLE_Z, (0, side, 0))
    hollow = cone(B, name + "_Cone", CUP_CONE_MOUTH_RADIUS, CUP_CONE_DEPTH,
                  x, y_at(side, "$BearingY"), AXLE_Z, side)
    feature = B.cut(name, B.fuse(name + "_Blank", [flange, body]), hollow)
    note(feature, "Hardware", "3SMR MU23 brass top-hat cup. Published 2 mm body, 3 mm flange, 2.5 mm listed length. Total-length interpretation, flange thickness and cone remain provisional.")
    note(feature, "Reuse", "Reused unchanged engineering representation from BR BBA R01 with equivalent native primitives; bought running hardware.")
    return feature


def spring(B, name, x, y):
    spring_base = z_at(-2.25)
    helix = B.add("Part::Helix", name + "_Guide")
    helix.Radius = 0.84
    helix.Pitch = 0.58
    helix.Height = 3.48
    for axis, value in zip("xyz", (x, y, spring_base)):
        B.ex(helix, "Placement.Base." + axis, value)
    section = B.add("Sketcher::SketchObject", name + "_WireSection")
    section.Placement = App.Placement(App.Vector(), App.Rotation(App.Vector(1, 0, 0), 90))
    for axis, value in zip("xyz", (f"({x})+0.84 mm", y, spring_base)):
        B.ex(section, "Placement.Base." + axis, value)
    circle = section.addGeometry(Part.Circle(App.Vector(), App.Vector(0, 0, 1), 0.18), False)
    section.addConstraint(Sketcher.Constraint("Coincident", circle, 3, -1, 1))
    section.addConstraint(Sketcher.Constraint("Radius", circle, 0.18))
    coil = B.add("Part::Sweep", name)
    coil.Sections = [section]
    coil.Spine = (helix, ["Edge1"])
    coil.Solid = True
    coil.Frenet = True
    return coil


def sideframe(B, name, side):
    inner_y = "$SideframeWidth/2-0.95 mm"
    outer_y = "$SideframeWidth/2"
    points = [
        (x_at(-1, -7.15), z_at(2.35)), (x_at(-1, -6.8), z_at(3.6)),
        (x_at(-1, -2.1), z_at(4.95)), (x_at(-1, 2.65), z_at(5.35)),
        (x_at(-1, 6.3), z_at(4.35)), (x_at(1, -6.3), z_at(4.35)),
        (x_at(1, -2.65), z_at(5.35)), (x_at(1, 2.1), z_at(4.95)),
        (x_at(1, 6.8), z_at(3.6)), (x_at(1, 7.15), z_at(2.35)),
        (x_at(1, 7.15), z_at(1.85)), (x_at(1, 3.45), z_at(1.7)),
        (x_at(1, -3.45), z_at(1.65)), (x_at(1, -6.5), z_at(0.50)),
        (1.85, z_at(-0.95)), (-1.85, z_at(-0.95)),
        (x_at(-1, 6.5), z_at(0.50)), (x_at(-1, 3.45), z_at(1.65)),
        (x_at(-1, -3.45), z_at(1.7)), (x_at(-1, -7.15), z_at(1.85)),
    ]
    blank = profile(B, name + "_Casting", points, y_at(side, inner_y), side, 0.95)
    recess_points = [(-6.35, z_at(3.98)), (6.35, z_at(3.98)), (5.0, z_at(1.25)),
                     (1.3, z_at(-0.33)), (-1.3, z_at(-0.33)), (-5.0, z_at(1.25))]
    recess = profile(B, name + "_PocketTool", recess_points,
                     y_at(side, f"({outer_y})-0.32 mm"), side, 0.55)
    body = B.cut(name + "_RecessedCasting", blank, recess)
    ribs = []
    for index, x in enumerate((-4.0, -2.0, 0.0, 2.0, 4.0), 1):
        y = f"({outer_y})-0.40 mm" if side > 0 else f"-({outer_y})-0.06 mm"
        bottom = -0.35 + abs(x) * 0.38
        ribs.append(B.box(f"{name}_Web{index}", 0.46, 0.46, 4.12 - bottom,
                          x - 0.23, y, z_at(bottom)))
    for index, x in enumerate((-4.0, 4.0), 1):
        ribs.append(B.cyl(f"{name}_LocatingPin{index}", 0.4, 1.25, x, y_at(side, f"({inner_y})+0.08 mm"),
                          z_at(3.25), (0, -side, 0)))
    for end, tag in [(-1, "Inner"), (1, "Outer")]:
        x = x_at(end)
        box_y = inner_y if side > 0 else f"-({inner_y})-1.25 mm"
        cover_y = y_at(side, f"({inner_y})+1.19 mm")
        block = B.box(name + "_" + tag + "Housing", 3.45, 1.25, 3.72,
                      x_at(end, -1.725), box_y, z_at(-1.62))
        cap = B.cyl(name + "_" + tag + "Cover", 1.36, 0.45, x, cover_y, AXLE_Z, (0, side, 0))
        boss = B.cyl(name + "_" + tag + "Boss", 0.63, 0.24, x,
                     y_at(side, f"({inner_y})+1.60 mm"), AXLE_Z, (0, side, 0))
        ribs.extend([block, cap, boss])
        for index, (dx, dz) in enumerate(((-1.23, -1.17), (-1.23, 1.21), (1.23, -1.17), (1.23, 1.21)), 1):
            ribs.append(B.cyl(f"{name}_{tag}Stud{index}", 0.21, 0.18,
                              x_at(end, dx), cover_y, z_at(dz), (0, side, 0)))
        for index, offset in enumerate((-3.0, 3.0), 1):
            sx = x_at(end, offset)
            sy = y_at(side, f"({inner_y})+0.65 mm")
            spring_name = f"{name}_{tag}Coil{index}"
            ribs.extend([spring(B, spring_name, sx, sy),
                         B.cyl(spring_name + "_Foot", 1.055, 0.43, sx, sy, z_at(-2.40)),
                         B.cyl(spring_name + "_Seat", 1.09, 0.58, sx, sy, z_at(1.17)),
                         B.cyl(spring_name + "_Spine", 0.55, 3.55, sx, sy, z_at(-2.14))])
    # Shafts sit at the outboard ends of the two bogies. A resin bracket
    # supports the independent brass wire and handwheel reference geometry.
    brake_x = x_at(1, BRAKE_SHAFT_OFFSET)
    bracket = B.box(name + "_HandbrakeBracket", 2.4, 0.95, 1.80,
                    x_at(1, 6.65), inner_y if side > 0 else f"-({outer_y})", z_at(0.55))
    hole = B.cyl(name + "_HandbrakeShaftTool", 0.55, 2.5,
                 brake_x, y_at(side, f"({inner_y})-0.25 mm"), z_at(1.20), (0, side, 0))
    frame = B.cut(name, B.fuse(name + "_Detailed", [body, bracket] + ribs), hole)
    note(frame, "PrototypeBasis", "New FBT6-family outline with roller axlebox, adjacent paired primary coils, centre well and external webs. Pocket depth and exact rib profile are inferred; no FBT6A surfaces copied.")
    return frame


def disc_and_caliper(B, name, x, side):
    rotor_y = f"$BackToBack/2+{WHEEL_WIDTH} mm+$BogieBrakeGap"
    thickness = 0.38
    radius = 4.48
    blank = B.cyl(name + "_Rotor", radius, thickness, x, y_at(side, rotor_y), AXLE_Z, (0, side, 0))
    centre = B.cyl(name + "_AxleClearance", 1.55, 0.8, x, y_at(side, f"({rotor_y})-0.18 mm"), AXLE_Z, (0, side, 0))
    rotor = B.cut(name + "_Annulus", blank, centre)
    offset = f"({rotor_y})+0.10 mm"
    bridge_y = offset if side > 0 else "-$BearingY"
    bracket = B.box(name + "_Caliper", 3.25, f"$BearingY-({offset})", 0.96,
                    f"({x})-1.625 mm", bridge_y, z_at(3.77))
    pin = B.cyl(name + "_LocatingPin", 0.4, 1.2,
                x, y_at(side, "$BearingY-0.10 mm"), z_at(4.31), (0, side, 0))
    details = [rotor, bracket, pin]
    for index in range(6):
        angle = index * pi / 3
        details.append(B.cyl(f"{name}_Fastener{index + 1}", 0.22, 0.17,
                             f"({x})+({3.50*cos(angle)} mm)", y_at(side, f"({rotor_y})+0.34 mm"),
                             z_at(3.50*sin(angle)), (0, side, 0)))
    feature = B.fuse(name, details)
    note(feature, "EngineeringScope", "Stationary resin display disc and external caliper, spaced off the bought metal running wheel. Prototype disc rotates. Model operating gap uses the editable BogieBrakeGap alias.")
    return feature



def handbrake_wire(B, name, radius):
    """Dogleg the hidden centre of the removable shaft in plan."""
    outer = BRAKE_SHAFT_OFFSET
    inner = outer - 0.95
    bend_y = 3.70
    blend_y = 5.40
    delta_y = blend_y - bend_y
    diag = hypot(outer - inner, delta_y)
    pieces = [
        B.cyl(name + "_Centre", radius, bend_y * 2, x_at(1, inner), -bend_y, z_at(1.20), (0, 1, 0)),
    ]
    for side, tag in [(-1, "L"), (1, "R")]:
        outside_x = x_at(1, outer)
        inside_x = x_at(1, inner)
        pieces.extend([
            B.cyl(f"{name}_{tag}Tip", radius, f"$SideframeWidth/2+0.825 mm-{blend_y} mm",
                  outside_x, side * blend_y, z_at(1.20), (0, side, 0)),
            B.cyl(f"{name}_{tag}Diagonal", radius, diag,
                  inside_x, side * bend_y, z_at(1.20), ((outer - inner) / diag, side * delta_y / diag, 0)),
        ])
        for label, x, y in (("Inner", inside_x, bend_y), ("Outer", outside_x, blend_y)):
            bend = B.add("Part::Sphere", f"{name}_{tag}{label}Bend")
            bend.Radius = radius
            for axis, value in zip("xyz", (x, side * y, z_at(1.20))):
                B.ex(bend, "Placement.Base." + axis, value)
            pieces.append(bend)
    return B.fuse(name, pieces)

def build_bogie(B):
    """Return named native mechanical components for one outboard-facing bogie."""
    components = {}

    def record(name, feature, material, description):
        feature.Label = name.replace("_", " ")
        note(feature, "Purpose", description)
        note(feature, "PhysicalTest", "NOT RUN")
        components[name] = (feature, material)

    plate_z = "$BogiePivotZ-3.05 mm"
    plate_top = "$BogiePivotZ-1.35 mm"
    mount_z = f"({plate_z})-1.32 mm"
    plate = B.box("FBT6_BolsterCrossplate", 13.10, 22.9, 1.70, -6.55, -11.45, plate_z)
    pad = B.cyl("FBT6_CentralPad", 3.85, 1.40, 0, 0, "$BogiePivotZ-1.40 mm")
    blanks = [plate, pad]
    cut_tools = [B.cyl("FBT6_ShoulderBore", CENTRE_BORE / 2, 5.1, 0, 0, "$BogiePivotZ-4.10 mm")]
    for side, label in [(-1, "L"), (1, "R")]:
        blanks.append(B.cyl("FBT6_" + label + "SideBearer", 1.7, 1.15, 0, side * 8.0, "$BogiePivotZ-1.40 mm"))
        for index, x in enumerate((-4.0, 4.0), 1):
            name = f"FBT6_{label}Mount{index}"
            tool = B.cyl(name + "_ScrewTool", MOUNT_CLEARANCE / 2, 3.5, x, side * 9.15, "$BogiePivotZ-4.00 mm")
            nut = B.add("Part::Prism", name + "_NutTool")
            nut.Polygon = 6
            nut.Circumradius = NUT_ACROSS_FLATS / sqrt(3)
            nut.Height = NUT_RECESS_DEPTH + 0.06
            for axis, value in zip("xyz", (x, side * 9.15, f"({plate_top})-{NUT_RECESS_DEPTH} mm")):
                B.ex(nut, "Placement.Base." + axis, value)
            cut_tools.extend([tool, nut])
    bolster = B.cut("FBT6_Bolster", B.fuse("FBT6_BolsterBlank", blanks), B.fuse("FBT6_BolsterTools", cut_tools))
    record("FBT6_Bolster", bolster, FDM,
           "Removable crosshead. Ø3.2 bore over Ø3.0 shoulder supported on central seating ring; side bearers 0.25 mm below seating plane. M1.6 captive nuts for separate bearing carriers. 3.30 mm across flats and 1.17 mm recess; DIN 934 nominal 3.20 mm across flats with 1.30 mm maximum height.")

    for end, tag in [(-1, "Inner"), (1, "Outer")]:
        name = "FBT6_" + tag + "_Dapol_Wheelset"
        record(name, wheelset(B, name, x_at(end)), BOUGHT, "Replaceable bought metal OO wheelset.")

    for side, side_tag in [(-1, "L"), (1, "R")]:
        prefix = "FBT6_" + side_tag
        edge = "$BearingY" if side > 0 else f"-$BearingY-{CARRIER_THICKNESS} mm"
        y_boss = y_at(side, "$BearingY")
        strap = B.box(prefix + "_CarrierStrap", "$BogieWheelbase+4.7 mm", CARRIER_THICKNESS, 3.10,
                      "-$BogieWheelbase/2-2.35 mm", edge, f"({plate_z})-3.10 mm")
        blanks = [strap]
        cuts = []
        for end, end_tag in [(-1, "Inner"), (1, "Outer")]:
            x = x_at(end)
            name = prefix + "_" + end_tag
            blanks.extend([B.cyl(name + "_BearingBoss", 2.12, CARRIER_THICKNESS, x, y_boss, AXLE_Z, (0, side, 0)),
                           B.box(name + "_BossWeb", 4.1, CARRIER_THICKNESS, 2.20,
                                 x_at(end, -2.05), edge, AXLE_Z)])
            cuts.extend([B.cyl(name + "_BearingSeatTool", (CUP_BODY_DIA + BEARING_CLEARANCE) / 2,
                               CARRIER_THICKNESS + 0.5, x, y_at(side, "$BearingY-0.20 mm"), AXLE_Z, (0, side, 0)),
                         B.cyl(name + "_BearingFlangeTool", (CUP_FLANGE_DIA + BEARING_CLEARANCE) / 2,
                               CUP_FLANGE_THICKNESS + 0.08, x, y_at(side, "$BearingY-0.025 mm"), AXLE_Z, (0, side, 0)),
                         B.cyl(name + "_BrakeModuleTool", 0.52, 1.36,
                               x, y_at(side, "$BearingY-0.10 mm"), z_at(4.31), (0, side, 0))])
            for index, offset in enumerate((-3.0, 3.0), 1):
                relief_y = "$BearingY+2.47 mm" if side > 0 else "-$BearingY-3.25 mm"
                cuts.append(B.box(f"{name}_SpringSeatRelief{index}", 2.36, 0.78, 0.80,
                                  x_at(end, offset - 1.18), relief_y, z_at(1.10)))
            record(name + "_MU23_Cup", bearing(B, name + "_MU23_Cup", x, side), BOUGHT,
                   "Replaceable bought brass pinpoint bearing. Reamer and coupon required.")
            record(name + "_Disc_And_Caliper", disc_and_caliper(B, name + "_Disc_And_Caliper", x, side), RESIN,
                   "Replaceable outboard disc and external caliper with stationary clearance for the metal running wheel.")
        for index, x in enumerate((-4.0, 4.0), 1):
            name = f"{prefix}_Lug{index}"
            lug_y = 7.30 if side > 0 else "-$BearingY-0.15 mm"
            blanks.append(B.box(name, 3.65, "$BearingY-7.13 mm", 1.32,
                                x - 1.825, lug_y, mount_z))
            cuts.append(localisation_slot(B, name + "_AdjustTool", f"{x} mm", f"{side*9.15} mm",
                                          f"({mount_z})-0.12 mm", 1.60))
            cuts.append(B.cyl(name + "_SideframePinTool", 0.52, 1.45,
                              x, y_at(side, "$SideframeWidth/2-2.25 mm"), z_at(3.25), (0, side, 0)))
            screw_name = f"{prefix}_Carrier_Screw_{index}"
            head = B.cyl(screw_name + "_Head", 1.36, 0.62, x, side * 9.15, f"({mount_z})-0.62 mm")
            shaft = B.cyl(screw_name + "_Shaft", 0.80, 3.04, x, side * 9.15, f"({mount_z})-0.04 mm")
            record(screw_name, B.fuse(screw_name, [head, shaft]), BOUGHT,
                   "M1.6 × 3.0 mm under-head reference. Approx. 1.15 mm thread engagement at nominal assembled seating. Fit bought nut from the top of the detached bolster; measure before committing.")
        carrier = B.cut(prefix + "_Bearing_Carrier", B.fuse(prefix + "_CarrierBlank", blanks),
                        B.fuse(prefix + "_CarrierTools", cuts))
        record(prefix + "_Bearing_Carrier", carrier, FDM,
               "Independent transverse-adjustable carrier. Ø2.16 cup body seat and Ø3.16 flange recess, both provisional. Lateral slots give ±0.60 mm positioning range.")
        record(prefix + "_Sideframe", sideframe(B, prefix + "_Sideframe", side), RESIN,
               "New removable cosmetic FBT6 casting representation with strengthening webs, axleboxes, paired coils and handbrake bracket. No axle load passes through it.")
        wheel_x = x_at(1, BRAKE_SHAFT_OFFSET)
        wheel_y = y_at(side, "$SideframeWidth/2+0.30 mm")
        disc = B.cyl(prefix + "_HandwheelDisc", 2.15, 0.43, wheel_x, wheel_y, z_at(1.20), (0, side, 0))
        hub = B.cyl(prefix + "_HandwheelHub", 0.77, 0.62, wheel_x,
                    y_at(side, "$SideframeWidth/2+0.12 mm"), z_at(1.20), (0, side, 0))
        tool = B.cyl(prefix + "_HandwheelBore", 0.50, 1.5, wheel_x,
                     y_at(side, "$SideframeWidth/2-0.10 mm"), z_at(1.20), (0, side, 0))
        wheel = B.cut(prefix + "_Handwheel", B.fuse(prefix + "_HandwheelBlank", [disc, hub]), tool)
        note(wheel, "Finish", "Off-white control wheel. Exact holes and colour need a close dated full-resolution view.")
        record(prefix + "_Handwheel", wheel, RESIN, "Separate bogie-mounted handbrake control at the outward end, fitted to bought 0.8 mm wire.")

    shaft = handbrake_wire(B, "FBT6_Handbrake_Cross_Shaft", 0.40)
    record("FBT6_Handbrake_Cross_Shaft", shaft, BOUGHT,
           "0.8 mm brass wire with a 0.95 mm inboard central dogleg for articulation. With both handwheels removed, feed the shaft through the sideframe brackets before fixing the split cosmetic bodies.")
    transom = B.box("FBT6_OutboardTransom", 1.15, "$SideframeWidth-1.90 mm", 1.35,
                    x_at(1, 7.42), "-$SideframeWidth/2+0.95 mm", z_at(1.58))
    air_actuator = B.cyl("FBT6_BrakeCylinder", 1.42, 3.65, x_at(1, 4.20), 0, z_at(2.16), (1, 0, 0))
    rod = B.cyl("FBT6_ActuatorRod", 0.47, 0.65, x_at(1, 7.62), 0, z_at(2.16), (1, 0, 0))
    wire_relief = handbrake_wire(B, "FBT6_TransomShaftTool", 0.57)
    swing_relief = B.box("FBT6_HiddenDrawgearSwingRelief", 1.40, 8.6, 3.90,
                         x_at(1, 7.89), -4.30, z_at(0.90))
    blank = B.fuse("FBT6_BrakeTransomBlank", [transom, air_actuator, rod])
    relieved = B.cut("FBT6_HiddenDrawgearRelieved", blank, swing_relief)
    brake = B.cut("FBT6_Brake_Transom_And_Actuator", relieved, wire_relief)
    record("FBT6_Brake_Transom_And_Actuator", brake, RESIN,
           "Separately removable outboard brake-actuator envelope with a concealed centre relief for the working model coupling. Exact production pipe runs and actuator dimensions remain inferred.")
    return components



def build_spoked_handwheel(B, side):
    """Three-spoke replacement visible on the dated photograph of 900276."""
    tag = "L" if side < 0 else "R"
    name = f"FBT6_{tag}_ThreeSpoke_Handwheel"
    x = x_at(1, BRAKE_SHAFT_OFFSET)
    y = y_at(side, "$SideframeWidth/2+0.30 mm")
    z = z_at(1.20)
    direction = (0, side, 0)
    face = B.cyl(name + "_RimBlank", 2.15, 0.43, x, y, z, direction)
    hollow = B.cyl(name + "_RimTool", 1.70, 0.70, x,
                   y_at(side, "$SideframeWidth/2+0.20 mm"), z, direction)
    rim = B.cut(name + "_Rim", face, hollow)
    hub = B.cyl(name + "_Hub", 0.77, 0.62, x,
                y_at(side, "$SideframeWidth/2+0.12 mm"), z, direction)
    components = [rim, hub]
    for index in range(3):
        angle = pi/2 + index*2*pi/3
        c, s = cos(angle), sin(angle)
        points = [(f"({x})+({radius*c - edge*s} mm)",
                   f"({z})+({radius*s + edge*c} mm)")
                  for radius, edge in ((0.50, -0.24), (1.95, -0.24),
                                       (1.95, 0.24), (0.50, 0.24))]
        spoke = profile(B, f"{name}_Spoke{index+1}", points, y, side, 0.43)
        components.append(spoke)
    tool = B.cyl(name + "_BoreTool", 0.50, 1.5, x,
                 y_at(side, "$SideframeWidth/2-0.10 mm"), z, direction)
    wheel = B.cut(name, B.fuse(name + "_Blank", components), tool)
    wheel.Label = "FBT6 three-spoke handbrake wheel"
    note(wheel, "PrototypeBasis", "Visible on BAA 900276 at Llanwern on 2 November 1988 at the right-hand bogie of the photographed side. The opposite side remains unverified.")
    note(wheel, "Purpose", "Separate pale-metal finish handwheel. 0.45 mm radial rim, 0.48 mm spoke width, 1.00 mm bore for nominal 0.80 mm brass wire. Fit remains provisional.")
    note(wheel, "PhysicalTest", "NOT RUN")
    return wheel

def build_bogie_coupons(B):
    """One bogie-specific matrix. Hole rows read one, two and three pips."""
    name = "Coupon_FBT6_Wire_Bore"
    block_height = 3.0
    block = B.box(name + "_Blank", 23.6, 8.6, block_height, -11.8, -4.3, 0)
    holes = []
    for index, diameter in enumerate((0.92, 1.00, 1.08)):
        x = (index - 1) * 7.4
        key = f"{name}_Position{index+1}"
        holes.append(B.cyl(key + "_Bore", diameter / 2, block_height + 0.4, x, 0.4, -0.2))
        for pip in range(index + 1):
            offset = (pip - index / 2) * 1.15
            holes.append(B.cyl(f"{key}_Mark{pip+1}", 0.37, 0.44, x + offset, -2.7, block_height - 0.36))
    coupon = B.cut(name, block, B.fuse(name + "_Tools", holes))
    coupon.Label = name.replace("_", " ")
    note(coupon, "Purpose", "Try cured 0.92, 1.00 and 1.08 mm through-bores with the chosen 0.8 mm brass wire before and after primer.")
    note(coupon, "PhysicalTest", "NOT RUN")
    return {name: (coupon, RESIN)}
