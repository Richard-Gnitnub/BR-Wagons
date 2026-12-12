"""Build ZCA Seahare 460165 R01 from the retained native ZAA Pike R02 master."""

import argparse
import hashlib
import json
from pathlib import Path
from tempfile import TemporaryDirectory
from uuid import NAMESPACE_URL, uuid5

import FreeCAD as App

DONOR_SHA = "057436034b85172f30dc504041c9aeb345c5ab697e5cd2e44efd2ee60f4a89e5"
DONOR_CENSUS_SHA = "90cac4ae0de359fa8ae0bb055f2c004b9537f8d3484098414f1ee119416ce0ce"
IDENTITY = "BR-WAGONS-ZCA_SEAHARE"
DOCUMENT_UID = str(uuid5(NAMESPACE_URL, "urn:br-wagons:ZCA_SEAHARE:R01"))
LABEL = "BR_ZCA_Seahare_R01"
STATES = {
    "Fitted": "460165 | fixed sides fitted",
    "Exploded": "Exploded assembly | fixed-side print parts",
    "Fit_Coupons": "Retained running and buffer fit coupons",
}
OLD_STATES = ("Empty", "Ballast", "Spoil", "Sleepers", "Exploded", "Fit_Coupons")
SIDE_OPERANDS = {
    side: tuple(f"Dropside{side}{index}" for index in (1, 2, 3))
    + tuple(f"DividingPost{side}{index}" for index in (1, 2))
    for side in ("L", "R")
}
INHERITED_TO_REMOVE = {
    "BallastFormer", "SpoilFormer", "SleeperLoad", "CouponDoorFoot", "CouponDoorSeat",
    "DeckCrossBattenA", "DeckCrossBattenB", "ChequerPlateSurface",
}
AXES = ("XMin", "YMin", "ZMin", "XMax", "YMax", "ZMax")
ALIASES = {
    "SeamDepth": "seam_depth_mm",
    "SeamLap": "seam_lap_mm",
    "SeamInset": "seam_inner_offset_mm",
    "SeamTopClear": "seam_top_clearance_mm",
    "CheekProjection": "cheek_projection_mm",
    "CheekWidth": "cheek_width_mm",
    "CheekInset": "cheek_inset_mm",
    "CheekFootClear": "cheek_foot_clearance_mm",
    "CheekTopClear": "cheek_top_clearance_mm",
    "RibWidth": "rib_width_mm",
    "RibProjection": "rib_projection_mm",
    "RibFootClear": "rib_foot_clearance_mm",
    "RibTopClear": "rib_top_clearance_mm",
    "CapHeight": "cap_height_mm",
    "CapWidth": "cap_width_mm",
    "CapInset": "cap_inset_mm",
    "CapEngagement": "cap_engagement_mm",
    "CapEndRelief": "cap_end_relief_mm",
    "CapReturnWidth": "cap_return_width_mm",
    "CapReturnDepth": "cap_return_depth_mm",
    "SeatPostClear": "seat_post_clearance_mm",
    "SeatEndSetback": "seat_end_setback_mm",
    "SeatLashClear": "seat_lash_clearance_mm",
}


def require(condition, message):
    if not condition:
        raise ValueError(message)


