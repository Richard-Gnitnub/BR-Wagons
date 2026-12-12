"""Original, parameter-driven upper assembly for the empty Thames Board OTA-C."""

import math

import FreeCAD as App
import Part
import Sketcher

STAKE_STATIONS = (-4550, -3550, -1850, -850, 0, 850, 1850, 3550, 4550)
# The arrangement is read from OT001C. Individual offsets are a modelling estimate.
WINCH_ADJACENCIES = ((0, -1), (1, 1), (2, -1), (3, 1), (5, -1), (6, 1), (7, -1), (8, 1))
PROTOTYPE_DATUMS = {
    "FrameLength": (10450, "OT001C length over headstocks"),
    "Wheelbase": (6320, "OT001C wheelbase"),
    "InsideLength": (10438, "OT001C length between end walls"),
    "FloorTop": (1288, "OT001C rail to floor datum"),
    "EndWidth": (2435, "OT001C width over body ends"),
    "EndTop": (3658, "OT001C rail to top of end"),
    "EndFlatTop": (1524, "OT001C flat top width"),
    "EnvelopeWidth": (2621, "OT001C maximum width across socket zone"),
    "BufferProjection": (520, "OT001C headstock face to buffer face"),
    "BufferSpacing": (1714, "OT001C buffer centres across beam"),
    "BufferHeight": (1060, "OT001C buffer centres above rail"),
    "BufferHeadDiameter": (457, "OT001C hydraulic buffer head diameter"),
}
MODEL_CONTROLS = {
    "FloorThickness": ("0.60 mm", "Candidate timber insert thickness"),
    "BodyInsideWidth": ("31.60 mm", "Candidate timber width inside the body end"),
    "DeckUnderside": ("=FloorTop-FloorThickness", "Timber floor underside"),
    "FloorEdgeGap": ("0.11 mm", "Nominal deck gap at each end wall"),
    "PlankPitch": ("3.1 mm", "Provisional plank pitch for the empty deck"),
    "PlankGrooveWidth": ("0.18 mm", "Candidate visible seam width"),
    "PlankGrooveDepth": ("0.12 mm", "Candidate depth below timber top"),
    "EndShoulder": ("=3000 mm/Scale", "Angled shoulder estimate from OT001C and the Taynuilt photograph"),
    "EndJointZ": ("=2200 mm/Scale", "Lower-to-upper panel seam estimate from the photographed end"),
    "EndSkin": ("0.62 mm", "Model wall thickness"),
    "EndRelief": ("0.46 mm", "Model raised framing depth"),
    "HeadstockDepth": ("2.40 mm", "Candidate beam and end assembly depth"),
    "HeadstockTop": ("=DeckUnderside-0.08 mm", "Clearance below loose deck insert"),
    "HeadstockHeight": ("3.65 mm", "Candidate lower beam section from side profile"),
    "SocketDepth": ("1.60 mm", "Candidate transverse socket section"),
    "SocketWidth": ("1.85 mm", "Candidate socket section along wagon"),
    "SocketHeight": ("3.75 mm", "Photographic estimate regularised for the model"),
    "StakeWidth": ("1.13 mm", "Photographic estimate of parallel section"),
    "StakeDepth": ("0.85 mm", "Photographic estimate of parallel section"),
    "StakeTop": ("=3150 mm/Scale", "Photographic and diagram estimate above rail"),
    "SocketClearance": ("0.12 mm", "Total clearance between stake and pocket"),
    "SocketInner": ("=EnvelopeWidth/2-SocketDepth", "Innermost socket wall"),
    "StakeY": ("=EnvelopeWidth/2-SocketDepth/2", "Transverse centre of stake"),
    "WinchOffset": ("4.0 mm", "Undimensioned winch station offset estimate"),
}


