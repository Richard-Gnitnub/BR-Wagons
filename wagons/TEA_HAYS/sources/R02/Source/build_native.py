#!/usr/bin/env python3
"""Build the TE004A Hays 85706 R02 candidate from editable native features."""

import argparse
import hashlib
import json
import math
from pathlib import Path

import FreeCAD as App
import Part
import Sketcher  # noqa: F401  Registers the native type used by the bogie blanks.

IDENTITY = "TEA_HAYS"
LABEL = "BR_TEA_Hays_85706_R02"
AXES = ("XMin", "YMin", "ZMin", "XMax", "YMax", "ZMax")
BLUE = (0.115, 0.345, 0.525)
DARK = (0.15, 0.16, 0.165)
STEEL = (0.29, 0.30, 0.30)
YELLOW = (0.85, 0.61, 0.18)
COUPON = (0.74, 0.42, 0.17)


def require(condition, message):
    if not condition:
        raise ValueError(message)


def sha256(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def bounds(box):
    return [getattr(box, axis) for axis in AXES]


def signature(shape):
    return {"solids": len(shape.Solids), "bounds_mm": bounds(shape.BoundBox),
            "optimal_bounds_mm": bounds(shape.optimalBoundingBox(False, False)),
            "volume_mm3": shape.Volume}


def xof(sign, expression):
    return f"{sign} * ({expression})"


def step_x(sign, position, length):
    """Start an x-aligned primitive mirrored about the model centre."""
    return xof(sign, position) if sign > 0 else f"{xof(sign, position)} - ({length})"


class Model:
    def __init__(self, doc, design):
        self.doc = doc
        self.operands = doc.addObject("App::DocumentObjectGroup", "Construction")
        self.definitions = doc.addObject("App::DocumentObjectGroup", "Definitions")
        self.states = {name: doc.addObject("App::Part", name)
                       for name in ("Fitted", "Exploded", "Fit_Coupons")}
        self.parts = {}
        self.design = design
        self.parameter_sheet(design)

    def parameter_sheet(self, design):
        sheet = self.doc.addObject("Spreadsheet::Sheet", "Dims")
        sheet.set("A1", "TE004A and candidate assembly controls")
        sheet.set("B1", "Nominal")
        sheet.set("C1", "Basis")
        rows = [("Scale", "76.2", "OO scale divisor")]
        for category in ("diagram_mm", "inferred_prototype_mm", "model_mm"):
            for alias, value in design[category].items():
                entry = str(value)
                if category != "model_mm":
                    entry = f"={value} / Scale"
                rows.append((alias, entry, category))
        rows.extend([
            ("TankR", "=TankOD / 2", "Barrel radius"),
            ("TankStraightHalf", "=TankLength / 2 - HeadDepth", "From split to head seat"),
            ("ShellLength", "=TankStraightHalf - JointGap / 2 - HeadContactGap",
             "Finished shell face to face"),
            ("SleeveOuterR", "=TankR - ShellWall - SlipClear", "Assembly clearance"),
            ("FrameTop", "=BufferCz + 1.16", "Top of model girder"),
            ("FrameBottom", "=BufferCz - 1.26", "Underside of model girder"),
            ("PivotZ", "=FrameBottom - 0.45", "Top of bogie pin boss"),
            ("WheelCz", "=WheelOD / 2", "Railhead to wheelset axis"),
            ("WalkZ", "=WagonHeight - 3.80", "Walkway upper deck"),
            ("TankBottom", "=TankCz - TankR", "Nominal belly height"),
        ])
        for index, (alias, value, basis) in enumerate(rows, 2):
            cell = f"B{index}"
            sheet.set(f"A{index}", alias)
            sheet.set(cell, value)
            sheet.setAlias(cell, alias)
            sheet.set(f"C{index}", basis)
        sheet.setColumnWidth("A", 175)
        sheet.setColumnWidth("B", 120)
        sheet.setColumnWidth("C", 250)

    def object(self, kind, name):
        obj = self.doc.addObject(kind, name)
        self.operands.addObject(obj)
        return obj

    def place(self, obj, x, y, z, axis=None):
        if axis is not None:
            obj.Placement = App.Placement(App.Vector(), App.Rotation(App.Vector(0, 0, 1), App.Vector(*axis)))
        for name, value in zip("xyz", (x, y, z), strict=True):
            obj.setExpression(f"Placement.Base.{name}", str(value))

    def box(self, name, length, width, height, x, y, z):
        obj = self.object("Part::Box", name)
        for field, value in zip(("Length", "Width", "Height"), (length, width, height), strict=True):
            obj.setExpression(field, str(value))
        self.place(obj, x, y, z)
        return obj

    def cyl(self, name, radius, length, x, y, z, axis=(0, 0, 1)):
        obj = self.object("Part::Cylinder", name)
        obj.setExpression("Radius", str(radius))
        obj.setExpression("Height", str(length))
        self.place(obj, x, y, z, axis)
        return obj

    def round_bar(self, name, start, end, radius):
        start = App.Vector(*start)
        end = App.Vector(*end)
        direction = end - start
        return self.cyl(name, radius, direction.Length, *start, tuple(direction))

    def rounded_rail(self, name, points, radius):
        pieces = []
        for index, (start, end) in enumerate(zip(points[:-1], points[1:], strict=True), 1):
            pieces.append(self.round_bar(f"{name}Run{index}", start, end, radius))
        for index, point in enumerate(points[1:-1], 1):
            node = self.object("Part::Sphere", f"{name}Bend{index}")
            node.Radius = radius
            self.place(node, *point)
            pieces.append(node)
        return self.fuse(name, pieces)

    def xring(self, name, outer, inner, length, x):
        axis = (1, 0, 0)
        outside = self.cyl(name + "Outer", outer, length, x, 0, "Dims.TankCz", axis)
        inside = self.cyl(name + "Inner", inner, f"({length}) + 0.20",
                          f"({x}) - 0.10", 0, "Dims.TankCz", axis)
        return self.cut(name, outside, inside)

    def fuse(self, name, parts):
        obj = self.object("Part::MultiFuse", name)
        obj.Shapes = list(parts)
        obj.Refine = True
        return obj

    def cut(self, name, base, tool):
        obj = self.object("Part::Cut", name)
        obj.Base = base
        obj.Tool = tool
        obj.Refine = True
        return obj

    def pack(self, name, objects):
        obj = self.object("Part::Compound", name)
        obj.Links = list(objects)
        return obj

    def component(self, obj, group, process, colour, offset, label=None):
        self.operands.removeObject(obj)
        self.definitions.addObject(obj)
        obj.Label = label or obj.Name
        obj.addProperty("App::PropertyString", "DesignGroup", "Manufacturing").DesignGroup = group
        obj.addProperty("App::PropertyString", "ManufacturingProcess", "Manufacturing").ManufacturingProcess = process
        obj.addProperty("App::PropertyColor", "DisplayColor", "Presentation").DisplayColor = colour
        if App.GuiUp:
            obj.ViewObject.ShapeColor = colour
        self.parts[obj.Name] = (group, obj, offset)
        return obj

    def domes(self, side, sign, x):
        # The tangent knuckle joins the broader crown. The drawing sets the envelope.
        # The inferred knuckle and editable profile are retained in the build source.
        dimensions = self.design["inferred_prototype_mm"]
        controls = self.design["model_mm"]
        radius = dimensions["TankOD"] / (2 * 76.2)
        depth = dimensions["HeadDepth"] / 76.2
        knuckle = controls["HeadKnuckle"]
        wall = controls["ShellWall"]
        knuckle_centre = radius - knuckle
        crown = (depth**2 + knuckle_centre**2 - knuckle**2) / (2 * (depth - knuckle))
        crown_centre = depth - crown
        tangent = math.atan2(knuckle_centre, -crown_centre)

        def arc_points(centre, r, start, end):
            return [
                App.Vector(centre[0] + r * math.cos(angle), centre[1] + r * math.sin(angle), 0)
                for angle in (start, (start + end) / 2, end)
            ]

        outer_knuckle = arc_points((0, knuckle_centre), knuckle, math.pi / 2, tangent)
        outer_crown = arc_points((crown_centre, 0), crown, tangent, 0)
        inner_crown = arc_points((crown_centre, 0), crown - wall, 0, tangent)
        inner_knuckle = arc_points((0, knuckle_centre), knuckle - wall, tangent, math.pi / 2)
        body = self.object("PartDesign::Body", "DomeCup" + side)
        sketch = body.newObject("Sketcher::SketchObject", "DishedMeridian" + side)
        for points in (outer_knuckle, outer_crown, inner_crown, inner_knuckle):
            sketch.addGeometry(Part.Arc(*points), False)
        sketch.addGeometry(Part.LineSegment(outer_crown[-1], inner_crown[0]), False)
        sketch.addGeometry(Part.LineSegment(inner_knuckle[-1], outer_knuckle[0]), False)
        revolution = body.newObject("PartDesign::Revolution", "DishedRevolution" + side)
        revolution.Profile = sketch
        revolution.ReferenceAxis = (sketch, ["H_Axis"])
        revolution.Angle = 360
        revolution.Refine = True
        body.Tip = revolution
        if sign < 0:
            body.Placement = App.Placement(App.Vector(), App.Rotation(App.Vector(0, 0, 1), 180))
        self.place(body, x, 0, "Dims.TankCz")
        if App.GuiUp:
            sketch.Visibility = False
        return body

    def tank(self):
        for side, sign in (("A", -1), ("B", 1)):
            shell_start = step_x(sign, "Dims.JointGap / 2", "Dims.ShellLength")
            pipe = self.xring("Barrel" + side, "Dims.TankR", "Dims.TankR - Dims.ShellWall",
                              "Dims.ShellLength", shell_start)
            band_x = f"{xof(sign, 'Dims.BandStation')} - Dims.BandWidth / 2"
            band = self.xring("BarrelBand" + side, "Dims.TankR + Dims.BandAdd",
                              "Dims.TankR - 0.32", "Dims.BandWidth", band_x)
            members = [pipe, band]
            for flank, label in ((-1, "Near"), (1, "Far")):
                foot = self.box(f"BandEnd{side}{label}", 0.82, 0.74, 1.45,
                                f"{xof(sign, 'Dims.BandStation')} - 0.41",
                                flank * 3.23 - 0.37, 15.19)
                members.append(foot)
            preformed = self.fuse("BandedShell" + side, members)
            groove_length = "Dims.SleeveLen / 2 + 0.62"
            groove_x = step_x(sign, "-0.20", groove_length)
            groove = self.box("CentralKeyway" + side, groove_length, "Dims.KeyWidth + 2 * Dims.KeyClear",
                              "Dims.KeyDepth + Dims.KeyClear + 0.68",
                              groove_x, "-Dims.KeyWidth / 2 - Dims.KeyClear",
                              "Dims.TankCz - Dims.SleeveOuterR - Dims.KeyDepth - Dims.KeyClear")
            shell = self.cut("TankShell" + side, preformed, groove)
            self.component(shell, "shell", "resin", BLUE, (sign * 12, 0, 27),
                           f"Banded hollow tank half {side}")

            head_x = xof(sign, "Dims.TankStraightHalf")
            dome = self.domes(side, sign, head_x)
            flange_length = 0.58
            flange = self.xring("EndHeadInnerFlange" + side, "Dims.TankR - 0.20",
                                "Dims.SleeveOuterR - 0.98", str(flange_length),
                                step_x(sign, "Dims.TankStraightHalf", str(flange_length)))
            collar_length = "Dims.HeadSpigotLen + 0.36"
            collar = self.xring("EndHeadSpigot" + side, "Dims.SleeveOuterR",
                                "Dims.SleeveOuterR - 0.98", collar_length,
                                step_x(sign, "Dims.TankStraightHalf - Dims.HeadSpigotLen", collar_length))
            part = self.fuse("DishedHead" + side, [dome, flange, collar])
            self.component(part, "shell", "resin", BLUE, (sign * 32, 0, 27),
                           f"Replaceable dished head {side} and spigot")

        sleeve = self.xring("CentralSleeve", "Dims.SleeveOuterR",
                            "Dims.SleeveOuterR - Dims.SleeveWall", "Dims.SleeveLen", "-Dims.SleeveLen / 2")
        key = self.box("SleeveBottomKey", "Dims.SleeveLen - 0.08", "Dims.KeyWidth", "Dims.KeyDepth + 0.52",
                       "-Dims.SleeveLen / 2 + 0.04", "-Dims.KeyWidth / 2",
                       "Dims.TankCz - Dims.SleeveOuterR - Dims.KeyDepth")
        part = self.fuse("TankJoinSleeve", [sleeve, key])
        self.component(part, "joinery", "resin", BLUE, (0, -28, 31), "Keyed hollow tank joining sleeve")

    def chassis(self):
        for side, sign in (("A", -1), ("B", 1)):
            pivot = xof(sign, "Dims.BogiePitch / 2")
            frame_length = "Dims.Headstocks / 2 - Dims.JointGap / 2"
            frame_x = step_x(sign, "Dims.JointGap / 2", frame_length)
            frame = self.box("SpineBlank" + side, frame_length, 9.5,
                             "Dims.FrameTop - Dims.FrameBottom", frame_x, -4.75, "Dims.FrameBottom")
            lower_flange = self.box("SolebarLowerFlange" + side, frame_length, 14.2, 0.55,
                                    frame_x, -7.1, "Dims.FrameBottom")
            upper_flange = self.box("SolebarUpperFlange" + side, frame_length, 14.2, 0.50,
                                    frame_x, -7.1, "Dims.FrameTop - 0.50")
            webs = [self.box(f"SolebarWeb{side}{flank}", frame_length, 2.46, 1.74, frame_x,
                             -6.7 if flank == "Near" else 4.24, "Dims.FrameBottom + 0.31")
                    for flank in ("Near", "Far")]
            headstock = self.box("Headstock" + side, 1.65, 29.05, 3.5,
                                 step_x(sign, "Dims.Headstocks / 2 - 1.65", "1.65"),
                                 -14.525, "Dims.BufferCz - 1.75")
            # The diagram shows two rising saddle webs over each bogie. The open spans between them
            # let the underside of the vessel remain visible in the side elevation.
            crossmembers = []
            web_sets = (
                ("Out", ((16.8, -0.5), (23.9, -0.5), (15.95, 7.25), (13.85, 7.25))),
                ("In", ((-6.9, -0.5), (-2.5, -0.5), (-11.8, 6.8), (-13.9, 6.8))),
            )
            foot_deck = self.box("SaddleCarrier" + side, 39.8, 15.0, 0.73,
                                 f"{pivot} + {(-15.6 if sign > 0 else -24.2)}", -7.5, "Dims.FrameTop - 0.53")
            crossmembers.append(foot_deck)
            for tag, outline in web_sets:
                foot_left, foot_right = sorted((sign * outline[0][0], sign * outline[1][0]))
                foot = self.box(f"SaddleFoot{side}{tag}", foot_right - foot_left + 0.34, 23.1, 0.90,
                                 f"{pivot} + ({foot_left - 0.17})", -11.55, "Dims.FrameTop - 0.57")
                crossmembers.append(foot)
                points = [(sign * x, z) for x, z in outline]
                for flank, y in (("Near", -8.35), ("Far", 10.55)):
                    web = self.longitudinal_profile(f"SaddleWeb{side}{tag}{flank}", points, pivot, y, 2.20,
                                                    "Dims.FrameTop")
                    crossmembers.append(web)
            bolster_rib = self.box("SaddleBolsterRib" + side, 3.16, 23.1,
                                   "Dims.TankBottom - Dims.FrameTop + 5.45", f"{pivot} - 1.58",
                                   -11.55, "Dims.FrameTop - 0.46")
            crossmembers.append(bolster_rib)
            saddle_blank = self.fuse("SaddleBlank" + side, crossmembers)
            tank_tool = self.cyl("SaddleShapeTool" + side, "Dims.TankR + Dims.SaddleClear", 50.0,
                                 f"{pivot} - 25", 0, "Dims.TankCz", (1, 0, 0))
            saddle = self.cut("LowerSaddle" + side, saddle_blank, tank_tool)
            pivot_plinth = self.cyl("PivotPlinth" + side, 3.1, 1.75, pivot, 0, "Dims.FrameBottom - 0.16")
            built = self.fuse("ChassisBlank" + side,
                              [frame, lower_flange, upper_flange, *webs, headstock, saddle, pivot_plinth])
            key_x = step_x(sign, "-0.20", "7.50")
            pocket = self.box("ChassisJoinSlot" + side, 7.50, "4.8 + 2 * Dims.FrameJoinClear",
                              "1.28 + Dims.FrameJoinClear + 0.25", key_x, "-2.40 - Dims.FrameJoinClear",
                              "Dims.FrameBottom - 0.25")
            keyed = self.cut("ChassisKeyed" + side, built, pocket)
            pin_tool = self.cyl("ChassisPivotSeat" + side, "Dims.PivotDia / 2 + Dims.PivotSeatClear",
                                1.93, pivot, 0, "Dims.FrameBottom - 0.30")
            pivotted = self.cut("ChassisPivoted" + side, keyed, pin_tool)
            seats = [
                self.cyl(f"BufferStemSeat{side}{index}", 1.66, 1.44,
                         xof(sign, "Dims.Headstocks / 2 - 1.17"),
                         f"{ysign} * Dims.BufferPitch / 2", "Dims.BufferCz", (sign, 0, 0))
                for index, ysign in enumerate((-1, 1), 1)
            ]
            seats.append(self.cyl("DrawHookPilot" + side, 0.85, 1.54,
                                  xof(sign, "Dims.Headstocks / 2 - 1.28"), 0,
                                  "Dims.BufferCz - 0.25", (sign, 0, 0)))
            component = self.cut("Chassis" + side, pivotted, self.pack("HeadstockTools" + side, seats))
            self.component(component, "underframe", "resin", DARK, (sign * 11, 0, 12),
                           f"Flanged underframe and sloped saddle webs {side}")
            for index, ysign in enumerate((-1, 1), 1):
                self.buffer(side, index, sign, ysign)
            shaft = self.cyl("PinShaft" + side, "Dims.PivotDia / 2",
                             "Dims.FrameBottom - Dims.PivotZ + 3.13", pivot, 0, "Dims.PivotZ - 2.28")
            base = self.cyl("PinFlange" + side, 2.45, 0.70, pivot, 0, "Dims.PivotZ - 2.89")
            pin = self.fuse("PivotPin" + side, [shaft, base])
            self.component(pin, "joinery", "fdm", STEEL, (0, 0, -8), f"Bogie pivot retaining pin {side}")

        joiner = self.box("ChassisJoiner", 14.1, 4.8, 1.28, -7.05, -2.4, "Dims.FrameBottom")
        self.component(joiner, "joinery", "fdm", DARK, (0, -20, 3), "Longitudinal chassis alignment key")

    def buffer(self, side, index, sign, ysign):
        tag = f"{side}{index}"
        y = f"{ysign} * Dims.BufferPitch / 2"
        z = "Dims.BufferCz"
        axis = (sign, 0, 0)
        stem = self.cyl("BufferStem" + tag, 1.52, 2.16,
                        xof(sign, "Dims.Headstocks / 2 - 0.90"), y, z, axis)
        housing = self.cyl("BufferHousing" + tag, 1.92, 3.52,
                           xof(sign, "Dims.Headstocks / 2 + 0.14"), y, z, axis)
        shoulder = self.object("Part::Cone", "BufferShoulder" + tag)
        shoulder.Radius1, shoulder.Radius2, shoulder.Height = 1.92, 1.27, 1.15
        self.place(shoulder, xof(sign, "Dims.Headstocks / 2 + 3.52"), y, z, axis)
        ram = self.cyl("BufferRam" + tag, 1.27, "Dims.BufferProjection - 4.96",
                       xof(sign, "Dims.Headstocks / 2 + 4.38"), y, z, axis)
        face_depth, corner_radius = "0.72", "0.95"
        centre = xof(sign, f"Dims.OverBuffers / 2 - {face_depth}")
        face_x = step_x(sign, f"Dims.OverBuffers / 2 - {face_depth}", face_depth)
        face = self.box("BufferFace" + tag, face_depth, f"Dims.BufferWidth - 2 * {corner_radius}",
                        "Dims.BufferHeight", face_x, f"{y} - Dims.BufferWidth / 2 + {corner_radius}",
                        "Dims.BufferCz - Dims.BufferHeight / 2")
        shoulders = self.box("BufferFaceShoulders" + tag, face_depth, "Dims.BufferWidth",
                             f"Dims.BufferHeight - 2 * {corner_radius}", face_x,
                             f"{y} - Dims.BufferWidth / 2", f"({z}) - Dims.BufferHeight / 2 + {corner_radius}")
        corners = []
        for i, (flank, level) in enumerate(((-1, -1), (-1, 1), (1, -1), (1, 1)), 1):
            corners.append(self.cyl(f"BufferFaceRadius{tag}{i}", corner_radius, face_depth, centre,
                                    f"{y} + {flank} * (Dims.BufferWidth / 2 - {corner_radius})",
                                    f"({z}) + {level} * (Dims.BufferHeight / 2 - {corner_radius})", axis))
        buffer = self.fuse("Buffer" + tag, [stem, housing, shoulder, ram, face, shoulders, *corners])
        self.component(buffer, "underframe", "resin", DARK, (sign * 32, 0, 3),
                       f"Self-contained buffer and radiused plate {tag}")

    def longitudinal_profile(self, name, points, station, y, thickness, base_z=0):
        sketch = self.object("Sketcher::SketchObject", name + "Outline")
        for a, b in zip(points, points[1:] + points[:1], strict=True):
            sketch.addGeometry(Part.LineSegment(App.Vector(*a, 0), App.Vector(*b, 0)), False)
        sketch.Placement = App.Placement(App.Vector(), App.Rotation(App.Vector(1, 0, 0), 90))
        sketch.setExpression("Placement.Base.x", station)
        sketch.setExpression("Placement.Base.y", str(y))
        sketch.setExpression("Placement.Base.z", str(base_z))
        obj = self.object("Part::Extrusion", name)
        obj.Base = sketch
        obj.DirMode = "Custom"
        obj.Dir = App.Vector(0, -1, 0)
        obj.LengthFwd = thickness
        obj.Solid = True
        return obj

    def sideframe_blank(self, name, pivot, y):
        # The through openings leave the visible X in the shallow centre web.
        profile = [(-16.1, 7.03), (-15.22, 9.23), (-10.25, 10.13), (-5.45, 10.54),
                   (5.45, 10.54), (10.25, 10.13), (15.22, 9.23), (16.1, 7.03),
                   (14.83, 5.1), (11.02, 5.11), (9.38, 7.04), (5.44, 7.12),
                   (3.56, 5.04), (-3.56, 5.04), (-5.44, 7.12), (-9.38, 7.04),
                   (-11.02, 5.11), (-14.83, 5.1)]
        blank = self.longitudinal_profile(name + "Casting", profile, pivot, y, 2.22)
        windows = [
            ((-2.34, 9.68), (2.34, 9.68), (0, 8.17)),
            ((-1.73, 5.86), (1.73, 5.86), (0, 7.19)),
            ((-3.47, 7.05), (-3.47, 9.28), (-0.97, 7.72)),
            ((3.47, 7.05), (3.47, 9.28), (0.97, 7.72)),
        ]
        cutters = [self.longitudinal_profile(f"{name}Window{index}", points, pivot, y + 0.12, 2.46)
                   for index, points in enumerate(windows, 1)]
        return self.cut(name, blank, self.pack(name + "WindowTools", cutters))

    def wheelset(self, side, index, x):
        tag = f"{side}{index}"
        axle = self.cyl("ReferenceAxle" + tag, "Dims.AxleDia / 2", "Dims.AxleWidth",
                        x, "-Dims.AxleWidth / 2", "Dims.WheelCz", (0, 1, 0))
        members = [axle]
        for flank, sign in enumerate((-1, 1), 1):
            y = (xof(sign, "Dims.WheelB2B / 2") if sign > 0
                 else "-Dims.WheelB2B / 2 - Dims.WheelWidth")
            face = self.cyl(f"ReferenceWheel{tag}{flank}", "Dims.WheelOD / 2", "Dims.WheelWidth",
                            x, y, "Dims.WheelCz", (0, 1, 0))
            lip_y = ("Dims.WheelB2B / 2" if sign > 0 else "-Dims.WheelB2B / 2 - 0.72")
            lip = self.cyl(f"ReferenceFlange{tag}{flank}", "Dims.WheelOD / 2 + Dims.WheelFlange",
                           0.72, x, lip_y, "Dims.WheelCz", (0, 1, 0))
            members.extend((face, lip))
        wheelset = self.fuse("Wheelset" + tag, members)
        self.component(wheelset, "bought-in", "bought", STEEL, (0, 0, -21), f"Bought OO wheelset reference {tag}")

    def bogies(self):
        for side, sign in (("A", -1), ("B", 1)):
            pivot = xof(sign, "Dims.BogiePitch / 2")
            bolster = self.box("TransverseBolster" + side, 5.3, 24.1, 2.08,
                               f"{pivot} - 2.65", -12.05, "Dims.PivotZ - 2.08")
            members = [bolster, self.sideframe_blank("SideframeNear" + side, pivot, -11.3),
                       self.sideframe_blank("SideframeFar" + side, pivot, 13.52)]
            cutouts = []
            accents = []
            for index, position in enumerate((-1, 1), 1):
                x = f"{pivot} + {position} * Dims.BogieWB / 2"
                self.wheelset(side, index, x)
                for flank, ysign in enumerate((-1, 1), 1):
                    label = f"{side}{index}{flank}"
                    # Straight candidate blind axle seat. A real pinpoint bearing and axle require a physical check.
                    box = self.cyl("AxleBox" + label, 1.83, 2.70, x, ysign * 11.15,
                                   "Dims.WheelCz", (0, ysign, 0))
                    journal_profile = [(-1.94, -0.44), (-1.54, -1.35), (-0.89, -1.67), (0.89, -1.67),
                                       (1.54, -1.35), (1.94, -0.44), (1.58, 0.86), (1.16, 1.52),
                                       (-1.16, 1.52), (-1.58, 0.86)]
                    journal = self.longitudinal_profile("JournalCasting" + label, journal_profile, x,
                                                        -11.65 if ysign < 0 else 13.63, 1.98, "Dims.WheelCz")
                    cover = self.cyl("JournalCover" + label, 1.19, 0.30, x, ysign * 13.77,
                                     "Dims.WheelCz", (0, ysign, 0))
                    bore = self.cyl("AxleBore" + label, "Dims.AxleSeatDia / 2", 2.57, x, ysign * 10.75,
                                    "Dims.WheelCz", (0, ysign, 0))
                    members.extend((box, journal, cover))
                    cutouts.append(bore)
                    cap = self.cyl("AxleboxPaint" + label, 0.77, 0.10, x, ysign * 14.072,
                                   "Dims.WheelCz", (0, ysign, 0))
                    accents.append(cap)

            # Raised turns represent the visible secondary coil packs. A continuous print core
            # connects the ribs to the casting without exposed fine overhangs.
            for ysign in (-1, 1):
                for index, offset in enumerate((-4.82, 4.82), 1):
                    tag = f"{side}{'N' if ysign < 0 else 'F'}{index}"
                    x = f"{pivot} + ({offset})"
                    y = 12.68 * ysign
                    core = self.cyl("SecondaryCoilCore" + tag, 0.68, 2.85, x, y, 6.34)
                    turns = [self.cyl(f"SecondaryCoilTurn{tag}{turn}", 1.01, 0.28, x, y, 6.38 + 0.55 * turn)
                             for turn in range(5)]
                    members.extend((core, *turns))

            solid = self.fuse("BogieBlank" + side, members)
            pivot_tool = self.cyl("BogiePivotBore" + side, "Dims.PivotDia / 2 + Dims.PivotClear",
                                  3.2, pivot, 0, "Dims.PivotZ - 2.7")
            cutouts.append(pivot_tool)
            bogie = self.cut("Bogie" + side, solid, self.pack("BogieTools" + side, cutouts))
            self.component(bogie, "running-gear", "resin", DARK, (0, 0, -19),
                           f"Open bogie frame {side}")
            highlights = self.pack("AxleboxAccents" + side, accents)
            self.component(highlights, "display-only", "display", YELLOW, (0, 0, -19),
                           f"Yellow axlebox face cues {side}")

    def grating(self, name, start, length, width, top, thickness, crosspieces):
        edges = []
        for label, position in (("Near", f"-({width}) / 2"), ("Far", f"({width}) / 2 - 0.48")):
            edges.append(self.box(name + label, length, 0.48, thickness, start, position,
                                  f"({top}) - ({thickness})"))
        for index in range(crosspieces):
            station = f"({start}) + {index} * (({length}) - 0.48) / {crosspieces - 1}"
            edges.append(self.box(f"{name}Tread{index + 1}", 0.48, f"({width}) - 0.64",
                                  thickness, station, f"-({width}) / 2 + 0.32",
                                  f"({top}) - ({thickness})"))
        return edges

    def access(self):
        begin = "-Dims.WalkwayStart"
        length = "Dims.WalkwayStart + Dims.WalkwayEnd"
        width = "Dims.WalkwayWidth"
        pieces = self.grating("WalkwayDeck", begin, length, width, "Dims.WalkZ",
                              "Dims.WalkwayThickness", 31)
        top = "Dims.WagonHeight - Dims.RailDia / 2"
        for flank, sign in (("Near", -1), ("Far", 1)):
            y = f"{sign} * ({width} / 2 - 0.24)"
            line = self.cyl("WalkwayRail" + flank, "Dims.RailDia / 2", f"({length}) - 0.12",
                            f"({begin}) + 0.06", y, top, (1, 0, 0))
            pieces.append(line)
            for index, fraction in enumerate((0.007, 0.075, 0.26, 0.43, 0.61, 0.79, 0.992), 1):
                station = f"({begin}) + {fraction} * ({length})"
                upright = self.cyl(f"RailUpright{flank}{index}", "Dims.RailDia / 2",
                                   "Dims.WagonHeight - Dims.WalkZ", station, y, "Dims.WalkZ - 0.18")
                pieces.append(upright)
        for index, fraction in enumerate((0.14, 0.40, 0.65, 0.91), 1):
            station = f"({begin}) + {fraction} * ({length}) - 0.38"
            support = self.box(f"WalkwaySupport{index}", 0.76, 4.18,
                               "Dims.WalkZ - Dims.TankCz - Dims.TankR + 0.015",
                               station, -2.09, "Dims.TankCz + Dims.TankR + 0.085")
            pieces.append(support)
        walkway = self.fuse("TopWalkway", pieces)
        self.component(walkway, "access", "resin", DARK, (-5, 0, 44),
                       "High guarded treadway towards the central valve deck")

        lower_deck = "Dims.WalkZ - 0.14"
        gear_members = self.grating("ValveDeck", "Dims.WalkwayEnd + 0.15", 14.75, 4.12,
                                    lower_deck, 0.46, 9)
        gear_members.append(self.box("CentralAccessSeat", 1.42, 3.90,
                                     f"({lower_deck}) - Dims.TankCz - Dims.TankR + 0.04",
                                     -2.56, -1.95, "Dims.TankCz + Dims.TankR + 0.085"))
        for label, sign in (("Near", -1), ("Far", 1)):
            y = sign * 1.82
            gear_members.append(self.cyl("ValveDeckRail" + label, 0.25, 14.61,
                                         "Dims.WalkwayEnd + 0.20", y, f"{lower_deck} + 2.30", (1, 0, 0)))
            for index, offset in enumerate((0.29, 7.15, 14.56), 1):
                gear_members.append(self.cyl(f"ValveRailUpright{label}{index}", 0.25, 2.48,
                                             f"Dims.WalkwayEnd + 0.15 + {offset}", y,
                                             f"{lower_deck} - 0.12"))
        gear_members.extend([
            self.cyl("ManholeCollar", 1.56, 0.63, -2.0, 0, f"{lower_deck} - 0.11"),
            self.cyl("ManholeLid", 1.73, 0.32, -2.0, 0, f"{lower_deck} + 0.47"),
            self.box("ManholeHinge", 1.06, 0.56, 0.46, -2.53, -1.70, f"{lower_deck} + 0.40"),
            self.cyl("ValveStub", 0.47, 1.10, 2.0, 0.78, f"{lower_deck} - 0.16"),
            self.cyl("ValveCap", 0.71, 0.35, 2.0, 0.78, f"{lower_deck} + 0.84"),
        ])
        gear = self.fuse("RoofGear", gear_members)
        self.component(gear, "access", "resin", DARK, (5, 0, 48), "Lower valve deck and manhole")

        # Raked ladder and wraparound guard, scaled from the side and end elevations.
        foot_x, foot_z = -86.6, 19.18
        top_x, top_z = -81.81, 46.88
        landing_x = -82.27
        deck_x, deck_z = -94.2, 18.48
        members = self.grating("EndDeck", deck_x, 8.81, 26.75, foot_z, 0.70, 6)
        members.append(self.box("EndPlatformMount", 3.75, 14.3, 1.24, -90.6, -7.15, deck_z - 1.04))
        members.append(self.box("UpperLadderLanding", f"({begin}) - ({landing_x}) - 0.12", width,
                                "Dims.WalkwayThickness", landing_x, "-Dims.WalkwayWidth / 2",
                                "Dims.WalkZ - Dims.WalkwayThickness"))
        for sign, label in ((-1, "Near"), (1, "Far")):
            stile_y = sign * 1.40
            members.append(self.round_bar("LadderStile" + label, (foot_x, stile_y, foot_z - 0.27),
                                          (top_x, stile_y, top_z), 0.30))
            members.append(self.round_bar("LadderGrip" + label, (top_x, stile_y, top_z - 0.08),
                                          (-81.87, stile_y, top_z + 1.06), 0.28))
            # Short ties connect the ladder feet to the lower platform crosspiece.
            members.append(self.box("LadderShoe" + label, 1.22, 0.76, 0.61, foot_x - 0.69,
                                    stile_y - 0.38, foot_z - 0.46))
            members.append(self.box("LandingTie" + label, 0.70, 0.52, 0.55, -82.16,
                                    stile_y - 0.26, top_z - 0.39))
        for index in range(1, 14):
            fraction = index / 14
            x = foot_x + fraction * (top_x - foot_x)
            z = foot_z + fraction * (top_z - foot_z)
            members.append(self.round_bar(f"LadderRung{index}", (x, -1.47, z), (x, 1.47, z), 0.24))
        guard_x = -93.93
        guard_points = [(guard_x, -13.12, foot_z - 0.17), (guard_x, -13.12, 32.52),
                        (guard_x, -12.84, 33.34), (guard_x, -12.08, 33.68),
                        (guard_x, 12.08, 33.68), (guard_x, 12.84, 33.34),
                        (guard_x, 13.12, 32.52), (guard_x, 13.12, foot_z - 0.17)]
        members.append(self.rounded_rail("EndWrapGuard", guard_points, 0.30))
        for index, z in enumerate((23.65, 26.85), 1):
            members.append(self.round_bar(f"EndGuardCross{index}", (guard_x, -13.22, z),
                                          (guard_x, 13.22, z), 0.26))
        for sign, label in ((-1, "Near"), (1, "Far")):
            members.append(self.round_bar("EndGuardBrace" + label,
                                          (guard_x, sign * 13.12, 23.65),
                                          (-87.15, sign * 13.12, foot_z - 0.17), 0.29))
        end_access = self.fuse("EndAccess", members)
        self.component(end_access, "access", "resin", DARK, (-31, 0, 38),
                       "Raked ladder, end platform and wraparound guard")

    def side_pipe(self):
        # The elbow and two low fittings follow the visible TE004A side elevation.
        # The bend and clamp sections are sized for OO resin work.
        x, centre_z, stand_off = 1.9, 2340 / 76.2, 2300 / (2 * 76.2) + 0.23
        def on_shell(angle):
            angle = math.radians(angle)
            return App.Vector(x, stand_off * math.sin(angle), centre_z + stand_off * math.cos(angle))

        def bezier(*poles):
            segment = Part.BezierCurve()
            segment.setPoles(list(poles))
            return segment.toShape()

        upper = Part.Arc(on_shell(19), on_shell(75), on_shell(130)).toShape()
        departure = on_shell(130)
        departure_tangent = upper.tangentAt(upper.LastParameter)
        elbow_start = App.Vector(x, 10.35, 14.20)
        elbow_end = App.Vector(4.2, 10.35, 11.94)
        leg = bezier(departure, departure + departure_tangent * 1.30, App.Vector(x, 10.35, 16.10), elbow_start)
        elbow = bezier(elbow_start, App.Vector(x, 10.35, 12.98), App.Vector(2.55, 10.35, 11.94), elbow_end)
        run = Part.makeLine(elbow_end, App.Vector(10.68, 10.35, 11.94))
        guide = Part.Wire([upper, leg, elbow, run])
        section = Part.Wire([Part.makeCircle(0.19, on_shell(19), upper.tangentAt(upper.FirstParameter))])
        sweep = self.object("Part::Feature", "Downpipe")
        sweep.Shape = guide.makePipeShell([section], True, False)
        members = [sweep]
        for index, angle in enumerate((49, 79, 109), 1):
            centre = on_shell(angle)
            before = on_shell(angle - 1)
            after = on_shell(angle + 1)
            direction = (after - before).normalize() * 0.40
            centre += (centre - App.Vector(x, 0, centre_z)).normalize() * 0.035
            members.append(self.round_bar(f"DownpipeUnion{index}", centre - direction, centre + direction, 0.25))
        for index, station in enumerate((6.20, 9.35), 1):
            members.append(self.cyl(f"LineValve{index}", 0.56, 0.88, station - 0.44, 10.35, 11.94, (1, 0, 0)))
            members.append(self.cyl(f"ValveBonnet{index}", 0.36, 0.84, station, 10.35, 12.25))
        members.append(self.round_bar("LineMount", (6.20, 10.38, 11.94), (6.20, 7.74, 12.06), 0.36))
        self.component(self.fuse("SidePipe", members), "access", "resin", DARK, (9, 26, 13),
                       "Flank downpipe, unions and low valve fittings")

    def handwheel(self):
        x, y, z = -23.1, 12.06, 10.62
        blank = self.cyl("HandwheelBlank", 2.93, 0.58, x, y, z, (0, 1, 0))
        aperture = self.cyl("HandwheelRingOpening", 2.45, 0.94, x, y - 0.18, z, (0, 1, 0))
        members = [self.cut("HandwheelRim", blank, aperture)]
        hub_y = y + 0.26
        for index in range(6):
            angle = math.radians(index * 60 + 15)
            tip = (x + 2.68 * math.cos(angle), hub_y, z + 2.68 * math.sin(angle))
            members.append(self.round_bar(f"HandwheelSpoke{index + 1}", (x, hub_y, z), tip, 0.24))
        members.append(self.cyl("HandwheelHub", 0.53, 0.75, x, y - 0.06, z, (0, 1, 0)))
        members.append(self.cyl("HandwheelShaft", 0.42, 4.34, x, 8.14, z, (0, 1, 0)))
        members.append(self.round_bar("HandwheelBracket", (x, 8.37, z), (x, 7.30, 12.48), 0.36))
        wheel = self.fuse("Handwheel", members)
        self.component(wheel, "access", "resin", (0.62, 0.64, 0.63), (0, 18, 3),
                       "Six-spoke handbrake wheel and shaft")

    def coupons(self):
        # Individual features use the same seat parameters as the parts they represent.
        bore_holder = self.box("PivotCouponBlank", 15, 10, 4.6, -7.5, -5, -35)
        holes = (
            self.cyl("CouponPinHoleTight", "Dims.PivotDia / 2 + Dims.PivotSeatClear", 6, -3.7, 0, -35.3),
            self.cyl("CouponPinHoleRunning", "Dims.PivotDia / 2 + Dims.PivotClear", 6, 3.7, 0, -35.3),
        )
        coupon = self.cut("PivotFitCoupon", bore_holder, self.pack("PivotCouponTools", holes))
        self.component(coupon, "coupon", "fdm", COUPON, (0, 0, 0), "Fixed and running pivot clearance coupon")
        # Section of the barrel fit with open bore. A short axial section avoids a complete tank print.
        ring = self.xring("TankFitCoupon", "Dims.TankR", "Dims.TankR - Dims.ShellWall", "3.4", "-1.7")
        self.component(ring, "coupon", "resin", COUPON, (0, 30, -30), "Shell bore and spigot trial ring")

    def make_links(self):
        for name, (group, part, offset) in self.parts.items():
            states = ("Fit_Coupons",) if group == "coupon" else ("Fitted", "Exploded")
            for state in states:
                instance = self.doc.addObject("App::Link", f"{state}_{name}")
                instance.setLink(part)
                instance.LinkTransform = True
                move = (0, 0, 0) if state == "Fitted" else offset
                instance.LinkPlacement = App.Placement(App.Vector(*move), App.Rotation())
                self.states[state].addObject(instance)
        if App.GuiUp:
            for group in (self.operands, self.definitions):
                group.Visibility = False
                for obj in group.Group:
                    obj.Visibility = False
            for name, group in self.states.items():
                group.Visibility = name == "Fitted"

    def rebuild(self):
        self.doc.recompute()
        invalid = [obj.Name for obj in self.doc.Objects if {"Invalid", "Error", "Recompute"} & set(obj.State)]
        require(not invalid, f"Failed native recompute: {invalid}")

    def verify_components(self):
        report = {}
        for name, (_, part, _) in sorted(self.parts.items()):
            shape = part.Shape
            process = part.ManufacturingProcess
            require(not shape.isNull() and shape.isValid(), f"{name} has invalid geometry")
            require(process == "display" or len(shape.Solids) == 1, f"{name} has {len(shape.Solids)} solids")
            report[name] = {"design_group": part.DesignGroup, "process": process, **signature(shape)}
        return report


def build(design_path, output):
    design = json.loads(design_path.read_text(encoding="utf-8"))
    output.mkdir(parents=True, exist_ok=False)
    master = output / f"{LABEL}.FCStd"
    doc = App.newDocument(LABEL)
    try:
        doc.Id = IDENTITY
        doc.Uid = "c3198395-4829-4c40-a66e-9a4d41389706"
        doc.Label = LABEL
        doc.Comment = "TE004A Hays STL 85706 R02. Warrington, 25 February 1989."
        model = Model(doc, design)
        model.tank()
        model.chassis()
        model.bogies()
        model.access()
        model.side_pipe()
        model.handwheel()
        model.coupons()
        model.rebuild()
        rows = model.verify_components()
        model.make_links()
        model.rebuild()
        doc.saveAs(str(master))
    finally:
        App.closeDocument(doc.Name)

    saved = App.openDocument(str(master))
    try:
        saved.recompute()
        require(not [obj.Name for obj in saved.Objects if {"Invalid", "Error", "Recompute"} & set(obj.State)],
                "Saved model recompute failed")
        for name, row in rows.items():
            reopened = signature(saved.getObject(name).Shape)
            require(abs(row["volume_mm3"] - reopened["volume_mm3"]) <= 1e-5
                    and row["solids"] == reopened["solids"], f"{name} changed after readback")
        arrangements = {name: {obj.Name: {"offset_mm": list(obj.LinkPlacement.Base),
                                             "link_transform": obj.LinkTransform,
                                             "definition": obj.LinkedObject.Name}
                               for obj in saved.getObject(name).Group}
                        for name in ("Fitted", "Exploded", "Fit_Coupons")}
        report = {
            "status": "PASS", "model_id": IDENTITY, "label": LABEL, "design_sha256": sha256(design_path),
            "master_sha256": sha256(master), "runtime": list(App.Version()),
            "object_count": len(saved.Objects), "components": rows, "arrangements": arrangements,
            "fresh_slicing": "NOT RUN", "physical_trials": "NOT RUN",
        }
        (output / "native-build.json").write_text(json.dumps(report, indent=2, sort_keys=True) + "\n",
                                                  encoding="utf-8")
    finally:
        App.closeDocument(saved.Name)
    print(f"Verified native candidate {master}")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--design", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    build(args.design.resolve(strict=True), args.output.resolve())


if __name__ == "__main__":
    main()
