"""Build HFA 358764 R01 from the exact HAA R02 FreeCAD donor."""

import argparse
import hashlib
import json
import shutil
from pathlib import Path
from tempfile import TemporaryDirectory
from uuid import NAMESPACE_URL, uuid5

import FreeCAD as App
import Part
import Sketcher

DONOR_SHA = "245d95554903f66619e6b46f66be5c3f807ef97da26b2ed6d80115843a352b8a"
DONOR_COMPONENTS_SHA = "b36a0babc701b0123306288763930cf1ed7a1606f6dc19c2356a6ffc89d2767d"
IDENTITY = "BR-WAGONS-HFA"
DOCUMENT_UID = str(uuid5(NAMESPACE_URL, "urn:br-wagons:HFA:R01"))
DOCUMENT_LABEL = "BR_HFA_R01"
MASTER = "BR_HFA_R01.FCStd"
CANOPY = "Canopy"
COUPON = "Canopy_End_Fit_Coupon"
STATES = {
    "Installed": "358764 with aerodynamic canopy fitted",
    "Bare": "Retained donor with canopy removed",
    "Exploded": "Exploded wagon and canopy",
    "Fit_Coupons": "Canopy rim-fit coupon",
}
DEFINITION_ALIASES = {
    "Rise": ("height_mm", "Candidate rise above rim"),
    "Wall": ("side_wall_plan_offset_mm", "Plan offset, not a true normal thickness"),
    "UpperBreadth": ("upper_outside_breadth_mm", "Outside width below the upper lip"),
    "EndRake": ("end_rake_mm_per_end", "Provisional outward longitudinal taper per end"),
    "BaseFlange": ("rim_flange_height_mm", "Lower flange height"),
    "BaseProjection": ("rim_flange_overhang_mm", "Lower flange projection"),
    "LipHeight": ("upper_lip_height_mm", "Upper edge flange height"),
    "LipProjection": ("upper_lip_overhang_mm", "Upper edge flange projection"),
    "FitClearance": ("rim_clearance_mm_per_side", "Nominal clearance per side of concealed tabs"),
    "TabDepth": ("locating_depth_mm", "Tab projection below the rim"),
    "TabThickness": ("tab_thickness_mm", "Concealed tab cross section"),
    "RibStation": ("rib_station_mm", "Rounded side stiffener longitudinal station"),
    "RibLength": ("rib_length_mm", "Side stiffener width in X"),
}
DIMENSIONS = {
    "SeatZ": ("=Parameters.TopZ + 0.3 mm", "HAA rim-cap top above rail"),
    "RimLength": ("=Parameters.BodyLength + 0.8 mm", "Outside length at seating plane"),
    "RimWidth": ("=Parameters.BodyWidth + 0.8 mm", "Outside width at seating plane"),
    "ClearLength": ("=Parameters.BodyLength - 1.6 mm", "Donor clear axial span at rim"),
    "ClearWidth": ("=Parameters.BodyWidth - 1.6 mm", "Donor clear transverse span at rim"),
    "Corner": ("1.2 mm", "Inherited outer rim chamfer"),
    "TabCapZ": ("=SeatZ + 0.34 mm", "Bridge above donor interior rim geometry"),
}
BOUND_NAMES = ("XMin", "YMin", "ZMin", "XMax", "YMax", "ZMax")
V = App.Vector


def require(condition, message):
    if not condition:
        raise ValueError(message)


