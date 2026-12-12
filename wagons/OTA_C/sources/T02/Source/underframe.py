"""Build an original OO OTA-C underframe from BR diagrams and dated photographs."""

import math

import FreeCAD as App
import Part
import Sketcher

FRAME_LENGTH = 10450.0
WHEELBASE = 6320.0
SCALE = 76.2
FLOOR_TOP = 1288.0
STAY_X = (-59.0, -22.0, 22.0, 59.0)
BEAM_Y = 15.52


def register_underframe(doc, body_parameters):
    sheet = doc.addObject("Spreadsheet::Sheet", "UnderframeParameters")
    sheet.Label = "Underframe datums and proposed running interfaces"
    sheet.set("A1", "DATUM / FIT")
    sheet.set("B1", "OO mm")
    sheet.set("C1", "Basis")
    rows = [
        ("FrameEnd", f"={body_parameters.Name}.FrameLength / 2 - 2.68 mm", "Proposed joint behind lower end beam"),
        ("AxlePitch", f"={body_parameters.Name}.Wheelbase", "BR diagram OT001C wheel centres"),
        ("FrameTop", f"={body_parameters.Name}.DeckUnderside - 0.08 mm", "Nominal floor seat"),
        ("SolebarBottom", "11.76 mm", "Lower edge estimated from the OT001C side elevation"),
        ("AxleCentreZ", "6.05 mm", "Candidate 12.10 mm running wheel envelope"),
        ("WheelDiameter", "12.10 mm", "OO modelling interface, measure intended wheelsets"),
        ("BackToBack", "14.50 mm", "Candidate OO wheel envelope"),
        ("FixedClear", "0.14 mm", "Radial fit at the removable fixed carrier studs"),
        ("RockerAxisZ", "14.07 mm", "Proposed longitudinal centre pin axis"),
        ("RockerBore", "0.82 mm", "Radius of the proposed running hole for a 1.40 mm pin"),
    ]
    for row, (name, value, basis) in enumerate(rows, 2):
        sheet.set(f"A{row}", name)
        sheet.set(f"B{row}", value)
        sheet.set(f"C{row}", basis)
        sheet.setAlias(f"B{row}", name)
    sheet.setColumnWidth("A", 140)
    sheet.setColumnWidth("B", 135)
    sheet.setColumnWidth("C", 410)
    return sheet


