"""Build SEA 461005 R02 from the verified SEA R01 engineering archive."""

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

ARCHIVE_SHA = "f189c229bc82be82a7e7a817e46eb669e6055578dc9c9bc0ae9b264466848c07"
DONOR_SHA = "c8ccf385ea514bd70ee6b80444c250650df4e2b2186fd5860524b512d660f95d"
IDENTITY = "BR-WAGONS-SEA"
DOCUMENT_UID = str(uuid5(NAMESPACE_URL, "urn:br-wagons:SEA:R02"))
DOCUMENT_LABEL = "BR_SEA_R02"
MEMBERS = (
    "source/SPA_R01_Donor.FCStd",
    "source/design.json",
    "source/hood_sections.json",
    "source/spa_manifest.json",
    "source/retained_manifest.json",
    "records/component_manifest.json",
)
DESIGN_ALIASES = {
    "RailLength": "rail_length",
    "RailWidth": "rail_width",
    "RailBase": "rail_base",
    "RailWall": "rail_wall",
    "RailHeight": "rail_height",
    "RailCentre": "runner_centre",
    "RailZ": "rail_z",
    "HoodX0": "hood_x0",
    "ClosedLength": "closed_length",
    "RetractedLength": "retracted_length",
}
STATES = {
    "Closed": "Closed hood with optional rod coils",
    "Retracted": "Retracted hood with optional rod coils",
    "Open_Deck": "Hood removed with optional rod coils",
    "Exploded": "Exploded closed hood assembly",
    "Fit_Coupons": "Fit coupons",
}
BOUNDS = ("XMin", "YMin", "ZMin", "XMax", "YMax", "ZMax")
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
    require(sha256(archive) == ARCHIVE_SHA, "SEA R01 archive identity differs")
    with ZipFile(archive) as original:
        for member in MEMBERS:
            (work / Path(member).name).write_bytes(original.read(f"BR_SEA_R01/{member}"))
        rows = read(work / "component_manifest.json")
        for row in rows:
            if row["provenance"] == "inferred SEA candidate":
                member = f"{row['name']}.brep"
                (work / member).write_bytes(original.read(f"BR_SEA_R01/brep/{member}"))
    require(sha256(work / "SPA_R01_Donor.FCStd") == DONOR_SHA, "SPA donor identity differs")
    return rows


def signature(shape):
    return len(shape.Solids), float(shape.Volume), [float(getattr(shape.BoundBox, key)) for key in BOUNDS]


def geometry_delta(first, second, label):
    solids, volume, bounds = first
    require(solids == second[0], f"{label}: changed solid count")
    volume_delta = abs(volume - second[1])
    bounds_delta = max(abs(a - b) for a, b in zip(bounds, second[2], strict=True))
    require(volume_delta <= 1e-5 and bounds_delta <= 1e-6, f"{label}: changed solid geometry")
    return {"volume_delta_mm3": volume_delta, "bounds_delta_mm": bounds_delta}


def recompute(doc):
    doc.recompute()
    invalid = [obj.Name for obj in doc.Objects if {"Invalid", "Error", "Recompute"} & set(obj.State)]
    require(not invalid, f"Native recompute failed for {invalid}")


def remove_spa_options(doc, previous, retained):
    for row in previous:
        name = row["name"]
        if name in retained:
            continue
        part = doc.getObject(name)
        plate_members = list(part.Shapes) if name == "PlateLoad" else []
        for link in row["links"]:
            doc.removeObject(link)
        doc.removeObject(name)
        for member in plate_members:
            if not member.InList:
                doc.removeObject(member.Name)


