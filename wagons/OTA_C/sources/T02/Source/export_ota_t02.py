"""Export and verify the fitted OTA-C without changing the FreeCAD master."""

import argparse
import json
import math
import sys
import xml.etree.ElementTree as ET
from pathlib import Path
from zipfile import ZIP_DEFLATED, ZipFile, ZipInfo

import FreeCAD as App
import MeshPart
import Part

CORE = "http://schemas.microsoft.com/3dmanufacturing/core/2015/02"
OPC = "http://schemas.openxmlformats.org/package/2006"
IDENTITY_TRANSLATION = "1 0 0 0 1 0 0 0 1 {} {} {}"
LAYOUT_MARGIN_MM = 5.0
LAYOUT_GAP_MM = 3.0


def write_json(path, record):
    path.write_text(json.dumps(record, sort_keys=True, indent=2) + "\n", encoding="utf-8")


def pack_layout(routes, facets, envelope):
    """Pack flat parts in rows inside an explicit geometry envelope."""
    width, depth, height = envelope
    item_sizes = {}
    for route in routes:
        name = route["part"]
        columns = zip(*(point for facet in facets[name] for point in facet), strict=True)
        item_sizes[name] = [max(column) - min(0.0, min(column)) for column in columns]

    items = []
    x = y = LAYOUT_MARGIN_MM
    shelf_depth = 0.0
    for route in sorted(routes, key=lambda row: (-item_sizes[row["part"]][1], row["part"])):
        name = route["part"]
        w, d, h = item_sizes[name]
        if w > width - 2 * LAYOUT_MARGIN_MM or d > depth - 2 * LAYOUT_MARGIN_MM or h > height:
            raise ValueError(f"{name} exceeds the geometry-only plate envelope")
        if x + w > width - LAYOUT_MARGIN_MM:
            x, y = LAYOUT_MARGIN_MM, y + shelf_depth + LAYOUT_GAP_MM
            shelf_depth = 0.0
        if y + d > depth - LAYOUT_MARGIN_MM:
            yield items
            items = []
            x = y = LAYOUT_MARGIN_MM
            shelf_depth = 0.0
        items.append({"part": name, "translation_mm": [round(x, 6), round(y, 6), 0.0]})
        x += w + LAYOUT_GAP_MM
        shelf_depth = max(shelf_depth, d)
    if items:
        yield items


def write_plate(path, items, facets):
    """Retain stable ZIP metadata and preserve STL winding and facet vertices."""
    ET.register_namespace("", CORE)
    ns = f"{{{CORE}}}"
    model = ET.Element(ns + "model", unit="millimeter")
    resources = ET.SubElement(model, ns + "resources")
    build = ET.SubElement(model, ns + "build")
    for number, item in enumerate(items, 1):
        name = item["part"]
        obj = ET.SubElement(resources, ns + "object", id=str(number), type="model", name=name)
        mesh = ET.SubElement(obj, ns + "mesh")
        vertices = ET.SubElement(mesh, ns + "vertices")
        triangles = ET.SubElement(mesh, ns + "triangles")
        indices = {}
        for facet in facets[name]:
            face = []
            for point in facet:
                if point not in indices:
                    indices[point] = len(indices)
                    ET.SubElement(vertices, ns + "vertex",
                                  dict(zip("xyz", (format(value, ".9g") for value in point), strict=True)))
                face.append(indices[point])
            ET.SubElement(triangles, ns + "triangle",
                          dict(zip(("v1", "v2", "v3"), map(str, face), strict=True)))
        ET.SubElement(build, ns + "item", objectid=str(number),
                      transform=IDENTITY_TRANSLATION.format(*item["translation_mm"]))

    with ZipFile(path, "x") as archive:
        contents = {
            "[Content_Types].xml": (
                f'<Types xmlns="{OPC}/content-types">'
                '<Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/>'
                '<Default Extension="model" ContentType="application/vnd.ms-package.3dmanufacturing-3dmodel+xml"/>'
                '</Types>'
            ).encode(),
            "_rels/.rels": (
                f'<Relationships xmlns="{OPC}/relationships">'
                '<Relationship Target="/3D/3dmodel.model" Id="rel0" '
                'Type="http://schemas.microsoft.com/3dmanufacturing/2013/01/3dmodel"/>'
                '</Relationships>'
            ).encode(),
            "3D/3dmodel.model": ET.tostring(model, encoding="utf-8", xml_declaration=True),
        }
        for name, payload in contents.items():
            entry = ZipInfo(name)
            entry.compress_type = ZIP_DEFLATED
            archive.writestr(entry, payload)


