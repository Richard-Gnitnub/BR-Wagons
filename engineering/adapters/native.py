"""Interrogate persisted component geometry inside the FreeCAD interpreter."""

import hashlib
import json
import math
import xml.etree.ElementTree as ET
from pathlib import Path, PurePosixPath
from typing import Any
from zipfile import ZipFile

import FreeCAD as App

from engineering.adapters.common import Record, close, maximum_delta, require


def bounds(box: Any) -> list[float]:
    return [box.XMin, box.YMin, box.ZMin, box.XMax, box.YMax, box.ZMax]


def component(doc: Any, name: str) -> Any:
    obj = doc.getObject(name)
    if obj is None:
        raise ValueError(f"Missing native object {name}")
    return obj


def shape(doc: Any, name: str) -> Any:
    obj = component(doc, name)
    result = obj.Shape
    require(not result.isNull(), f"Null native shape {name}")
    return result


def _identity(objects: list[tuple[str, str]]) -> str:
    encoded = json.dumps(sorted(objects), separators=(",", ":")).encode()
    return hashlib.sha256(encoded).hexdigest()


def preflight(master: Path, policy: Record) -> tuple[dict[str, str], ET.Element | None]:
    """Accept only the expected native object inventory and a portable local model."""
    with ZipFile(master) as archive:
        names = archive.namelist()
        require(len(names) == len(set(names)), "Native document contains duplicate ZIP members")
        require(all(name == "thumbnails/Thumbnail.png" or (len(PurePosixPath(name).parts) == 1
                    and not PurePosixPath(name).is_absolute() and "\\" not in name) for name in names),
                "Native document contains non-local ZIP members")
        doc = ET.fromstring(archive.read("Document.xml"))
        if "GuiDocument.xml" in names:
            view = ET.fromstring(archive.read("GuiDocument.xml"))
        else:
            require(policy.get("allow_headless_native") is True and "link_configurations" in policy,
                    "Native document has no saved GUI. Headless verification requires explicit link configuration policy.")
            view = None
    objects = [(row.attrib["name"], row.attrib["type"]) for row in doc.findall("Objects/Object")]
    require(len(objects) == len(dict(objects)) == policy["object_count"],
            "Native object count or name uniqueness differs")
    require(_identity(objects) == policy["object_inventory_sha256"], "Native object inventory differs")
    uid = doc.find("Properties/Property[@name='Uid']/Uuid")
    require(uid is not None and uid.get("value") == policy["document_uuid"], "Native document UUID differs")
    allowed = set(policy["native_property_types"])
    for prop in doc.findall(".//Property"):
        require(prop.attrib["type"] in allowed, f"Unexpected native property type {prop.attrib['type']}")
        for link in prop.iter("XLink"):
            require(not link.get("file") and not link.get("document"), "External native link detected")
    return dict(objects), view


def recompute(doc: Any) -> int:
    changes = doc.recompute()
    problems = [obj.Name for obj in doc.Objects
                if {"Invalid", "Error", "Recompute"} & set(obj.State)]
    require(not problems, f"Native recompute failed for {problems}")
    return int(changes)


def intersection(a: Any, b: Any) -> float:
    return float(a.common(b).Volume if a.BoundBox.intersect(b.BoundBox) else 0.0)


def _read_measure(doc: Any, term: list[str]) -> float:
    name, key = term
    bb = shape(doc, name).BoundBox
    if key.startswith("Center."):
        return float(getattr(bb.Center, key.split(".")[1]))
    return float(getattr(bb, key))


def dimensions(doc: Any, policy: Record) -> Record:
    result = {}
    for row in policy["dimensions"]:
        measurements = [_read_measure(doc, term) for term in row["terms"]]
        actual = measurements[0] if len(measurements) == 1 else measurements[0] - measurements[1]
        close(actual, row["expected_mm"], row["tolerance_mm"], row["id"])
        result[row["id"]] = actual
    return {"measured_mm": result}


