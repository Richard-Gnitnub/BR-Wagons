"""Build the independent ZAA Pike DC460315 R02 candidate in FreeCAD."""

import argparse
import hashlib
import json
from pathlib import Path
from tempfile import TemporaryDirectory
from uuid import NAMESPACE_URL, uuid5
from zipfile import ZipFile

import FreeCAD as App
import Part
import Sketcher

ARCHIVE_SHA = "421c14727b99f55cf3150e77e9d66e605572c6c5b00cc6ac7b0fb976c20dd35d"
DONOR_SHA = "c8ccf385ea514bd70ee6b80444c250650df4e2b2186fd5860524b512d660f95d"
IDENTITY = "BR-WAGONS-ZAA_PIKE"
DOCUMENT_UID = str(uuid5(NAMESPACE_URL, "urn:br-wagons:ZAA_PIKE:R02"))
DOCUMENT_LABEL = "BR_ZAA_Pike_R02"
DONOR_MEMBER = "source/SPA_R01_Donor.FCStd"
MEMBERS = (DONOR_MEMBER, "source/design.json", "source/spa_manifest.json", "records/component_manifest.json")
LOAD_STATES = {"BallastFormer": "Ballast", "SpoilFormer": "Spoil", "SleeperLoad": "Sleepers"}
STATES = {
    "Empty": "Empty wagon | closed sides",
    "Ballast": "Wagon with ballast former",
    "Spoil": "Wagon with spoil former",
    "Sleepers": "Wagon with sleeper load",
    "Exploded": "Exploded closed-side wagon",
    "Fit_Coupons": "Retained fit coupons",
}
DESIGN_ALIASES = {
    "TrayLength": "tray_length",
    "TrayWidth": "tray_width",
    "TrayThickness": "tray_thickness",
    "FloorGap": "floor_gap",
    "BattenX": "batten_x",
    "ReliefWidth": "relief_width",
    "ReliefDepth": "relief_depth",
    "SleeperLength": "sleeper_length",
    "SleeperWidth": "sleeper_width",
    "SleeperHeight": "sleeper_height",
    "SleeperPitch": "sleeper_pitch",
}
V = App.Vector


def require(condition, message):
    if not condition:
        raise ValueError(message)