def read_census(doc, plan, native, require):
    parts = plan["parts"]
    expected_printed = {part for part, spec in parts.items() if spec["process"] == "fdm"}
    expected_references = {part for part, spec in parts.items() if spec["process"] == "bought"}
    require({obj.Name for obj in doc.PrintedParts.Group} == expected_printed,
            "Native printable-part inventory differs from routing plan")
    require({obj.Name for obj in doc.BoughtReference.Group} == expected_references,
            "Native reference inventory differs from routing plan")
    exploded_group = native.component(doc, plan["assembly_groups"]["exploded"])
    exploded = {obj.LinkedObject.Name: obj.Name for obj in exploded_group.Group}
    require(len(exploded) == len(exploded_group.Group) and set(exploded) == set(parts),
            "Exploded links do not represent all routed parts")
    fitted_group = native.component(doc, plan["assembly_groups"]["fitted"])
    fitted = {obj.LinkedObject.Name: obj for obj in fitted_group.Group}
    require(len(fitted) == len(fitted_group.Group) and set(fitted) == set(parts),
            "Fitted links do not represent all routed parts")
    rows = []
    for name, spec in parts.items():
        obj = native.component(doc, name)
        shape = native.shape(doc, name)
        require(shape.isValid() and shape.Volume > 0, f"{name}: invalid native solid")
        solids = len(shape.Solids)
        if spec["process"] == "fdm":
            require(solids == 1, f"{name}: disconnected native printable solid")
        fitted_link = fitted[name]
        exploded_link = native.component(doc, exploded[name])
        require(fitted_link.LinkPlacement.isIdentity()
                and max(abs(actual - expected) for actual, expected in zip(
                    native.bounds(fitted_link.Shape.BoundBox), native.bounds(shape.BoundBox), strict=True,
                )) < 1e-6, f"{name}: fitted geometry has moved")
        for link in (fitted_link, exploded_link):
            require(link.TypeId == "App::Link" and link.LinkedObject == obj
                    and abs(link.Shape.Volume - shape.Volume) < 1e-5,
                    f"{name}: presentation instance differs from its defining object")
        offset = exploded_link.LinkPlacement.Base
        rows.append({"name": name, "label": obj.Label, **spec,
                     "bounds": native.bounds(shape.BoundBox), "solids": solids,
                     "volume": shape.Volume, "links": [fitted_link.Name, exploded_link.Name],
                     "explode": [offset.x, offset.y, offset.z]})
    return rows