def _signature(part: Any) -> tuple[int, float, list[float]]:
    return len(part.Solids), round(part.Volume, 6), [round(value, 6) for value in bounds(part.BoundBox)]


def inventory(doc: Any, expected: dict[str, str], rows: list[Record], policy: Record) -> Record:
    actual = {obj.Name: obj.TypeId for obj in doc.Objects}
    require(expected == actual, "Reopened FreeCAD object census differs")
    require(doc.Label == policy["document_label"], f"Unexpected document label {doc.Label}")
    for obj in doc.Objects:
        require(all(dependency.Document == doc for dependency in obj.OutList),
                f"External native dependency for {obj.Name}")
    names = [row["name"] for row in rows]
    require(len(names) == len(set(names)) == policy["component_count"], "Unexpected component census")
    for row in rows:
        name = row["name"]
        solid = shape(doc, name)
        count, volume, bb = _signature(solid)
        require(solid.isValid() and count == row["solids"], f"Invalid or missing solid(s): {name}")
        require(row["process"] not in {"resin", "fdm"} or (count == 1 and volume > 0),
                f"Expected a connected printable solid: {name}")
        close(volume, row["volume"], max(1e-5, abs(row["volume"] * 1e-7)), f"{name} reference volume")
        require(maximum_delta(bb, row["bounds"]) <= 2e-5, f"{name} reference bounds differ")
    return {"objects": len(actual), "components": len(rows), "reference": "digest-locked historical census"}


def link_configurations(doc: Any, rows: list[Record], configurations: Record) -> Record:
    """Verify exact presentation states against their native definitions."""
    definitions = {row["name"] for row in rows}
    require(configurations and definitions, "Empty native presentation contract")
    linked: set[str] = set()
    presented: set[str] = set()
    counts = {}
    for name, links in configurations.items():
        group = component(doc, name)
        require(group.TypeId == "App::Part" and links and {item.Name for item in group.Group} == set(links),
                f"{name}: native configuration membership differs")
        require(group.Placement.isIdentity(), f"{name}: unexpected native configuration placement")
        for link_name, spec in links.items():
            definition = spec["part"]
            link = component(doc, link_name)
            require(definition in definitions and link_name not in linked
                    and link.TypeId == "App::Link" and link.LinkedObject == component(doc, definition),
                    f"{link_name}: invalid or repeated native geometry link")
            linked.add(link_name)
            presented.add(definition)
            offset = spec["translate_mm"]
            require(len(offset) == 3, f"{link_name}: malformed presentation offset")
            quaternion = spec.get("rotation_quaternion", [0, 0, 0, 1])
            link_transform = spec.get("link_transform", False)
            require(isinstance(link_transform, bool) and len(quaternion) == 4
                    and math.isclose(sum(value * value for value in quaternion), 1, abs_tol=1e-9),
                    f"{link_name}: malformed presentation transform")
            rotation = App.Rotation(*quaternion)
            placement = link.LinkPlacement
            require(maximum_delta(tuple(placement.Base), offset) <= 0.001
                    and placement.Rotation.isSame(rotation, 1e-9)
                    and link.LinkTransform == link_transform and link.Scale == 1
                    and tuple(link.ScaleVector) == (1, 1, 1),
                    f"{link_name}: unexpected native link transform")
            original = shape(doc, definition)
            instance = shape(doc, link_name)
            if "rotation_quaternion" in spec or "link_transform" in spec:
                # LinkTransform=False replaces the target's object placement instead of composing it.
                transform = App.Placement(App.Vector(*offset), rotation)
                if not link_transform:
                    transform = transform.multiply(component(doc, definition).Placement.inverse())
                moved = original.copy()
                moved.Placement = transform.multiply(original.Placement)
                expected = bounds(moved.BoundBox)
            else:
                expected = [value + offset[index % 3] for index, value in enumerate(bounds(original.BoundBox))]
            require(instance.isValid() and len(instance.Solids) == len(original.Solids)
                    and maximum_delta(bounds(instance.BoundBox), expected) <= 0.001,
                    f"{link_name}: invalid native configuration shape or placement")
            close(instance.Volume, original.Volume, 1e-5, f"{link_name} linked volume")
        counts[name] = len(links)
    require(presented == definitions and linked == {obj.Name for obj in doc.Objects if obj.TypeId == "App::Link"},
            "Native configuration links do not cover the component and link inventories")
    return {"configurations": counts, "linked_instances": len(linked)}