def add_design_sheet(doc, design):
    sheet = doc.addObject("Spreadsheet::Sheet", "SEADims")
    sheet.Label = "SEA candidate dimensions in model mm"
    sheet.set("A1", "Engineering assumption")
    sheet.set("B1", "Model mm")
    sheet.setColumnWidth("A", 220)
    sheet.setColumnWidth("B", 125)
    for index, (alias, key) in enumerate(DESIGN_ALIASES.items(), 2):
        sheet.set(f"A{index}", alias)
        sheet.set(f"B{index}", str(design[key]))
        sheet.setAlias(f"B{index}", alias)
    sheet.set("A14", "Hood section profiles")
    sheet.set("B14", "Edit section sketches. Revalidate fixed fittings after edits.")


def set_box(doc, name, dimensions, coordinates):
    obj = doc.addObject("Part::Box", name)
    doc.Features.addObject(obj)
    for key, value in zip(("Length", "Width", "Height"), dimensions, strict=True):
        if isinstance(value, str):
            obj.setExpression(key, value)
        else:
            setattr(obj, key, value)
    for axis, value in zip("xyz", coordinates, strict=True):
        if isinstance(value, str):
            obj.setExpression(f"Placement.Base.{axis}", value)
        else:
            placement = obj.Placement
            base = placement.Base
            setattr(base, axis, value)
            placement.Base = base
            obj.Placement = placement
    return obj


def hood_profile(design, sag):
    half_width = design["hood_half_width"]
    bottom = design["hood_bottom"]
    wall = design["hood_wall"]
    shoulder = design["hood_shoulder"] - sag
    crown = design["hood_crown"] - sag
    shoulder_width = half_width - 0.22 * sag
    a, b = V(-half_width, bottom, 0), V(-shoulder_width, shoulder, 0)
    c, d = V(shoulder_width, shoulder, 0), V(half_width, bottom, 0)
    e, f = V(half_width - wall, bottom, 0), V(shoulder_width - wall, shoulder - wall, 0)
    g, h = V(-shoulder_width + wall, shoulder - wall, 0), V(-half_width + wall, bottom, 0)
    return [
        Part.LineSegment(a, b), Part.Arc(b, V(0, crown, 0), c), Part.LineSegment(c, d),
        Part.LineSegment(d, e), Part.LineSegment(e, f), Part.Arc(f, V(0, crown - wall, 0), g),
        Part.LineSegment(g, h), Part.LineSegment(h, a),
    ]


def make_hood(doc, design, sections, name, length_alias, length):
    sketches = []
    rotation = App.Rotation(V(0, 1, 0), V(0, 0, 1), V(1, 0, 0), "ZXY")
    for index, (x, sag) in enumerate(sections):
        sketch = doc.addObject("Sketcher::SketchObject", f"{name}Section{index:02}")
        doc.Features.addObject(sketch)
        sketch.Placement = App.Placement(V(x, 0, 0), rotation)
        edges = hood_profile(design, sag)
        sketch.addGeometry(edges, False)
        for edge in range(len(edges)):
            sketch.addConstraint(Sketcher.Constraint("Block", edge))
        fraction = (x - design["hood_x0"]) / length
        sketch.setExpression("Placement.Base.x", f"SEADims.HoodX0 + {fraction:.12f} * SEADims.{length_alias}")
        sketches.append(sketch)

    bays = []
    for index in range(design["bays"]):
        bay = doc.addObject("Part::Loft", f"{name}Bay{index:02}")
        doc.Features.addObject(bay)
        bay.Sections = sketches[2 * index:2 * index + 3]
        bay.Solid = True
        bay.Ruled = False
        bay.Closed = False
        bays.append(bay)
    hood = doc.addObject("Part::MultiFuse", name)
    hood.Shapes = bays
    hood.Refine = True
    return hood


