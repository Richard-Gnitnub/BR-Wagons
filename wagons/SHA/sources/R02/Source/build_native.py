"""Build the SHA 460726 R02 candidate from the verified R01 archive."""

import argparse
import hashlib
import json
import runpy
from pathlib import Path
from tempfile import TemporaryDirectory
from uuid import NAMESPACE_URL, uuid5
from zipfile import ZipFile

import FreeCAD as App

ARCHIVE_SHA = "f8aa958f045a06d51da629b89a584beabbcc21ae054e627588f9d31c8ef37477"
DONOR_SHA = "c8ccf385ea514bd70ee6b80444c250650df4e2b2186fd5860524b512d660f95d"
IDENTITY = "BR-WAGONS-SHA"
DOCUMENT_UID = str(uuid5(NAMESPACE_URL, "urn:br-wagons:SHA:R02"))
DOCUMENT_LABEL = "BR_SHA_R02"
DESIGN_ALIASES = {
    "BaseXY": "spigot_base_xy",
    "BaseH": "spigot_base_h",
    "SpigotDia": "spigot_diameter",
    "SpigotH": "spigot_height_above_base",
    "PegDia": "outer_spigot_peg_diameter",
    "PegDepth": "outer_spigot_peg_depth",
    "CoilOD": "coil_outer_diameter",
    "CoilID": "coil_eye_diameter",
    "CoilH": "coil_height",
    "LockerX": "locker_x",
    "LockerW": "locker_width",
    "LockerL": "locker_length",
    "LockerH": "locker_height",
    "LidOverhang": "locker_lid_overhang",
    "LidH": "locker_lid_thickness",
}
LOCAL_MEMBERS = (
    "SPA_R01_Donor.FCStd",
    "design.json",
    "retained_manifest.json",
    "spa_manifest.json",
    "sha_details.py",
)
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
    require(sha256(archive) == ARCHIVE_SHA, "The SHA R01 archive does not match its retained identity")
    with ZipFile(archive) as original:
        for name in LOCAL_MEMBERS:
            (work / name).write_bytes(original.read(f"BR_SHA_R01/source/{name}"))
    require(sha256(work / LOCAL_MEMBERS[0]) == DONOR_SHA, "Unexpected SHA donor bytes")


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
        max(abs(a - b) for a, b in zip(first[2], second[2], strict=True)) <= 1e-6, f"{label}: changed bounds"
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
        plate_parts = list(obj.Shapes) if name == "PlateLoad" else []
        for link_name in row["links"]:
            if doc.getObject(link_name):
                doc.removeObject(link_name)
        if obj:
            doc.removeObject(name)
        for part in plate_parts:
            if doc.getObject(part.Name) and not part.InList:
                doc.removeObject(part.Name)


def design_sheet(doc, design):
    sheet = doc.addObject("Spreadsheet::Sheet", "SHADims")
    sheet.Label = "SHA candidate dimensions in model mm"
    sheet.set("A1", "Candidate dimension")
    sheet.set("B1", "OO mm")
    sheet.setColumnWidth("A", 230)
    sheet.setColumnWidth("B", 110)
    for index, (alias, key) in enumerate(DESIGN_ALIASES.items(), 2):
        sheet.set(f"A{index}", alias)
        sheet.set(f"B{index}", str(design[key]))
        sheet.setAlias(f"B{index}", alias)
        sheet.setBackground(f"B{index}", (1, 0.93, 0.72))
    return sheet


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


def primitive(doc, source, kind, name, fields, coordinates):
    obj = doc.addObject(kind, name)
    source.addObject(obj)
    for name, value in fields.items():
        assign(obj, name, value)
    place(obj, coordinates)
    return obj