def sha256(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def read(path):
    return json.loads(path.read_text(encoding="utf-8"))


def signature(shape):
    box = shape.BoundBox
    return len(shape.Solids), float(shape.Volume), [float(getattr(box, key)) for key in BOUND_NAMES]


def compare_geometry(first, second, label):
    require(first[0] == second[0], f"{label}: solid count changed")
    volume_delta = abs(first[1] - second[1])
    bounds_delta = max(abs(a - b) for a, b in zip(first[2], second[2], strict=True))
    require(volume_delta <= 1e-5 and bounds_delta <= 1e-6, f"{label}: geometry changed")
    return {"volume_delta_mm3": volume_delta, "bounds_delta_mm": bounds_delta}


def recompute(doc):
    doc.recompute()
    bad = [obj.Name for obj in doc.Objects if {"Invalid", "Error", "Recompute"} & set(obj.State)]
    require(not bad, f"Native recompute failed for {bad}")


def intersection(first, second):
    return first.common(second).Volume if first.BoundBox.intersect(second.BoundBox) else 0.0


def process_group(name):
    group_by_prefix = {
        "Hopper_": "body",
        "Chassis": "chassis",
        "Discharge_": "discharge",
        "Buffer": "buffers",
        "Operating_": "brake",
        "Handbrake": "brake",
        "Air_Unit": "brake",
        "End_Grab": "fittings",
        "Wheelset": "hardware",
    }
    for prefix, group in group_by_prefix.items():
        if name.startswith(prefix):
            return group
    if name.endswith("_Suspension_Final"):
        return "suspension"
    raise ValueError(f"Missing group for {name}")


def classify(obj, group, process, color):
    for property_name, value in (("DesignGroup", group), ("ManufacturingProcess", process)):
        obj.addProperty("App::PropertyString", property_name, "HFA Identification")
        setattr(obj, property_name, value)
    obj.addProperty("App::PropertyColor", "DisplayColor", "HFA Identification")
    obj.DisplayColor = (float(color[0]), float(color[1]), float(color[2]))
    if App.GuiUp:
        obj.ViewObject.ShapeColor = obj.DisplayColor


def add_sheet(doc, design):
    sheet = doc.addObject("Spreadsheet::Sheet", "CanopyDims")
    sheet.Label = "HFA canopy. OO model mm, provisional."
    sheet.set("A1", "Control")
    sheet.set("B1", "Value")
    sheet.set("C1", "Basis")
    sheet.setColumnWidth("A", 170)
    sheet.setColumnWidth("B", 125)
    sheet.setColumnWidth("C", 420)
    values = {alias: (f"{design[key]:.9g} mm", note) for alias, (key, note) in DEFINITION_ALIASES.items()}
    for row, (alias, (value, explanation)) in enumerate((values | DIMENSIONS).items(), 2):
        sheet.set(f"A{row}", alias)
        sheet.set(f"B{row}", value)
        sheet.setAlias(f"B{row}", alias)
        sheet.set(f"C{row}", explanation)
    recompute(doc)


def as_number(sheet, expression):
    quantity = sheet.evalExpression(expression)
    return float(getattr(quantity, "Value", quantity))


def add_feature(group, type_name, name):
    obj = group.Document.addObject(type_name, name)
    group.addObject(obj)
    return obj


def sketch_polygon(group, name, points, placement_axis, position, rotation=None):
    """Create a closed, fully constrained wire with spreadsheet-driven vertices."""
    sheet = group.Document.CanopyDims
    sketch = add_feature(group, "Sketcher::SketchObject", name)
    coordinates = [V(as_number(sheet, first), as_number(sheet, second), 0) for first, second in points]
    if rotation is not None:
        sketch.Placement = App.Placement(V(), rotation)
    sketch.setExpression(f"Placement.Base.{placement_axis}", position)
    for index, point in enumerate(coordinates):
        sketch.addGeometry(Part.LineSegment(point, coordinates[(index + 1) % len(points)]), False)
    for index, point in enumerate(coordinates):
        sketch.addConstraint(Sketcher.Constraint("Coincident", index, 2, (index + 1) % len(points), 1))
        for axis, coordinate, expression in zip("XY", (point.x, point.y), points[index], strict=True):
            constraint = sketch.addConstraint(Sketcher.Constraint(f"Distance{axis}", index, 1, coordinate))
            alias = f"{axis}{index}"
            sketch.renameConstraint(constraint, alias)
            sketch.setExpression(f"Constraints.{alias}", expression)
    return sketch


def octagon(group, name, half_length, half_width, corner, elevation):
    a, b, c = f"({half_length})", f"({half_width})", f"({corner})"
    points = [
        (f"{a}-{c}", b), (f"-{a}+{c}", b), (f"-{a}", f"{b}-{c}"),
        (f"-{a}", f"-{b}+{c}"), (f"-{a}+{c}", f"-{b}"), (f"{a}-{c}", f"-{b}"),
        (a, f"-{b}+{c}"), (a, f"{b}-{c}"),
    ]
    return sketch_polygon(group, name, points, "z", elevation)


def loft(group, name, levels):
    obj = add_feature(group, "Part::Loft", name)
    obj.Sections = levels
    obj.Ruled, obj.Solid = True, True
    return obj


def box(group, name, sizes, lower):
    obj = add_feature(group, "Part::Box", name)
    for key, value in zip(("Length", "Width", "Height"), sizes, strict=True):
        obj.setExpression(key, value)
    for axis, value in zip("xyz", lower, strict=True):
        obj.setExpression(f"Placement.Base.{axis}", value)
    return obj


def cut(group, name, base, tool):
    obj = add_feature(group, "Part::Cut", name)
    obj.Base, obj.Tool, obj.Refine = base, tool, True
    return obj


def fuse(group, name, solids):
    obj = add_feature(group, "Part::MultiFuse", name)
    obj.Shapes, obj.Refine = solids, True
    return obj


def make_shell(group):
    seat = "CanopyDims.SeatZ"
    a = "CanopyDims.RimLength / 2"
    b = "CanopyDims.RimWidth / 2"
    s = "CanopyDims.UpperBreadth / 2"
    e = "CanopyDims.EndRake"
    c = "CanopyDims.Corner"
    w = "CanopyDims.Wall"
    heights = [
        f"{seat}",
        f"{seat} + CanopyDims.BaseFlange",
        f"{seat} + 0.19 * CanopyDims.Rise",
        f"{seat} + 0.42 * CanopyDims.Rise",
        f"{seat} + CanopyDims.Rise - CanopyDims.LipHeight",
        f"{seat} + CanopyDims.Rise",
    ]
    structural = [
        (a, b), (a, b),
        (f"{a} + 0.19 * {e}", f"{b} - 0.13 * ({b} - {s})"),
        (f"{a} + 0.42 * {e}", f"{b} - 0.42 * ({b} - {s})"),
        (f"{a} + {e}", s), (f"{a} + {e}", s),
    ]
    # The small flanges project beyond the shell. The aperture remains continuous.
    projections = ["CanopyDims.BaseProjection", "CanopyDims.BaseProjection",
                   "0 mm", "0 mm", "0 mm", "CanopyDims.LipProjection"]
    outer, void = [], []
    for index, ((x, y), z, projection) in enumerate(zip(structural, heights, projections, strict=True)):
        outer.append(octagon(group, f"CanopyOuterSection{index}", f"{x} + {projection}",
                             f"{y} + {projection}", c, z))
        # Extend the void above and below the shell to avoid coincident cutter caps.
        clip_z = f"{z} - 0.18 mm" if index == 0 else f"{z} + 0.18 mm" if index == len(heights) - 1 else z
        void.append(octagon(group, f"CanopyThroatSection{index}", f"{x} - {w}", f"{y} - {w}",
                            f"{c} - 0.4 mm", clip_z))
    return cut(group, "Canopy_Sloped_Sheetwork", loft(group, "Canopy_Outer_Skin", outer),
               loft(group, "Canopy_Open_Throat", void))


def mounting_tabs(group):
    seat = "CanopyDims.SeatZ"
    cap = "CanopyDims.TabCapZ"
    clearance = "CanopyDims.FitClearance"
    t = "CanopyDims.TabThickness"
    source_dimensions = (
        ("Side", "CanopyDims.ClearWidth / 2", "CanopyDims.RimWidth / 2", "5.8 mm", "33 mm"),
        ("End", "CanopyDims.ClearLength / 2", "CanopyDims.RimLength / 2", "5.8 mm", "0 mm"),
    )
    tabs = []
    for label, aperture, outer, across, offset in source_dimensions:
        for sign in ("Positive", "Negative"):
            for location in (("Fore", "Aft") if label == "Side" else ("Middle",)):
                along = f"-({offset}) - {across}/2" if location == "Aft" else f"({offset}) - {across}/2"
                radial_max = f"({aperture}) - {clearance}"
                radial = f"({radial_max}) - {t}" if sign == "Positive" else f"-({radial_max})"
                cap_width = f"({outer}) - 0.30 mm - (({radial_max}) - {t})"
                cap_radial = radial if sign == "Positive" else f"-({outer}) + 0.30 mm"
                stem_dims = (across, t) if label == "Side" else (t, across)
                cap_dims = (across, cap_width) if label == "Side" else (cap_width, across)
                stem_xy = (along, radial) if label == "Side" else (radial, along)
                cap_xy = (along, cap_radial) if label == "Side" else (cap_radial, along)
                stem = box(group, f"Canopy{label}{sign}{location}Stem",
                           (*stem_dims, f"{cap} - {seat} + CanopyDims.TabDepth + 0.16 mm"),
                           (*stem_xy, f"{seat} - CanopyDims.TabDepth"))
                pad = box(group, f"Canopy{label}{sign}{location}Pad", (*cap_dims, "0.45 mm"),
                          (*cap_xy, cap))
                tabs.extend((stem, pad))
    return tabs


def make_side_stiffeners(group):
    # Three profile stations follow the canopy shoulder. Separate physical ribs
    # are fused into the one-piece removable canopy.
    seat = "CanopyDims.SeatZ"
    y_base = "CanopyDims.RimWidth / 2"
    taper = f"({y_base} - CanopyDims.UpperBreadth / 2)"
    z1 = f"{seat} + 0.19 * CanopyDims.Rise"
    z2 = f"{seat} + 0.42 * CanopyDims.Rise"
    z3 = f"{seat} + 0.66 * CanopyDims.Rise"
    profile = [
        (f"{y_base} - 0.13 * {taper} + 0.35 mm", z1),
        (f"{y_base} - 0.42 * {taper} + 0.24 mm", z2),
        (f"{y_base} - 0.674 * {taper} - 0.09 mm", z3),
        (f"{y_base} - 0.674 * {taper} - 0.37 mm", z3),
        (f"{y_base} - 0.42 * {taper} - 0.29 mm", z2),
        (f"{y_base} - 0.13 * {taper} - 0.29 mm", z1),
    ]
    rotation = App.Rotation(V(0, 1, 0), V(0, 0, 1), V(1, 0, 0), "ZXY")
    ribs = []
    for side in (-1, 1):
        for end in (-1, 1):
            name = f"CanopySideStiffener{side > 0:d}{end > 0:d}"
            points = [(y, z) if side == 1 else (f"-({y})", z) for y, z in profile]
            offset = f"{end} * CanopyDims.RibStation - CanopyDims.RibLength / 2"
            sketch = sketch_polygon(group, f"{name}Section", points, "x", offset, rotation)
            rib = add_feature(group, "Part::Extrusion", name)
            rib.Base, rib.DirMode, rib.Solid = sketch, "Normal", True
            rib.setExpression("LengthFwd", "CanopyDims.RibLength")
            ribs.append(rib)
    return ribs


def make_canopy(doc, design):
    add_sheet(doc, design)
    hidden = doc.addObject("App::DocumentObjectGroup", "HFA_Canopy_Construction")
    shell = make_shell(hidden)
    canopy = fuse(hidden, CANOPY, [shell, *mounting_tabs(hidden), *make_side_stiffeners(hidden)])
    canopy.Label = "Aerodynamic canopy, open loading throat"
    classify(canopy, "canopy", "resin", (0.61, 0.64, 0.63))

    # Cross-section at the +X end. It keeps the end locating tab and adjacent
    # seating land, without needing to print the full canopy for a rim-fit trial.
    trim = box(hidden, "Fit_Coupon_Section_Box",
               ("11 mm", "CanopyDims.RimWidth + 3 mm", "CanopyDims.Rise + CanopyDims.TabDepth + 1 mm"),
               ("CanopyDims.RimLength / 2 - 7 mm", "-CanopyDims.RimWidth / 2 - 1.5 mm",
                "CanopyDims.SeatZ - CanopyDims.TabDepth - 0.5 mm"))
    coupon = add_feature(hidden, "Part::Common", COUPON)
    coupon.Base, coupon.Tool, coupon.Refine = canopy, trim, True
    coupon.Label = "Positive end and locating tab fit coupon"
    classify(coupon, "coupon", "resin", (0.68, 0.55, 0.32))
    recompute(doc)
    return canopy, coupon, hidden


def create_presentations(doc, donor_rows, donor_state, extra):
    states = {name: doc.addObject("App::Part", name) for name in STATES}
    for name, state in states.items():
        state.Label = STATES[name]
    witnesses = {name: {} for name in states}
    expected = {}
    for name, group in states.items():
        parts = [] if name == "Fit_Coupons" else [row["name"] for row in donor_rows]
        if name in {"Installed", "Exploded"}:
            parts.append(CANOPY)
        if name == "Fit_Coupons":
            parts.append(COUPON)
        prefix = {"Installed": "HFA_A", "Bare": "HFA_B", "Exploded": "HFA_E", "Fit_Coupons": "HFA_C"}[name]
        for part_name in parts:
            part = doc.getObject(part_name)
            if part_name in donor_state:
                target = donor_state[part_name]["exploded" if name == "Exploded" else "assembled"]
                placement, transform, witness, expressions = target
            elif part_name == CANOPY:
                # Keep the canopy visibly above the exploded hopper.
                placement = App.Placement(V(0, 0, 47 if name == "Exploded" else 0), App.Rotation())
                transform, witness, expressions = True, None, []
            else:
                placement = App.Placement(V(-43.4, 0, -42.3), App.Rotation())
                transform, witness, expressions = True, None, []
            link = doc.addObject("App::Link", f"{prefix}_{part_name}")
            group.addObject(link)
            link.setLink(part)
            link.LinkTransform = transform
            link.LinkPlacement = placement
            for property_name, expression in expressions:
                link.setExpression(property_name, expression)
            link.Label = part.Label
            link.Visibility = True
            if App.GuiUp:
                link.ViewObject.ShapeColor = part.DisplayColor
            witnesses[name][link.Name] = {
                "part": part_name, "translate_mm": list(placement.Base),
                "rotation_quaternion": list(placement.Rotation.Q), "link_transform": bool(transform),
            }
            if witness is not None:
                expected[link.Name] = witness
        group.Visibility = (name == "Installed")
    for group in extra:
        group.Visibility = False
        for obj in group.Group:
            obj.Visibility = False
    recompute(doc)
    for key, witness in expected.items():
        compare_geometry(witness, signature(doc.getObject(key).Shape), key)
    return witnesses, len(expected)


def donor_presentations(doc, rows):
    assembled = doc.Assembled_View
    exploded = doc.Exploded_View
    by_group = {
        state: {link.LinkedObject.Name: link for link in group.Group}
        for state, group in (("assembled", assembled), ("exploded", exploded))
    }
    result = {}
    for row in rows:
        name = row["name"]
        result[name] = {}
        for state, group in (("assembled", assembled), ("exploded", exploded)):
            link = by_group[state][name]
            # Both inherited state groups use translation only. Keep all intrinsic
            # exploded member offsets and remove the group-level side-by-side move.
            rot = group.Placement.Rotation
            require(rot.isSame(App.Rotation(), 1e-9), f"Unexpected inherited group rotation for {state}")
            result[name][state] = (link.LinkPlacement, bool(link.LinkTransform), signature(link.Shape),
                                   list(link.ExpressionEngine))
    for group in (assembled, exploded):
        for obj in list(group.Group):
            doc.removeObject(obj.Name)
        doc.removeObject(group.Name)
    require(not any(obj.TypeId == "App::Link" for obj in doc.Objects), "Unaccounted donor presentation link")
    return result


def check_solids(doc, expected, prefix):
    detail = {}
    for name, original in expected.items():
        part = doc.getObject(name)
        shape = part.Shape
        require(not shape.isNull() and shape.isValid() and len(shape.Solids) == 1, f"{prefix} {name}: invalid solid")
        actual = signature(shape)
        if original:
            compare_geometry(original, actual, f"{prefix} {name}")
        detail[name] = {"solids": actual[0], "volume_mm3": actual[1], "bounds_mm": actual[2],
                        "process": part.ManufacturingProcess, "group": part.DesignGroup}
    return detail


def edit_restore(doc, nominal):
    sheet = doc.CanopyDims
    edits = []
    for alias, delta, member, axis, expect in (
        ("Rise", 0.65, CANOPY, "ZLength", 0.65),
        ("Wall", 0.12, "Canopy_Open_Throat", "YLength", -0.24),
        ("UpperBreadth", 1.0, "CanopyOuterSection5", "YLength", 1.0),
    ):
        slot = sheet.getCellFromAlias(alias)
        before_text = sheet.getContents(slot)
        before_shape = doc.getObject(member).Shape.copy()
        before_canopy = doc.getObject(CANOPY).Shape.Volume
        before_dim = getattr(before_shape.BoundBox, axis)
        old_value = as_number(sheet, f"CanopyDims.{alias}")
        try:
            sheet.set(slot, f"{old_value + delta:.9g} mm")
            recompute(doc)
            after_shape = doc.getObject(member).Shape
            change = getattr(after_shape.BoundBox, axis) - before_dim
            volume_delta = doc.getObject(CANOPY).Shape.Volume - before_canopy
            require(abs(change - expect) <= 1e-5 and abs(volume_delta) > 1e-4,
                    f"{alias}: expected dimension change {expect}, received {change}")
            require(doc.getObject(CANOPY).Shape.isValid() and len(doc.getObject(CANOPY).Shape.Solids) == 1,
                    f"{alias}: edit generated invalid shell")
            edits.append({"parameter": alias, "changed_by_mm": delta, "observed_change_mm": change,
                          "observed_volume_change_mm3": volume_delta})
        finally:
            sheet.set(slot, before_text)
            recompute(doc)
    check_solids(doc, {name: (row["solids"], row["volume_mm3"], row["bounds_mm"])
                      for name, row in nominal.items()}, "Restoration")
    return edits


def fit_check(doc):
    canopy = doc.getObject(CANOPY).Shape
    body = doc.Hopper_and_Cradle.Shape
    opening = doc.Rim_Opening.Shape.BoundBox
    stem = doc.CanopySidePositiveForeStem.Shape.BoundBox
    end_stem = doc.CanopyEndPositiveMiddleStem.Shape.BoundBox
    nominal = as_number(doc.CanopyDims, "CanopyDims.FitClearance")
    cross_clearance = opening.YMax - stem.YMax
    end_clearance = opening.XMax - end_stem.XMax
    require(abs(cross_clearance - nominal) <= 1e-6 and abs(end_clearance - nominal) <= 1e-6,
            "Rim fit clearance differs from the sheet")
    steps = []
    for offset in (0, .25, .5, 1, 3, 7, 14):
        lifted = canopy.copy()
        if offset:
            lifted.translate(V(0, 0, offset))
        common = intersection(lifted, body)
        require(common <= 1e-6, f"Canopy interferes with donor hopper by {common:.6g} mm³ at {offset} mm")
        steps.append({"upward_motion_mm": offset, "overlap_mm3": common})
    distance = canopy.distToShape(doc.Top_Capping_Angle.Shape)[0]
    require(distance <= 1e-6, f"No bearing contact between canopy and rim cap: {distance:.6g} mm")
    too_low = canopy.copy()
    too_low.translate(V(0, 0, -0.4))
    after_shift = intersection(too_low, body)
    require(after_shift > 0.001, "Lowered-canopy negative overlap fixture remained clear")
    upper_z = canopy.BoundBox.ZMax
    points = (V(0, 0, upper_z - .5), V(25, 0, upper_z - .5), V(-25, 0, upper_z - .5))
    require(not any(canopy.isInside(point, 1e-6, True) for point in points),
            "The loading aperture is obstructed")
    return {"nominal_lateral_clearance_each_mm": cross_clearance,
            "nominal_axial_clearance_each_mm": end_clearance,
            "rim_contact_gap_mm": distance, "sampled_lifts": steps,
            "negative_fixture_lowered_0.4_mm_overlap_mm3": after_shift,
            "method": "Native nominal geometry, vertical withdrawal only. Does not qualify printing or physical fit."}


def build(donor, donor_components, design_path, output):
    require(sha256(donor) == DONOR_SHA, "HAA R02 donor byte identity differs")
    require(sha256(donor_components) == DONOR_COMPONENTS_SHA, "HAA R02 component listing differs")
    require(not output.exists(), f"Output directory already exists: {output}")
    design = read(design_path)
    rows = read(donor_components)["components"]
    output.mkdir(parents=True)
    with TemporaryDirectory(prefix="br-hfa-native-") as temp:
        isolated_donor = Path(temp) / MASTER
        shutil.copyfile(donor, isolated_donor)
        doc = App.openDocument(str(isolated_donor))
        try:
            recompute(doc)
            geometry = {row["name"]: signature(doc.getObject(row["name"]).Shape) for row in rows}
            views = donor_presentations(doc, rows)
            if doc.Original_Mesh_Reference:
                doc.removeObject(doc.Original_Mesh_Reference.Name)
            for row in rows:
                part = doc.getObject(row["name"])
                classify(part, process_group(part.Name), "resin" if row["print"] else "bought", row["color"])
            canopy, coupon, hidden = make_canopy(doc, design)
            roots = [doc.Native_Construction, hidden]
            for group_name in ("Printable_Sources", "Supplied_STL_Reference_Only"):
                if doc.getObject(group_name):
                    roots.append(doc.getObject(group_name))
            witnesses, comparison_count = create_presentations(doc, rows, views, roots)
            nominal = check_solids(doc, {**geometry, canopy.Name: None, coupon.Name: None}, "Construction")
            doc.Id, doc.Uid, doc.Label = IDENTITY, DOCUMENT_UID, DOCUMENT_LABEL
            doc.saveAs(str(output / MASTER))
        finally:
            App.closeDocument(doc.Name)

    doc = App.openDocument(str(output / MASTER))
    try:
        require(doc.Id == IDENTITY and doc.Uid == DOCUMENT_UID and doc.Label == DOCUMENT_LABEL,
                "Saved independent HFA identity differs")
        recompute(doc)
        saved_visibility = {state: bool(doc.getObject(state).Visibility) for state in STATES}
        require(saved_visibility == {state: state == "Installed" for state in STATES},
                f"Unexpected saved state visibility {saved_visibility}")
        exact = {name: (row["solids"], row["volume_mm3"], row["bounds_mm"]) for name, row in nominal.items()}
        check_solids(doc, exact, "Readback")
        require(all(ref.Document == doc for obj in doc.Objects for ref in obj.OutList),
                "External native dependency")
        report = {
            "status": "PASS", "native_uid": doc.Uid, "runtime": App.Version(),
            "object_count": len(doc.Objects), "donor_sha256": DONOR_SHA,
            "donor_components_sha256": DONOR_COMPONENTS_SHA,
            "canopy_design_sha256": sha256(design_path),
            "donor_shapes_reconciled": len(geometry),
            "donor_view_instances_reconciled": comparison_count,
            "removed_donor_presentation": "Original HAA links and mesh comparison reference",
            "native_reopen_and_recompute": "PASS",
            "definitions": nominal,
            "links": witnesses,
            "fit_screen": fit_check(doc),
            "parameter_edits_and_restore": edit_restore(doc, nominal),
            "fresh_slicing": "NOT RUN", "physical_trials": "NOT RUN",
            "scope": design["provenance"],
        }
    finally:
        App.closeDocument(doc.Name)
    require(sha256(donor) == DONOR_SHA, "Original donor changed during build")
    report["native_master_sha256"] = sha256(output / MASTER)
    (output / "native-build.json").write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--donor", type=Path, required=True)
    parser.add_argument("--donor-components", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--design", type=Path, default=Path(__file__).with_name("canopy_design.json"))
    args = parser.parse_args()
    build(args.donor, args.donor_components, args.design, args.output)


if __name__ == "__main__":
    main()