def placements(doc: Any, rows: list[Record], view: ET.Element | None, policy: Record) -> Record:
    if "link_configurations" in policy:
        return {**link_configurations(doc, rows, policy["link_configurations"]),
                "saved_gui_presentation": "NOT RUN",
                "saved_gui_detail": "Configuration membership and geometry checked independently of GUI state"}
    if view is None:
        raise ValueError("Native document has no saved GUI")
    views = {row.attrib["name"]: row for row in view.findall("ViewProviderData/ViewProvider")}
    require(len(views) == policy["object_count"], "Saved view-provider inventory differs")
    camera = view.find("Camera")
    camera_text = "" if camera is None else camera.attrib["settings"]
    require(hashlib.sha256(camera_text.encode()).hexdigest() == policy["saved_camera_sha256"],
            "Saved orthographic camera differs")
    seen: set[str] = set()
    visible = 0
    expected_groups: dict[str, set[str]] = {key: set() for key in policy["presentation_groups"]}
    for row in rows:
        obj = component(doc, row["name"])
        base = bounds(obj.Shape.BoundBox)
        for index, link_name in enumerate(row["links"]):
            link = component(doc, link_name)
            require(link.TypeId == "App::Link" and link.LinkedObject == obj,
                    f"{link_name} lost its authoritative geometry link")
            require(link_name not in seen, f"Repeated assembly instance {link_name}")
            seen.add(link_name)
            expected_offset = row["explode"] if index else [0.0, 0.0, 0.0]
            require(len(expected_offset) == 3, f"Malformed exploded placement for {link_name}")
            box = bounds(link.Shape.BoundBox)
            require(maximum_delta(box, [value + expected_offset[i % 3]
                                        for i, value in enumerate(base)]) <= 0.001,
                    f"{link_name} placement differs")
            saved = views[link_name].find("Properties/Property[@name='Visibility']/Bool")
            if saved is None:
                raise ValueError(f"{link_name} has no saved visibility")
            group = "exploded" if index else ("load" if row["group"] == "load" else "assembled")
            expected_groups[group].add(link_name)
            expected_visible = group == "assembled" and row["name"] not in policy["hidden_assembled"]
            require((saved.attrib["value"] == "true") == expected_visible,
                    f"{link_name} saved visibility differs")
            visible += int(expected_visible)
    for key, name in policy["presentation_groups"].items():
        actual = {obj.Name for obj in component(doc, name).Group}
        require(actual == expected_groups[key],
                f"{name} visible arrangement membership differs: missing {sorted(expected_groups[key] - actual)}, "
                f"unexpected {sorted(actual - expected_groups[key])}")
    return {"linked_instances": len(seen), "visible_instances": visible, "camera": "saved orthographic"}