def conversion_parts(doc, design, markings):
    source = doc.Features
    definitions = {}

    def box(name, lwh, position):
        return primitive(
            doc, source, "Part::Box", name, dict(zip(("Length", "Width", "Height"), lwh)), position
        )

    def cylinder(name, radius, height, position):
        return primitive(doc, source, "Part::Cylinder", name, {"Radius": radius, "Height": height}, position)

    def fuse(name, members):
        obj = doc.addObject("Part::MultiFuse", name)
        obj.Shapes = members
        obj.Refine = True
        return obj

    def cut(name, base, tool):
        obj = doc.addObject("Part::Cut", name)
        obj.Base, obj.Tool = base, tool
        obj.Refine = True
        return obj

    def record(obj, group, colour, offset=(0, 0, 0), process="resin"):
        collection = doc.Coupons if group == "coupon" else doc.Components
        collection.addObject(obj)
        obj.addProperty("App::PropertyString", "ManufacturingProcess", "Engineering")
        obj.ManufacturingProcess = process
        obj.addProperty("App::PropertyString", "EvidenceStatus", "Engineering")
        obj.EvidenceStatus = "Provisional SHA conversion detail"
        definitions[obj.Name] = {"group": group, "colour": colour, "process": process, "explode": offset}

    for index, x in enumerate(("-Dims.LoadPinX", "0", "Dims.LoadPinX"), 1):
        base = box(
            f"SHA_Base{index}",
            ("SHADims.BaseXY", "SHADims.BaseXY", "SHADims.BaseH"),
            (f"{x} - SHADims.BaseXY/2", "-SHADims.BaseXY/2", "Dims.FloorTop"),
        )
        boss = cylinder(
            f"SHA_Boss{index}",
            "SHADims.SpigotDia/2",
            "SHADims.SpigotH + 0.02",
            (x, 0, "Dims.FloorTop + SHADims.BaseH - 0.02"),
        )
        members = [base, boss]
        if index != 2:
            members.append(
                cylinder(
                    f"SHA_Peg{index}",
                    "SHADims.PegDia/2",
                    "SHADims.PegDepth + 0.02",
                    (x, 0, "Dims.FloorTop - SHADims.PegDepth"),
                )
            )
        record(fuse(f"Spigot{index}", members), "conversion", (0.20, 0.17, 0.14), (0, 0, 12))
        blank = cylinder(
            f"SHA_CoilBlank{index}",
            "SHADims.CoilOD/2",
            "SHADims.CoilH",
            (x, 0, "Dims.FloorTop + SHADims.BaseH"),
        )
        eye = cylinder(
            f"SHA_CoilEye{index}",
            "SHADims.CoilID/2",
            "SHADims.CoilH + 0.04",
            (x, 0, "Dims.FloorTop + SHADims.BaseH - 0.02"),
        )
        record(cut(f"Coil{index}", blank, eye), "load", (0.58, 0.60, 0.62), (0, 0, 35))

    locker = box(
        "SHA_LockerBody",
        ("SHADims.LockerL", "SHADims.LockerW", "SHADims.LockerH - SHADims.LidH"),
        ("SHADims.LockerX", "-SHADims.LockerW/2", "Dims.FloorTop"),
    )
    lid = box(
        "SHA_LockerLid",
        (
            "SHADims.LockerL+2*SHADims.LidOverhang",
            "SHADims.LockerW+2*SHADims.LidOverhang",
            "SHADims.LidH + 0.02",
        ),
        (
            "SHADims.LockerX-SHADims.LidOverhang",
            "-SHADims.LockerW/2-SHADims.LidOverhang",
            "Dims.FloorTop+SHADims.LockerH-SHADims.LidH-0.02",
        ),
    )
    record(fuse("EndLocker", [locker, lid]), "conversion", (0.4, 0.16, 0.12), (0, 0, 20))

    for name, (shape, colour) in markings(
        10450 / 76.2 / 2, 33.70 / 2, 1283 / 76.2, 1912 / 76.2, (-19.2, 19.2), design["target_wagon"]
    ).items():
        feature = doc.addObject("Part::Feature", name)
        feature.Shape = shape
        record(feature, "markings", colour, process="display")

    pin_base = box("SHA_CouponBase", (12, 12, 0.6), (-6, -6, 0))
    pin = cylinder("SHA_CouponBoss", "SHADims.SpigotDia/2", "SHADims.SpigotH + 0.02", (0, 0, 0.58))
    record(fuse("LocatorCouponPin", [pin_base, pin]), "coupon", (0.25, 0.3, 0.35))
    for index, gap in enumerate(design["coupon_clearances"], 1):
        blank = cylinder(f"SHA_CouponRingBlank{index}", 6.5, 3, (0, 0, 0))
        # The archive's sheet uses plain numeric values in model mm. Mixing a
        # unit-bearing literal with that alias leaves FreeCAD's cut invalid.
        tool = cylinder(f"SHA_CouponRingTool{index}", f"(SHADims.SpigotDia + {gap})/2", 3.04, (0, 0, -0.02))
        record(cut(f"LocatorCouponRing{index}", blank, tool), "coupon", (0.35, 0.4, 0.45))
    return definitions


