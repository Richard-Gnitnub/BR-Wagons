#!/usr/bin/env python3
"""Build the TE004A Hays 85706 R01 candidate from editable native features."""

import argparse
import hashlib
import json
from pathlib import Path

import FreeCAD as App
import Part
import Sketcher  # noqa: F401  Registers the native type used by the bogie blanks.

IDENTITY = "TEA_HAYS"
LABEL = "BR_TEA_Hays_85706_R01"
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
            ("OuterSphereR", "=(TankR ^ 2 + HeadDepth ^ 2) / (2 * HeadDepth)", "Inferred dish"),
            ("InnerSphereR", "=OuterSphereR - ShellWall", "Nominal normal depth"),
            ("DomeBaseOffset", "=OuterSphereR - HeadDepth", "Sphere centre to flange"),
            ("CapStart", "=asin(DomeBaseOffset / OuterSphereR)", "Native outer sphere clipping"),
            ("CapInnerStart", "=asin(DomeBaseOffset / InnerSphereR)", "Native inner sphere clipping"),
            ("ShellLength", "=TankStraightHalf - JointGap / 2 - HeadContactGap",
             "Finished shell face to face"),
            ("SleeveOuterR", "=TankR - ShellWall - SlipClear", "Assembly clearance"),
            ("FrameTop", "=BufferCz + 1.16", "Top of model girder"),
            ("FrameBottom", "=BufferCz - 1.26", "Underside of model girder"),
            ("PivotZ", "=FrameBottom - 0.45", "Top of bogie pin boss"),
            ("WheelCz", "=WheelOD / 2", "Railhead to wheelset axis"),
            ("WalkZ", "=WagonHeight - 2.90", "Walkway upper deck"),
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
        axis = (sign, 0, 0)
        radius = "Dims.OuterSphereR"
        outer = self.object("Part::Sphere", "DomeBlank" + side)
        inside = self.object("Part::Sphere", "DomeHollowTool" + side)
        for obj, radius, angle in (
            (outer, radius, "Dims.CapStart"),
            (inside, "Dims.InnerSphereR", "Dims.CapInnerStart"),
        ):
            obj.setExpression("Radius", radius)
            obj.setExpression("Angle1", angle)
            obj.Angle2 = 90
            obj.Angle3 = 360
            self.place(obj, f"({x}) - {sign} * Dims.DomeBaseOffset", 0, "Dims.TankCz", axis)
        return self.cut("DomeCup" + side, outer, inside)

    def tank(self):
        for side, sign in (("A", -1), ("B", 1)):
            shell_start = step_x(sign, "Dims.JointGap / 2", "Dims.ShellLength")
            pipe = self.xring("Barrel" + side, "Dims.TankR", "Dims.TankR - Dims.ShellWall",
                              "Dims.ShellLength", shell_start)
            band_x = f"{xof(sign, 'Dims.BandStation')} - Dims.BandWidth / 2"
            band = self.xring("BarrelBand" + side, "Dims.TankR + Dims.BandAdd",
                              "Dims.TankR - 0.32", "Dims.BandWidth", band_x)
            preformed = self.fuse("BandedShell" + side, [pipe, band])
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
            frame_x = step_x(sign, "Dims.JointGap / 2", "Dims.Headstocks / 2 - Dims.JointGap / 2")
            frame = self.box("SpineBlank" + side, "Dims.Headstocks / 2 - Dims.JointGap / 2", 9.5,
                             "Dims.FrameTop - Dims.FrameBottom", frame_x, -4.75, "Dims.FrameBottom")
            headstock = self.box("Headstock" + side, 1.65, 29.05, 3.5,
                                 step_x(sign, "Dims.Headstocks / 2 - 1.65", "1.65"),
                                 -14.525, "Dims.BufferCz - 1.75")
            saddle_blank = self.box("SaddleBlank" + side, 13.0, 23.2, "Dims.TankBottom - Dims.FrameBottom + 3.15",
                                    f"{pivot} - 6.5", -11.6, "Dims.FrameBottom + 0.03")
            tank_tool = self.cyl("SaddleShapeTool" + side, "Dims.TankR + Dims.SaddleClear", 13.4,
                                 f"{pivot} - 6.7", 0, "Dims.TankCz", (1, 0, 0))
            saddle = self.cut("LowerSaddle" + side, saddle_blank, tank_tool)
            pivot_plinth = self.cyl("PivotPlinth" + side, 3.1, 1.75, pivot, 0, "Dims.FrameBottom - 0.16")
            built = self.fuse("ChassisBlank" + side, [frame, headstock, saddle, pivot_plinth])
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
                           f"Split spine and supported headstock {side}")
            for index, ysign in enumerate((-1, 1), 1):
                y = f"{ysign} * Dims.BufferPitch / 2"
                start = xof(sign, "Dims.Headstocks / 2 - 0.90")
                barrel = self.cyl(f"BufferStem{side}{index}", 1.52, "Dims.BufferProjection - 0.58 + 0.97",
                                  start, y, "Dims.BufferCz", (sign, 0, 0))
                plate = self.box(f"BufferFace{side}{index}", 0.72, "Dims.BufferWidth", "Dims.BufferHeight",
                                 step_x(sign, "Dims.OverBuffers / 2 - 0.72", "0.72"),
                                 f"{y} - Dims.BufferWidth / 2", "Dims.BufferCz - Dims.BufferHeight / 2")
                buffer = self.fuse(f"Buffer{side}{index}", [barrel, plate])
                self.component(buffer, "underframe", "resin", DARK, (sign * 32, 0, 3),
                               f"Rectangular buffer {side}{index}")
            shaft = self.cyl("PinShaft" + side, "Dims.PivotDia / 2",
                             "Dims.FrameBottom - Dims.PivotZ + 3.13", pivot, 0, "Dims.PivotZ - 2.28")
            base = self.cyl("PinFlange" + side, 2.45, 0.70, pivot, 0, "Dims.PivotZ - 2.89")
            pin = self.fuse("PivotPin" + side, [shaft, base])
            self.component(pin, "joinery", "fdm", STEEL, (0, 0, -8), f"Bogie pivot retaining pin {side}")

        joiner = self.box("ChassisJoiner", 14.1, 4.8, 1.28, -7.05, -2.4, "Dims.FrameBottom")
        self.component(joiner, "joinery", "fdm", DARK, (0, -20, 3), "Longitudinal chassis alignment key")

    def sideframe_blank(self, name, pivot, y):
        # The visible cast outline is photo-led. Its sketch fixes the candidate silhouette.
        # Placement and the axle centres follow the explicit recorded bogie dimensions.
        points = [(-16.0, 7.2), (-15.1, 9.5), (-9.6, 10.5), (9.6, 10.5), (15.1, 9.5),
                  (16.0, 7.2), (14.1, 4.5), (11.4, 4.5), (9.2, 7.2), (4.2, 7.2),
                  (3.4, 5.0), (-3.4, 5.0), (-4.2, 7.2), (-9.2, 7.2), (-11.4, 4.5), (-14.1, 4.5)]
        sketch = self.object("Sketcher::SketchObject", name + "Outline")
        for a, b in zip(points, points[1:] + points[:1], strict=True):
            sketch.addGeometry(Part.LineSegment(App.Vector(*a, 0), App.Vector(*b, 0)), False)
        sketch.Placement = App.Placement(App.Vector(), App.Rotation(App.Vector(1, 0, 0), 90))
        sketch.setExpression("Placement.Base.x", pivot)
        sketch.setExpression("Placement.Base.y", str(y))
        obj = self.object("Part::Extrusion", name)
        obj.Base = sketch
        obj.DirMode = "Custom"
        obj.Dir = App.Vector(0, -1, 0)
        obj.LengthFwd = 2.22
        obj.Solid = True
        return obj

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
                    box = self.cyl("AxleBox" + label, 1.98, 2.70, x, ysign * 11.15,
                                   "Dims.WheelCz", (0, ysign, 0))
                    bore = self.cyl("AxleBore" + label, "Dims.AxleSeatDia / 2", 2.57, x, ysign * 10.75,
                                    "Dims.WheelCz", (0, ysign, 0))
                    members.append(box)
                    cutouts.append(bore)
                    cap = self.cyl("AxleboxPaint" + label, 1.24, 0.14, x, ysign * 13.85,
                                   "Dims.WheelCz", (0, ysign, 0))
                    accents.append(cap)

            # The cylindrical coils are an impression of the diagram's secondary springs.
            for ysign in (-1, 1):
                for index, offset in enumerate((-2.88, 2.88), 1):
                    tag = f"{side}{'N' if ysign < 0 else 'F'}{index}"
                    spring = self.cyl("SecondaryCoil" + tag, 0.82, 3.05, f"{pivot} + {offset}",
                                      12.75 * ysign, 6.04)
                    members.append(spring)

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

    def access(self):
        begin = "-Dims.WalkwayStart"
        length = "Dims.WalkwayStart + Dims.WalkwayEnd"
        width = "Dims.WalkwayWidth"
        box = self.box("WalkwayDeck", length, width, "Dims.WalkwayThickness", begin,
                       f"-({width}) / 2", "Dims.WalkZ - Dims.WalkwayThickness")
        pieces = [box]
        top = "Dims.WagonHeight - Dims.RailDia / 2"
        for flank, sign in (("Near", -1), ("Far", 1)):
            y = f"{sign} * ({width} / 2 - 0.22)"
            line = self.cyl("WalkwayRail" + flank, "Dims.RailDia / 2", f"({length}) - 0.40",
                            f"({begin}) + 0.22", y, top, (1, 0, 0))
            pieces.append(line)
            for index, fraction in enumerate((0.009, 0.19, 0.38, 0.57, 0.74, 0.91, 0.994), 1):
                station = f"({begin}) + {fraction} * ({length})"
                upright = self.cyl(f"RailUpright{flank}{index}", "Dims.RailDia / 2",
                                   "Dims.WagonHeight - Dims.WalkZ - 0.12", station, y,
                                   "Dims.WalkZ - 0.14")
                pieces.append(upright)
        for index, fraction in enumerate((0.15, 0.44, 0.77), 1):
            station = f"({begin}) + {fraction} * ({length}) - 0.55"
            support = self.box(f"WalkwaySupport{index}", 1.10, 2.18,
                               "Dims.WalkZ - Dims.TankCz - Dims.TankR + 0.21",
                               station, -1.09, "Dims.TankCz + Dims.TankR + 0.065")
            pieces.append(support)
        walkway = self.fuse("TopWalkway", pieces)
        self.component(walkway, "access", "resin", DARK, (-5, 0, 44), "Guarded walkway to central access")

        platform = self.box("CentralAccessPlatform", 5.5, 3.48, 0.74, "Dims.WalkwayEnd + 0.13", -1.74, "Dims.WalkZ - 0.74")
        deck_seat = self.box("CentralAccessSeat", 2.80, 2.22, "Dims.WalkZ - Dims.TankCz - Dims.TankR - 0.13",
                             "Dims.WalkwayEnd + 0.70", -1.11, "Dims.TankCz + Dims.TankR + 0.06")
        hatch = self.cyl("ManholeCollar", 1.39, 1.32, "Dims.WalkwayEnd + 2.25", 0, "Dims.WalkZ - 0.18")
        lid = self.cyl("ManholeLid", 1.59, 0.45, "Dims.WalkwayEnd + 2.25", 0, "Dims.WalkZ + 0.96")
        relief = self.cyl("ValveStub", 0.43, 0.84, "Dims.WalkwayEnd + 4.30", 0, "Dims.WalkZ - 0.11")
        gear = self.fuse("RoofGear", [platform, deck_seat, hatch, lid, relief])
        self.component(gear, "access", "resin", BLUE, (5, 0, 48), "Central access and top fittings")

        feet_z = "Dims.BufferCz + 2.52"
        board_x = "-Dims.Headstocks / 2 - 0.85"
        end_platform = self.box("EndPlatform", 7.2, 7.3, 0.82, board_x, -3.65, feet_z)
        mount = self.box("EndPlatformMount", 4.94, 3.38, 1.16, "-Dims.Headstocks / 2 + 1.05", -1.69,
                         "Dims.BufferCz + 1.81")
        ladder_x = "-Dims.TankLength / 2 - 2.30"
        landing = self.box("UpperLadderLanding", f"({begin}) - ({ladder_x}) - 0.12", width,
                           "Dims.WalkwayThickness", ladder_x, "-Dims.WalkwayWidth / 2",
                           "Dims.WalkZ - Dims.WalkwayThickness")
        members = [end_platform, mount, landing]
        for ysign, tag in ((-1, "N"), (1, "F")):
            stile = self.box("LadderStile" + tag, 0.62, 0.62,
                             "Dims.WalkZ - Dims.BufferCz - 2.62",
                             ladder_x, 1.35 * ysign - 0.31, "Dims.BufferCz + 3.15")
            members.append(stile)
        for index, factor in enumerate((0.08, 0.20, 0.32, 0.44, 0.56, 0.68, 0.80, 0.92), 1):
            rung = self.cyl(f"LadderRung{index}", 0.24, 2.73, f"{ladder_x} + 0.33", -1.36,
                           f"({feet_z}) + {factor} * (Dims.WalkZ - ({feet_z}))", (0, 1, 0))
            members.append(rung)
        end_access = self.fuse("EndAccess", members)
        self.component(end_access, "access", "resin", DARK, (-31, 0, 38),
                       "Single-ended ladder and access landing")

    def handwheel(self):
        # Ring and three spokes remain one part. They represent the photographed hand control.
        x = -23.0
        y = -8.9
        z = "Dims.BufferCz - 0.93"
        blank = self.cyl("HandwheelBlank", 1.28, 0.58, x, y, z, (0, 1, 0))
        aperture = self.cyl("HandwheelRingOpening", 0.89, 0.85, x, y - 0.13, z, (0, 1, 0))
        rim = self.cut("HandwheelRim", blank, aperture)
        spoke_v = self.box("HandwheelSpokeZ", 0.42, 0.53, 2.16, x - 0.21, y + 0.025, f"{z} - 1.08")
        spoke_h = self.box("HandwheelSpokeX", 2.15, 0.52, 0.40, x - 1.07, y + 0.025, f"{z} - 0.20")
        shaft = self.cyl("HandwheelShaft", 0.43, 3.80, x, y + 0.31, z, (0, 1, 0))
        wheel = self.fuse("Handwheel", [rim, spoke_v, spoke_h, shaft])
        self.component(wheel, "access", "resin", STEEL, (0, -15, 0), "Side handwheel and shaft")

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
        doc.Comment = "Standalone TE004A Hays STL 85706 R01. Warrington, 25 February 1989."
        model = Model(doc, design)
        model.tank()
        model.chassis()
        model.bogies()
        model.access()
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