class Underframe:
    def __init__(self, document, parameters):
        self.doc = document
        self.p = parameters.Name
        self.d = document.addObject("App::DocumentObjectGroup", "UnderframeConstruction")
        self.d.Label = "Underframe construction"
        self.parts = []
        self.references = []

    def source(self, kind, name):
        obj = self.doc.addObject(kind, name)
        self.d.addObject(obj)
        return obj

    def pos(self, obj, x, y, z, direction=None):
        if direction is not None:
            obj.Placement.Rotation = App.Rotation(App.Vector(0, 0, 1), App.Vector(*direction))
        for key, value in zip("xyz", (x, y, z), strict=True):
            obj.setExpression("Placement.Base." + key, str(value))

    def box(self, name, lx, ly, lz, x, y, z):
        obj = self.source("Part::Box", name)
        for key, value in zip(("Length", "Width", "Height"), (lx, ly, lz), strict=True):
            obj.setExpression(key, str(value))
        self.pos(obj, x, y, z)
        return obj

    def cylinder(self, name, radius, length, origin, direction=(0, 0, 1)):
        obj = self.source("Part::Cylinder", name)
        obj.setExpression("Radius", str(radius))
        obj.setExpression("Height", str(length))
        self.pos(obj, *origin, direction)
        return obj

    def fuse(self, name, pieces):
        obj = self.source("Part::MultiFuse", name)
        obj.Shapes = pieces
        obj.Refine = True
        return obj

    def cut(self, name, base, cutters):
        tools = self.source("Part::Compound", name + "Tools")
        tools.Links = cutters
        obj = self.source("Part::Cut", name)
        obj.Base, obj.Tool = base, tools
        obj.Refine = True
        return obj

    def profile(self, name, points, thickness, x, y, z):
        # Sketch X and Y are vehicle X and Z. Extrusion goes inboard from +Y.
        sketch = self.source("Sketcher::SketchObject", name + "Profile")
        for a, b in zip(points, points[1:] + points[:1], strict=True):
            edge = sketch.addGeometry(Part.LineSegment(App.Vector(*a, 0), App.Vector(*b, 0)), False)
            sketch.addConstraint(Sketcher.Constraint("Block", edge))
        sketch.Placement.Rotation = App.Rotation(App.Vector(1, 0, 0), 90)
        self.pos(sketch, x, y, z)
        part = self.source("Part::Extrusion", name)
        part.Base = sketch
        part.DirMode = "Custom"
        part.Dir = App.Vector(0, -1, 0)
        part.setExpression("LengthFwd", str(thickness))
        part.Solid = True
        return part

    def classify(self, obj, label, reference=False):
        self.d.removeObject(obj)
        (self.references if reference else self.parts).append(obj)
        obj.Label = label
        return obj

    def station(self, sign):
        return f"{sign} * {self.p}.AxlePitch / 2"

    def main_frame(self):
        p = self.p
        depth = f"{p}.FrameTop - 14.53 mm"
        pieces = [
            self.box("InnerSpineLeft", f"2 * {p}.FrameEnd", 2.05, depth,
                     f"-{p}.FrameEnd", -6.30, 14.53),
            self.box("InnerSpineRight", f"2 * {p}.FrameEnd", 2.05, depth,
                     f"-{p}.FrameEnd", 4.25, 14.53),
            self.box("CentreCrossbearer", 3.8, 25.94, depth, -1.9, -12.97, 14.53),
        ]
        for index, station in enumerate(STAY_X, 1):
            pieces.append(self.box(f"SideframeSeatBearer{index}", 4.1, 26.01, f"{p}.FrameTop - 13.80 mm",
                                   station - 2.05, -13.005, 13.80))
        for index, station in enumerate((-32.0, 31.0), 1):
            pieces.append(self.box(f"DiagonalBraceAnchor{index}", 1.20, 23.8, depth,
                                   station, -11.9, 14.53))
        fixed, rocker = self.station(-1), self.station(1)
        pieces.append(self.box("FixedCarrierReceiver", 6.4, 13.4, depth,
                               f"{fixed} - 3.2 mm", -6.7, 14.53))
        holes = []
        for sign, label in ((-1, "Front"), (1, "Back")):
            lug = f"{rocker} + {sign} * 5.10 mm"
            pieces.append(self.box("RockerCrossbearer" + label, 2.0, 13.02, depth,
                                   f"({lug}) - 1 mm", -6.51, 14.53))
            pieces.append(self.box("PinClevis" + label, 1.81, 3.1, f"{p}.FrameTop - 12.54 mm",
                                   f"({lug}) - 0.905 mm", -1.55, 12.54))
            holes.append(self.cylinder("ClevisBore" + label, 0.81, 2.2,
                                       (f"({lug}) - 1.10 mm", 0, f"{p}.RockerAxisZ"), (1, 0, 0)))
        for sign, side in ((-1, "Left"), (1, "Right")):
            holes.append(self.cylinder("FixedSeat" + side, f"0.94 mm + {p}.FixedClear", 1.91,
                                       (fixed, sign * 3.55, 14.43)))
            for index, position in enumerate(STAY_X, 1):
                y = 12.28 if sign > 0 else -13.13
                holes.append(self.box(f"SideframeSeat{side}{index}", 2.97, 0.85, 0.85,
                                      position - 1.485, y, 14.73))
        frame = self.cut("FrameMain", self.fuse("FrameLattice", pieces), holes)
        return self.classify(frame, "Original underframe lattice and axle carrier seats")

    def sideframes(self):
        p = self.p
        end = f"{p}.FrameEnd - 0.08 mm"
        top = f"{p}.FrameTop - 0.04 mm"
        low = f"{p}.SolebarBottom"
        raised = f"{p}.SolebarBottom + 1.37 mm"
        web = self.box("SolebarWebBlank", f"2 * ({end})", 0.68, f"({top}) - ({low})",
                       f"-({end})", 13.51, low)
        cuts = []
        for sign, tag in ((-1, "A"), (1, "B")):
            axle = self.station(sign)
            cuts.append(self.profile("WebRelief" + tag,
                                     [(-13.1, -1.1), (-13.1, 0), (-11.4, 1.37),
                                      (11.4, 1.37), (13.1, 0), (13.1, -1.1)],
                                     3.0, axle, 16.25, low))
        pieces = [self.cut("RaisedAxleBayWeb", web, cuts),
                  self.box("SolebarTopFlange", f"2 * ({end})", 2.10, 0.48,
                           f"-({end})", BEAM_Y - 2.10, f"({top}) - 0.48 mm")]
        left, right = self.station(-1), self.station(1)
        lower_sections = [
            ("EndA", f"-({end})", f"({left}) - 13 mm + ({end})", low),
            ("AxleA", f"({left}) - 11.45 mm", 22.90, raised),
            ("Centre", f"({left}) + 13.00 mm", f"{p}.AxlePitch - 26.0 mm", low),
            ("AxleB", f"({right}) - 11.45 mm", 22.90, raised),
            ("EndB", f"({right}) + 13.00 mm", f"({end}) - ({right}) - 13.0 mm", low),
        ]
        for name, x, length, z in lower_sections:
            pieces.append(self.box("SolebarBottom" + name, length, 2.10, 0.45, x, BEAM_Y - 2.10, z))
        up = [(-13.22, 0), (-11.33, 1.41), (-11.33, 1.83), (-13.22, 0.45)]
        down = [(-x, z) for x, z in reversed(up)]
        for tag, axle in (("A", left), ("B", right)):
            pieces.append(self.profile(f"SolebarRamp{tag}Lead", up, 2.10, axle, BEAM_Y, low))
            pieces.append(self.profile(f"SolebarRamp{tag}Trail", down, 2.10, axle, BEAM_Y, low))
            pieces.extend(self.suspension(axle, tag))
        for index, position in enumerate(STAY_X, 1):
            pieces.append(self.box(f"FrameBondTab{index}", 2.70, 1.60, 0.66,
                                   position - 1.35, 12.41, 14.82))
        for index, position in enumerate((-61.0, -22.6, -7.0, 7.0, 22.6, 61.0), 1):
            pieces.append(self.box(f"WebStiffener{index}", 0.54, 0.63, 2.9,
                                   position - 0.27, 14.08, 12.08))
        right_part = self.fuse("SolebarRight", pieces)
        mirrored = self.source("Part::Mirroring", "SolebarLeftBlank")
        mirrored.Source = right_part
        mirrored.Normal = App.Vector(0, 1, 0)
        mirrored.Base = App.Vector()
        plate = self.number_plate()
        left_part = self.fuse("SolebarLeft", [mirrored, *plate])
        self.classify(right_part, "Right flanged solebar with spring and hanger detail")
        self.classify(left_part, "Left flanged solebar with spring gear and Lot 4014 number plate")

    def suspension(self, axle, tag):
        parts = []
        outboard = 0.38
        # Long links and guide cheek profiles follow the side photographs.
        # The spring sections and gaps are inferred and sized for model handling.
        for end, label in ((-1, "Lead"), (1, "Trail")):
            bracket = [(5.7, 12.0), (8.65, 13.50), (8.75, 14.90),
                       (7.9, 14.91), (6.35, 13.52), (5.7, 12.78)]
            if end < 0:
                bracket = [(-x, z) for x, z in reversed(bracket)]
            parts.append(self.profile(f"SpringHanger{tag}{label}", bracket, 1.96, axle, 15.24 + outboard, 0))
            link = [(5.65, 10.2), (6.35, 10.3), (8.18, 13.10), (7.51, 13.37)]
            if end < 0:
                link = [(-x, z) for x, z in reversed(link)]
            for index, front in enumerate((14.36, 15.69), 1):
                parts.append(self.profile(f"SpringLink{tag}{label}{index}", link, 0.46, axle, front + outboard, 0))
            parts.append(self.cylinder(f"SpringEye{tag}{label}", 0.54, 2.25,
                                       (f"({axle}) + {end} * 6.26 mm", 13.48 + outboard, 10.78), (0, 1, 0)))
            guide = [(2.15, 4.02), (2.91, 4.02), (3.02, 6.82), (5.4, 10.53),
                     (4.97, 11.18), (2.34, 7.55)]
            if end < 0:
                guide = [(-x, z) for x, z in reversed(guide)]
            parts.append(self.profile(f"HornGuide{tag}{label}", guide, 1.13, axle, 14.77 + outboard, 0))
        for index, span in enumerate((12.75, 10.75, 8.5), 1):
            s = span / 2.0
            z = 9.79 - (index - 1) * 0.42
            upper = [(x, z + 0.94 * (x / 6.375) ** 2) for x in
                     (-s, -0.75 * s, -0.50 * s, -0.25 * s, 0, 0.25 * s, 0.50 * s, 0.75 * s, s)]
            lower = [(x, height - 0.29) for x, height in reversed(upper)]
            parts.append(self.profile(f"SpringLeaf{tag}{index}", upper + lower, 1.75, axle, 15.32 + outboard, 0))
        parts.extend([
            self.box(f"SpringBand{tag}", 1.28, 2.0, 1.41, f"({axle}) - 0.64 mm", 13.43 + outboard, 8.69),
            self.box(f"SpringBacking{tag}", 8.6, 0.42, 1.62, f"({axle}) - 4.30 mm", 13.33 + outboard, 9.08),
            self.box(f"SpringSeat{tag}", 1.66, 1.91, 4.12, f"({axle}) - 0.83 mm", 13.50 + outboard, 8.69),
        ])
        return parts

    def number_plate(self):
        # The photographed plate has a straight head, bowed bottom and two bolts.
        profile = [(-1.39, 0.83), (1.39, 0.83), (1.66, 0.64), (1.73, 0.30), (1.70, -0.13),
                   (1.46, -0.53), (0.95, -0.79), (0, -0.93), (-0.95, -0.79),
                   (-1.46, -0.53), (-1.70, -0.13), (-1.73, 0.30), (-1.66, 0.64)]
        plate = self.profile("CastPlate112380", profile, 0.30, 59.2, -14.12, 13.24)
        outer = self.profile("CastPlateLipBlank", profile, 0.14, 59.2, -14.35, 13.24)
        inside = self.profile("CastPlateLipRelief", [(x * 0.87, z * 0.82) for x, z in profile],
                              0.23, 59.2, -14.27, 13.24)
        lip = self.cut("CastPlateLip", outer, [inside])
        bolts = []
        corners = [(0.24 * math.cos(n * math.pi / 3), 0.24 * math.sin(n * math.pi / 3)) for n in range(6)]
        for tag, x in (("Left", 58.36), ("Right", 60.04)):
            bolts.append(self.profile("CastPlateBolt" + tag, corners, 0.20, x, -14.34, 13.28))
        return [plate, lip, *bolts]

    def running_gear(self):
        p = self.p
        for sign, tag in ((-1, "A"), (1, "B")):
            axle = self.station(sign)
            carrier_pieces = [self.box("AxleArch" + tag, 6.8, 26.20, 1.30,
                                       f"({axle}) - 3.40 mm", -13.10, 12.96)]
            cuts = []
            reference = [self.cylinder("AxleShaft" + tag, 0.94, 26.30,
                                       (axle, -13.15, f"{p}.AxleCentreZ"), (0, 1, 0))]
            for side, flank in ((-1, "Left"), (1, "Right")):
                housing_y = 10.15 if side > 0 else -13.96
                leg_y = 10.37 if side > 0 else -13.16
                carrier_pieces.append(self.box(f"JournalFork{tag}{flank}", 2.94, 2.80, 7.97,
                                               f"({axle}) - 1.47 mm", leg_y, 5.17))
                carrier_pieces.append(self.cylinder(f"JournalHousing{tag}{flank}", 1.84, 3.81,
                                                    (axle, side * 10.15, f"{p}.AxleCentreZ"), (0, side, 0)))
                carrier_pieces.append(self.cylinder(f"OuterJournalCap{tag}{flank}", 1.36, 0.42,
                                                    (axle, side * 13.75, f"{p}.AxleCentreZ"), (0, side, 0)))
                carrier_pieces.append(self.box(f"JournalCrown{tag}{flank}", 2.26, 0.72, 0.85,
                                               f"({axle}) - 1.13 mm", housing_y, f"{p}.AxleCentreZ + 1.2 mm"))
                cuts.append(self.cylinder(f"JournalCup{tag}{flank}", 1.18, 3.18,
                                          (axle, side * 10.03, f"{p}.AxleCentreZ"), (0, side, 0)))
                wheel_y = f"{p}.BackToBack / 2" if side > 0 else f"-{p}.BackToBack / 2 - 2.25 mm"
                flange_y = f"{p}.BackToBack / 2" if side > 0 else f"-{p}.BackToBack / 2 - 0.60 mm"
                reference.extend([
                    self.cylinder(f"ReferenceRim{tag}{flank}", f"{p}.WheelDiameter / 2", 2.25,
                                  (axle, wheel_y, f"{p}.AxleCentreZ"), (0, 1, 0)),
                    self.cylinder(f"ReferenceFlange{tag}{flank}", f"{p}.WheelDiameter / 2 + 0.55 mm", 0.60,
                                  (axle, flange_y, f"{p}.AxleCentreZ"), (0, 1, 0)),
                ])
            if sign < 0:
                for side, label in ((-1, "Left"), (1, "Right")):
                    carrier_pieces.append(self.cylinder("FixedStud" + label, 0.94, 1.34,
                                                        (axle, side * 3.55, 14.13)))
                carrier_name = "FixedCarrier"
            else:
                carrier_pieces.append(self.cylinder("RockerBoss", 1.21, 6.94,
                                                    (f"({axle}) - 3.47 mm", 0, f"{p}.RockerAxisZ"), (1, 0, 0)))
                cuts.append(self.cylinder("RockerPilot", f"{p}.RockerBore", 7.2,
                                          (f"({axle}) - 3.6 mm", 0, f"{p}.RockerAxisZ"), (1, 0, 0)))
                pin = self.cylinder("RockerPinReference", 0.70, 12.0,
                                    (f"({axle}) - 6.0 mm", 0, f"{p}.RockerAxisZ"), (1, 0, 0))
                self.classify(pin, "Bought 1.40 mm rocker pin reference", reference=True)
                carrier_name = "RockingCarrier"
            carrier = self.cut(carrier_name, self.fuse("AxleCarrierBlank" + tag, carrier_pieces), cuts)
            self.classify(carrier, "Removable " + ("fixed" if sign < 0 else "rocking") + " axle cartridge")
            wheels = self.fuse("WheelsetReference" + tag, reference)
            self.classify(wheels, f"Bought OO wheelset {tag} envelope", reference=True)


def build_underframe(doc, body_parameters):
    parameters = register_underframe(doc, body_parameters)
    frame = Underframe(doc, parameters)
    frame.main_frame()
    frame.sideframes()
    frame.running_gear()
    return {part.Name: part for part in frame.parts}, {part.Name: part for part in frame.references}