def sha256(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def read_json(path):
    return json.loads(path.read_text(encoding="utf-8"))


def signature(shape):
    return {
        "solids": len(shape.Solids),
        "bounds_mm": [getattr(shape.BoundBox, axis) for axis in AXES],
        "volume_mm3": shape.Volume,
    }


def compare_geometry(before, after, label):
    require(before["solids"] == after["solids"], f"{label}: solid count changed")
    volume = abs(before["volume_mm3"] - after["volume_mm3"])
    bounds = max(abs(a - b) for a, b in zip(before["bounds_mm"], after["bounds_mm"], strict=True))
    require(volume <= 1e-5 and bounds <= 1e-6, f"{label}: geometry changed")
    return {"bounds_delta_mm": bounds, "volume_delta_mm3": volume}


def recompute(doc):
    doc.recompute()
    invalid = [part.Name for part in doc.Objects if {"Invalid", "Error", "Recompute"} & set(part.State)]
    require(not invalid, f"Failed recompute: {invalid}")


def retain_source_graph(doc, definitions, operand_names):
    """Remove predecessor alternatives while keeping each required native dependency."""
    pending = [doc.getObject(name) for name in (*definitions, *operand_names, "Dims")]
    keep = set()
    while pending:
        element = pending.pop()
        if element.Name not in keep:
            keep.add(element.Name)
            pending.extend(element.OutList)
    removable = {part.Name for part in doc.Features.Group if part.Name not in keep}
    removable.update(part.Name for part in doc.Objects if "ManufacturingProcess" in part.PropertiesList
                     and part.Name not in keep)
    removable.add("PikeDims")
    while removable:
        leaves = sorted(name for name in removable
                        if not any(part.Name in removable for part in doc.getObject(name).InList))
        require(leaves, "Retired Pike geometry contains a dependency cycle")
        for name in leaves:
            doc.removeObject(name)
            removable.remove(name)
    for name in operand_names:
        part = doc.getObject(name)
        doc.Components.removeObject(part)
        doc.Features.addObject(part)
        part.removeProperty("ManufacturingProcess")
        part.removeProperty("DesignGroup")
        part.Label = f"Retained Pike form | {name}"


def parameter_sheet(doc, design):
    sheet = doc.addObject("Spreadsheet::Sheet", "SeahareDims")
    sheet.Label = "Seahare fixed-side controls in OO model mm"
    sheet.set("A1", "Control")
    sheet.set("B1", "OO mm")
    sheet.setColumnWidth("A", 245)
    sheet.setColumnWidth("B", 130)
    for index, (alias, key) in enumerate(ALIASES.items(), 2):
        sheet.set(f"A{index}", alias)
        sheet.set(f"B{index}", str(design[key]))
        sheet.setAlias(f"B{index}", alias)
        sheet.setBackground(f"B{index}", (1, 0.93, 0.72))


def box(doc, name, sizes, position):
    shape = doc.addObject("Part::Box", name)
    doc.Features.addObject(shape)
    for field, expression in zip(("Length", "Width", "Height"), sizes, strict=True):
        shape.setExpression(field, expression)
    for axis, expression in zip("xyz", position, strict=True):
        shape.setExpression(f"Placement.Base.{axis}", expression)
    return shape


def join_stations(side):
    """Find the four gap centres from the retained editable panel and post faces."""
    chain = [f"Skin{side}1", f"PostWeb{side}1", f"Skin{side}2", f"PostWeb{side}2", f"Skin{side}3"]
    for left, right in zip(chain, chain[1:]):
        yield f"({left}.Placement.Base.x + {left}.Length + {right}.Placement.Base.x) / (2 mm)"


def seat_relief(doc, side, lower_y):
    sheet = "SeahareDims"
    below = "Dims.FloorTop - 2"
    cutters = []
    stop = f"Dims.BodyLength / 2 - {sheet}.SeatEndSetback"
    for end, x in (("A", f"-({stop}) - 10"), ("B", stop)):
        cutters.append(box(doc, f"SideEndRelief{side}{end}", ("10", "21", "20"),
                           (x, lower_y("0", "21"), below)))
    post_outer = f"Dims.BodyWidth / 2 - 0.55 + {sheet}.SeatPostClear"
    for index in (1, 2):
        post = f"PostWeb{side}{index}"
        station = f"({post}.Placement.Base.x + {post}.Length / 2) / (1 mm)"
        cutters.append(box(doc, f"SidePostFootRelief{side}{index}",
                           ("1.46", post_outer, f"2 + {sheet}.SeatPostClear"),
                           (f"({station}) - 0.73", lower_y("0", post_outer), below)))
    for index in (1, 2, 3):
        lash = doc.getObject(f"DoorLash{side}{index}").Shape.BoundBox
        outer = f"{max(abs(lash.YMin), abs(lash.YMax)):.8f} + {sheet}.SeatLashClear"
        x = f"{lash.XMin:.8f} - {sheet}.SeatLashClear"
        z = f"{lash.ZMax:.8f} - ({below}) + {sheet}.SeatLashClear"
        length = f"{lash.XLength:.8f} + 2 * {sheet}.SeatLashClear"
        cutters.append(box(doc, f"SideLashingRelief{side}{index}", (length, outer, z),
                           (x, lower_y("0", outer), below)))
    tool = doc.addObject("Part::Compound", f"SideSeatTool{side}")
    tool.Links = cutters
    doc.Features.addObject(tool)
    return tool


def build_fixed_side(doc, side):
    datum = "Dims.BodyWidth / 2"
    floor, top = "Dims.FloorTop", "Dims.DoorTop"
    sheet = "SeahareDims"

    def lower_y(inner, width):
        return inner if side == "R" else f"-({inner}) - ({width})"

    operands = [doc.getObject(name) for name in SIDE_OPERANDS[side]]
    web_length = f"Dims.DoorJointClearance + 2 * {sheet}.SeamLap"
    web_inner = f"{datum} - {sheet}.SeamInset"
    cheek_inner = f"{datum} - {sheet}.CheekInset"
    web_y = lower_y(web_inner, f"{sheet}.SeamDepth")
    cheek_y = lower_y(cheek_inner, f"{sheet}.CheekProjection")
    for index, station in enumerate(join_stations(side)):
        operands.append(box(doc, f"SeamWeb{side}{index}",
                            (web_length, f"{sheet}.SeamDepth", f"{top} - {floor} - {sheet}.SeamTopClear - 0.04"),
                            (f"({station}) - ({web_length}) / 2", web_y, f"{floor} + 0.04")))
        operands.append(box(doc, f"SeamCheek{side}{index}",
                            (f"{sheet}.CheekWidth", f"{sheet}.CheekProjection",
                             f"{top} - {floor} - {sheet}.CheekFootClear - {sheet}.CheekTopClear"),
                            (f"({station}) - {sheet}.CheekWidth / 2", cheek_y, f"{floor} + {sheet}.CheekFootClear")))

    for index in (1, 2, 3):
        spine = f"CentralStiffener{side}{index}"
        station = f"({spine}.Placement.Base.x + {spine}.Length / 2) / (1 mm)"
        operands.append(box(doc, f"MidbayRib{side}{index}",
                            (f"{sheet}.RibWidth", f"{sheet}.RibProjection",
                             f"{top} - {floor} - {sheet}.RibFootClear - {sheet}.RibTopClear"),
                            (f"({station}) - {sheet}.RibWidth / 2", lower_y(cheek_inner, f"{sheet}.RibProjection"),
                             f"{floor} + {sheet}.RibFootClear")))

    rail_length = f"Dims.BodyLength - 2 * {sheet}.CapEndRelief"
    rail_x = f"-({rail_length}) / 2"
    rail_inner = f"{datum} - {sheet}.CapInset"
    rail_y = lower_y(rail_inner, f"{sheet}.CapWidth")
    operands.append(box(doc, f"SideCap{side}", (rail_length, f"{sheet}.CapWidth", f"{sheet}.CapHeight"),
                        (rail_x, rail_y, f"{top} - {sheet}.CapEngagement")))
    return_y = lower_y(f"{rail_inner} - 0.03", f"{sheet}.CapReturnWidth")
    operands.append(box(doc, f"SideCapReturn{side}", (rail_length, f"{sheet}.CapReturnWidth",
                                                      f"{sheet}.CapReturnDepth + {sheet}.CapHeight - {sheet}.CapEngagement"),
                        (rail_x, return_y, f"{top} - {sheet}.CapReturnDepth")))

    blank = doc.addObject("Part::MultiFuse", f"FixedSideBlank{side}")
    blank.Shapes, blank.Refine = operands, True
    doc.Features.addObject(blank)
    part = doc.addObject("Part::Cut", f"FixedSide{side}")
    part.Label = f"Welded fixed side {side} and reinforcement"
    part.Base, part.Tool, part.Refine = blank, seat_relief(doc, side, lower_y), True
    part.addProperty("App::PropertyString", "DesignGroup", "Engineering")
    part.DesignGroup = "fixed-sides"
    part.addProperty("App::PropertyString", "ManufacturingProcess", "Engineering")
    part.ManufacturingProcess = "resin"
    part.addProperty("App::PropertyColor", "DisplayColor", "Engineering")
    part.DisplayColor = (0.23, 0.25, 0.27)
    if App.GuiUp:
        part.ViewObject.ShapeColor = part.DisplayColor
    doc.Components.addObject(part)
    return part


def link_snapshot(link):
    return link.LinkPlacement, link.LinkTransform, signature(link.Shape)


def capture_donor(doc, definitions):
    templates = {}
    for name, row in definitions.items():
        if row["group"] == "coupon":
            chosen = {"Fit_Coupons": f"Coupon_{name}"}
        else:
            chosen = {"Fitted": f"Empty_{name}", "Exploded": f"Exploded_{name}"}
        templates[name] = {state: link_snapshot(doc.getObject(link)) for state, link in chosen.items()}
    return templates


def build_links(doc, templates):
    groups = {}
    for name, label in STATES.items():
        group = doc.addObject("App::Part", name)
        group.Label = label
        groups[name] = group
    witness = {name: {} for name in groups}
    inherited = {}

    def link(state, target, placement, transform):
        item = doc.addObject("App::Link", f"{state}_{target.Name}")
        item.setLink(target)
        item.LinkTransform = transform
        item.LinkPlacement = placement
        item.Label = target.Label
        groups[state].addObject(item)
        item.Visibility = not target.Name.startswith("CouplerGauge")
        witness[state][item.Name] = {
            "part": target.Name,
            "translate_mm": list(placement.Base),
            "rotation_quaternion": list(placement.Rotation.Q),
            "link_transform": transform,
        }
        return item.Name

    for name, values in templates.items():
        for state, (placement, transform, measures) in values.items():
            item = link(state, doc.getObject(name), placement, transform)
            inherited[item] = measures
    for side, displacement in (("L", -17), ("R", 17)):
        target = doc.getObject(f"FixedSide{side}")
        link("Fitted", target, App.Placement(), True)
        link("Exploded", target, App.Placement(App.Vector(0, displacement, 16), App.Rotation()), False)
    for group in (doc.Features, doc.Components, doc.Coupons, doc.Hardware):
        group.Visibility = False
        for obj in group.Group:
            obj.Visibility = False
    for state, group in groups.items():
        group.Visibility = state == "Fitted"
    return witness, inherited


def measure_edits(doc):
    cases = (("CapHeight", 0.34, "SideCapL", "ZLength"),
             ("SeamDepth", 0.71, "SeamWebL0", "YLength"),
             ("CheekProjection", 0.58, "SeamCheekL0", "YLength"))
    sheet = doc.SeahareDims
    part = doc.FixedSideL
    nominal_signature = signature(part.Shape)
    results = []
    for alias, value, name, axis in cases:
        cell = sheet.getCellFromAlias(alias)
        nominal = sheet.getContents(cell)
        before = getattr(doc.getObject(name).Shape.BoundBox, axis)
        try:
            sheet.set(cell, str(value))
            recompute(doc)
            after = getattr(doc.getObject(name).Shape.BoundBox, axis)
            delta_volume = part.Shape.Volume - nominal_signature["volume_mm3"]
            delta = value - float(nominal)
            require(part.Shape.isValid() and len(part.Shape.Solids) == 1, f"{alias}: invalid edited fixed side")
            require(abs(after - before - delta) < 1e-6 and delta_volume > 1e-4, f"{alias}: no expected edit response")
            results.append({"alias": alias, "nominal_mm": float(nominal), "edited_mm": value,
                            "measured_feature": name, "bounds_field": axis, "feature_delta_mm": after - before,
                            "side_volume_delta_mm3": delta_volume})
        finally:
            sheet.set(cell, nominal)
            recompute(doc)
        compare_geometry(nominal_signature, signature(part.Shape), f"{alias} restore")
    return results


def side_checks(doc):
    results = {}
    for side, sign in (("L", -1), ("R", 1)):
        fixed = doc.getObject(f"FixedSide{side}").Shape
        require(fixed.isValid() and len(fixed.Solids) == 1, f"Fixed side {side} is not one valid solid")
        probes = []
        for index in range(4):
            web = doc.getObject(f"SeamWeb{side}{index}").Shape.BoundBox
            cheek = doc.getObject(f"SeamCheek{side}{index}").Shape.BoundBox
            x, z = web.Center.x, web.Center.z
            samples = [
                ("joined former door seam", App.Vector(x, sign * 16.38, z), True),
                ("reinforcing cheek", App.Vector(cheek.Center.x, sign * 17.06, cheek.Center.z), True),
                ("clear tray interior", App.Vector(x, sign * 15.50, z), False),
            ]
            for name, point, expected in samples:
                require(fixed.isInside(point, 1e-6, False) == expected, f"{side}{index}: {name} failed")
                probes.append({"kind": name, "xyz_mm": list(point), "inside_solid": expected})
        for index in (1, 2, 3):
            rib = doc.getObject(f"MidbayRib{side}{index}").Shape.BoundBox
            point = App.Vector(rib.Center.x, sign * 17.21, rib.Center.z)
            require(fixed.isInside(point, 1e-6, False), f"{side}{index}: midbay rib failed")
            probes.append({"kind": "midbay rib", "xyz_mm": list(point), "inside_solid": True})
        results[side] = probes
    deck = doc.DeckSolebarAssembly.Shape
    floor = deck.BoundBox.ZMax
    for plug in (doc.DeckPlugA, doc.DeckPlugB):
        require(abs(plug.Shape.BoundBox.ZMax - floor) <= 1e-8, f"{plug.Name}: raised above floor")
    require(not any(doc.getObject(part) for part in ("DeckCrossBattenA", "DeckCrossBattenB", "ChequerPlateSurface")),
            "Retired Pike raised floor features remain")
    return {"sides": results, "plain_floor_top_mm": floor, "flush_plugs": ["DeckPlugA", "DeckPlugB"]}


def verify(doc, placements, original_definitions, donor_links):
    recompute(doc)
    require(doc.Uid == DOCUMENT_UID and doc.Label == LABEL and doc.Id == IDENTITY, "Wrong saved candidate identity")
    require(all(ref.Document == doc for obj in doc.Objects for ref in obj.OutList), "External native dependency")
    require(all(doc.getObject(state).Visibility == (state == "Fitted") for state in STATES), "Unexpected saved view")
    process_parts = {part.Name for part in doc.Objects if "ManufacturingProcess" in part.PropertiesList}
    classified_sources = set(original_definitions) - set(SIDE_OPERANDS["L"]) - set(SIDE_OPERANDS["R"])
    require(process_parts == classified_sources | {"FixedSideL", "FixedSideR"}, "Native definition inventory differs")
    inherited = {name: compare_geometry(measured, signature(doc.getObject(name).Shape), name)
                 for name, measured in original_definitions.items()}
    links = {name: compare_geometry(measured, signature(doc.getObject(name).Shape), name)
             for name, measured in donor_links.items()}
    require({link.Name for link in doc.Objects if link.TypeId == "App::Link"}
            == {name for group in placements.values() for name in group}, "Unexpected presentation links")
    for state, expected in placements.items():
        group = doc.getObject(state)
        require(group.Placement.isIdentity() and {obj.Name for obj in group.Group} == set(expected),
                f"{state}: link membership differs")
        for name, witness in expected.items():
            link = doc.getObject(name)
            require(link.LinkedObject == doc.getObject(witness["part"]) and link.Shape.isValid(), f"{name}: invalid link")
    return {
        "status": "PASS",
        "native_uid": doc.Uid,
        "runtime": list(App.Version()),
        "object_count": len(doc.Objects),
        "definitions": {name: signature(doc.getObject(name).Shape) for name in sorted(process_parts)},
        "inherited_geometry": inherited,
        "inherited_link_geometry": links,
        "placements": placements,
        "side_checks": side_checks(doc),
        "parameter_edits_and_restore": measure_edits(doc),
        "fresh_slicing": "NOT RUN",
        "physical_trials": "NOT RUN",
    }


def build(donor, census, design_path, output):
    expected = {donor: DONOR_SHA, census: DONOR_CENSUS_SHA}
    for path, digest in expected.items():
        require(sha256(path) == digest, f"Retained Pike input differs: {path.name}")
    design = read_json(design_path)
    output.mkdir(parents=True)
    master = output / f"{LABEL}.FCStd"
    rows = {row["name"]: row for row in read_json(census)}
    operands = (*SIDE_OPERANDS["L"], *SIDE_OPERANDS["R"])
    retained = {name: row for name, row in rows.items() if name not in INHERITED_TO_REMOVE
                and name not in operands and not name.startswith("DoorSpring")}
    # Work on a private copy even though the independent output also uses saveAs.
    with TemporaryDirectory(prefix="br-seahare-donor-") as directory:
        working = Path(directory) / donor.name
        working.write_bytes(donor.read_bytes())
        doc = App.openDocument(str(working))
        try:
            recompute(doc)
            shapes = {name: signature(doc.getObject(name).Shape) for name in (*retained, *operands)}
            templates = capture_donor(doc, retained)
            for item in list(doc.Objects):
                if item.TypeId == "App::Link":
                    doc.removeObject(item.Name)
            for name in OLD_STATES:
                doc.removeObject(name)
            retain_source_graph(doc, retained, operands)
            parameter_sheet(doc, design)
            for side in ("L", "R"):
                build_fixed_side(doc, side)
            recompute(doc)
            for name in ("FixedEndA", "FixedEndB"):
                part = doc.getObject(name)
                part.DisplayColor = (0.72, 0.34, 0.16)
                if App.GuiUp:
                    part.ViewObject.ShapeColor = part.DisplayColor
            placements, inherited_links = build_links(doc, templates)
            recompute(doc)
            side_checks(doc)
            doc.Id = IDENTITY
            doc.Uid = DOCUMENT_UID
            doc.Label = LABEL
            doc.Comment = "ZCA Seahare 460165. Standalone R01 candidate with fixed sides and a plain floor."
            doc.saveAs(str(master))
        finally:
            App.closeDocument(doc.Name)
    restored = App.openDocument(str(master))
    try:
        report = verify(restored, placements, shapes, inherited_links)
    finally:
        App.closeDocument(restored.Name)
    for path, digest in expected.items():
        require(sha256(path) == digest, f"Read-only Pike input was changed: {path.name}")
    report.update(donor_native_sha256=DONOR_SHA, donor_census_sha256=DONOR_CENSUS_SHA,
                  native_master_sha256=sha256(master), design_sha256=sha256(design_path),
                  retained_donor_definition_count=len(retained), fixed_side_operand_count=len(operands),
                  omitted_donor_definitions=sorted(set(rows) - set(retained) - set(operands)))
    (output / "native-build.json").write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    print(f"Verified native candidate {master}")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--donor", type=Path, required=True)
    parser.add_argument("--donor-census", type=Path, required=True)
    parser.add_argument("--design", type=Path, default=Path(__file__).with_name("seahare_design.json"))
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    build(args.donor.resolve(), args.donor_census.resolve(), args.design.resolve(), args.output.resolve())


if __name__ == "__main__":
    main()
