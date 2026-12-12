"""Convert the verified SPA R01 native document to the SDA R01 release."""
import argparse
from hashlib import sha256
import json
import os
from pathlib import Path
import re

import FreeCAD as App
import Part

from sda_markings import add_markings

V = App.Vector
SOURCE = Path(__file__).resolve().parent
SPA_HASH = "c8ccf385ea514bd70ee6b80444c250650df4e2b2186fd5860524b512d660f95d"
RED = (0.39, 0.145, 0.100)
IRON = (0.225, 0.153, 0.122)
DECK = (0.28, 0.199, 0.146)
TIMBER = (0.34, 0.253, 0.161)
STEEL = (0.286, 0.302, 0.322)

# SD001A uses prototype millimetres. Physical allowances are model millimetres.
PARAMETERS = [
    ("OuterStation", "=3335 mm / Dims.Scale", "Centre to each outer bolster; BR SD001A"),
    ("BolsterSpan", "=2380 mm / Dims.Scale", "Overall width over bolster; BR SD001A"),
    ("StanchionTop", "=2464 mm / Dims.Scale", "Rail top to post crown; BR SD001A"),
    ("OuterSocketY", "=1105 mm / Dims.Scale", "Nominal outer socket offset; See evidence register"),
    ("Clear1", "=736 mm / Dims.Scale", "Stanchion clear gap, option 1; BR SD001A"),
    ("Clear2", "=1218 mm / Dims.Scale", "Stanchion clear gap, option 2; BR SD001A"),
    ("Clear3", "=1574 mm / Dims.Scale", "Stanchion clear gap, option 3; BR SD001A"),
    ("Clear4", "=1930 mm / Dims.Scale", "Stanchion clear gap, option 4; BR SD001A"),
    ("Clear5", "=2286 mm / Dims.Scale", "Stanchion clear gap, option 5; BR SD001A"),
    ("StationA", "=-B2", "Bolster A station"),
    ("StationM", "0 mm", "Centre bolster station"),
    ("StationB", "=B2", "Bolster B station"),
    ("BolsterWidth", "4.10 mm", "Fore-aft BDA-derived timber width"),
    ("BolsterRise", "2.65 mm", "Bolster top above floor; inferred SDA mounting detail"),
    ("CoreRise", "1.07 mm", "Visible timber cap thickness; inferred"),
    ("KeyX", "2.15 mm", "Bolster key fore-aft width"),
    ("KeyY", "3.00 mm", "Bolster key transverse width"),
    ("KeySpan", "9.80 mm", "Key centre each side of bolster centre"),
    ("KeyDepth", "0.75 mm", "Key insertion height"),
    ("KeyClear", "0.20 mm", "Total key clearance on each axis"),
    ("KeyBottom", "0.10 mm", "Extra depth under the key"),
    ("SocketDia", "0.95 mm", "Post peg diameter, BDA engineering baseline"),
    ("SocketClear", "0.17 mm", "Total diametral socket clearance"),
    ("PostDepth", "1.18 mm", "Post insertion depth below ferrule seat"),
    ("PostThickness", "0.84 mm", "BDA-derived upright transverse thickness"),
    ("PostSeat", "0.19 mm", "Ferrule rise above timber; BDA baseline"),
    ("PostA1Y", "=-B5", "Post A1 socket; use the socket schedule"),
    ("PostA2Y", "=B5", "Post A2 socket; use the socket schedule"),
    ("PostM1Y", "=-B5", "Post M1 socket; use the socket schedule"),
    ("PostM2Y", "=B5", "Post M2 socket; use the socket schedule"),
    ("PostB1Y", "=-B5", "Post B1 socket; use the socket schedule"),
    ("PostB2Y", "=B5", "Post B2 socket; use the socket schedule"),
    ("PostA1Offset", "=-(B10+B26)/2+B5", "Upright lateral offset from peg; set to zero at an inner socket"),
    ("PostA2Offset", "=(B10+B26)/2-B5", "Upright lateral offset from peg; set to zero at an inner socket"),
    ("PostM1Offset", "=B34", "Upright lateral offset from peg; set to zero at an inner socket"),
    ("PostM2Offset", "=B35", "Upright lateral offset from peg; set to zero at an inner socket"),
    ("PostB1Offset", "=B34", "Upright lateral offset from peg; set to zero at an inner socket"),
    ("PostB2Offset", "=B35", "Upright lateral offset from peg; set to zero at an inner socket"),
    ("LoadLength", "112 mm", "Representative steel slab length"),
    ("LoadWidth", "24.0 mm", "Representative steel slab width"),
    ("SlabThickness", "1.10 mm", "Thickness of each slab in the representative stack"),
    ("PackHeight", "0.50 mm", "Timber packing above bolster top"),
    ("LocatorY", "2.70 mm", "Load locator offset each side of centreline"),
    ("LocatorDia", "0.95 mm", "Load locator diameter"),
    ("LocatorClear", "0.25 mm", "Total diametral load-locator clearance"),
    ("LocatorDepth", "0.86 mm", "Load locator depth below bolster top"),
    ("LocatorBottom", "0.14 mm", "Extra depth below load locator"),
]