def make_runner(doc, name):
    side = "-" if name.endswith("L") else ""
    y = f"{side}SEADims.RailCentre - SEADims.RailWidth/2"
    blank = set_box(
        doc, name + "Blank", ("SEADims.RailLength", "SEADims.RailWidth", "SEADims.RailHeight"),
        ("-SEADims.RailLength/2", y, "SEADims.RailZ"),
    )
    channel = set_box(
        doc, name + "Channel",
        ("SEADims.RailLength + 0.02", "SEADims.RailWidth - 2*SEADims.RailWall",
         "SEADims.RailHeight - SEADims.RailBase + 0.02"),
        ("-SEADims.RailLength/2 - 0.01", y + " + SEADims.RailWall", "SEADims.RailZ + SEADims.RailBase"),
    )
    cut = doc.addObject("Part::Cut", name)
    cut.Base, cut.Tool = blank, channel
    cut.Refine = True
    return cut


def add_new_definitions(doc, rows, design, sections, archive):
    for row in rows:
        name = row["name"]
        if row["provenance"] != "inferred SEA candidate":
            continue
        reference = Part.Shape()
        reference.read(str(archive / f"{name}.brep"))
        if name == "HoodClosed":
            target = make_hood(doc, design, sections[name], name, "ClosedLength", design["closed_length"])
        elif name == "HoodRetracted":
            target = make_hood(doc, design, sections[name], name, "RetractedLength", design["retracted_length"])
        elif name in {"RunnerL", "RunnerR"}:
            target = make_runner(doc, name)
        elif name in {"SaddleL", "SaddleR"}:
            target = set_box(doc, name, (108, 3, 2.5), (-54, -8 if name.endswith("L") else 5, "Dims.FloorTop"))
        else:
            target = doc.addObject("Part::Feature", name)
            target.Shape = reference
        collection = doc.Coupons if row["group"] == "coupon" else doc.Components
        collection.addObject(target)
        target.addProperty("App::PropertyString", "EvidenceStatus", "Engineering")
        target.EvidenceStatus = "Inferred geometry from the SEA R01 engineering candidate"
        target.Label = name


def part_states(row):
    group = row["group"]
    if group == "coupon":
        return ("Fit_Coupons",)
    if group == "closed":
        return ("Closed", "Exploded")
    if group == "retracted":
        return ("Retracted",)
    if row["name"] == "EndPanelA":
        return ("Closed", "Retracted", "Exploded")
    return ("Closed", "Retracted", "Open_Deck", "Exploded")


