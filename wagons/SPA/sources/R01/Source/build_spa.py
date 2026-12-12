"""Build the SPA R01 native model, using FreeCAD's own Python interpreter."""
import argparse
from pathlib import Path
import math
import json
import os
import FreeCAD as App
import Part

V = App.Vector
RED = (0.55, 0.13, 0.105)
DARK = (0.18, 0.155, 0.14)
BLACK = (0.105, 0.103, 0.10)
STEEL = (0.34, 0.35, 0.36)
WOOD = (0.37, 0.30, 0.225)
GOLD = (0.63, 0.45, 0.23)
LETTER = (0.91, 0.86, 0.77)

# Scalar entries are in model mm, unless marked prototype or degrees.
PARAMS = [
    ("Scale", 76.2, "Scale denominator"),
    ("ProtoLOB", 11490, "Prototype buffer face to buffer face, mm"),
    ("ProtoWB", 6320, "Prototype axle centre to axle centre, mm"),
    ("LengthOverBuffers", "=B3/B2", "OO buffer-face span"),
    ("Wheelbase", "=B4/B2", "OO rigid axle span"),
    ("BodyLength", 10450/76.2, "Outer headstock planes"),
    ("BodyWidth", 33.70, "Door skin envelope before surface details"),
    ("FloorTop", 1283/76.2, "Floor above rail"),
    ("DoorTop", 1912/76.2, "Dropside top above rail"),
    ("DeckThick", 1.65, "Deck moulding thickness"),
    ("DoorWall", 0.70, "Doors and returns"),
    ("EndWall", 0.90, "Fixed-end plates"),
    ("BufferSpacing", 1714/76.2, "Buffer centre spacing"),
    ("BufferZ", 1060/76.2, "Buffer centre above rail"),
    ("BufferDiameter", 457/76.2, "Flat envelope of round head"),
    ("WheelDiameter", 952/76.2, "Rolling circle, bought reference"),
    ("BackToBack", 14.50, "Bought wheelset back-to-back assumption"),
    ("SeatSpan", 26.00, "Nominal distance between axle point apices"),
    ("BearingHole", 2.12, "Brass bearing outside + trial allowance, diameter"),
    ("PivotX", 58.00, "Coupling pivot distance from centre"),
    ("CouplingOffset", 3.25, "Coupling plane beyond buffer face at neutral"),
    ("CouplerYaw", 0.0, "Coupler demonstration yaw in degrees, check ±15"),
    ("LoadPinDia", 1.50, "Load locator diameter"),
    ("LoadClearance", 0.25, "Load locator DIAMETRAL clearance"),
    ("LoadPinX", 32.0, "Load locators, mirrored"),
    ("DoorJointClearance", 0.20, "Door locating slot TOTAL transverse allowance"),
    ("EndHeight", (1912-1283)/76.2, "Fixed end height above floor"),
    ("CarrierWidth", 15.6, "Carrier bridge width inside wheels"),
    ("RailGap", 0.36, "Visible split at dropside boundaries"),
    ("DoorCentreSpan", 38.4, "Centres of the two intermediate posts"),
    ("CouplerPocketWidth", 3.35, "Trial internal pocket width"),
    ("CouplerPocketHeight", 1.72, "Trial internal pocket height"),
    ("CouplerPocketMouthZ", 7.64, "Pocket centre above rail"),
    ("LoadSeatDepth", 0.90, "Blind load peg engagement target"),
]