def edits(doc: Any, rows: list[Record], policy: Record, staged: Path) -> Record:
    sheet = component(doc, policy["spreadsheet"])
    for name, expressions in policy["expressions"].items():
        actual = dict(component(doc, name).ExpressionEngine)
        for target, expected in expressions.items():
            require(expected == actual.get(target), f"Broken or changed expression: {name}.{target}")
    edits: dict[str, Record] = {}
    baseline = {row["name"]: _signature(shape(doc, row["name"])) for row in rows}
    links = {row["name"]: row["links"] for row in rows}
    for change in policy["parameter_edits"]:
        alias = change["alias"]
        cell = sheet.getCellFromAlias(alias)
        require(cell, f"Missing spreadsheet alias {alias}")
        before = sheet.getContents(cell)
        require(before == change["original"], f"Spreadsheet default changed: {alias} {before!r}")
        parameter = _read_measure(doc, change["measure"])
        dependent = change["component"]
        original_volume = shape(doc, dependent).Volume
        try:
            sheet.set(cell, change["edited"])
            recompute(doc)
            delta = _read_measure(doc, change["measure"]) - parameter
            close(delta, change["expected_delta"], 1e-5, f"Geometry response to {alias}")
            new_shape = shape(doc, dependent)
            change_mm3 = new_shape.Volume - original_volume
            require(not change["change_volume"] or abs(change_mm3) > 1e-6,
                    f"{alias} did not regenerate {dependent}")
            for name in links[dependent]:
                close(shape(doc, name).Volume, new_shape.Volume, 1e-5, f"{alias}: {name}")
            edits[alias] = {"measured_delta_mm": delta, "native_volume_delta_mm3": change_mm3}
        finally:
            sheet.set(cell, before)
            recompute(doc)
    require(all(_signature(shape(doc, name)) == signature
                for name, signature in baseline.items()), "Parameter edits did not restore component geometry")
    doc.saveCopy(str(staged))
    reopened = App.openDocument(str(staged))
    try:
        recompute(reopened)
        require(all(_signature(shape(reopened, name)) == signature
                    for name, signature in baseline.items()), "Restored copy changed on reopen")
    finally:
        App.closeDocument(reopened.Name)
    return {"edits": edits, "restored_copy_reopened": True}


def clearances(doc: Any, policy: Record) -> Record:
    evidence: dict[str, Record] = {}
    for row in policy["clearances"]:
        part = shape(doc, row["part"]).copy()
        if "translate_mm" in row:
            part.translate(App.Vector(*row["translate_mm"]))
        obstacle = shape(doc, row["against"])
        distance = float(part.distToShape(obstacle)[0])
        overlap = intersection(part, obstacle)
        require(row["minimum_mm"] <= distance <= row.get("maximum_mm", math.inf)
                and overlap <= policy["overlap_mm3"],
                f"{row['id']}: clearance {distance:.8g} mm, overlap {overlap:.8g} mm³")
        evidence[row["id"]] = {"clearance_mm": distance, "overlap_mm3": overlap}
    return {"interfaces": evidence}


def sweeps(doc: Any, rows: list[Record], policy: Record) -> Record:
    evidence: dict[str, Record] = {}
    sheet = component(doc, policy["spreadsheet"])
    for spec in policy["sweeps"]:
        objects = [component(doc, name) for name in spec["parts"]]
        stationary = [obj.Shape for obj in objects]
        centre = objects[0].Placement.Base
        low, high, step = spec["angles"]
        cell = sheet.getCellFromAlias(spec["angle_alias"])
        neutral = sheet.getContents(cell)
        close(float(neutral), 0.0, 1e-8, f"{spec['id']} neutral yaw")
        try:
            for angle in (low, high):
                sheet.set(cell, str(angle))
                recompute(doc)
                source_axis = App.Vector(1, 0, 0)
                wanted = App.Rotation(App.Vector(0, 0, 1), angle).multVec(source_axis)
                for obj in objects:
                    require((obj.Placement.Rotation.multVec(source_axis) - wanted).Length <= 1e-6,
                            f"{obj.Name} does not regenerate at {angle}°")
        finally:
            sheet.set(cell, neutral)
            recompute(doc)
        obstacles = {row["name"]: shape(doc, row["name"]) for row in rows
                     if row["group"] not in spec["exclude_groups"]
                     and row["name"] not in spec["exclude"]}
        worst = 0.0
        for angle in range(low, high + 1, step):
            for obj, original in zip(objects, stationary, strict=True):
                moved = original.copy()
                moved.rotate(centre, App.Vector(0, 0, 1), angle)
                for name, target in obstacles.items():
                    overlap = intersection(moved, target)
                    require(overlap <= policy["overlap_mm3"],
                            f"{obj.Name} intersects {name} at {angle}° by {overlap:.8g} mm³")
                    worst = max(overlap, worst)
        evidence[spec["id"]] = {"angles": spec["angles"], "maximum_intersection_mm3": worst}
    return {"sampled_yaw": evidence}


