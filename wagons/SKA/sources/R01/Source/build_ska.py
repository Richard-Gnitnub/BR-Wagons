"""Convert the verified SPA R01 native document to the SKA R01 release."""
import argparse
from hashlib import sha256
import json
import os
from pathlib import Path
import re

import FreeCAD as App
import Part

from ska_markings import add_markings

V = App.Vector
SOURCE = Path(__file__).resolve().parent
SPA_HASH = "c8ccf385ea514bd70ee6b80444c250650df4e2b2186fd5860524b512d660f95d"
RED = (0.295, 0.151, 0.128)
IRON = (0.244, 0.214, 0.195)
DECK = (0.250, 0.190, 0.165)
TIMBER = (0.399, 0.381, 0.345)
STEEL = (0.286, 0.302, 0.322)

# Documented prototype measurements use scaled millimetres. Fittings use model millimetres.
PARAMETERS = [
    ("InsideLength", "=10438 mm / Dims.Scale", "SK003A inside length"),
    ("OverallWidth", "=2555 mm / Dims.Scale", "SK003A wagon maximum width"),
    ("EndHeight", "=1912 mm / Dims.Scale", "SK003A overall height above rail"),
    ("CurbLength", "134.05 mm", "Length of each continuous steel curb"),
    ("CurbHeight", "0.53 mm", "Curb projection above deck"),
    ("CurbWidth", "1.22 mm", "Width of rolled curb foot"),
    ("CurbInset", "0.30 mm", "Curb outboard face inset from deck edge"),
    ("SaddleLength", "128.5 mm", "Overall longitudinal timber length"),
    ("SaddleWidth", "4.90 mm", "Width of each individual timber"),
    ("SaddleInset", "3.05 mm", "Distance from the centreline to the inner timber edge"),
    ("SaddleHeight", "2.85 mm", "Timber crown height above deck datum"),
    ("BayPitch", "9.25 mm", "Pitch of the thirteen reconstructed bearer bays"),
    ("BayLength", "7.85 mm", "Fore-aft clear length of each bearer bay"),
    ("BayOuterWidth", "6.50 mm", "Clear outer bearer bay width"),
    ("BayInnerWidth", "4.80 mm", "Clear centre bearer bay width"),
    ("KeyX", "2.20 mm", "Saddle key longitudinal width"),
    ("KeyY", "2.90 mm", "Saddle key transverse width"),
    ("KeyOffset", "6.60 mm", "Saddle key transverse centre offset"),
    ("KeyDepth", "0.72 mm", "Saddle key insertion height"),
    ("KeyClear", "0.22 mm", "Total saddle key clearance on each axis"),
    ("KeyBottom", "0.12 mm", "Additional socket depth below key"),
    ("CoilDiameter", "18.2 mm", "Representative rod coil outside diameter"),
    ("CoilEye", "8.10 mm", "Representative open coil eye"),
    ("CoilWidth", "9.65 mm", "Representative coil width along the eye"),
    ("CoilPitch", "10.30 mm", "Representative bundle pitch within each group"),
    ("CoilGroupShift", "3.35 mm", "Additional half-gap between the two groups"),
    ("CoilCentreHeight", "9.40 mm", "Coil eye above deck"),
    ("LocatorDia", "0.95 mm", "Lift-out load pin diameter"),
    ("LocatorClear", "0.24 mm", "Total diametral lift-out pin clearance"),
    ("LocatorDepth", "0.72 mm", "Lift-out load pin insertion"),
    ("LocatorBottom", "0.12 mm", "Additional depth under load pin"),
    ("LocatorY", "5.80 mm", "Transverse offset of load pin under coil"),
    ("LocatorStation", "=3.5 * CoilPitch + CoilGroupShift", "Offset of each locator from wagon centre"),
    ("LocatorLevel", "=CoilCentreHeight - sqrt((CoilDiameter/2)^2 - LocatorY^2)",
     "Height at the locator axis on the circular cradle surface"),
]
REMOVE = re.compile(r"^(Dropside|DividingPost|DeckPlug|DoorSpring|DoorLash|markings|badge|DeckCrossBatten|"
                    r"ChequerPlateSurface|PlateLoad|CouponPegSeat|CouponLoadPeg|CouponDoor)")