def build_links(doc, rows):
    old = {
        row["name"]: [doc.getObject(name) for name in row["links"]]
        for row in rows if row.get("links")
    }
    for name in ("Assembled", "Loaded", "Exploded"):
        doc.removeObject(name)
    groups = {key: doc.addObject("App::Part", key) for key in STATES}
    for key, group in groups.items():
        group.Label = STATES[key]
    witnesses = {key: {} for key in groups}
    expected = {}
    coupon_index = 0

    for row in rows:
        name = row["name"]
        target = doc.getObject(name)
        target.addProperty("App::PropertyColor", "DisplayColor", "Engineering")
        target.DisplayColor = tuple(row["colour"])
        if App.GuiUp:
            target.ViewObject.ShapeColor = tuple(row["colour"])
        target.addProperty("App::PropertyString", "DesignGroup", "Engineering")
        target.DesignGroup = row["group"]
        target.addProperty("App::PropertyString", "ManufacturingProcess", "Engineering")
        target.ManufacturingProcess = row["process"]
        target.Visibility = False

        for state in part_states(row):
            template = None
            placement = App.Placement()
            transform = True
            if state == "Fit_Coupons":
                bounds = target.Shape.BoundBox
                cell = V(22 * (coupon_index % 5) - bounds.XMin, 18 * (coupon_index // 5) - bounds.YMin, -bounds.ZMin)
                placement = App.Placement(cell, App.Rotation())
                coupon_index += 1
            elif name in old:
                template = old[name][state == "Exploded"]
                placement, transform = template.LinkPlacement, template.LinkTransform
            elif state == "Exploded":
                z = {"closed": 25, "load": 12}.get(row["group"], 8)
                placement = App.Placement(V(0, 0, z), App.Rotation())
            prefix = "Coupon" if state == "Fit_Coupons" else state
            link = doc.addObject("App::Link", f"{prefix}_{name}")
            link.setLink(target)
            link.LinkTransform = transform
            link.LinkPlacement = placement
            link.Label = target.Label
            groups[state].addObject(link)
            link.Visibility = not name.startswith("CouplerGauge")
            witnesses[state][link.Name] = {
                "part": name,
                "translate_mm": list(placement.Base),
                "rotation_quaternion": list(placement.Rotation.Q),
                "link_transform": transform,
            }
            if template is not None:
                expected[link.Name] = signature(template.Shape)

    recompute(doc)
    for name, witness in expected.items():
        geometry_delta(witness, signature(doc.getObject(name).Shape), name)
    for originals in old.values():
        for obj in originals:
            doc.removeObject(obj.Name)
    for group in (doc.Features, doc.Components, doc.Coupons, doc.Hardware):
        group.Visibility = False
        for obj in group.Group:
            obj.Visibility = False
    for state, group in groups.items():
        group.Visibility = state == "Closed"
    recompute(doc)
    return witnesses, len(expected)


def check_definitions(doc, rows, archive, donor_geometry):
    details = {}
    neutral = {}
    for row in rows:
        name = row["name"]
        shape = doc.getObject(name).Shape
        solids, volume, bounds = signature(shape)
        require(not shape.isNull() and shape.isValid() and solids == row["solids"], f"Invalid definition {name}")
        if row["process"] in {"resin", "fdm"}:
            require(solids == 1 and volume > 0, f"{name}: expected single printable solid")
        details[name] = {"solids": solids, "volume_mm3": volume, "bounds_mm": bounds}
        if row["provenance"] == "inferred SEA candidate":
            reference = Part.Shape()
            reference.read(str(archive / f"{name}.brep"))
            # Evaluate both geometries in the same FreeCAD/OCCT kernel. CadQuery's
            # archived hood bounds were meshed before measurement.
            neutral[name] = geometry_delta(signature(reference), (solids, volume, bounds), name)
        else:
            geometry_delta(donor_geometry[name], (solids, volume, bounds), f"{name} donor geometry")
    return details, neutral


def check_parameter_edits(doc, details):
    sheet = doc.SEADims
    measurements = []
    for alias, delta, name in (
        ("ClosedLength", 0.5, "HoodClosed"),
        ("RetractedLength", 0.25, "HoodRetracted"),
        ("RailLength", 0.5, "RunnerL"),
    ):
        cell = sheet.getCellFromAlias(alias)
        nominal = sheet.getContents(cell)
        target = doc.getObject(name)
        before = signature(target.Shape)
        try:
            sheet.set(cell, str(float(nominal) + delta))
            recompute(doc)
            after = signature(target.Shape)
            span_delta = (after[2][3] - after[2][0]) - (before[2][3] - before[2][0])
            require(target.Shape.isValid() and after[0] == 1 and abs(span_delta - delta) <= 1e-6,
                    f"{alias}: wrong geometry response")
            require(abs(after[1] - before[1]) > 1e-5, f"{alias}: no solid volume response")
            measurements.append({
                "alias": alias, "part": name, "edit_mm": delta, "length_delta_mm": span_delta,
                "volume_delta_mm3": after[1] - before[1],
            })
        finally:
            sheet.set(cell, nominal)
            recompute(doc)
    for name, row in details.items():
        geometry_delta((row["solids"], row["volume_mm3"], row["bounds_mm"]),
                       signature(doc.getObject(name).Shape), f"{name} restoration")
    return measurements


def verify(doc, rows, links, reconciled, donor_geometry, archive):
    require(doc.Uid == DOCUMENT_UID and doc.Id == IDENTITY and doc.Label == DOCUMENT_LABEL,
            "Saved independent SEA identity differs")
    recompute(doc)
    details, neutral = check_definitions(doc, rows, archive, donor_geometry)
    require(all(ref.Document == doc for obj in doc.Objects for ref in obj.OutList), "External native dependency")
    require(sum(map(len, links.values())) == sum(obj.TypeId == "App::Link" for obj in doc.Objects),
            "Unaccounted native link")
    for state, expected in links.items():
        group = doc.getObject(state)
        require(group.TypeId == "App::Part" and group.Placement.isIdentity(), f"{state}: invalid state group")
        require(group.Visibility == (state == "Closed"), f"{state}: saved visibility differs")
        require({obj.Name for obj in group.Group} == set(expected), f"{state}: presentation membership differs")
        for name, witness in expected.items():
            link = doc.getObject(name)
            require(link.LinkedObject == doc.getObject(witness["part"]) and link.Shape.isValid(),
                    f"{name}: invalid link target or shape")
        names = {row["part"] for row in expected.values()}
        require(("HoodClosed" in names) == (state in ("Closed", "Exploded")), f"{state}: closed hood selection")
        require(("HoodRetracted" in names) == (state == "Retracted"), f"{state}: retracted hood selection")
        require(("EndPanelA" in names) == (state in ("Closed", "Retracted", "Exploded")), f"{state}: end panel selection")

    return {
        "status": "PASS",
        "native_uid": doc.Uid,
        "runtime": list(App.Version()),
        "object_count": len(doc.Objects),
        "donor_definitions_reconciled": len(donor_geometry),
        "donor_geometry_instances_reconciled": reconciled,
        "unit_repair": "Use consistent model-mm numbers in the SEA worksheet and runner cutter expressions.",
        "native_reopen_and_recompute": "PASS",
        "parameter_edit_scope": "Individual hood lofts and runner. Revalidate fixed hood fittings after any change.",
        "parameter_edits_and_restore": check_parameter_edits(doc, details),
        "definitions": details,
        "archived_neutral_same_kernel_comparison": neutral,
        "links": links,
        "fresh_slicing": "NOT RUN",
        "physical_trials": "NOT RUN",
    }


def build(archive, output):
    require(not output.exists(), f"Output directory already exists: {output}")
    output.mkdir(parents=True)
    master = output / f"{DOCUMENT_LABEL}.FCStd"
    with TemporaryDirectory(prefix="br-sea-donor-") as directory:
        extracted = Path(directory)
        rows = unpack(archive, extracted)
        donor = extracted / "SPA_R01_Donor.FCStd"
        design = read(extracted / "design.json")
        sections = read(extracted / "hood_sections.json")
        retained = {row["name"] for row in read(extracted / "retained_manifest.json")}
        doc = App.openDocument(str(donor))
        try:
            recompute(doc)
            donor_geometry = {name: signature(doc.getObject(name).Shape) for name in sorted(retained)}
            doc.Uid = DOCUMENT_UID
            doc.Id = IDENTITY
            doc.Comment = "Independent SEA 461005 R02 candidate, SE002A dated prototype reference. Fixed hood alternatives."
            remove_spa_options(doc, read(extracted / "spa_manifest.json"), retained)
            add_design_sheet(doc, design)
            add_new_definitions(doc, rows, design, sections, extracted)
            recompute(doc)
            links, reconciled = build_links(doc, rows)
            doc.Label = DOCUMENT_LABEL
            doc.saveAs(str(master))
        finally:
            App.closeDocument(doc.Name)
        reopened = App.openDocument(str(master))
        try:
            evidence = verify(reopened, rows, links, reconciled, donor_geometry, extracted)
        finally:
            App.closeDocument(reopened.Name)
        require(sha256(donor) == DONOR_SHA, "The native build changed the retained donor")
    evidence["source_archive_sha256"] = ARCHIVE_SHA
    evidence["native_master_sha256"] = sha256(master)
    (output / "native-build.json").write_text(json.dumps(evidence, indent=2) + "\n", encoding="utf-8")
    print(f"Verified native candidate {master}")


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--archive", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    build(args.archive.resolve(), args.output.resolve())


if __name__ == "__main__":
    main()