def section_samples(doc: Any, spec: Record) -> tuple[list[Any], list[Any]]:
    """Generate void and material probes from fixed historical engineering datums."""
    void = [App.Vector(*point) for point in spec["void_points_mm"]]
    solid = [App.Vector(*point) for point in spec["material_points_mm"]]
    native = shape(doc, spec["part"])
    failed_void = [list(point) for point in void if native.isInside(point, 1e-6, False)]
    failed_solid = [list(point) for point in solid if not native.isInside(point, 1e-6, False)]
    require(not(failed_void or failed_solid),
            f"{spec['id']}: obstructed void samples {failed_void}, missing walls {failed_solid}")
    return void, solid


def features(doc: Any, policy: Record) -> Record:
    evidence: dict[str, Record] = {}
    for spec in policy["features"]:
        void, material = section_samples(doc, spec)
        evidence[spec["id"]] = {"native_object": spec["part"], "void_samples": len(void),
                                "material_samples": len(material)}
    return {"features": evidence}


def archive_views(source: Path, policy: Record, master_sha: str) -> Record:
    from engineering.adapters.common import sha256, source_path, trusted_record

    evidence = trusted_record(source, policy["archived_views"])
    require(evidence["status"] == "PASS" and evidence["final_native_master_sha256"] == master_sha,
            "Archived visual evidence refers to a different native master")
    retained = []
    for filename, row in evidence["files"].items():
        path = source_path(source, "Views/" + filename)
        require(sha256(path) == row["sha256"], f"Archived view bytes differ: {filename}")
        retained.append(filename)
    return {"retained_views": retained, "fresh_renderer": "NOT RUN"}


def running_screen(doc: Any, rows: list[Record], source: Path, policy: Record) -> Record:
    from engineering.adapters import running
    from engineering.adapters.common import trusted_record

    config = trusted_record(source, policy["running_inputs"])
    archive = trusted_record(source, policy["archived_running"])
    require(archive["inputs_sha256"] == policy["running_inputs"]["sha256"],
            "Running evidence has different model inputs")
    datum = config["vehicles"]["SPA"]
    native_dimensions = dimensions(doc, policy)["measured_mm"]
    close(native_dimensions["wheelbase"], datum["support_span_mm"], 2e-5, "Running wheelbase")
    close(native_dimensions["buffer-span"], 2 * datum["buffer_face_x_mm"], 2e-5, "Running buffer reach")
    for end in "AB":
        close(native_dimensions[f"coupling-reach-{end}"], datum["coupler_face_offset_mm"], 2e-5,
              f"Running coupling reach {end}")
        close(native_dimensions[f"buffers-centre-to-centre-{end}"], 2 * datum["buffer_half_spacing_mm"], 2e-5,
              f"Running buffer spacing {end}")
        pivot = abs(component(doc, f"PocketCarrier{end}").Placement.Base.x)
        close(pivot, datum["coupler_pivot_x_mm"], 2e-5, f"Running pivot {end}")
    fixed = [bounds(shape(doc, row["name"]).BoundBox) for row in rows
             if row["group"] not in {"coupon", "load", "coupler", "hardware"}
             and not row["name"].startswith("Buffer")]
    require(max(max(abs(box[0]), abs(box[3])) for box in fixed) <= datum["body_half_length_mm"] + 2e-5
            and max(max(abs(box[1]), abs(box[4])) for box in fixed) <= datum["body_half_width_mm"] + 2e-5,
            "Native wagon body exceeds the declared planar running envelope")
    observed = running.run(config)
    require(observed["checks"] == archive["checks"] and observed["pairings"] == archive["pairings"],
            "Fresh planar screen differs from retained running evidence")
    return {
        "case_count": len(observed["pairings"]),
        "restricted_cases": sum(row["geometry_screen"] == "RESTRICT" for row in observed["pairings"]),
        "restrictions": [row for row in observed["pairings"] if row["geometry_screen"] == "RESTRICT"],
        "physical_trials": "NOT RUN",
    }