def register_body_parameters(doc):
    """Register the shared vehicle datums before either assembly is built."""
    sheet = doc.addObject("Spreadsheet::Sheet", "Parameters")
    sheet.Label = "OT001C datums and OO upper assembly controls"
    for cell, value in (("A1", "Parameter"), ("B1", "Value"), ("C1", "Basis")):
        sheet.set(cell, value)
    rows = {"Scale": ("76.2", "OO model scale divisor")}
    rows.update({name: (f"={length} mm/Scale", note) for name, (length, note) in PROTOTYPE_DATUMS.items()})
    rows.update(MODEL_CONTROLS)
    rows.update({f"StakeStation{index:02d}": (f"={x} mm/Scale", "OT001C longitudinal stake chain")
                 for index, x in enumerate(STAKE_STATIONS, 1)})
    for index, (name, (value, note)) in enumerate(rows.items(), 2):
        sheet.set(f"A{index}", name)
        sheet.set(f"B{index}", value)
        sheet.setAlias(f"B{index}", name)
        sheet.set(f"C{index}", note)
    sheet.setColumnWidth("A", 180)
    sheet.setColumnWidth("B", 130)
    sheet.setColumnWidth("C", 430)
    doc.recompute()
    return sheet


class UpperAssembly:
    """Build the OTA-specific assemblies with native primitives and sketches."""

    def __init__(self, doc, sheet):
        self.doc = doc
        self.sheet = sheet
        self.parts = {}
        self.end_rotation = App.Rotation(App.Vector(0, 1, 0), App.Vector(0, 0, 1),
                                         App.Vector(1, 0, 0), "ZXY")
        self.side_rotation = App.Rotation(App.Vector(1, 0, 0), 90)

    def parameter(self, alias):
        return f"{self.sheet.Name}.{alias}"

    def value(self, expression):
        quantity = self.sheet.evalExpression(expression)
        return float(quantity.Value if hasattr(quantity, "Value") else quantity)

    def add(self, native, name):
        obj = self.doc.addObject(native, name)
        obj.Visibility = False
        return obj

    def place(self, obj, xyz, rotation=None):
        if rotation is not None:
            obj.Placement = App.Placement(App.Vector(), rotation)
        for axis, value in zip("xyz", xyz, strict=True):
            obj.setExpression(f"Placement.Base.{axis}", str(value))

    def box(self, name, length, width, height, x, y, z):
        obj = self.add("Part::Box", name)
        for key, value in zip(("Length", "Width", "Height"), (length, width, height), strict=True):
            obj.setExpression(key, str(value))
        self.place(obj, (x, y, z))
        return obj

    def rod(self, name, radius, length, x, y, z, axis=(0, 0, 1)):
        obj = self.add("Part::Cylinder", name)
        obj.setExpression("Radius", str(radius))
        obj.setExpression("Height", str(length))
        rotation = App.Rotation(App.Vector(0, 0, 1), App.Vector(*axis))
        self.place(obj, (x, y, z), rotation)
        return obj

    def between(self, name, radius, origin, end):
        direction = App.Vector(*end) - App.Vector(*origin)
        return self.rod(name, radius, direction.Length, *origin, axis=tuple(direction))

    def cut(self, name, base, tools):
        if len(tools) == 1:
            tool = tools[0]
        else:
            tool = self.add("Part::Compound", f"{name}Tools")
            tool.Links = tools
        result = self.add("Part::Cut", name)
        result.Base = base
        result.Tool = tool
        result.Refine = True
        return result

    def fuse(self, name, members):
        obj = self.add("Part::MultiFuse", name)
        obj.Shapes = members
        obj.Refine = True
        return obj

    def mirror(self, name, source, normal):
        obj = self.add("Part::Mirroring", name)
        obj.Source = source
        obj.Normal = App.Vector(*normal)
        obj.Base = App.Vector()
        return obj

    def reflect_at_station(self, name, source, station):
        # A translated reflection moves the socket without a presentation link.
        # Winches use a reversed master first to keep the ratchet hand.
        obj = self.mirror(name, source, (1, 0, 0))
        obj.setExpression("Base.x", f"({station})/2")
        return obj

    def extrude_profile(self, name, points, plane, normal_at, thickness):
        sketch = self.add("Sketcher::SketchObject", f"{name}Outline")
        if plane == "end":
            self.place(sketch, (normal_at, -100, -100), self.end_rotation)
            direction = (1, 0, 0)
        else:
            self.place(sketch, (-100, normal_at, -100), self.side_rotation)
            direction = (0, -1, 0)
        def offset(value):
            source = f"{value} mm" if isinstance(value, (float, int)) else value
            return f"100 mm+({source})"

        vertices = [(offset(u), offset(z)) for u, z in points]
        for a, b in zip(vertices, vertices[1:] + vertices[:1], strict=True):
            points_ab = (App.Vector(self.value(a[0]), self.value(a[1]), 0),
                         App.Vector(self.value(b[0]), self.value(b[1]), 0))
            index = sketch.addGeometry(Part.LineSegment(*points_ab), False)
            for end, point in enumerate((a, b), 1):
                for kind, source in zip(("DistanceX", "DistanceY"), point, strict=True):
                    constraint = sketch.addConstraint(Sketcher.Constraint(kind, index, end, self.value(source)))
                    sketch.setExpression(f"Constraints[{constraint}]", source)
        obj = self.add("Part::Extrusion", name)
        obj.Base = sketch
        obj.DirMode = "Custom"
        obj.Dir = App.Vector(*direction)
        obj.Solid = True
        obj.setExpression("LengthFwd", str(thickness))
        return obj

    def component(self, obj, finish, label):
        obj.Label = label
        obj.addProperty("App::PropertyString", "Finish", "Presentation").Finish = finish
        self.parts[obj.Name] = obj
        return obj

    def ends(self):
        p = self.parameter
        face = f"{p('FrameLength')}/2"
        half_width, flat = f"{p('EndWidth')}/2", f"{p('EndFlatTop')}/2"
        wall_inner = f"{p('InsideLength')}/2"
        outer_wall = f"({wall_inner})+{p('EndSkin')}"
        bottom, top, shoulder = f"{p('HeadstockTop')}-0.48 mm", p("EndTop"), p("EndShoulder")
        beam_blank = self.box("HeadstockBeamBlankB", p("HeadstockDepth"), p("EndWidth"), p("HeadstockHeight"),
                              f"({face})-{p('HeadstockDepth')}", f"-({half_width})",
                              f"{p('HeadstockTop')}-{p('HeadstockHeight')}")
        sockets = [
            self.rod(f"BufferSocketB{index}", 0.50, 0.77, f"({face})-0.62 mm",
                     f"{side}*{p('BufferSpacing')}/2", p("BufferHeight"), (1, 0, 0))
            for index, side in enumerate((-1, 1), 1)
        ]
        beam = self.cut("HeadstockBeamB", beam_blank, sockets)
        self.mirror("HeadstockBeamA", beam, (1, 0, 0))
        wall = self.extrude_profile(
            "OTAEndSheetB",
            [(f"-({half_width})", bottom), (half_width, bottom), (half_width, shoulder),
             (flat, top), (f"-({flat})", top), (f"-({half_width})", shoulder)],
            "end", wall_inner, p("EndSkin"),
        )
        raised_x = f"({outer_wall})-0.035 mm"
        depth = p("EndRelief")
        members = [beam, wall]
        members.extend([
            self.box("EndCrownRailB", depth, f"2*({flat})", 0.56,
                     raised_x, f"-({flat})", f"{top}-0.56 mm"),
            self.box("EndRetainedJointRailB", depth, p("EndWidth"), 0.48,
                     raised_x, f"-({half_width})", f"{p('EndJointZ')}-0.24 mm"),
            self.box("EndLowerRailB", depth, p("EndWidth"), 0.56,
                     f"({wall_inner})-0.04 mm", f"-({half_width})", f"{bottom}+0.04 mm"),
        ])
        for suffix, side in (("Left", -1), ("Right", 1)):
            def reflect(value, direction=side):
                return f"{direction}*({value})"

            shoulder_points = [
                (reflect(f"({half_width})-0.22 mm"), f"{shoulder}-0.38 mm"),
                (reflect(half_width), shoulder),
                (reflect(flat), top),
                (reflect(f"({flat})-0.16 mm"), f"{top}-0.55 mm"),
            ]
            members.append(self.extrude_profile(
                f"EndShoulderRailB{suffix}", shoulder_points, "end", raised_x, depth
            ))
            members.append(self.box(f"EndLowerCornerB{suffix}", depth, 1.10,
                                    f"{shoulder}-({bottom})+0.06 mm", raised_x,
                                    f"{reflect(f'({half_width})-0.55 mm')}-0.55 mm", bottom))
            z0 = f"({bottom})+0.22 mm"
            members.append(self.box(f"EndChannelWebB{suffix}", depth, 1.05, f"{top}-({z0})-0.40 mm",
                                    raised_x, side * 5.65 - 0.525, z0))
            for index, lip in enumerate((-0.525, 0.265), 1):
                members.append(self.box(f"EndChannelLipB{suffix}{index}", "0.61 mm", 0.26,
                                        f"{top}-({z0})-0.46 mm", raised_x, side * 5.65 + lip, z0))
        for index, side in enumerate((-1, 1), 1):
            members.append(self.box(f"EndBoardBracketB{index}", 0.26, 1.10, 1.47,
                                    raised_x, side * 7.05 - 0.55, "34.95 mm"))
        members.append(self.box("EndSignboardB", 0.22, 15.10, 1.62,
                                f"({outer_wall})+0.15 mm", -7.55, 35.05))
        end_b = self.component(self.fuse("OTAEndB", members), "thames-blue", "Angled Thames Board end B and headstock")
        self.component(self.mirror("OTAEndA", end_b, (1, 0, 0)), "thames-blue",
                       "Angled Thames Board end A and headstock")

    def floor(self):
        p = self.parameter
        half_x = f"{p('InsideLength')}/2-{p('FloorEdgeGap')}"
        half_y = f"{p('BodyInsideWidth')}/2"
        top = p("FloorTop")
        blank = self.box("TimberFloorBlank", f"2*({half_x})", p("BodyInsideWidth"), p("FloorThickness"),
                         f"-({half_x})", f"-({half_y})", p("DeckUnderside"))
        tools = []
        half_slot = f"{p('SocketWidth')}/2+0.11 mm"
        notch_y = f"{p('SocketInner')}-0.11 mm"
        for index in range(1, len(STAKE_STATIONS) + 1):
            station = p(f"StakeStation{index:02d}")
            width = f"({half_y})-({notch_y})+0.20 mm"
            for name, y in (("Left", f"-({notch_y})-({width})"), ("Right", notch_y)):
                tools.append(self.box(f"DeckSocketRelief{name}{index:02d}", f"2*({half_slot})", width,
                                      f"{p('FloorThickness')}+0.20 mm", f"{station}-({half_slot})", y,
                                      f"{p('DeckUnderside')}-0.10 mm"))
        # 43 centre-fed slots make 44 transverse boards at the nominal pitch.
        for index in range(-21, 22):
            tools.append(self.box(f"DeckSeam{index + 22:02d}", p("PlankGrooveWidth"), f"2*({half_y})+0.40 mm",
                                  f"{p('PlankGrooveDepth')}+0.18 mm",
                                  f"{index}*{p('PlankPitch')}-{p('PlankGrooveWidth')}/2",
                                  f"-({half_y})-0.20 mm", f"{top}-{p('PlankGrooveDepth')}"))
        self.component(self.cut("TimberFloorInsertBody", blank, tools), "timber", "Loose notched timber deck")

    def socket_and_stake(self):
        p = self.parameter
        centre, inner = p("StakeY"), p("SocketInner")
        outer = f"{p('EnvelopeWidth')}/2"
        top, bottom = p("FloorTop"), f"{p('DeckUnderside')}+0.03 mm"
        mouth_x = f"{p('StakeWidth')}+{p('SocketClearance')}"
        mouth_y = f"{p('StakeDepth')}+{p('SocketClearance')}"
        socket = self.box("SocketCupBlank", p("SocketWidth"), p("SocketDepth"),
                          f"({top})+{p('SocketHeight')}-({bottom})", f"-{p('SocketWidth')}/2", inner, bottom)
        socket_cutter = self.box("SocketCupCore", mouth_x, mouth_y, f"{p('SocketHeight')}+0.08 mm",
                                 f"-({mouth_x})/2", f"{centre}-({mouth_y})/2", f"({top})+0.23 mm")
        cup = self.cut("OpenSocketCup", socket, [socket_cutter])
        stakes = []
        for index in range(1, len(STAKE_STATIONS) + 1):
            x = p(f"StakeStation{index:02d}")
            stake_height = f"{p('StakeTop')}-({top})-0.35 mm"
            for flank, sign, finish in (("Right", 1, "stake-light"), ("Left", -1, "stake-light")):
                obj = self.box(f"OTAStake{flank}{index:02d}", p("StakeWidth"), p("StakeDepth"), stake_height,
                               f"{x}-{p('StakeWidth')}/2", f"{sign}*{centre}-{p('StakeDepth')}/2",
                               f"({top})+0.35 mm")
                stakes.append(self.component(obj, finish, f"{flank} stake {index}, removable"))
        shoes = []
        for index, sign in enumerate((-1, 1), 1):
            root = f"{sign}*({p('SocketWidth')}/2-0.045 mm)"
            toe = f"{sign}*({p('SocketWidth')}/2+2.65 mm)"
            shoes.append(self.extrude_profile(
                f"SocketTriangle{index}",
                [(root, bottom), (toe, bottom), (root, f"({top})+{p('SocketHeight')}*0.77")],
                "side", outer, "0.33 mm",
            ))
        return self.fuse("SocketWithTriangularCheeks", [cup, *shoes]), stakes

    def winch_prototype(self):
        p = self.parameter
        new = "Winch"
        y = f"{p('EnvelopeWidth')}/2-0.49 mm"
        z = f"{p('FloorTop')}+0.26 mm"
        parts = [
            self.box(f"{new}Foot", 1.62, 1.08, 0.27, -0.81,
                     f"{p('BodyInsideWidth')}/2+0.07 mm", f"{p('FloorTop')}-0.34 mm"),
            self.rod(f"{new}Drum", 0.36, 1.53, -0.76, y, z, (1, 0, 0)),
            self.rod(f"{new}TailFlange", 0.45, 0.23, +0.66, y, z, (1, 0, 0)),
            self.rod(f"{new}Spindle", 0.14, 1.99, -0.99, y, z, (1, 0, 0)),
        ]
        perimeter = []
        for point in range(24):
            angle = point * math.tau / 24
            r = 0.46 if point % 2 == 0 else 0.35
            perimeter.append((f"({y})+({r * math.cos(angle):.9f} mm)", f"({z})+({r * math.sin(angle):.9f} mm)"))
        parts.append(self.extrude_profile(f"{new}Ratchet", perimeter, "end", -0.90, 0.26))
        for label, x in (("Left", -0.65), ("Right", 0.48)):
            parts.append(self.box(f"{new}Bearing{label}", 0.25, 0.72, 0.67, x,
                                  f"({y})-0.36 mm", f"{p('FloorTop')}-0.23 mm"))
        guide_y = f"{p('EnvelopeWidth')}/2-0.32 mm"
        guide_z = f"{p('FloorTop')}-0.21 mm"
        guide = self.box(f"{new}GuideBlank", 0.60, 0.29, 0.95, -0.30, guide_y, guide_z)
        guide_hole = self.box(f"{new}GuideSlot", 0.26, 0.50, 0.31, -0.13,
                              f"({guide_y})-0.10 mm", f"({guide_z})+0.42 mm")
        # Cut through the finished union so the drum cannot partly fill the guide.
        parts.append(guide)
        return self.cut("StrapWinchWithOpenGuide", self.fuse("StrapWinchBlank", parts), [guide_hole])

    def sides(self):
        p = self.parameter
        socket, stakes = self.socket_and_stake()
        winch = self.winch_prototype()
        reversed_winch = self.mirror("ReversedWinchMaster", winch, (1, 0, 0))
        edge = f"{p('EnvelopeWidth')}/2"
        rail_inner = f"{p('BodyInsideWidth')}/2+0.08 mm"
        rail_z = f"{p('DeckUnderside')}+0.045 mm"
        rail = self.box("DeckEdgeRailRight", p("InsideLength"), f"({edge})-({rail_inner})-0.10 mm",
                        f"{p('FloorTop')}-({rail_z})+0.015 mm", f"-{p('InsideLength')}/2", rail_inner, rail_z)
        shapes = [rail]
        for index in range(1, len(STAKE_STATIONS) + 1):
            shapes.append(self.reflect_at_station(f"SocketRight{index:02d}", socket, p(f"StakeStation{index:02d}")))
        for index, (station_index, direction) in enumerate(WINCH_ADJACENCIES, 1):
            x = f"{p(f'StakeStation{station_index + 1:02d}')}+({direction}*{p('WinchOffset')})"
            shapes.append(self.reflect_at_station(f"WinchRight{index:02d}", reversed_winch, x))
        right = self.component(self.fuse("OTASideFurnitureRight", shapes), "thames-blue",
                               "Right deck edge, nine open sockets and eight winches")
        self.component(self.mirror("OTASideFurnitureLeft", right, (0, 1, 0)), "thames-blue",
                       "Left deck edge, nine open sockets and eight winches")
        return stakes

    def drawgear(self):
        p = self.parameter
        x = f"{p('FrameLength')}/2"
        z = p("BufferHeight")
        for index, side in enumerate((-1, 1), 1):
            y = f"{side}*{p('BufferSpacing')}/2"
            tag = f"B{index}"
            parts = [
                self.box(f"BufferMount{tag}", 0.36, 4.28, 3.44, f"({x})+0.065 mm",
                         f"({y})-2.14 mm", f"{z}-1.79 mm"),
                self.rod(f"BufferPeg{tag}", 0.40, 0.68, f"({x})-0.48 mm", y, z, (1, 0, 0)),
                self.rod(f"HydraulicStock{tag}", 1.60, 2.90, f"({x})+0.37 mm", y, z, (1, 0, 0)),
                self.rod(f"HydraulicGland{tag}", 1.18, 0.62, f"({x})+3.19 mm", y, z, (1, 0, 0)),
                self.rod(f"BufferShank{tag}", 0.83, f"{p('BufferProjection')}-4.42 mm",
                         f"({x})+3.62 mm", y, z, (1, 0, 0)),
                self.rod(f"BufferHeadBack{tag}", 1.24, 0.55,
                         f"({x})+{p('BufferProjection')}-0.93 mm", y, z, (1, 0, 0)),
                self.rod(f"BufferHeadFace{tag}", f"{p('BufferHeadDiameter')}/2", 0.42,
                         f"({x})+{p('BufferProjection')}-0.42 mm", y, z, (1, 0, 0)),
            ]
            for counter, (flank, vertical) in enumerate(((-1, -1), (-1, 1), (1, -1), (1, 1)), 1):
                parts.append(self.rod(f"BufferMountBolt{tag}{counter}", 0.20, 0.19, f"({x})+0.35 mm",
                                      f"({y})+{flank}*1.70 mm", f"{z}+{vertical}*1.44 mm", (1, 0, 0)))
            buffer = self.component(self.fuse(f"HydraulicBuffer{tag}", parts), "blackened-metal",
                                    f"Hydraulic buffer {tag} with locating peg")
            self.component(self.mirror(f"HydraulicBufferA{index}", buffer, (1, 0, 0)), "blackened-metal",
                           f"Hydraulic buffer A{index} with locating peg")
        plate = self.box("DrawgearPlateB", 0.30, 2.12, 1.58, f"({x})+0.065 mm", -1.06, f"{z}-0.79 mm")
        drawhook = self.box("DrawhookB", 1.26, 0.65, 0.86, f"({x})+0.30 mm", -0.325, f"{z}-0.39 mm")
        shoulder = self.rod("DrawhookRoundedTipB", 0.40, 0.64, f"({x})+1.33 mm", -0.32,
                            f"{z}+0.19 mm", (0, 1, 0))
        ring_z = f"{z}-1.23 mm"
        ring_x = f"({x})+1.20 mm"
        ring = self.rod("ScrewShackleB", 0.91, 0.38, ring_x, 0, ring_z, (1, 0, 0))
        opening = self.rod("ScrewShackleOpeningB", 0.60, 0.55, f"({ring_x})-0.07 mm", 0, ring_z, (1, 0, 0))
        shackle = self.cut("OpenScrewShackleB", ring, [opening])
        rod_z = f"({ring_z})-1.20 mm"
        screw = self.rod("ScrewStemB", 0.21, 0.62, f"({ring_x})+0.19 mm", 0, rod_z)
        lower_z = f"({rod_z})-0.66 mm"
        lower = self.rod("EndLoopBlankB", 0.80, 0.38, ring_x, 0, lower_z, (1, 0, 0))
        lower_void = self.rod("EndLoopOpeningB", 0.53, 0.55, f"({ring_x})-0.07 mm", 0, lower_z, (1, 0, 0))
        loop = self.cut("OpenEndLoopB", lower, [lower_void])
        member = self.component(self.fuse("ScrewCouplingB", [plate, drawhook, shoulder, shackle, screw, loop]),
                                "blackened-metal", "Static screw coupling B")
        self.component(self.mirror("ScrewCouplingA", member, (1, 0, 0)), "blackened-metal",
                       "Static screw coupling A")

    def handbrake(self):
        # Only the visible linkage is represented. Keep it clear of bought wheel parts.
        guide = self.box("HandbrakeGuideMount", 1.58, 0.65, 1.65, 4.40, -16.14, 12.45)
        opening = self.box("HandbrakeGuidePassage", 0.74, 0.92, 0.85, 4.83, -16.26, 12.73)
        window = self.cut("OpenHandbrakeGuide", guide, [opening])
        bracket = self.box("HandbrakeSolebarTab", 0.45, 1.87, 0.42, 4.40, -16.14, 13.68)
        arm = self.extrude_profile(
            "HandbrakeLever",
            [(5.53, 13.68), (5.62, 14.02), (12.83, 11.78), (12.75, 11.47)],
            "side", -15.87, 0.42,
        )
        grip = self.between("HandbrakeGrip", 0.24, (12.08, -16.09, 11.81), (13.10, -16.09, 11.55))
        pivot = self.rod("HandbrakePivot", 0.42, 0.55, 5.64, -16.48, 13.84, (0, 1, 0))
        loop = self.add("Part::Torus", "HandbrakeHangingLoop")
        loop.Radius1 = 0.52
        loop.Radius2 = 0.145
        loop.Angle1 = -180
        loop.Angle2 = 180
        loop.Angle3 = 360
        rotation = App.Rotation(App.Vector(0, 0, 1), App.Vector(0, 1, 0))
        self.place(loop, (5.14, -16.05, 12.03), rotation)
        assembly = self.component(
            self.fuse("OTAHandbrakeObservedLeft", [window, bracket, arm, grip, pivot, loop]),
            "blackened-metal", "Visible static handbrake lever, guide and hanging loop",
        )
        assembly.addProperty("App::PropertyLink", "WhiteHandgrip", "Presentation").WhiteHandgrip = grip


def build_upper(doc, parameters):
    """Return original editable upper definitions in the empty fitted configuration."""
    model = UpperAssembly(doc, parameters)
    model.ends()
    model.floor()
    model.sides()
    model.drawgear()
    model.handbrake()
    doc.recompute()
    failed = [record.Name for record in doc.Objects if {"Invalid", "Error"} & set(record.State)]
    if failed:
        raise ValueError(f"Native errors in the upper assembly: {failed}")
    return model.parts