DECK_TOP = "(Dims.FloorTop * 1 mm)"


def slug(name):
    return re.sub(r"(?<=[a-z0-9])(?=[A-Z])", "_", name).lower()


def offset(expression, amount):
    return f"({expression}) + {amount} mm"


def set_property(obj, name, value):
    if isinstance(value, str):
        obj.setExpression(name, value)
    else:
        setattr(obj, name, value)


def location(obj, x, y, z):
    obj.Placement = App.Placement(V(*(p if not isinstance(p, str) else 0 for p in (x, y, z))), App.Rotation())
    for coord, value in zip("xyz", (x, y, z)):
        if isinstance(value, str):
            obj.setExpression(f"Placement.Base.{coord}", value)


class Conversion:
    def __init__(self, donor):
        if sha256(donor.read_bytes()).hexdigest() != SPA_HASH:
            raise ValueError("SPA donor must match the verified R01 native master")
        self.doc = App.openDocument(str(donor))
        self.doc.Label = "BR SKA R01 | 460659 | Brierley Hill 29 March 1989"
        self.doc.Comment = "SK003A Issue 1, OO 1:76.2. Independent SPA R01 conversion. Physical trials NOT RUN."
        self.features = self.doc.getObject("Features")
        self.components = self.doc.getObject("Components")
        self.assembly = self.doc.getObject("Assembled")
        self.loaded = self.doc.getObject("Loaded")
        self.exploded = self.doc.getObject("Exploded")
        self.coupons = self.doc.getObject("Coupons")
        self.sheet = self.doc.addObject("Spreadsheet::Sheet", "SKA")
        self.assembly.Label = "Assembled | empty 460659"
        self.loaded.Label = "Optional load | lift-out rod coils"
        self.exploded.Label = "Exploded | hide assembled wagon first"
        self.doc.Dims.Label = "SPA donor chassis datums | OO millimetres"
        self.features.Label = "Native construction | SPA and SKA features"
        self.rows = []
        self.removals = []
        self.links = {}
        self.make_sheet()
        self.retain_spa()

    def make_sheet(self):
        for col, width in (("A", 167), ("B", 120), ("C", 430)):
            self.sheet.setColumnWidth(col, width)
        self.sheet.set("A1", "SKA parameter")
        self.sheet.set("B1", "OO value")
        self.sheet.set("C1", "Meaning")
        self.sheet.setStyle("A1:C1", "bold", "add")
        self.sheet.Label = "SKA conversion dimensions | edit yellow cells"
        for row, (name, value, meaning) in enumerate(PARAMETERS, 2):
            self.sheet.set(f"A{row}", name)
            self.sheet.set(f"B{row}", value)
            self.sheet.setAlias(f"B{row}", name)
            self.sheet.set(f"C{row}", meaning)
            self.sheet.setBackground(f"B{row}", (0.84, 0.93, 0.86) if row <= 4 else (1.0, 0.93, 0.72))
        # Retain the inherited dimension aliases so every remaining expression resolves.
        for name in ("DoorTop", "DoorWall", "LoadPinDia", "LoadClearance", "LoadPinX",
                     "DoorJointClearance", "RailGap", "DoorCentreSpan", "LoadSeatDepth"):
            address = self.doc.Dims.getCellFromAlias(name)
            if address:
                row = address[1:]
                self.doc.Dims.set(f"C{row}", "SPA donor legacy datum; unused in the SKA conversion")

    def retain_spa(self):
        prior = json.loads((SOURCE / "spa_donor_manifest.json").read_text())
        rebates = self.doc.DeckRebatesTools
        self.removed_rebates = [obj.Name for obj in rebates.Shapes if not obj.Name.startswith("EndTabSocket")]
        rebates.Shapes = [obj for obj in rebates.Shapes if obj.Name.startswith("EndTabSocket")]
        used = {"Dims"}
        pending = []
        for part in prior:
            name = part["name"]
            if REMOVE.match(name):
                self.removals.append(name)
                continue
            material = {"bought": "Hardware", "display": "Display", "resin": "Resin", "fdm": "FDM"}[part["process"]]
            colour = DECK if name == "DeckSolebarAssembly" else RED if name.startswith("FixedEnd") else part["colour"]
            if name.startswith("Suspension"):
                colour = (0.287, 0.193, 0.134)
            elif name.startswith("Buffer"):
                colour = (0.235, 0.175, 0.134)
            elif name.startswith("Wheelset"):
                colour = (0.185, 0.145, 0.117)
            orient = part["orientation"]
            if orient[3] and sum(bool(axis) for axis in orient[:3]) != 1:
                raise ValueError(f"Unsupported donor print axis: {name}")
            scene = not name.startswith(("BrassCup", "CouplerGauge"))
            step = not name.startswith("PaintedHandle")
            self.add_row(self.doc.getObject(name), part["group"], material, colour,
                         part["explode"], [axis * orient[3] for axis in orient[:3]], part["links"],
                         scene=scene, step=step)
            pending.extend([self.doc.getObject(name), *(self.doc.getObject(link) for link in part["links"])])
        while pending:
            obj = pending.pop()
            if obj.Name in used:
                continue
            used.add(obj.Name)
            pending.extend(obj.OutList)
        for obj in reversed(self.doc.Objects):
            if obj.Name not in used and obj.TypeId not in ("App::DocumentObjectGroup", "Spreadsheet::Sheet"):
                self.doc.removeObject(obj.Name)
        self.doc.DeckSolebarAssembly.Label = "SPA solebars and running interfaces | SKA open bearer deck"

    def feature(self, type_name, name):
        obj = self.doc.addObject(type_name, name)
        self.features.addObject(obj)
        return obj

    def box(self, name, length, width, height, x, y, z):
        obj = self.feature("Part::Box", name)
        for prop, value in zip(("Length", "Width", "Height"), (length, width, height)):
            set_property(obj, prop, value)
        location(obj, x, y, z)
        return obj

    def cylinder(self, name, diameter, height, x, y, z):
        obj = self.feature("Part::Cylinder", name)
        set_property(obj, "Radius", f"({diameter}) / 2" if isinstance(diameter, str) else diameter / 2)
        set_property(obj, "Height", height)
        location(obj, x, y, z)
        return obj

    def fused(self, name, shapes):
        obj = self.feature("Part::MultiFuse", name)
        obj.Shapes = shapes
        obj.Refine = True
        return obj

    def cut(self, name, base, tools):
        tool = self.feature("Part::Compound", name + "Tools")
        tool.Links = tools
        obj = self.feature("Part::Cut", name)
        obj.Base = base
        obj.Tool = tool
        obj.Refine = True
        return obj

    def add_row(self, obj, group, material, colour, explode, orient, links, *, scene=True, step=True):
        is_load = group == "load"
        self.links[obj.Name] = links
        self.rows.append(dict(
            object=obj.Name, slug=slug(obj.Name.removeprefix("SKA")), label=obj.Label,
            material=material, assembly=group not in ("coupon", "load"), load=is_load,
            orientation_deg=orient, colour=colour, explode_mm=explode, group=group,
            scene=scene, step=step, quantity=1,
        ))

    def component(self, obj, label, group, material, colour, explode=(0, 0, 0), orient=(0, 0, 0),
                  *, step=True):
        obj.Label = label
        self.features.removeObject(obj)
        target = self.coupons if group == "coupon" else self.components
        target.addObject(obj)
        obj.addProperty("App::PropertyString", "Fabrication", "Release")
        obj.Fabrication = material
        links = []
        if group != "coupon":
            assembly = self.loaded if group == "load" else self.assembly
            for collection, suffix, shift in ((assembly, "_InPlace", (0, 0, 0)),
                                               (self.exploded, "_Separated", explode)):
                link = self.doc.addObject("App::Link", obj.Name + suffix)
                link.setLink(obj)
                link.Label = label
                collection.addObject(link)
                link.LinkTransform = True
                if suffix == "_Separated":
                    link.LinkPlacement = App.Placement(V(*shift), App.Rotation())
                links.append(link.Name)
        self.add_row(obj, group, material, colour, explode, orient, links, step=step)
        return obj

    def key(self, name, x, y, z, socket):
        allowance = " + SKA.KeyClear" if socket else ""
        extra = " + SKA.KeyBottom" if socket else ""
        width_x, width_y = f"SKA.KeyX{allowance}", f"SKA.KeyY{allowance}"
        return self.box(name, width_x, width_y, f"SKA.KeyDepth{extra} + 0.06 mm",
                        f"({x}) - ({width_x})/2", f"({y}) - ({width_y})/2", f"({z}) - (SKA.KeyDepth{extra})")

    def pin(self, name, x, y, z, socket):
        clearance = " + SKA.LocatorClear" if socket else ""
        extra = " + SKA.LocatorBottom" if socket else ""
        return self.cylinder(name, f"SKA.LocatorDia{clearance}", f"SKA.LocatorDepth{extra} + 0.07 mm",
                             x, y, f"({z}) - (SKA.LocatorDepth{extra})")

    def axial_cylinder(self, name, diameter, length, x, y, z):
        obj = self.cylinder(name, diameter, length, x, y, z)
        obj.Placement.Rotation = App.Rotation(V(0, 1, 0), 90)
        return obj

    def torus(self, name, major, minor, x, y, z):
        obj = self.feature("Part::Torus", name)
        set_property(obj, "Radius1", major)
        set_property(obj, "Radius2", minor)
        location(obj, x, y, z)
        obj.Placement.Rotation = App.Rotation(V(0, 1, 0), 90)
        return obj

    def make_curbs(self):
        deck_edge = "(Dims.BodyWidth - 1.10) * 0.5 mm"
        for tag, y in (("L", f"-({deck_edge}) + SKA.CurbInset"),
                       ("R", f"({deck_edge}) - SKA.CurbInset - SKA.CurbWidth")):
            x = "-SKA.CurbLength/2"
            foot = self.box(f"SKACurbFoot{tag}", "SKA.CurbLength", "SKA.CurbWidth", 0.28, x, y, DECK_TOP)
            web = self.box(f"SKACurbWeb{tag}", "SKA.CurbLength", 0.57, "SKA.CurbHeight - 0.18 mm",
                           x, f"({y}) + (SKA.CurbWidth - 0.57 mm)/2", f"{DECK_TOP} + 0.18 mm")
            curb = self.fused(f"SKACurbRail{tag}", [foot, web])
            self.component(curb, f"Steel curb rail {tag}", "curbs", "Resin", IRON, (0, 0, 13))

    def bay_openings(self):
        strips = (("L", "-14.93 mm", "SKA.BayOuterWidth"),
                  ("M", "-SKA.BayInnerWidth/2", "SKA.BayInnerWidth"),
                  ("R", "14.93 mm - SKA.BayOuterWidth", "SKA.BayOuterWidth"))
        for tag, y, width in strips:
            for i in range(-6, 7):
                yield self.box(f"SKABay{tag}{i+6:02}", "SKA.BayLength", width,
                               "Dims.DeckThick * 1 mm + 0.20 mm",
                               f"{i} * SKA.BayPitch - SKA.BayLength/2", y,
                               f"{DECK_TOP} - Dims.DeckThick * 1 mm - 0.04 mm")

    def spring_housings(self):
        """Near-side bodies remain visible beneath the conversion curb."""
        for tag, side, centres in (
            ("L", -1, (-56.72, -41.42, -28.58, -8.83, 10.75, 27.59, 40.43, 56.23)),
            ("R", 1, (-56.23, -40.43, -27.59, -10.75, 8.83, 28.58, 41.42, 56.72)),
        ):
            for i, x in enumerate(centres, 1):
                name = f"SKARemnant{tag}{i}"
                mount_y = -16.25 if side < 0 else 15.16
                mount = self.box(name + "Mount", 3.90, 1.09, 0.41, x - 1.95, mount_y, f"{DECK_TOP} - 1.74 mm")
                body = self.axial_cylinder(name + "Housing", 0.90, 3.44, x - 1.72,
                                           side * 15.79, f"{DECK_TOP} - 1.86 mm")
                ends = [self.axial_cylinder(name + f"Collar{j}", 1.01, 0.41, x + offset,
                                            side * 15.79, f"{DECK_TOP} - 1.86 mm")
                        for j, offset in enumerate((-1.63, 1.22))]
                yield self.fused(name, [mount, body, *ends])

    def make_saddle(self, tag, side):
        inner = "SKA.SaddleInset"
        y = f"-({inner} + SKA.SaddleWidth)" if side < 0 else inner
        base = self.box(f"SKASaddleBlank{tag}", "SKA.SaddleLength", "SKA.SaddleWidth", "SKA.SaddleHeight",
                        "-SKA.SaddleLength/2", y, DECK_TOP)
        sag = self.axial_cylinder(f"SKASaddleProfile{tag}", "SKA.CoilDiameter", "SKA.SaddleLength + 0.4 mm",
                                 "-SKA.SaddleLength/2 - 0.2 mm", 0, f"{DECK_TOP} + SKA.CoilCentreHeight")
        key_y = f"{side} * SKA.KeyOffset"
        seats, keys = [], []
        for i, x in enumerate(("-0.38 * SKA.SaddleLength", "0 mm", "0.38 * SKA.SaddleLength")):
            seats.append(self.key(f"SKASaddleSeat{tag}{i}", x, key_y, DECK_TOP, True))
            keys.append(self.key(f"SKASaddleKey{tag}{i}", x, key_y, DECK_TOP, False))
        timber = self.fused(f"SKASaddleTimber{tag}", [base, *keys])
        seat_z = f"{DECK_TOP} + SKA.LocatorLevel"
        hole = self.pin(f"SKALocatorSeat{tag}", f"{side} * SKA.LocatorStation", f"{side} * SKA.LocatorY",
                        seat_z, True)
        # Pierce through the curved face while keeping the blind floor at its designed depth.
        hole.setExpression("Height", "SKA.LocatorDepth + SKA.LocatorBottom + 0.90 mm")
        tools = [sag, hole]
        visible_joint_x = (-21.8, 25.6) if side < 0 else (-27.6, 19.3)
        for i, x in enumerate(visible_joint_x):
            tools.append(self.box(f"SKATimberJoint{tag}{i}", 0.18, "SKA.SaddleWidth",
                                  "SKA.SaddleHeight - 0.40 mm", x, y, f"{DECK_TOP} + 0.54 mm"))
            for j, dx in enumerate((-1.28, 1.25)):
                tools.append(self.cylinder(f"SKATimberFix{tag}{i}{j}", 0.46, 0.32, x + dx,
                                           f"{side} * (SKA.SaddleInset + SKA.SaddleWidth - 0.90 mm)",
                                           f"{DECK_TOP} + SKA.SaddleHeight - 0.25 mm"))
        saddle = self.cut(f"SKASaddle{tag}", timber, tools)
        self.component(saddle, f"Longitudinal timber saddle {tag}", "saddles", "Resin", TIMBER, (0, 0, 20))
        return seats

    def coil(self, tag, x):
        z = f"{DECK_TOP} + SKA.CoilCentreHeight"
        start = f"({x}) - SKA.CoilWidth/2"
        skin = self.axial_cylinder(f"SKACoilOuter{tag}", "SKA.CoilDiameter - 0.44 mm", "SKA.CoilWidth",
                                   start, 0, z)
        eye = self.axial_cylinder(f"SKACoilBore{tag}", "SKA.CoilEye", "SKA.CoilWidth + 0.3 mm",
                                  f"({start}) - 0.15 mm", 0, z)
        bundle = self.cut(f"SKACoilCore{tag}", skin, [eye])
        strands = [self.torus(f"SKACoilRim{tag}{i}", "SKA.CoilDiameter/2 - 0.34 mm", 0.34,
                              f"({start}) + 0.38 mm + {i}/6 * (SKA.CoilWidth - 0.76 mm)", 0, z)
                   for i in range(7)]
        cap = [self.torus(f"SKACoilFace{tag}{j}{i}",
                          f"SKA.CoilEye/2 + 0.52 mm + {i}/3 * ((SKA.CoilDiameter - SKA.CoilEye)/2 - 1.10 mm)",
                          0.23, f"({x}) + {side} * (SKA.CoilWidth/2 - 0.12 mm)", 0, z)
               for j, side in enumerate((-1, 1)) for i in range(4)]
        return self.fused(f"SKACoil{tag}", [bundle, *strands, *cap])

    def fit_coupons(self):
        for title, is_saddle in (("Saddle", True), ("Locator", False)):
            block = self.box(f"SKA{title}CouponBlank", 7, 6, 2, -3.5, -3, 0)
            grip = self.box(f"SKA{title}CouponGrip", 4, 4, 1, -2, -2, 2)
            make = self.key if is_saddle else self.pin
            seat = make(f"SKA{title}CouponTool", "0 mm", "0 mm", "2 mm", True)
            plug = make(f"SKA{title}CouponPlug", "0 mm", "0 mm", "2 mm", False)
            self.component(self.cut(f"SKA{title}CouponSeat", block, [seat]), f"{title} seat fit coupon",
                           "coupon", "Resin", DECK)
            self.component(self.fused(f"SKA{title}CouponKey", [grip, plug]), f"{title} key fit coupon",
                           "coupon", "Resin", TIMBER, orient=(180, 0, 0))

    def make_conversion(self):
        self.make_curbs()
        rebates = [*self.doc.DeckRebatesTools.Shapes, *self.bay_openings()]
        for tag, side in (("L", -1), ("R", 1)):
            rebates.extend(self.make_saddle(tag, side))
        self.doc.DeckRebatesTools.Shapes = rebates
        chassis = self.doc.DeckSolebarAssembly
        chassis.Base = self.fused("SKADeckWithRemnants", [chassis.Base, *self.spring_housings()])

        # The exact dated view shows an empty wagon. The optional load is based on the
        # later photographed rod-coil orientation, with model-specific hidden joiners.
        coils = [self.coil(f"{tag}{i}", f"{side} * ({i + 0.5} * SKA.CoilPitch + SKA.CoilGroupShift)")
                 for tag, side in (("L", -1), ("R", 1)) for i in range(5)]
        z = f"{DECK_TOP} + SKA.CoilCentreHeight - SKA.CoilDiameter/2 + 1.05 mm"
        carrier = [self.box(f"SKALoadRunner{i}", "9 * SKA.CoilPitch + 2 * SKA.CoilGroupShift + 2 mm",
                            0.80, 0.92, "-4.5 * SKA.CoilPitch - SKA.CoilGroupShift - 1 mm", y, z)
                   for i, y in enumerate((-1.80, 1.00))]
        for tag, side in (("L", -1), ("R", 1)):
            z = f"{DECK_TOP} + SKA.LocatorLevel"
            peg = self.pin(f"SKALoadPin{tag}", f"{side} * SKA.LocatorStation", f"{side} * SKA.LocatorY", z, False)
            peg.setExpression("Height", "SKA.LocatorDepth + 0.78 mm")
            carrier.append(peg)
        load = self.fused("SKALoadUnit", [*coils, *carrier])
        self.component(load, "Representative rod coils | one lift-out unit", "load", "Resin", STEEL,
                       (0, 0, 36), (12, 0, 0))
        self.rows[-1].update(linear_deflection_mm=0.018, angular_deflection_deg=12,
                             scene_deflection_mm=0.031)
        self.fit_coupons()
        add_markings(self)

    def finish(self):
        self.make_conversion()
        self.doc.recompute()