class Builder:
    def __init__(self):
        self.doc = App.newDocument("BR_SPA_R01")
        self.doc.Label = "BR SPA R01 | 460770 | Shildon SP020A"
        self.dims = self.doc.addObject("Spreadsheet::Sheet", "Dims")
        self.dims.Label = "Parameters | OO millimetres"
        self.params = {}
        self.dims.set("A1", "Parameter")
        self.dims.set("B1", "Value")
        self.dims.set("C1", "Meaning")
        self.dims.setColumnWidth("A", 160)
        self.dims.setColumnWidth("B", 110)
        self.dims.setColumnWidth("C", 370)
        for row, (alias, val, meaning) in enumerate(PARAMS, 2):
            self.params[alias] = val
            self.dims.set(f"A{row}", alias)
            self.dims.set(f"B{row}", str(val))
            self.dims.setAlias(f"B{row}", alias)
            self.dims.set(f"C{row}", meaning)
            self.dims.setBackground(f"B{row}", (0.82, 0.93, 0.86) if str(val).startswith("=") else (1.0, 0.93, 0.72))
        self.doc.recompute()
        self.work = self.group("Features", "Native construction | expand to edit")
        self.master = self.group("Components", "Component definitions")
        self.assembled = self.group("Assembled", "Assembled | empty wagon")
        self.load = self.group("Loaded", "Optional load | hide deck plugs first")
        self.exploded = self.group("Exploded", "Exploded | switch off assembled group")
        self.coupons = self.group("Coupons", "Fit coupons | parts and dimensions")
        self.refs = self.group("Hardware", "Bought hardware references")
        self.manifest = []

    def group(self, name, label):
        g = self.doc.addObject("App::DocumentObjectGroup", name)
        g.Label = label
        return g

    def expr(self, obj, prop, value):
        if isinstance(value, str):
            obj.setExpression(prop, value)
        else:
            setattr(obj, prop, value)

    def add(self, kind, name, label=None):
        obj = self.doc.addObject(kind, name)
        obj.Label = label or name.replace("_", " ")
        self.work.addObject(obj)
        return obj

    def box(self, name, l, w, h, x=0, y=0, z=0):
        obj = self.add("Part::Box", name)
        for prop, val in zip(("Length", "Width", "Height"), (l, w, h)):
            self.expr(obj, prop, val)
        for coord, val in zip("xyz", (x, y, z)):
            obj.setExpression(f"Placement.Base.{coord}", val) if isinstance(val, str) else self.set_pos(obj, coord, val)
        return obj

    @staticmethod
    def set_pos(obj, coord, value):
        pl = obj.Placement
        base = pl.Base
        setattr(base, coord, value)
        pl.Base = base
        obj.Placement = pl

    def cyl(self, name, r, h, x=0, y=0, z=0, axis=(0, 0, 1), cone=None):
        obj = self.add("Part::Cylinder" if cone is None else "Part::Cone", name)
        self.expr(obj, "Radius" if cone is None else "Radius1", r)
        if cone is not None:
            self.expr(obj, "Radius2", cone)
        self.expr(obj, "Height", h)
        obj.Placement = App.Placement(V(), App.Rotation(V(0, 0, 1), V(*axis)))
        for coord, val in zip("xyz", (x, y, z)):
            obj.setExpression(f"Placement.Base.{coord}", val) if isinstance(val, str) else self.set_pos(obj, coord, val)
        return obj

    def fixed(self, name, shape):
        obj = self.add("Part::Feature", name)
        obj.Shape = shape
        return obj

    def fuse(self, name, items):
        obj = self.add("Part::MultiFuse", name)
        obj.Shapes = items
        obj.Refine = True
        return obj

    def cut(self, name, a, b):
        obj = self.add("Part::Cut", name)
        obj.Base = a
        obj.Tool = b
        obj.Refine = True
        return obj

    def comp(self, obj, label, group, colour, process, explode=(0, 0, 0), turn=None):
        obj.Label = label
        target = self.coupons if group == "coupon" else self.refs if group == "hardware" else self.master
        self.work.removeObject(obj)
        target.addObject(obj)
        obj.addProperty("App::PropertyString", "Fabrication", "Release")
        obj.Fabrication = process
        links = []
        if group != "coupon":
            for collection, suffix, shift in [
                (self.load if group == "load" else self.assembled, "_InPlace", (0, 0, 0)),
                (self.exploded, "_Separated", explode)
            ]:
                link = self.doc.addObject("App::Link", obj.Name + suffix)
                link.setLink(obj)
                link.Label = obj.Label
                collection.addObject(link)
                link.LinkTransform = suffix == "_InPlace"
                if suffix == "_Separated":
                    original = obj.Placement
                    link.LinkPlacement = App.Placement(original.Base + V(*shift), original.Rotation)
                    if obj.Name.startswith(("PocketCarrier", "CouplerGauge")):
                        link.setExpression("LinkPlacement.Rotation.Angle", f"{obj.Name}.Placement.Rotation.Angle")
                    for coord, delta in zip("xyz", shift):
                        link.setExpression(f"LinkPlacement.Base.{coord}", f"{obj.Name}.Placement.Base.{coord} + {delta} mm")
                links.append(link.Name)
        row = dict(name=obj.Name, label=label, group=group, colour=colour, process=process, explode=explode,
                   orientation=turn or [0, 0, 1, 0], links=links)
        self.manifest.append(row)
        return obj

    def chassis(self):
        deck = self.box("DeckBlank", "Dims.BodyLength - 2.68", "Dims.BodyWidth - 1.10", "Dims.DeckThick",
                        "-Dims.BodyLength / 2 + 1.34", "-(Dims.BodyWidth - 1.10) / 2", "Dims.FloorTop - Dims.DeckThick")
        for k in [-1, 1]:
            m = "L" if k < 0 else "R"
            y = "-15.75" if k < 0 else "14.65"
            flange_y = "-16.02" if k < 0 else "14.56"
            web = self.box(m + "StraightSolebarWeb", "Dims.BodyLength - 2.62", 1.1, 3.15,
                           "-Dims.BodyLength / 2 + 1.31", y, "Dims.FloorTop - Dims.DeckThick - 3.0")
            foot = self.box(m + "SolebarLowerFlange", "Dims.BodyLength - 2.62", 1.46, 0.42,
                            "-Dims.BodyLength / 2 + 1.31", flange_y, "Dims.FloorTop - Dims.DeckThick - 3.04")
            crown = self.box(m + "SolebarUpperFlange", "Dims.BodyLength - 2.62", 1.46, 0.33,
                             "-Dims.BodyLength / 2 + 1.31", flange_y, "Dims.FloorTop - Dims.DeckThick - 0.29")
            if k == -1:
                rails = [web, foot, crown]
            else:
                rails += [web, foot, crown]
        beams = []
        for i, location in enumerate(["-Dims.Wheelbase / 2", "-20", "0", "20", "Dims.Wheelbase / 2"]):
            width = 23.6 if i in (0,4) else 30.8
            beams.append(self.box("DeckCrossMember" + str(i), 2.4, width, 1.53, location + " - 1.20", -width/2,
                                  "Dims.FloorTop - Dims.DeckThick - 1.42"))
        foundation = self.fuse("ChassisBlank", [deck] + rails + beams)
        tools = []
        for k in [-1,1]:
            for j,ykey in enumerate([-11.0,8.0]):
                xkey = "-Dims.BodyLength / 2 + 1.30" if k<0 else "Dims.BodyLength / 2 - 3.21"
                tools.append(self.box(f"EndTabSocket{k+1}{j}",1.91,3.18,0.82,xkey,ykey-.09,
                                      "Dims.FloorTop - Dims.DeckThick - 0.05"))
        for i, k in enumerate([-1, 1]):
            tools.append(self.cyl(f"LoadSeat{i}", "(Dims.LoadPinDia + Dims.LoadClearance) / 2", "Dims.LoadSeatDepth + 0.12",
                                  f"{k} * Dims.LoadPinX", 0, "Dims.FloorTop - Dims.LoadSeatDepth"))
        # Six shallow edge slots, open to the running-board side for lowering the individual doors.
        for s in [-1, 1]:
            for i in range(3):
                mid = self.door_mid(i)
                y = "-Dims.BodyWidth / 2 + 0.38" if s < 0 else "Dims.BodyWidth / 2 - 1.63 - Dims.DoorJointClearance"
                tools.append(self.box(f"DoorSlot{s+1}{i}", 7.7, "1.25 + Dims.DoorJointClearance", 0.73, mid + " - 3.85",
                                      y, "Dims.FloorTop - 0.65"))
        combined = self.fuse("DeckRebatesTools", tools)
        ready = self.cut("DeckSolebarAssembly", foundation, combined)
        return self.comp(ready, "Deck and straight channel solebars", "chassis", DARK, "resin", (0, 0, 8),
                         [1, 0, 0, 155])

    @staticmethod
    def door_mid(i):
        return ["(-Dims.BodyLength - Dims.DoorCentreSpan) / 4", "0",
                "(Dims.BodyLength + Dims.DoorCentreSpan) / 4"][i]

    def doors(self, detail_shapes):
        for s in [-1, 1]:
            side = "L" if s < 0 else "R"
            for i in range(3):
                tag = f"{side}{i+1}"
                le = "(Dims.BodyLength - Dims.DoorCentreSpan) / 2" if i != 1 else "Dims.DoorCentreSpan"
                # Keep end posts and spring hardware clear at the two outer ends.
                le = f"({le}) - Dims.RailGap - 1.20"
                x = self.door_mid(i) + f" - ({le}) / 2"
                yi = "-Dims.BodyWidth / 2" if s < 0 else "Dims.BodyWidth / 2 - Dims.DoorWall"
                yext = "-Dims.BodyWidth / 2 - 0.25" if s < 0 else "Dims.BodyWidth / 2 - 0.23"
                z0 = "Dims.FloorTop"
                panel = self.box("Skin" + tag, le, "Dims.DoorWall", "Dims.DoorTop - Dims.FloorTop", x, yi, z0)
                top = self.box("TopChannel" + tag, le, 0.49, 0.62, x, yext, "Dims.DoorTop - 0.62")
                lower = self.box("BottomChannel" + tag, le, 0.49, 0.55, x, yext, z0)
                rib = self.box("CentralStiffener" + tag, 0.80, 0.43, "Dims.DoorTop - Dims.FloorTop - 0.40",
                               self.door_mid(i) + " - 0.40", yext, "Dims.FloorTop + 0.22")
                inner_y = "-Dims.BodyWidth / 2 + 0.42" if s < 0 else "Dims.BodyWidth / 2 - 1.67"
                key = self.box("DoorHeel" + tag, 7.30, 1.25, 0.84, self.door_mid(i) + " - 3.65", inner_y,
                               "Dims.FloorTop - 0.62")
                pieces = [panel, top, lower, rib, key]
                addition = detail_shapes.get("door" + tag)
                if addition is not None:
                    geom = self.fixed("DoorFittings" + tag, addition)
                    self.set_pos(geom, "x", 0)
                    mid0 = [-(10450/76.2 + 38.4) / 4, 0.0, (10450/76.2 + 38.4) / 4][i]
                    geom.setExpression("Placement.Base.x", self.door_mid(i) + f" - ({mid0})")
                    geom.setExpression("Placement.Base.y", f"{s} * (Dims.BodyWidth - 33.70) / 2")
                    geom.setExpression("Placement.Base.z", "Dims.FloorTop - 1283 / 76.2")
                    pieces.append(geom)
                self.comp(self.fuse("Dropside" + tag, pieces), f"{side} dropside {i+1}", "body", RED, "resin",
                          ((i-1) * 4, s * 18, 14), [1, 0, 0, s * -55])
            for i, k in enumerate([-1, 1]):
                tag = f"{side}{i+1}"
                postx = f"{k} * Dims.DoorCentreSpan / 2 - 0.58"
                post = self.box("PostWeb" + tag, 1.16, 1.18, "Dims.DoorTop - Dims.FloorTop + 0.4",
                                postx, "-Dims.BodyWidth / 2 + 0.05" if s < 0 else "Dims.BodyWidth / 2 - 1.23", "Dims.FloorTop - 0.35")
                flange = self.box("PostOuterFlange" + tag, 0.67, 0.47, "Dims.DoorTop - Dims.FloorTop + 0.5",
                                  postx + " + 0.245", "-Dims.BodyWidth / 2 - 0.30" if s < 0 else "Dims.BodyWidth / 2 - 0.17", "Dims.FloorTop - 0.42")
                self.comp(self.fuse("DividingPost" + tag, [post, flange]), f"{side} dividing post {i+1}", "body", RED, "resin", (0, s*11, 23))

    def ends(self):
        for k in [-1, 1]:
            t = "A" if k < 0 else "B"
            front = f"{k} * Dims.BodyLength / 2"
            xp = front if k < 0 else front + " - Dims.EndWall"
            head_x = front if k < 0 else front + " - 1.30"
            face = self.box("EndSheet" + t, "Dims.EndWall", "Dims.BodyWidth - 0.18", "Dims.EndHeight + 0.68",
                            xp, "-Dims.BodyWidth / 2 + 0.09", "Dims.FloorTop - 0.67")
            header = self.box("HeadstockWeb" + t, 1.3, "Dims.BodyWidth - 0.3", 4.66,
                              head_x, "-Dims.BodyWidth / 2 + 0.15", "Dims.FloorTop - 5.14")
            rail = self.box("EndTopChannel" + t, 1.48, "Dims.BodyWidth - 0.18", 0.53,
                            front + (" - 0.25" if k < 0 else " - 1.23"), "-Dims.BodyWidth / 2 + 0.09", "Dims.FloorTop + Dims.EndHeight - 0.51")
            features = [face, header, rail]
            for j, y in enumerate([-12.9, -6.0, 5.15, 11.9]):
                thick = 0.92 if j in (1, 2) else 0.60
                features.append(self.box(f"EndStiffener{t}{j}", thick+0.25, 0.85, "Dims.EndHeight + 0.34",
                                         front + (f" - {thick}" if k < 0 else " - 0.25"), y, "Dims.FloorTop - 0.36"))
            for j,ykey in enumerate([-11.0,8.0]):
                tx = front + (" + 1.15" if k<0 else " - 3.03")
                features.append(self.box(f"EndTab{t}{j}",1.88,3.0,0.71,tx,ykey,"Dims.FloorTop - Dims.DeckThick"))
            # Model drawhook boss and the end hose service plate.
            boss = self.box("DrawgearPlate" + t, 0.55, 2.65, 1.65, front + (" - 0.4" if k < 0 else " - 0.15"), -1.325, "Dims.BufferZ - 0.83")
            features.append(boss)
            end_blank = self.fuse("FixedEndBlank" + t, features)
            buffer_seats = [self.cyl("BufferSeat" + t + str(i), 1.61, .25, front + f" + {k} * 0.035",
                                     f"{s} * Dims.BufferSpacing / 2","Dims.BufferZ",(-k,0,0))
                            for i,s in enumerate([-1,1])]
            end_part = self.cut("FixedEnd" + t, end_blank, self.fuse("BufferSeatTool" + t, buffer_seats))
            self.comp(end_part, f"Fixed end {t} and headstock", "body", RED, "resin", (k*21, 0, 13), [0, 1, 0, k*90])
            for s in [-1, 1]:
                name = t + ("L" if s < 0 else "R")
                direction = (k, 0, 0)
                y = f"{s} * Dims.BufferSpacing / 2"
                center_z = "Dims.BufferZ"
                barrel = self.cyl("BufferBarrel" + name, 1.33, "(Dims.LengthOverBuffers - Dims.BodyLength) / 2 - 1.70",
                                  front + f" - {k} * 0.18", y, center_z, direction)
                collar = self.cyl("BufferCollar" + name, 1.56, 0.82, front + f" - {k} * 0.10", y, center_z, direction)
                shaft = self.cyl("BufferPlunger" + name, 0.88, 1.60, f"{k} * (Dims.LengthOverBuffers / 2 - 2.35)", y, center_z, direction)
                disk = self.cyl("BufferHead" + name, "Dims.BufferDiameter / 2", 0.85,
                                f"{k} * (Dims.LengthOverBuffers / 2 - 0.85)", y, center_z, direction, cone="Dims.BufferDiameter / 2 - 0.13")
                self.comp(self.fuse("Buffer" + name, [barrel, collar, shaft, disk]), f"Buffer {name}", "details", DARK, "resin", (k*27, s*3, 0), [0, 1, 0, k*-90])

    def floor_finish(self):
        # A removable resin board skin carries shallow transverse scored lines.
        # It lies in the deck plane; dark scores are geometry references for views.
        for k in [-1, 1]:
            t = "A" if k < 0 else "B"
            plug = self.cyl("DeckPlug" + t, "(Dims.LoadPinDia + Dims.LoadClearance - 0.12) / 2",
                            "Dims.LoadSeatDepth - 0.10", f"{k} * Dims.LoadPinX", 0,
                            "Dims.FloorTop - Dims.LoadSeatDepth + 0.10")
            self.comp(plug, f"Flush deck plug {t}", "plug", WOOD, "resin", (0, 0, 30))

    def running(self):
        axis = (0, 1, 0)
        wz = "Dims.WheelDiameter / 2"
        for k in [-1, 1]:
            t = "A" if k < 0 else "B"
            x = f"{k} * Dims.Wheelbase / 2"
            print("  axle",t,flush=True)
            # Wheels are clearance references. Buy steel OO pinpoint wheelsets.
            rolling = [self.cyl("Axle" + t, 0.99, "Dims.SeatSpan - 2.16", x, "-Dims.SeatSpan / 2 + 1.08", wz, axis)]
            for s in [-1, 1]:
                q = t + ("L" if s < 0 else "R")
                rim = "-Dims.BackToBack / 2 - 2.48" if s < 0 else "Dims.BackToBack / 2"
                flange = "-Dims.BackToBack / 2 - 0.58" if s < 0 else "Dims.BackToBack / 2"
                disk = self.cyl("WheelTread" + q, wz, 2.48, x, rim, wz, axis)
                tire = self.cyl("WheelFlange" + q, wz + " + 0.55", 0.58, x, flange, wz, axis)
                hub = self.cyl("WheelHub" + q, 1.70, 0.42, x, rim + (" - 0.28" if s < 0 else " + 2.35"), wz, axis)
                tip = self.cyl("Point" + q, 0.93, 1.10, x, f"{s} * (Dims.SeatSpan / 2 - 1.10)", wz, (0, s, 0), cone=0.0)
                rolling.extend([disk, tire, hub, tip])
                # Split FDM carrier with replaceable Ø2 brass cup. The inner
                # face is set outside the wheel hub with 0.5 mm nominal gap.
                y0 = "-Dims.SeatSpan / 2 - 1.50" if s < 0 else "Dims.SeatSpan / 2 - 1.05"
                post = self.box("BearingBlock" + q, 6.0, 2.55, "Dims.FloorTop - Dims.DeckThick - Dims.WheelDiameter / 2 + 1.42",
                                x + " - 3", y0, wz + " - 1.42")
                bore_y = "-Dims.SeatSpan / 2 - 0.35" if s < 0 else "Dims.SeatSpan / 2 - 1.15"
                bore = self.cyl("Bore" + q, "Dims.BearingHole / 2", 1.5, x, bore_y, wz, axis)
                # Vertical FDM/rail seat has a slot through the carrier only.
                pad_y = "-Dims.SeatSpan / 2 - 1.50" if s < 0 else "Dims.SeatSpan / 2 - 1.05"
                pad = self.box("CarrierTopFlange" + q, 9.6, 2.55, 1.35, x + " - 4.8",
                               pad_y, "Dims.FloorTop - Dims.DeckThick - 1.35")
                screw = self.cyl("CarrierFastenerHole" + q, 0.80, 15,
                                 x + " + 3.78", f"{s} * (Dims.SeatSpan / 2 + 0.20)", 2.0)
                ready = self.cut("Carrier" + q, self.fuse("CarrierBlank" + q, [post,pad]),
                                 self.fuse("CarrierTool" + q, [bore,screw]))
                self.comp(ready, f"Split bearing carrier {q}", "running", DARK, "fdm", (0, s*13, -7), [1, 0, 0, 180])
                # Brass cup reference. Its nominal apex is the SeatSpan plane.
                cup_y = "-Dims.SeatSpan / 2 - 0.25" if s < 0 else "Dims.SeatSpan / 2 - 1.05"
                cup = self.cyl("BearingBlank" + q, 1.0, 1.30, x, cup_y, wz, axis)
                cup_cut = self.cyl("BearingCone" + q, 0.92, 1.05, x, f"{s} * (Dims.SeatSpan / 2 - 1.05)", wz, (0,s,0), cone=0.0)
                self.comp(self.cut("BrassCup" + q, cup, cup_cut), f"Brass bearing {q} (reference)", "hardware", GOLD, "bought", (0, s*17, -12))
                # Outside axlebox and friction-controlled parabolic suspension.
                yy = "-Dims.SeatSpan / 2 - 2.20" if s < 0 else "Dims.SeatSpan / 2 + 1.15"
                center = -13.0-2.2 if s < 0 else 13.0+1.15
                xb = k * (6320/76.2) / 2
                zb = (952/76.2) / 2
                spring = []
                def fbox(l,w,h,dx,dy,dz):
                    return Part.makeBox(l,w,h,V(xb+dx, center+dy,zb+dz))
                spring.append(fbox(4.0,1.02,4.7,-2.0,0,-2.03))
                spring.append(fbox(4.95,0.63,0.57,-2.475,s*0.50,1.00))
                spring.append(fbox(5.62,0.81,0.44,-2.81,0,-0.93))
                spring.append(Part.makeCylinder(1.35,0.40,V(xb,center + (0 if s < 0 else 1.02),zb),V(0,s,0)))
                # Cambered leaves, captured at the centre and in the outer links.
                for leaf in range(3):
                    half = 6.15 - leaf*0.70
                    dz = 3.32 - leaf*0.29
                    pts = [V(xb-half,center+0.08,zb+dz+1.10), V(xb-0.8,center+0.08,zb+dz),
                           V(xb+0.8,center+0.08,zb+dz), V(xb+half,center+0.08,zb+dz+1.10)]
                    lower = [p - V(0,0,0.35) for p in pts[::-1]]
                    leaf_wire = Part.makePolygon(pts+lower+[pts[0]])
                    spring.append(Part.Face(leaf_wire).extrude(V(0,0.90,0)))
                spring.append(fbox(1.07,1.06,3.5,-0.535,0,1.10))
                for side in [-1,1]:
                    spring.append(fbox(1.00,1.02,3.38,side*5.78-0.5,0,2.60))
                    spring.append(fbox(1.06,1.37,1.32,side*5.78-0.53,-0.18,4.75))
                    spring.append(fbox(0.52,0.84,4.68,side*2.20-0.26,0.01,-1.32))
                spring.append(fbox(13.2,0.78,0.61,-6.6,0.12,5.58))
                mount = fbox(8.4, 1.50, 0.55, -4.2, 0.45 if s<0 else -1.0, 5.70)
                spring.append(mount)
                print("    spring",q,flush=True)
                solid = spring[0].multiFuse(spring[1:]).removeSplitter()
                suspension = self.fixed("Suspension" + q, solid)
                suspension.setExpression("Placement.Base.x", x + f" - ({xb:.12g})")
                suspension.setExpression("Placement.Base.y", f"{s} * (Dims.SeatSpan - 26) / 2")
                suspension.setExpression("Placement.Base.z", wz + f" - {zb:.12g}")
                self.comp(suspension, f"Spring, W-iron and axlebox {q}", "axleboxes", DARK, "resin", (0,s*15,-9), [1,0,0,-s*90])
            self.comp(self.fuse("Wheelset" + t, rolling), f"OO pinpoint wheelset {t} (reference)", "hardware", BLACK, "bought", (0,0,-22))
            print("  brake axle",t,flush=True)
            self.brake_axle(t, x, wz)

    def brake_axle(self, t, x, wz):
        rotor = self.cyl("AxleBrakeDisc" + t, 3.75, 0.60, x, -3.15, wz, (0,1,0))
        self.comp(rotor, f"Axle brake disc {t}, display reference", "axleboxes", STEEL, "display", (0,0,-27))
        upright = self.box("BrakeBracketStem"+t, 1.02, 2.2, "Dims.FloorTop-Dims.DeckThick - Dims.WheelDiameter/2 - 2.0",
                           x + " - 0.51", -3.95, wz + " + 2.0")
        body = self.box("BrakeCalliper"+t, 2.35, 2.05, 1.55, x + " - 1.17", -3.9, wz + " + 4.1")
        # The represented static calliper envelope stays above the rotating disc.
        mount = self.box("BrakeMount"+t, 3.4, 3.25, 0.85, x + " - 1.70", -4.32, "Dims.FloorTop-Dims.DeckThick - 0.85")
        notch = self.box("BrakeDiscRelief"+t, 1.50, 0.95, 2.45, x + " - 0.75", -3.30, wz + " + 1.78")
        bracket = self.cut("BrakeCarrier"+t, self.fuse("BrakeCarrierBlank"+t,[upright,body,mount]),notch)
        self.comp(bracket, f"Disc brake calliper and bracket {t}", "brakes", DARK, "resin", (0,-6,-16))

    def equipment(self):
        # Air tank, actuator and retained visible underframe linkage. Leaf
        # locations come from the SPA diagram; fine plumbing is interpretive.
        for i,(x,y,r,l) in enumerate([(-21,1.2,2.14,12.7),(8,1.6,2.55,7.35)]):
            t = str(i)
            z = 11.15
            cylinder = self.cyl("AirBody"+t,r,l,x,y,z,(1,0,0))
            ends = [self.cyl("AirCap"+t+n,r*1.03,0.64,x+dx,y,z,(1,0,0))
                    for n,dx in [("A",-.4),("B",l-.24)]]
            straps = [self.cyl("AirBand"+t+str(j),r+.16,0.48,x+dist,y,z,(1,0,0))
                      for j,dist in enumerate([l*0.22,l*0.77])]
            bracket = self.box("AirUpperMount"+t,l*0.70,2.0,"Dims.FloorTop - Dims.DeckThick - 12.85",x+l*0.16,y-1,12.85)
            self.comp(self.fuse("AirEquipment"+t,[cylinder,bracket]+ends+straps),
                      ("Air reservoir" if i==0 else "Brake actuator"), "brakes", DARK, "resin", (0,9,-15),[1,0,0,180])
        rod = self.cyl("MainBrakeRod", 0.34, 57.0, -28.5, -5.4, 9.6, (1,0,0))
        mounts = [self.box("RodBracket"+str(i),0.90,1.22,4.0, x-0.45,-6.01,9.32) for i,x in enumerate([-26,0,26])]
        self.comp(self.fuse("LongBrakeLinkage",[rod]+mounts), "Longitudinal brake pull rod", "brakes", DARK, "resin", (0,-10,-14))
        for s in [-1, 1]:
            t = "L" if s<0 else "R"
            # Short linkage handle and cross-shaft, with the visible white tip.
            y = s*15.5
            dz = -0.85 if s<0 else 0.85
            start = V(-8,y,11.5)
            end = V(5,y,11.5+dz)
            bar = Part.makeCylinder(0.38,(end-start).Length,start,end-start)
            hanger = Part.makeBox(0.9,0.9,3.15,V(-8.35,y-.45,11.35))
            pivot = Part.makeCylinder(1.02,0.58,V(-8,y-s*0.11,11.5),V(0,s,0))
            hand = self.fixed("HandLever"+t,bar.multiFuse([hanger,pivot]).removeSplitter())
            self.comp(hand,f"Brake hand lever {t}","brakes",DARK,"resin",(0,s*12,-13))
            handtip = Part.makeCylinder(0.43,2.9,end-V(2.7,0,0),V(1,0,0))
            self.comp(self.fixed("PaintedHandle"+t,handtip),f"Lever white tip {t}","markings",LETTER,"display")

    def couplings(self):
        for k in [-1,1]:
            t = "A" if k<0 else "B"
            x = f"{k} * Dims.PivotX"
            origin = "-Dims.PivotX - 3.15" if k<0 else "Dims.PivotX - 3.15"
            base = self.box("CouplerMountBlank"+t, 6.30, 6.9,
                            "Dims.FloorTop - Dims.DeckThick - Dims.CouplerPocketMouthZ - 1.25",
                            origin, -3.45, "Dims.CouplerPocketMouthZ + 1.25")
            pilot = self.cyl("CouplerMountPilot"+t, 0.74, 7.3,x,0,"Dims.CouplerPocketMouthZ - 0.25")
            self.comp(self.cut("CouplerMount"+t,base,pilot),f"Coupling pivot mount {t}","coupler",DARK,"fdm",(k*15,0,-13),
                      [1,0,0,180])
            # Pocket floor and cheeks are one native parametric solid.
            raw_arm = self.box("CouplerArmBlank"+t, "Dims.BodyLength / 2 - Dims.PivotX + 1.4",4.8,2.28,
                               "-(Dims.BodyLength / 2 - Dims.PivotX) + 0.7" if k<0 else "-2.1", -2.4,
                               "Dims.CouplerPocketMouthZ - 1.14")
            socket = self.box("CouplerPocketTool"+t, 7.1,"Dims.CouplerPocketWidth","Dims.CouplerPocketHeight",
                              "-(Dims.BodyLength / 2 - Dims.PivotX) + 0.63" if k<0 else "Dims.BodyLength / 2 - Dims.PivotX - 7.73",
                              "-Dims.CouplerPocketWidth / 2","Dims.CouplerPocketMouthZ - Dims.CouplerPocketHeight / 2")
            # Clearance bore along z for an M1.4 pivot, with a plain 3 mm washer.
            pivot = self.cyl("CouplerArmPivotTool"+t,0.83,4.0,0,0,"Dims.CouplerPocketMouthZ - 2.0")
            carrier = self.cut("PocketCarrier"+t,raw_arm,self.fuse("PocketTools"+t,[socket,pivot]))
            carrier.setExpression("Placement.Base.x",x)
            carrier.setExpression("Placement.Rotation.Angle","Dims.CouplerYaw * 1 deg")
            self.comp(carrier,f"Swivel pocket arm {t}","coupler",BLACK,"fdm",(k*20,0,-19),[1,0,0,180])
            # Envelope to a hypothetical coupling plane. No substitute 3D
            # printed coupling head is generated.
            insertion = "Dims.LengthOverBuffers / 2 + Dims.CouplingOffset - Dims.BodyLength / 2 + 5.4"
            stub = self.box("CouplerGaugeBlank"+t,insertion,2.95,1.45,
                           "-Dims.LengthOverBuffers / 2 - Dims.CouplingOffset + Dims.PivotX" if k<0 else "Dims.BodyLength / 2 - Dims.PivotX - 5.4",
                           -1.475,"Dims.CouplerPocketMouthZ - 0.725")
            carrier_ref = self.fuse("CouplerGauge"+t,[stub,self.cyl("CouplerGaugeButton"+t,0.75,1.40, f"{k} * (Dims.LengthOverBuffers / 2 + Dims.CouplingOffset - Dims.PivotX - 0.75)",0,"Dims.CouplerPocketMouthZ - 0.70")])
            carrier_ref.setExpression("Placement.Base.x", x)
            carrier_ref.setExpression("Placement.Rotation.Angle", "Dims.CouplerYaw * 1 deg")
            self.comp(carrier_ref,f"Coupling reach gauge {t} (reference)","hardware",BLACK,"bought",(k*25,0,-18))

    def cargo(self):
        blocks = []
        for idx,k in enumerate([-1,1]):
            x = f"{k} * Dims.LoadPinX"
            blocks.append(self.box("Dunnage"+str(idx),3.4,25.2,0.94,x+" - 1.7",-12.6,"Dims.FloorTop"))
            blocks.append(self.cyl("LoadPeg"+str(idx),"Dims.LoadPinDia / 2","Dims.LoadSeatDepth + 0.06",x,0,
                                   "Dims.FloorTop - Dims.LoadSeatDepth + 0.10"))
        blocks.append(self.box("DunnageThird",3.40,25.2,0.94,-1.7,-12.6,"Dims.FloorTop"))
        for i,(length,width,dx,dy) in enumerate([(106,25,0,0),(105,24.2,0.3,0.18),(104.8,24.35,-.45,-.22),(103.6,23.75,-.18,.14)]):
            plate = self.box("SteelPlate"+str(i),length,width,.56,-length/2+dx,-width/2+dy,f"Dims.FloorTop + {0.90+i*.49}")
            blocks.append(plate)
        for i,x in enumerate([-34,0,34]):
            blocks.append(self.box("LoadBandTop"+str(i),0.59,25.4,0.12,x-.295,-12.7,"Dims.FloorTop + 2.87"))
            blocks.extend([self.box("LoadBandLeg"+str(i)+str(s+1),.59,.28,2.13,x-.295,s*12.38-.14,"Dims.FloorTop + 0.84") for s in [-1,1]])
        self.comp(self.fuse("PlateLoad",blocks),"Removable steel plates and packing","load",STEEL,"resin",(0,0,43),[1,0,0,180])

    def deck_face(self):
        # Chequer plate in a field, kept as a surface display option. Small
        # relief marks are model scale and intentionally omit stencil texture.
        for k in [-1,1]:
            tag = "A" if k<0 else "B"
            x = f"{k} * 41.47"
            strip = self.box("DeckCrossBatten"+tag, 1.35, 29.1, 0.26, x + " - 0.675", -14.55, "Dims.FloorTop")
            self.comp(strip, f"Timber deck batten {tag}", "deck", WOOD, "resin", (0,0,12))
        marks = []
        for i in range(-28,29):
            for j in range(-10,11):
                x,y = i*2.31,j*1.37
                if abs(y)<1.8 and min(abs(x-32),abs(x+32))<2.0:
                    continue
                if min(abs(x-41.47),abs(x+41.47))<1.0:
                    continue
                piece = Part.makeBox(.58,.14,.035,V(x-.29,y-.07,1283/76.2-.004))
                piece.rotate(V(x,y,0),V(0,0,1),27 if (i+j)%2 else -27)
                marks.append(piece)
        obj = self.fixed("ChequerPlateSurface",Part.Compound(marks))
        obj.setExpression("Placement.Base.z","Dims.FloorTop - 1283 / 76.2")
        self.comp(obj,"Chequer plate surface relief (display only)","markings",(0.27,0.255,0.23),"display",(0,0,8))

    def trial_coupons(self):
        for i,delta in enumerate([-0.06,0,0.10]):
            c = self.box("BearingTestBlank"+str(i),5,4.5,2.8,i*7,0,0)
            hole = self.cyl("BearingTestBore"+str(i),f"(Dims.BearingHole + ({delta})) / 2",3.1,i*7+2.5,2.25,-0.1)
            part = self.cut("CouponBearing"+str(i),c,hole)
            self.comp(part, f"Bearing trial {delta:+.2f} mm from nominal", "coupon", DARK,"fdm")
        for i,delta in enumerate([-0.10,0,0.10]):
            c = self.box("PegTestBlank"+str(i),4.4,4.4,2,i*6,0,0)
            hole = self.cyl("PegTestBore"+str(i),f"(Dims.LoadPinDia + Dims.LoadClearance + ({delta})) / 2",
                            "Dims.LoadSeatDepth + 0.1",i*6+2.2,2.2,"2 - Dims.LoadSeatDepth")
            part = self.cut("CouponPegSeat"+str(i),c,hole)
            self.comp(part, f"Blind load-peg seat {delta:+.2f} mm", "coupon", RED,"resin")
        peg = self.fuse("CouponLoadPeg", [
            self.box("PegCouponBase",5.0,4.0,1.0,-2.50,-2.0,0),
            self.cyl("PegCouponPin","Dims.LoadPinDia / 2","Dims.LoadSeatDepth - 0.06",0,0,0.96)])
        self.comp(peg,"Load peg trial","coupon",RED,"resin")
        tab = self.box("CouponDoorKey",7.30,1.25,0.63)
        self.comp(self.fuse("CouponDoorFoot",[tab,self.box("CouponDoorWeb",7.6,0.70,3.0,-.15,-.50,.19)]),
                  "Door heel trial","coupon",RED,"resin")
        slot_body = self.box("CouponDoorSeatBlank", 9, 4, 1.65, -0.85, 0, 0)
        seat = self.box("CouponDoorSeatSlot",7.7,"1.25 + Dims.DoorJointClearance",0.75,-0.20,-0.1,1.0)
        self.comp(self.cut("CouponDoorSeat",slot_body,seat),"Deck door slot trial","coupon",RED,"resin")
        blank = self.box("CouponEndContact",1.3,4.8,2.75,0,-0.9,0)
        tongue = self.box("CouponEndTongue",1.88,3.0,0.71,1.15,0,0.16)
        self.comp(self.fuse("CouponEndTab",[blank,tongue]),"Headstock tab trial","coupon",RED,"resin")
        edge = self.box("CouponEndDeck",5.0,4.8,1.65,0,-0.9,0)
        relief = self.box("CouponEndDeckRelief",1.91,3.18,0.82,-.05,-.09,-.05)
        self.comp(self.cut("CouponEndSocket",edge,relief),"Headstock deck socket trial","coupon",DARK,"resin")
        seat = self.box("CouponBufferBlank",3,5.5,5.5,0,-2.75,-2.75)
        recess = self.cyl("CouponBufferRelief",1.61,.25,-.035,0,0,(1,0,0))
        self.comp(self.cut("CouponBufferSeat",seat,recess),"Buffer counterbore trial","coupon",RED,"resin",
                  [0,1,0,-90])
        pocket = self.box("CouponPocketBlank",8.0,4.8,2.28,0,-2.4,0)
        socket = self.box("CouponPocketSlot",7.1,"Dims.CouplerPocketWidth","Dims.CouplerPocketHeight",1.0,
                          "-Dims.CouplerPocketWidth / 2","(2.28 - Dims.CouplerPocketHeight) / 2")
        self.comp(self.cut("CouponPocket",pocket,socket),"Swivel pocket mouth trial","coupon",DARK,"fdm")

    def build(self):
        from spa_details import door_details, door_markings
        dimensions = (10450/76.2/2,33.70/2,1283/76.2,1912/76.2,(-19.2,19.2),"460770")
        detail = door_details(*dimensions, solebar_outer_y=16.02)
        print("Chassis", flush=True)
        self.chassis()
        print("doors", flush=True)
        self.doors(detail)
        print("ends", flush=True)
        self.ends()
        print("floor_finish", flush=True)
        self.floor_finish()
        print("running", flush=True)
        self.running()
        print("equipment", flush=True)
        self.equipment()
        print("couplings", flush=True)
        self.couplings()
        print("cargo", flush=True)
        self.cargo()
        for family in ("spring","lash"):
            for side in ("L","R"):
                for idx,solid in enumerate(detail[family+side].Solids,1):
                    item = self.fixed("Door"+family.capitalize()+side+str(idx),solid)
                    label = ("Control spring" if family=="spring" else "Lashing eye") + f" {side}{idx}"
                    self.comp(item,label,"details",DARK,"resin",(0,-22 if side=="L" else 22,0),
                              [1,0,0,90 if side=="L" else -90])
        for name,(shape,colour) in door_markings(*dimensions).items():
            self.comp(self.fixed(name,shape),name.replace("_"," "),"markings",colour,"display")
        print("deck_face", flush=True)
        self.deck_face()
        print("trial_coupons", flush=True)
        self.trial_coupons()
        self.doc.recompute()
        for collection in [self.work,self.master,self.exploded,self.coupons,self.refs,self.load]:
            if collection.ViewObject:
                collection.ViewObject.Visibility = False
        for row in self.manifest:
            source = self.doc.getObject(row["name"])
            source.Visibility = False
            if source.ViewObject:
                source.ViewObject.ShapeColor = tuple(row["colour"])
                source.ViewObject.Deviation = 0.01
                source.ViewObject.AngularDeflection = 5
            for idx,name in enumerate(row["links"]):
                link = self.doc.getObject(name)
                link.Visibility = idx == 0 and row["group"] != "load"
        for obj in self.work.Group:
            obj.Visibility = False
        self.doc.recompute()