REMOVE = re.compile(r"^(Dropside|DividingPost|DeckPlug|DoorSpring|DoorLash|markings|badge|DeckCrossBatten|"
                    r"ChequerPlateSurface|PlateLoad|CouponPegSeat|CouponLoadPeg|CouponDoor)")
DECK_TOP = "(Dims.FloorTop * 1 mm)"
BOLSTER_TOP = DECK_TOP + " + SDA.BolsterRise"
POST_Z = BOLSTER_TOP + " + SDA.PostSeat"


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
        self.doc.Label = "BR SDA R01 | 460920 | Rotherham 26 February 1989"
        self.doc.Comment = "SD001A Issue 1, OO 1:76.2. Independent SPA R01 conversion. Physical trials NOT RUN."
        self.features = self.doc.getObject("Features")
        self.components = self.doc.getObject("Components")
        self.assembly = self.doc.getObject("Assembled")
        self.loaded = self.doc.getObject("Loaded")
        self.exploded = self.doc.getObject("Exploded")
        self.coupons = self.doc.getObject("Coupons")
        self.sheet = self.doc.addObject("Spreadsheet::Sheet", "SDA")
        self.stanchions = self.doc.addObject("App::DocumentObjectGroup", "Stanchions")
        self.stanchions.Label = "Removable stanchions | on by default"
        self.assembly.Label = "Assembled | empty 460920"
        self.loaded.Label = "Optional load | lift-out slabs"
        self.exploded.Label = "Exploded | hide assembled wagon first"
        self.doc.Dims.Label = "SPA donor chassis datums | OO millimetres"
        self.features.Label = "Native construction | SPA and SDA features"
        self.rows = []
        self.links = {}
        self.make_sheet()
        self.retain_spa()

    def make_sheet(self):
        for col, width in (("A", 167), ("B", 120), ("C", 430)):
            self.sheet.setColumnWidth(col, width)
        self.sheet.set("A1", "SDA parameter")
        self.sheet.set("B1", "OO value")
        self.sheet.set("C1", "Meaning")
        self.sheet.setStyle("A1:C1", "bold", "add")
        self.sheet.Label = "SDA conversion dimensions | edit yellow cells"
        for row, (name, value, meaning) in enumerate(PARAMETERS, 2):
            self.sheet.set(f"A{row}", name)
            self.sheet.set(f"B{row}", value)
            self.sheet.setAlias(f"B{row}", name)
            self.sheet.set(f"C{row}", meaning)
            self.sheet.setBackground(f"B{row}", (0.84, 0.93, 0.86) if row <= 10 else (1.0, 0.93, 0.72))
        # Retain the inherited dimension aliases so every remaining expression resolves.
        for name in ("DoorTop", "DoorWall", "LoadPinDia", "LoadClearance", "LoadPinX",
                     "DoorJointClearance", "RailGap", "DoorCentreSpan", "LoadSeatDepth"):
            address = self.doc.Dims.getCellFromAlias(name)
            if address:
                row = address[1:]
                self.doc.Dims.set(f"C{row}", "SPA donor legacy datum; unused in the SDA conversion")

    def retain_spa(self):
        prior = json.loads((SOURCE / "spa_donor_manifest.json").read_text())
        rebates = self.doc.DeckRebatesTools
        rebates.Shapes = [obj for obj in rebates.Shapes if obj.Name.startswith("EndTabSocket")]
        used = {"Dims"}
        pending = []
        for part in prior:
            name = part["name"]
            if REMOVE.match(name):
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
        self.doc.DeckSolebarAssembly.Label = "SPA deck and solebars | SDA bolster seats"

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
            object=obj.Name, slug=slug(obj.Name.removeprefix("SDA")), label=obj.Label,
            material=material, assembly=group not in ("coupon", "load"), load=is_load,
            orientation_deg=orient, colour=colour, explode_mm=explode, group="stanchions" if group == "stanchions" else group,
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
            assembly = {"load": self.loaded, "stanchions": self.stanchions}.get(group, self.assembly)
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

    def key(self, name, x, y, z, *, socket=False):
        allowance = " + SDA.KeyClear" if socket else ""
        depth = " + SDA.KeyBottom" if socket else ""
        return self.box(
            name, f"SDA.KeyX{allowance}", f"SDA.KeyY{allowance}", "SDA.KeyDepth" + depth + " + 0.06 mm",
            f"({x}) - (SDA.KeyX{allowance}) / 2", f"({y}) - (SDA.KeyY{allowance}) / 2",
            f"({z}) - (SDA.KeyDepth{depth})",
        )

    @staticmethod
    def socket_locations():
        inner = [f"(SDA.Clear{n} + SDA.PostThickness) / 2" for n in range(1, 5)]
        return ["0 mm", *(f"{side} * ({place})" for side in (-1, 1)
                          for place in [*inner, "SDA.OuterSocketY"])]

    def bolster(self, tag, x, locator_y):
        base = self.box(f"SDAMountFlange{tag}", 3.30, "SDA.BolsterSpan - 0.5 mm", 0.42,
                        offset(x, -1.65), "-(SDA.BolsterSpan - 0.5 mm)/2", DECK_TOP)
        web = self.box(f"SDAMountWeb{tag}", 2.20, "SDA.BolsterSpan - 0.74 mm",
                       "SDA.BolsterRise - SDA.CoreRise + 0.05 mm",
                       offset(x, -1.10), "-(SDA.BolsterSpan - 0.74 mm)/2", DECK_TOP)
        cap = self.box(f"SDATimberCap{tag}", "SDA.BolsterWidth", "SDA.BolsterSpan",
                       "SDA.CoreRise", f"{x} - SDA.BolsterWidth/2", "-SDA.BolsterSpan/2",
                       BOLSTER_TOP + " - SDA.CoreRise")
        fittings = [base, web, cap]
        rebate_tools = []
        for i, side in enumerate((-1, 1)):
            y = f"{side} * SDA.KeySpan"
            fittings.append(self.key(f"SDABolsterKey{tag}{i}", x, y, DECK_TOP))
            rebate_tools.append(self.key(f"SDABolsterSeat{tag}{i}", x, y, DECK_TOP, socket=True))
        holes = []
        for i, y in enumerate(self.socket_locations()):
            fittings.append(self.cylinder(f"SDAFerrule{tag}{i}", 1.60, "SDA.PostSeat + 0.12 mm",
                                          x, y, BOLSTER_TOP + " - 0.12 mm"))
            holes.append(self.cylinder(f"SDASocket{tag}{i}", "SDA.SocketDia + SDA.SocketClear",
                                       "SDA.PostDepth + 0.18 mm", x, y, POST_Z + " - SDA.PostDepth - 0.10 mm"))
        # BDA fastener pattern, brought inside the shortened transverse timber.
        for i, side in enumerate((-1, 1)):
            for j, dx in enumerate((-1.46, 1.46)):
                for k, inset in enumerate((1.10, 3.35)):
                    fittings.append(self.cylinder(f"SDABolt{tag}{i}{j}{k}", 0.30, 0.11,
                                                  offset(x, dx), f"{side} * (SDA.BolsterSpan/2 - {inset} mm)",
                                                  BOLSTER_TOP + " - 0.02 mm"))
        if locator_y:
            holes.append(self.locator(f"SDALoadSocket{tag}", x, locator_y, BOLSTER_TOP, socket=True))
        part = self.cut(f"SDABolster{tag}", self.fused(f"SDABolsterBlank{tag}", fittings), holes)
        self.component(part, f"Reclaimed BDA-style bolster {tag}", "bolsters", "Resin",
                       TIMBER, (0, 0, 9), (28, 0, 0))
        return rebate_tools

    def post(self, tag, x):
        y = f"SDA.Post{tag}Y"
        transverse = f"({y} + SDA.Post{tag}Offset)"
        toe_y = f"({y} + SDA.Post{tag}Offset / 2)"
        peg = self.cylinder(f"SDAPostPeg{tag}", "SDA.SocketDia", "SDA.PostDepth + 0.09 mm",
                            x, y, POST_Z + " - SDA.PostDepth")
        # The widened foot joins the peg and the offset BDA-style upright.
        foot = self.box(f"SDAPostFoot{tag}", 1.50, f"1.18 mm + abs(SDA.Post{tag}Offset)", 0.34,
                        offset(x, -0.75),
                        f"{toe_y} - (1.18 mm + abs(SDA.Post{tag}Offset))/2", POST_Z)
        stem = self.box(f"SDAPostStem{tag}", 1.34, "SDA.PostThickness",
                        f"SDA.StanchionTop - ({POST_Z}) - 0.39 mm",
                        offset(x, -0.67), f"{transverse} - SDA.PostThickness/2", POST_Z + " + 0.28 mm")
        tip = self.feature("Part::Wedge", f"SDAPostTaper{tag}")
        for key, value in {
            "Xmin": -0.67, "Xmax": 0.67, "X2min": -0.44, "X2max": 0.44,
            "Ymin": 0, "Ymax": 0.41, "Zmin": "-SDA.PostThickness/2", "Zmax": "SDA.PostThickness/2",
            "Z2min": "-SDA.PostThickness/2", "Z2max": "SDA.PostThickness/2",
        }.items():
            set_property(tip, key, value)
        tip.Placement = App.Placement(V(), App.Rotation(V(1, 0, 0), 90))
        for axis, value in zip("xyz", (x, transverse, f"SDA.StanchionTop - 0.41 mm")):
            tip.setExpression(f"Placement.Base.{axis}", value)
        part = self.fused(f"SDAStanchion{tag}", [peg, foot, stem, tip])
        self.component(part, f"Removable stanchion {tag}", "stanchions", "Resin", IRON,
                       (0, -6 if tag.endswith("1") else 6, 16), (0, 25, 0))

    def locator(self, name, x, y, z, *, socket=False):
        clearance = " + SDA.LocatorClear" if socket else ""
        bottom = " + SDA.LocatorBottom" if socket else ""
        return self.cylinder(name, f"SDA.LocatorDia{clearance}", f"SDA.LocatorDepth{bottom} + 0.08 mm",
                             x, y, f"({z}) - (SDA.LocatorDepth{bottom})")

    def deck_edge(self):
        # The diagram and the near side in the photograph show regular low projections.
        # Heights, shoulders and opposite-side replication are inferred.
        positions = (-62.3, -56.6, -51.8, -34.1, -28.9, -23.1, -15.7, -10.0,
                     -3.2, 3.2, 9.4, 15.3, 20.7, 25.8, 31.4, 36.9, 46.5, 53.2, 58.8, 63.4)
        plate = self.doc.ChassisBlank
        fixtures = list(plate.Shapes)
        for side in (-1, 1):
            for index, x in enumerate(positions):
                tall = index in (2, 6, 12, 17)
                y = ("-(Dims.BodyWidth - 1.10) * 0.5 mm + 0.10 mm" if side < 0
                     else "(Dims.BodyWidth - 1.10) * 0.5 mm - 1.04 mm")
                fixtures.append(self.box(f"SDAEdgeStub{side+1}_{index}", 1.45 if tall else 1.08,
                                         0.94, 0.79 if tall else 0.48, x - 0.60, y,
                                         DECK_TOP + " - 0.09 mm"))
        plate.Shapes = fixtures

    def load(self):
        pieces = []
        edge_finish = []
        for tag, x, y in (("A", "SDA.StationA", "-SDA.LocatorY"),
                          ("M", "SDA.StationM", None), ("B", "SDA.StationB", "SDA.LocatorY")):
            packing = self.box(f"SDAPackingBlank{tag}", 2.10, "SDA.LoadWidth",
                               "SDA.PackHeight + 0.02 mm", offset(x, -1.05), "-SDA.LoadWidth/2",
                               BOLSTER_TOP)
            relief = [self.cylinder(f"SDAPackingRelief{tag}{index}", 1.80, "SDA.PostSeat + 0.14 mm",
                                    x, position, BOLSTER_TOP + " - 0.04 mm")
                      for index, position in enumerate(self.socket_locations())]
            pieces.append(self.cut(f"SDAPacking{tag}", packing, relief))
            if y:
                pieces.append(self.locator(f"SDALoadPin{tag}", x, y, BOLSTER_TOP))
        for index, shorten in enumerate((0, 1.1, 2.8)):
            width = f"SDA.LoadWidth - {index * 0.28} mm"
            length = f"SDA.LoadLength - {shorten} mm"
            x = f"-({length})/2 + {index * 0.2} mm"
            z = BOLSTER_TOP + f" + SDA.PackHeight + {index} * (SDA.SlabThickness - 0.10 mm)"
            pieces.append(self.box(f"SDASteelSlab{index+1}", length, width, "SDA.SlabThickness",
                                   x, f"(-({width})/2)", z))
            if index > 0:
                for j, y in enumerate((f"-({width})/2 - 0.014 mm", f"({width})/2 - 0.002 mm")):
                    edge_finish.append(self.box(f"SDAUpperSlabEdge{index}_{j}", length, 0.016,
                                                "SDA.SlabThickness - 0.11 mm", x, y, z))
        # Low ribs give each casting layer a distinct edge while keeping one lift-out print.
        for i, x in enumerate((-30, 33)):
            pieces.append(self.box(f"SDASlabBand{i}", 0.36, "SDA.LoadWidth - 0.32 mm", 0.22, x,
                                   "-(SDA.LoadWidth - 0.32 mm)/2",
                                   BOLSTER_TOP + " + SDA.PackHeight + 3*SDA.SlabThickness - 0.23 mm"))
        self.component(self.fused("SDALoadUnit", pieces), "Representative slab stack and packing",
                       "load", "Resin", STEEL, (0, 0, 47), (12, 0, 0))
        finish = self.feature("Part::Compound", "SDAUpperSlabFinish")
        finish.Links = edge_finish
        self.component(finish, "Pale upper slab faces | painting reference", "load", "Display",
                       (0.50, 0.434, 0.32), (0, 0, 47), step=False)

    def fit_coupons(self):
        for name, kind, caption in (
            ("BolsterSeat", "key", "Bolster seat trial"),
            ("Socket", "post", "Stanchion socket trial"),
            ("Locator", "locator", "Load locator trial"),
        ):
            base = self.box(f"SDA{name}CouponBlank", 7, 6, 2, -3.5, -3, 0)
            cap = self.box(f"SDA{name}CouponGrip", 4, 4, 1, -2, -2, 2)
            if kind == "key":
                tool = self.key(f"SDA{name}CouponSocket", "0 mm", "0 mm", "2 mm", socket=True)
                peg = self.key("SDAKeyCouponPeg", "0 mm", "0 mm", "2 mm")
                mate = "Key"
            elif kind == "post":
                tool = self.cylinder("SDAPostCouponSocket", "SDA.SocketDia + SDA.SocketClear",
                                     "SDA.PostDepth + 0.18 mm", 0, 0, "1.90 mm - SDA.PostDepth")
                peg = self.cylinder("SDAPostCouponPeg", "SDA.SocketDia", "SDA.PostDepth + 0.09 mm",
                                    0, 0, "2 mm - SDA.PostDepth")
                mate = "Post"
            else:
                tool = self.locator("SDALocatorCouponSocket", "0 mm", "0 mm", "2 mm", socket=True)
                peg = self.locator("SDAPinCouponPeg", "0 mm", "0 mm", "2 mm")
                mate = "Pin"
            self.component(self.cut(f"SDA{name}Coupon", base, [tool]), caption + " | seat",
                           "coupon", "Resin", DECK)
            self.component(self.fused(f"SDA{mate}Coupon", [cap, peg]), caption + " | key",
                           "coupon", "Resin", TIMBER, orient=(180, 0, 0))

    def finish(self):
        rebates = list(self.doc.DeckRebatesTools.Shapes)
        for tag, y in (("A", "-SDA.LocatorY"), ("M", None), ("B", "SDA.LocatorY")):
            x = f"SDA.Station{tag}"
            rebates.extend(self.bolster(tag, x, y))
            for index in (1, 2):
                self.post(f"{tag}{index}", x)
        self.doc.DeckRebatesTools.Shapes = rebates
        self.deck_edge()
        self.load()
        self.fit_coupons()
        add_markings(self)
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
    for row in model.rows:
        obj = model.doc.getObject(row["object"])
        shape = obj.Shape
        if shape.isNull() or not shape.isValid() or (row["material"] in ("Resin", "FDM") and len(shape.Solids) != 1):
            raise RuntimeError(f"{obj.Name} invalid for release: {len(shape.Solids)} solids")
    if with_gui:
        presentation(model)
    master = output / "cad" / "BR_SDA_R01.FCStd"
    master.parent.mkdir(parents=True, exist_ok=True)
    model.doc.recompute()
    model.doc.saveAs(str(master))
    source = output / "source"
    source.mkdir(parents=True, exist_ok=True)
    (source / "export_inputs.json").write_text(json.dumps({
        "master": "cad/BR_SDA_R01.FCStd", "parts": model.rows,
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