def sha256(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def read(path):
    return json.loads(path.read_text(encoding="utf-8"))


def unpack(archive, work):
    require(sha256(archive) == ARCHIVE_SHA, "ZAA Pike R01 archive identity differs")
    with ZipFile(archive) as original:
        for name in MEMBERS:
            (work / Path(name).name).write_bytes(original.read(f"BR_ZAA_Pike_R01/{name}"))
    require(sha256(work / Path(DONOR_MEMBER).name) == DONOR_SHA, "SPA donor identity differs")


def signature(obj):
    shape = obj.Shape
    box = shape.BoundBox
    return (
        len(shape.Solids),
        float(shape.Volume),
        [float(getattr(box, prop)) for prop in ("XMin", "YMin", "ZMin", "XMax", "YMax", "ZMax")],
    )


def same_geometry(first, second, label):
    require(first[0] == second[0], f"{label}: changed solid count")
    require(abs(first[1] - second[1]) <= 1e-5, f"{label}: changed volume")
    require(
        max(abs(a - b) for a, b in zip(first[2], second[2], strict=True)) <= 1e-6,
        f"{label}: changed bounds",
    )


def recompute(doc):
    doc.recompute()
    invalid = [obj.Name for obj in doc.Objects if {"Invalid", "Error", "Recompute"} & set(obj.State)]
    require(not invalid, f"Native recompute failed for {invalid}")


def remove_spa_options(doc, previous, retained):
    kept = {row["name"] for row in retained}
    for row in previous:
        name = row["name"]
        if name in kept:
            continue
        obj = doc.getObject(name)
        plate_members = list(obj.Shapes) if name == "PlateLoad" else []
        for link_name in row["links"]:
            doc.removeObject(link_name)
        doc.removeObject(name)
        for part in plate_members:
            if not part.InList:
                doc.removeObject(part.Name)


def design_sheet(doc, design):
    sheet = doc.addObject("Spreadsheet::Sheet", "PikeDims")
    sheet.Label = "Pike load dimensions in model mm"
    sheet.set("A1", "Candidate dimension")
    sheet.set("B1", "OO mm")
    sheet.setColumnWidth("A", 230)
    sheet.setColumnWidth("B", 110)
    values = {alias: design[key] for alias, key in DESIGN_ALIASES.items()}
    values.update(BallastHeight=design["ballast_sections"][-1][0], SpoilHeight=design["spoil_sections"][-1][0])
    for index, (alias, value) in enumerate(values.items(), 2):
        sheet.set(f"A{index}", alias)
        sheet.set(f"B{index}", str(value))
        sheet.setAlias(f"B{index}", alias)
        sheet.setBackground(f"B{index}", (1, 0.93, 0.72))


def assign(obj, name, value):
    if isinstance(value, str):
        obj.setExpression(name, value)
    else:
        setattr(obj, name, value)


def place(obj, coordinates):
    placement = obj.Placement
    location = placement.Base
    for axis, value in zip("xyz", coordinates, strict=True):
        if isinstance(value, str):
            obj.setExpression(f"Placement.Base.{axis}", value)
        else:
            setattr(location, axis, value)
    placement.Base = location
    obj.Placement = placement


def make_load_definitions(doc, design):
    source = doc.Features
    floor = "Dims.FloorTop + PikeDims.FloorGap"
    top = f"{floor} + PikeDims.TrayThickness"

    def box(name, dimensions, position):
        obj = doc.addObject("Part::Box", name)
        source.addObject(obj)
        for key, value in zip(("Length", "Width", "Height"), dimensions, strict=True):
            assign(obj, key, value)
        place(obj, position)
        return obj

    def tray(name):
        solid = box(
            f"{name}Tray",
            ("PikeDims.TrayLength", "PikeDims.TrayWidth", "PikeDims.TrayThickness"),
            ("-PikeDims.TrayLength/2", "-PikeDims.TrayWidth/2", floor),
        )
        for index, sign in enumerate(("-", "")):
            # Dims and PikeDims use numeric model-mm values. Keep all
            # clearance offsets in the same unit space as those aliases.
            relief = box(
                f"{name}Relief{index}",
                ("PikeDims.ReliefWidth", "PikeDims.TrayWidth + 0.4", "PikeDims.ReliefDepth + 0.04"),
                (
                    f"{sign}PikeDims.BattenX - PikeDims.ReliefWidth/2",
                    "-PikeDims.TrayWidth/2 - 0.2",
                    f"{floor} - 0.04",
                ),
            )
            cut = doc.addObject("Part::Cut", f"{name}Cut{index}")
            source.addObject(cut)
            cut.Base, cut.Tool = solid, relief
            cut.Refine = True
            solid = cut
        return solid

    def section(name, length, width, x, y, z):
        sketch = doc.addObject("Sketcher::SketchObject", name)
        source.addObject(sketch)
        points = (
            (x - length / 2, y - width / 2),
            (x + length / 2, y - width / 2),
            (x + length / 2, y + width / 2),
            (x - length / 2, y + width / 2),
        )
        for start, end in zip(points, points[1:] + points[:1], strict=True):
            line = sketch.addGeometry(Part.LineSegment(V(*start, 0), V(*end, 0)), False)
            sketch.addConstraint(Sketcher.Constraint("Block", line))
        place(sketch, (0, 0, z))
        return sketch

    def finish(name, members):
        load = doc.addObject("Part::MultiFuse", name)
        load.Shapes = members
        load.Refine = True
        load.addProperty("App::PropertyString", "EvidenceStatus", "Engineering")
        load.EvidenceStatus = "Inferred removable load. Geometry-only candidate."
        doc.Components.addObject(load)

    for name, key, height_alias in (
        ("BallastFormer", "ballast_sections", "BallastHeight"),
        ("SpoilFormer", "spoil_sections", "SpoilHeight"),
    ):
        final_height = design[key][-1][0]
        sections = [
            section(
                f"{name}Section{index}", length, width, x, y,
                f"{top} - 0.03 + PikeDims.{height_alias} * {height / final_height}",
            )
            for index, (height, length, width, x, y) in enumerate(design[key])
        ]
        mound = doc.addObject("Part::Loft", f"{name}Mound")
        source.addObject(mound)
        mound.Sections = sections
        mound.Solid = mound.Ruled = True
        mound.Closed = False
        finish(name, [tray(name), mound])

    members = [tray("Sleepers")]
    for layer in range(design["sleeper_layers"]):
        for index, x in enumerate(design["sleeper_centres"]):
            for row in range(design["sleeper_rows"]):
                pitch = row - (design["sleeper_rows"] - 1) / 2
                members.append(
                    box(
                        f"Sleeper_{layer}_{index}_{row}",
                        ("PikeDims.SleeperLength", "PikeDims.SleeperWidth", "PikeDims.SleeperHeight + 0.03"),
                        (
                            f"{x + (0.4 if layer else 0)} - PikeDims.SleeperLength/2",
                            f"PikeDims.SleeperPitch * {pitch} - PikeDims.SleeperWidth/2",
                            f"{top} + PikeDims.SleeperHeight * {layer} - 0.03",
                        ),
                    )
                )
    finish("SleeperLoad", members)


def build_links(doc, rows):
    # Preserve the inherited placement and absolute/relative contract for
    # every donor link, including the rotated exploded brake discs.
    donor_links = {
        row["name"]: [doc.getObject(name) for name in row["links"]]
        for row in rows if row.get("links")
    }
    for name in ("Assembled", "Loaded", "Exploded"):
        doc.removeObject(name)
    groups = {key: doc.addObject("App::Part", key) for key in STATES}
    for key, group in groups.items():
        group.Label = STATES[key]
    witnesses = {key: {} for key in groups}
    expected_shapes = {}

    def make_link(state, target, placement, transform=True):
        prefix = "Coupon" if state == "Fit_Coupons" else state
        obj = doc.addObject("App::Link", f"{prefix}_{target.Name}")
        obj.setLink(target)
        obj.LinkTransform = transform
        obj.LinkPlacement = placement
        obj.Label = target.Label
        groups[state].addObject(obj)
        obj.Visibility = not target.Name.startswith("CouplerGauge")
        witnesses[state][obj.Name] = {
            "part": target.Name,
            "translate_mm": list(placement.Base),
            "rotation_quaternion": list(placement.Rotation.Q),
            "link_transform": transform,
        }
        return obj

    coupon_index = 0
    for row in rows:
        name = row["name"]
        target = doc.getObject(name)
        require(target is not None, f"Missing native definition {name}")
        target.addProperty("App::PropertyColor", "DisplayColor", "Engineering")
        target.DisplayColor = tuple(row["colour"])
        if App.GuiUp:
            target.ViewObject.ShapeColor = tuple(row["colour"])
        target.addProperty("App::PropertyString", "DesignGroup", "Engineering")
        design_group = row["group"]
        if name in LOAD_STATES:
            design_group = f"load-{LOAD_STATES[name].lower()}"
        elif row["process"] == "display" and design_group != "markings":
            design_group = "display-only"
        target.DesignGroup = design_group
        target.addProperty("App::PropertyString", "ManufacturingProcess", "Engineering")
        target.ManufacturingProcess = row["process"]
        target.Visibility = False
        if row["group"] == "coupon":
            bounds = target.Shape.BoundBox
            position = V(
                18 * (coupon_index % 5) - bounds.XMin,
                18 * (coupon_index // 5) - bounds.YMin,
                -bounds.ZMin,
            )
            make_link("Fit_Coupons", target, App.Placement(position, App.Rotation()))
            coupon_index += 1
        elif name in LOAD_STATES:
            make_link(LOAD_STATES[name], target, App.Placement())
        else:
            placed, exploded = donor_links[name]
            for state in ("Empty", "Ballast", "Spoil", "Sleepers", "Exploded"):
                template = exploded if state == "Exploded" else placed
                replacement = make_link(state, target, template.LinkPlacement, template.LinkTransform)
                expected_shapes[replacement.Name] = signature(template)

    recompute(doc)
    for name, expected in expected_shapes.items():
        same_geometry(expected, signature(doc.getObject(name)), name)
    for originals in donor_links.values():
        for obj in originals:
            doc.removeObject(obj.Name)
    for group in (doc.Features, doc.Components, doc.Coupons, doc.Hardware):
        group.Visibility = False
        for obj in group.Group:
            obj.Visibility = False
    for state, group in groups.items():
        group.Visibility = state == "Empty"
    recompute(doc)
    return witnesses, len(expected_shapes)


def check_nominal(doc, rows):
    definitions = {}
    neutral = {}
    for row in rows:
        name = row["name"]
        obj = doc.getObject(name)
        count, volume, bounds = signature(obj)
        require(obj.Shape.isValid() and count == row["solids"], f"Unexpected native definition {name}")
        if row["process"] in {"fdm", "resin"}:
            require(count == 1 and volume > 0, f"{name}: expected one connected printable solid")
        definitions[name] = {"solids": count, "volume_mm3": volume, "bounds_mm": bounds}
        # The independently saved neutral load rows retain the intended model
        # dimensions despite the R01 FreeCAD recipe's mixed units.
        if name in LOAD_STATES:
            volume_delta = abs(volume - row["volume"])
            bounds_delta = max(abs(a - b) for a, b in zip(bounds, row["bounds"], strict=True))
            require(volume_delta <= 1e-5 and bounds_delta <= 1e-6, f"{name}: archived neutral geometry differs")
            neutral[name] = {"volume_delta_mm3": volume_delta, "bounds_delta_mm": bounds_delta}
    return definitions, neutral


def check_edits(doc):
    sheet = doc.PikeDims
    edits = (("BallastHeight", 0.5, "BallastFormer"), ("SpoilHeight", 0.5, "SpoilFormer"),
             ("SleeperHeight", 0.25, "SleeperLoad"))
    measurements = []
    for alias, delta, name in edits:
        cell = sheet.getCellFromAlias(alias)
        nominal = sheet.getContents(cell)
        part = doc.getObject(name)
        before = signature(part)
        try:
            sheet.set(cell, str(float(nominal) + delta))
            recompute(doc)
            after = signature(part)
            height_change = after[2][5] - before[2][5]
            expected = 2 * delta if name == "SleeperLoad" else delta
            require(abs(height_change - expected) <= 1e-6, f"{alias}: wrong geometry response")
            require(abs(after[1] - before[1]) > 1e-5, f"{alias}: no solid volume response")
            measurements.append({
                "alias": alias, "load": name, "edit_mm": delta, "height_delta_mm": height_change,
                "volume_delta_mm3": after[1] - before[1],
            })
        finally:
            sheet.set(cell, nominal)
            recompute(doc)
        same_geometry(before, signature(part), name)
    return measurements


def verify(doc, rows, links, reconciled, donor_shapes):
    require(doc.Uid == DOCUMENT_UID and doc.Label == DOCUMENT_LABEL, "Saved independent Pike identity differs")
    recompute(doc)
    definitions, neutral = check_nominal(doc, rows)
    for name, expected in donor_shapes.items():
        same_geometry(expected, signature(doc.getObject(name)), f"{name} saved donor definition")
    require(all(ref.Document == doc for obj in doc.Objects for ref in obj.OutList), "External native dependency")
    require(
        all(doc.getObject(name).Visibility == (name == "Empty") for name in links),
        "Saved presentation differs from empty closed-side wagon",
    )
    require(
        sum(len(group) for group in links.values()) == sum(obj.TypeId == "App::Link" for obj in doc.Objects),
        "Unaccounted native link",
    )
    for state, expected in links.items():
        group = doc.getObject(state)
        require(
            group.Placement.isIdentity() and {obj.Name for obj in group.Group} == set(expected),
            f"{state}: presentation membership changed",
        )
        for name, witness in expected.items():
            obj = doc.getObject(name)
            require(obj.LinkedObject == doc.getObject(witness["part"]), f"{name}: wrong target")
            require(obj.Shape.isValid(), f"{name}: invalid linked shape")
        loads = {row["part"] for row in expected.values()} & LOAD_STATES.keys()
        allowed = {name for name, chosen in LOAD_STATES.items() if chosen == state}
        require(loads == allowed, f"{state}: load variants combined or missing")
    return {
        "status": "PASS",
        "native_uid": doc.Uid,
        "runtime": list(App.Version()),
        "object_count": len(doc.Objects),
        "donor_definitions_reconciled": len(donor_shapes),
        "donor_geometry_instances_reconciled": reconciled,
        "unit_repair": "Use numeric model-mm constants in relief, loft section and sleeper expressions.",
        "native_reopen_and_recompute": "PASS",
        "parameter_edits_and_restore": check_edits(doc),
        "definitions": definitions,
        "archived_neutral_load_comparison": neutral,
        "links": links,
        "fresh_slicing": "NOT RUN",
        "physical_trials": "NOT RUN",
    }


def build(archive, output):
    require(not output.exists(), f"Output directory already exists: {output}")
    output.mkdir(parents=True)
    master = output / f"{DOCUMENT_LABEL}.FCStd"
    with TemporaryDirectory(prefix="br-pike-donor-") as directory:
        extracted = Path(directory)
        unpack(archive, extracted)
        donor = extracted / Path(DONOR_MEMBER).name
        design = read(extracted / "design.json")
        rows = read(extracted / "component_manifest.json")
        doc = App.openDocument(str(donor))
        try:
            recompute(doc)
            donor_shapes = {
                row["name"]: signature(doc.getObject(row["name"])) for row in rows if row["name"] not in LOAD_STATES
            }
            doc.Uid = DOCUMENT_UID
            doc.Id = IDENTITY
            doc.Comment = "Independent candidate from the verified ZAA Pike R01 archive. Closed side doors."
            remove_spa_options(doc, read(extracted / "spa_manifest.json"), rows)
            design_sheet(doc, design)
            make_load_definitions(doc, design)
            recompute(doc)
            links, reconciled = build_links(doc, rows)
            doc.Label = DOCUMENT_LABEL
            doc.saveAs(str(master))
        finally:
            App.closeDocument(doc.Name)
        reopened = App.openDocument(str(master))
        try:
            evidence = verify(reopened, rows, links, reconciled, donor_shapes)
        finally:
            App.closeDocument(reopened.Name)
        require(sha256(donor) == DONOR_SHA, "The native build changed the retained donor")
    evidence["source_archive_sha256"] = ARCHIVE_SHA
    evidence["native_master_sha256"] = sha256(master)
    (output / "native-build.json").write_text(json.dumps(evidence, indent=2) + "\n", encoding="utf-8")
    print(f"Verified native candidate {master}")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--archive", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    build(args.archive.resolve(), args.output.resolve())


if __name__ == "__main__":
    main()