def export_step(doc, path, rows, native, maximum_delta, require):
    """Resolve the full fitted assembly into temporary exchange solids."""
    parts = [native.component(doc, row["name"]) for row in rows]
    exchange = App.newDocument("OTA_Exchange")
    try:
        resolved = []
        for part in parts:
            exchange_object = exchange.addObject("Part::Feature", part.Name)
            exchange_object.Label = part.Label
            exchange_object.Shape = part.Shape.copy(True, False)
            resolved.append(exchange_object)
        exchange.recompute()
        Part.export(resolved, str(path))
    finally:
        App.closeDocument(exchange.Name)
        App.setActiveDocument(doc.Name)

    step = Part.Shape()
    step.read(str(path))
    unmatched = list(step.Solids)
    require(step.isValid() and len(unmatched) == sum(len(part.Shape.Solids) for part in parts),
            "STEP solid count or geometry differs")
    evidence = {}
    for obj in parts:
        checks = []
        for shape in obj.Shape.Solids:
            bounds = native.bounds(shape.optimalBoundingBox(False, False))
            position_candidates = []
            for solid in unmatched:
                error = maximum_delta(bounds, native.bounds(solid.optimalBoundingBox(False, False)))
                if error < 0.01:
                    position_candidates.append((error, solid))
            volume_limit = max(0.001, shape.Volume * 1e-5)
            for error, solid in sorted(position_candidates, key=lambda item: item[0]):
                volume_error = abs(solid.Volume - shape.Volume)
                if volume_error <= volume_limit:
                    break
                difference = shape.cut(solid).Volume + solid.cut(shape).Volume
                if difference <= volume_limit:
                    break
            else:
                raise ValueError(f"{obj.Name}: STEP solid does not match the fitted native part")
            unmatched.remove(solid)
            checks.append({"bounds_delta_mm": error, "volume_integration_delta_mm3": volume_error})
        evidence[obj.Name] = checks
    return evidence


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--repo", type=Path, required=True, help="BR-Wagons checkout for verifier adapters")
    parser.add_argument("--master", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--plan", type=Path, default=Path(__file__).with_name("manufacturing_plan.json"))
    args = parser.parse_args()

    sys.path.insert(0, str(args.repo.resolve()))
    from engineering.adapters import manufacturing, native
    from engineering.adapters.common import maximum_delta, require, sha256
    from engineering.adapters.meshes import read_stl

    master = args.master.resolve(strict=True)
    output = args.output.resolve()
    plan = json.loads(args.plan.read_text(encoding="utf-8"))
    for route in ("Manufacture/STEP", "Manufacture/3MF", "Manufacture/FDM", "Verification"):
        (output / route).mkdir(parents=True, exist_ok=False)
    master_sha = sha256(master)
    doc = App.openDocument(str(master))
    try:
        native.recompute(doc)
        require(doc.Label == plan["document_label"], "Master label differs from the routing plan")
        rows = read_census(doc, plan, native, require)
        stem = master.stem
        step_path = output / "Manufacture/STEP" / f"{stem}_Empty.step"
        per_solid = export_step(doc, step_path, rows, native, maximum_delta, require)
        step_name = step_path.relative_to(output).as_posix()

        facets = {}
        stl = []
        groups = {}
        linear = plan["meshing"]["linear_deflection_mm"]
        angular = plan["meshing"]["angular_deflection_degrees"]
        for row in rows:
            if row["process"] != "fdm":
                continue
            name = row["name"]
            path = output / "Manufacture/FDM" / f"{name}.stl"
            oriented, _, _ = manufacturing.geometry_transform(native.shape(doc, name), row["orientation"])
            mesh = MeshPart.meshFromShape(
                Shape=oriented, LinearDeflection=linear, AngularDeflection=math.radians(angular), Relative=False,
            )
            mesh.write(str(path))
            facets[name] = read_stl(path)
            route = {"part": name, "process": "fdm", "file": path.relative_to(output).as_posix(),
                     "rotation": row["orientation"], "sha256": sha256(path), "triangles": len(facets[name]),
                     "linear_deflection_mm": linear, "angular_deflection_deg": angular}
            stl.append(route)
            groups.setdefault(row["group"], []).append(route)

        plates = []
        envelope = plan["layout_envelope_mm"]
        for group, routes in sorted(groups.items()):
            for number, items in enumerate(pack_layout(routes, facets, envelope), 1):
                path = output / "Manufacture/3MF" / f"{stem}_{group.title()}_{number:02d}_geometry_only.3mf"
                write_plate(path, items, facets)
                plates.append({"file": path.relative_to(output).as_posix(),
                               "sha256": sha256(path), "parts": items})

        manifest = {"native_sha256": master_sha, "print_parts_expected": len(stl), "stl": stl,
                    "step": [{"file": step_name, "sha256": sha256(step_path)}], "three_mf": plates}
        policy = {"export_paths": {"Manufacture/": "Manufacture/"}, "print_envelope_mm": envelope,
                  "step_configurations": [{"file": step_name, "exclude_groups": []}],
                  "step_bounds_tolerance_mm": 0.01, "step_relative_volume_tolerance": 0.001,
                  "mesh_bounds_tolerance_mm": 0.025, "mesh_relative_volume_tolerance": 0.01,
                  "mesh_vertex_tolerance_mm": 0.00003}
        step = manufacturing.verify_step(doc, output, policy, rows, manifest)
        actual, stl_readback = manufacturing.verify_stl(doc, output, policy, rows, manifest)
        plate_readback = manufacturing.verify_plates(output, policy, manifest, actual)
        require(sha256(master) == master_sha, "Native source bytes changed")
        verify = output / "Verification"
        write_json(verify / "export_manifest.json", manifest)
        write_json(verify / "native_census.json", rows)
        write_json(verify / "manufacturing-readback.json", {
            "status": "PASS", "native_sha256": master_sha, "step": step, "step_components": per_solid,
            "stl": stl_readback, "three_mf": plate_readback, "plate_envelope_mm": envelope,
            "step_bought_references": [row["name"] for row in rows if row["process"] == "bought"],
            "fresh_slicing": "NOT RUN", "physical_trials": "NOT RUN",
        })
        print(f"PASS. {len(stl)} native-derived STLs, {len(plates)} 3MF layouts and one fitted STEP.")
    finally:
        App.closeDocument(doc.Name)


if __name__ == "__main__":
    main()