def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("output",type=Path)
    parser.add_argument("--scene",type=Path)
    args = parser.parse_args()
    out = args.output
    (out / "records").mkdir(parents=True,exist_ok=True)
    if os.environ.get("SPA_GUI") == "1" and not App.GuiUp:
        import FreeCADGui
        FreeCADGui.showMainWindow()
    print("Create document", flush=True)
    model = Builder()
    print("Build geometry", flush=True)
    model.build()
    print("Validate component shapes", flush=True)
    issues = []
    for row in model.manifest:
        obj = model.doc.getObject(row["name"])
        shape = obj.Shape
        solids = len(shape.Solids)
        row.update(solids=solids,volume=round(shape.Volume,7),valid=shape.isValid(),
                   bounds=[round(v,7) for v in (shape.BoundBox.XMin,shape.BoundBox.YMin,shape.BoundBox.ZMin,
                                               shape.BoundBox.XMax,shape.BoundBox.YMax,shape.BoundBox.ZMax)])
        if not row["valid"] or (row["process"] in {"resin","fdm"} and solids!=1):
            issues.append((row["name"],solids))
    (out/"records/manifest.json").write_text(json.dumps(model.manifest,indent=2))
    (out/"records/parameters.json").write_text(json.dumps([dict(name=a,value=b,description=c) for a,b,c in PARAMS],indent=2))
    if App.GuiUp:
        import FreeCADGui
        view = FreeCADGui.activeDocument().activeView()
        view.viewAxonometric()
        view.fitAll()
    model.doc.saveAs(str((out/"BR_SPA_R01.FCStd").resolve()))
    if args.scene:
        from spa_scene import scene_part,write_scene
        items = [scene_part(r["label"],model.doc.getObject(r["name"]).Shape,r["colour"],r["group"],explode=r["explode"])
                 for r in model.manifest if r["group"]!="coupon"]
        write_scene(args.scene,items,"460770")
    print("FreeCAD", App.Version(), "OCCT",Part.OCC_VERSION)
    print("Components",len(model.manifest),"objects",len(model.doc.Objects),"issues",issues)

if __name__ == "__main__":
    main()