def build_links(doc, retained, additions):
    states = {
        "Empty": "Empty wagon",
        "Loaded": "Wagon with three removable coils",
        "Exploded": "Exploded assembly",
        "Fit_Coupons": "Fit coupons",
    }
    for name in ("Assembled", "Loaded", "Exploded"):
        doc.removeObject(name)
    selections = {key: doc.addObject("App::Part", key) for key in states}
    for key, group in selections.items():
        group.Label = states[key]

    # The inherited seats, gauges, brake discs and markings use definition
    # placements. Preserve each donor link's absolute/relative contract.
    donor_links = {}
    for row in retained:
        if row["links"]:
            donor_links[row["name"]] = [doc.getObject(name) for name in row["links"]]
    coupons = {obj.Name for obj in doc.Coupons.Group}
    definitions = {row["name"]: row for row in retained}
    definitions.update(additions)
    witnesses = {}
    expected_shapes = {}

    def link(kind, target, displacement, transform=True, visible=True):
        prefix = "Coupon" if kind == "Fit_Coupons" else kind
        obj = doc.addObject("App::Link", f"{prefix}_{target.Name}")
        obj.setLink(target)
        obj.LinkTransform = transform
        obj.LinkPlacement = displacement
        obj.Label = target.Label
        selections[kind].addObject(obj)
        obj.Visibility = visible
        witnesses.setdefault(kind, {})[obj.Name] = {
            "part": target.Name,
            "translate_mm": list(displacement.Base),
            "rotation_quaternion": list(displacement.Rotation.Q),
            "link_transform": transform,
        }
        return obj

    for name, definition in definitions.items():
        target = doc.getObject(name)
        target.addProperty("App::PropertyColor", "DisplayColor", "Engineering")
        target.DisplayColor = tuple(definition["colour"])
        target.addProperty("App::PropertyString", "DesignGroup", "Engineering")
        target.DesignGroup = definition["group"]
        target.Visibility = False
        if name in coupons:
            index = list(doc.Coupons.Group).index(target)
            bounds = target.Shape.BoundBox
            offset = V(18 * (index % 5) - bounds.XMin, 18 * (index // 5) - bounds.YMin, -bounds.ZMin)
            link("Fit_Coupons", target, App.Placement(offset, App.Rotation()))
            continue
        old = donor_links.get(name)
        if old:
            placed, exploded = old
            for kind, template in (("Empty", placed), ("Loaded", placed), ("Exploded", exploded)):
                replacement = link(
                    kind,
                    target,
                    template.LinkPlacement,
                    template.LinkTransform,
                    visible=not name.startswith("CouplerGauge"),
                )
                expected_shapes[replacement.Name] = signature(template)
        else:
            if definition["group"] != "load":
                link("Empty", target, App.Placement())
            link("Loaded", target, App.Placement())
            offset = V(*definition["explode"])
            link("Exploded", target, App.Placement(offset, App.Rotation()))
    recompute(doc)
    for name, expected in expected_shapes.items():
        same_geometry(expected, signature(doc.getObject(name)), name)
    for present in donor_links.values():
        for obj in present:
            doc.removeObject(obj.Name)
    for group in (doc.Features, doc.Components, doc.Coupons, doc.Hardware):
        group.Visibility = False
        for obj in group.Group:
            obj.Visibility = False
    for kind, group in selections.items():
        group.Visibility = kind == "Empty"
    recompute(doc)
    return definitions, witnesses, len(expected_shapes)


def verification(doc, definitions, links, compared):
    result = {}
    for name, definition in definitions.items():
        obj = doc.getObject(name)
        require(obj.Shape.isValid(), f"Invalid native component {name}")
        count, volume, bounds = signature(obj)
        if definition["process"] in {"fdm", "resin"}:
            require(count == 1 and volume > 0, f"{name}: expected one connected printable solid")
        result[name] = {"solids": count, "volume_mm3": volume, "bounds_mm": bounds}
    require(
        all(ref.Document == doc for obj in doc.Objects for ref in obj.OutList),
        "External native dependency detected",
    )
    require(
        all(doc.getObject(name).Visibility == (name == "Empty") for name in links),
        "Expected empty wagon as saved presentation",
    )
    require(
        sum(len(group) for group in links.values()) == sum(obj.TypeId == "App::Link" for obj in doc.Objects),
        "Unaccounted native link",
    )
    for kind, expected in links.items():
        group = doc.getObject(kind)
        require(
            group.Placement.isIdentity() and {obj.Name for obj in group.Group} == set(expected),
            f"{kind}: changed presentation membership",
        )
        for name, context in expected.items():
            obj = doc.getObject(name)
            require(obj.LinkedObject == doc.getObject(context["part"]), f"{name}: wrong native link target")
            require(obj.Shape.isValid(), f"{name}: invalid linked shape")
    measurements = []
    edits = (
        ("SpigotDia", 0.2, ("Spigot2", "LocatorCouponRing1"), "volume"),
        ("CoilID", 1, ("Coil1", "Coil2", "Coil3"), "volume"),
        ("LockerH", 0.5, ("EndLocker",), "height"),
    )
    sheet = doc.SHADims
    for alias, delta, targets, measure in edits:
        cell = sheet.getCellFromAlias(alias)
        nominal = float(sheet.get(cell))
        before = {name: signature(doc.getObject(name)) for name in targets}
        sheet.set(cell, str(nominal + delta))
        recompute(doc)
        after = {name: signature(doc.getObject(name)) for name in targets}
        changes = {
            name: (
                after[name][1] - before[name][1]
                if measure == "volume"
                else after[name][2][5] - before[name][2][5]
            )
            for name in targets
        }
        require(
            all(abs(change) > 1e-5 for change in changes.values()), f"{alias}: no dependent geometry change"
        )
        sheet.set(cell, str(nominal))
        recompute(doc)
        for name, expected in before.items():
            same_geometry(expected, signature(doc.getObject(name)), name)
        measurements.append({"alias": alias, "delta_mm": delta, "responses": changes, "measured": measure})
    return {
        "status": "PASS",
        "native_uid": doc.Uid,
        "runtime": list(App.Version()),
        "object_count": len(doc.Objects),
        "donor_geometry_instances_reconciled": compared,
        "coupon_unit_fix": "Add plain OO-mm increments to numerical SHADims.SpigotDia.",
        "native_reopen_and_recompute": "PASS",
        "parameter_edits_and_restore": measurements,
        "definitions": result,
        "links": links,
        "fresh_slicing": "NOT RUN",
        "physical_trials": "NOT RUN",
    }


def build(archive, output):
    require(not output.exists(), f"Output directory already exists: {output}")
    output.mkdir(parents=True)
    master = output / "BR_SHA_R02.FCStd"
    with TemporaryDirectory(prefix="br-sha-donor-") as directory:
        extracted = Path(directory)
        unpack(archive, extracted)
        donor = extracted / LOCAL_MEMBERS[0]
        design = read(extracted / "design.json")
        retained = read(extracted / "retained_manifest.json")
        markup = runpy.run_path(str(extracted / "sha_details.py"))
        doc = App.openDocument(str(donor))
        try:
            doc.Uid = DOCUMENT_UID
            doc.Id = IDENTITY
            doc.Comment = "Candidate derived from the verified SHA R01 archive. Geometry and hardware assumptions remain provisional."
            remove_spa_options(doc, read(extracted / "spa_manifest.json"), retained)
            design_sheet(doc, design)
            recompute(doc)
            additions = conversion_parts(doc, design, markup["door_markings"])
            recompute(doc)
            definitions, links, compared = build_links(doc, retained, additions)
            doc.Label = DOCUMENT_LABEL
            doc.saveAs(str(master))
        finally:
            App.closeDocument(doc.Name)
        reopened = App.openDocument(str(master))
        try:
            require(
                reopened.Uid == DOCUMENT_UID and reopened.Label == DOCUMENT_LABEL,
                "Saved independent SHA identity differs",
            )
            recompute(reopened)
            result = verification(reopened, definitions, links, compared)
        finally:
            App.closeDocument(reopened.Name)
        require(sha256(donor) == DONOR_SHA, "Native builder changed the retained donor")
    result["source_archive_sha256"] = ARCHIVE_SHA
    result["native_master_sha256"] = sha256(master)
    (output / "native-build.json").write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")
    print(f"Verified native candidate {master}")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--archive", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    build(args.archive.resolve(), args.output.resolve())


if __name__ == "__main__":
    main()