def presentation(model):
    document = model.doc
    for name in ("Features", "Components", "Coupons", "Hardware", "Exploded", "Loaded"):
        group = document.getObject(name)
        group.Visibility = False
        for obj in group.Group:
            obj.Visibility = False
    for part in model.rows:
        obj = document.getObject(part["object"])
        obj.Visibility = False
        view = obj.ViewObject
        view.ShapeColor = tuple(part["colour"])
        view.LineColor = (0.105, 0.083, 0.071)
        view.Deviation = 0.01
        view.AngularDeflection = 5
        for i, name in enumerate(model.links[obj.Name]):
            link = document.getObject(name)
            link.Visibility = i == 0 and part["assembly"] and part["scene"]
    import FreeCADGui as Gui
    view = Gui.activeDocument().activeView()
    view.setCameraOrientation(App.Rotation(V(0, 0, 1), -30).multiply(App.Rotation(V(1, 0, 0), 64)).Q)
    view.fitAll()


def build(output, donor, with_gui=False):
    if with_gui:
        import FreeCADGui as Gui
        Gui.showMainWindow()
        Gui.getMainWindow().hide()
    model = Conversion(donor)
    model.finish()
    (output / "verification").mkdir(parents=True, exist_ok=True)
    audit = {"donor_sha256": SPA_HASH, "removed_final_definitions": model.removals,
             "retained_donor_definitions": [row["object"] for row in model.rows if not row["object"].startswith("SKA")],
             "modified_donor_parts": ["DeckSolebarAssembly"],
             "removed_interface_tools": model.removed_rebates,
             "scale": 76.2, "freecad": ".".join(App.Version()[:3])}
    (output / "verification" / "donor_conversion.json").write_text(json.dumps(audit, indent=2) + "\n")
    for row in model.rows:
        obj = model.doc.getObject(row["object"])
        shape = obj.Shape
        if shape.isNull() or not shape.isValid() or (row["material"] in ("Resin", "FDM") and len(shape.Solids) != 1):
            raise RuntimeError(f"{obj.Name} invalid for release: {len(shape.Solids)} solids")
    if with_gui:
        presentation(model)
    master = output / "cad" / "BR_SKA_R01.FCStd"
    master.parent.mkdir(parents=True, exist_ok=True)
    model.doc.recompute()
    model.doc.saveAs(str(master))
    source = output / "source"
    source.mkdir(parents=True, exist_ok=True)
    (source / "export_inputs.json").write_text(json.dumps({
        "master": "cad/BR_SKA_R01.FCStd", "parts": model.rows,
    }, indent=2) + "\n")
    print(f"{master}: {len(model.rows)} component definitions, FreeCAD {'.'.join(App.Version()[:3])}", flush=True)
    App.closeDocument(model.doc.Name)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path)
    parser.add_argument("--donor", type=Path, default=SOURCE / "SPA_R01_Donor.FCStd")
    parser.add_argument("--gui", action="store_true")
    args = parser.parse_args()
    build(args.output.resolve(), args.donor.resolve(), args.gui)
    if args.gui and os.environ.get("QT_QPA_PLATFORM") == "offscreen":
        # FreeCADGui's offscreen Qt teardown needs an active OpenGL context.
        # The saved and closed document has already flushed all output.
        os._exit(0)
