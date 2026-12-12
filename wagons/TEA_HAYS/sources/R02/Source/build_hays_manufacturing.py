"""Export Hays STL 85706 R02 print geometry and the fitted STEP assembly."""

import argparse
import json
import math
import sys
import xml.etree.ElementTree as ET
from collections import defaultdict
from pathlib import Path
from zipfile import ZIP_DEFLATED, ZipFile, ZipInfo

import FreeCAD as App
import MeshPart
import Part

MESH_LINEAR_MM = 0.01
MESH_ANGLE_DEG = 4.0
PLATE_ENVELOPE_MM = (165.0, 105.0, 100.0)
PLATE_GAP_MM = 5.0
PROCESSES = {"fdm": "FDM", "resin": "Resin"}
ASSEMBLY_EXCLUSIONS = {"coupon", "markings", "display-only"}
PREFIX = "BR_TEA_Hays_85706_R02"
THREEMF_CORE = "http://schemas.microsoft.com/3dmanufacturing/core/2015/02"
OPC_TYPES = "http://schemas.openxmlformats.org/package/2006/content-types"
OPC_RELATIONSHIPS = "http://schemas.openxmlformats.org/package/2006/relationships"
OPC_MODEL = "http://schemas.microsoft.com/3dmanufacturing/2013/01/3dmodel"


def parse_args():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--repo", type=Path, required=True, help="BR-Wagons trusted checker checkout")
    parser.add_argument("--master", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True, help="New directory for generated files")
    parser.add_argument("--plan", type=Path, default=Path(__file__).with_name("manufacturing_plan.json"))
    return parser.parse_args()


def write_json(path, data):
    path.write_text(json.dumps(data, indent=2, sort_keys=True) + "\n", encoding="utf-8")


def facet_bounds(facets):
    columns = zip(*(point for face in facets for point in face), strict=True)
    return [(min(column), max(column)) for column in columns]


def layouts(routes, meshes):
    width, depth, height = PLATE_ENVELOPE_MM
    dims = {}
    for route in routes:
        name = route["part"]
        bounding = facet_bounds(meshes[name])
        dims[name] = [far - min(0.0, near) for near, far in bounding]
    shelf_height = 0.0
    x = y = PLATE_GAP_MM
    plate = []
    for route in sorted(routes, key=lambda way: (-dims[way["part"]][1], way["part"])):
        item_width, item_depth, item_height = dims[route["part"]]
        if item_width > width - 2 * PLATE_GAP_MM or item_depth > depth - 2 * PLATE_GAP_MM or item_height > height:
            raise ValueError(f"{route['part']}: print cannot fit the geometry-only envelope")
        if x + item_width > width - PLATE_GAP_MM:
            x = PLATE_GAP_MM
            y += shelf_height + PLATE_GAP_MM
            shelf_height = 0.0
        if y + item_depth > depth - PLATE_GAP_MM:
            yield plate
            plate = []
            x = y = PLATE_GAP_MM
        plate.append({
            "part": route["part"], "label": route["label"], "stl": route["file"],
            "process": route["process"], "translation_mm": [round(x, 6), round(y, 6), 0.0],
        })
        x += item_width + PLATE_GAP_MM
        shelf_height = max(shelf_height, item_depth)
    if plate:
        yield plate


def write_plate(path, items, facets_by_name):
    ET.register_namespace("", THREEMF_CORE)
    ns = f"{{{THREEMF_CORE}}}"
    model = ET.Element(ns + "model", unit="millimeter")
    resources = ET.SubElement(model, ns + "resources")
    build = ET.SubElement(model, ns + "build")
    for index, item in enumerate(items, start=1):
        obj = ET.SubElement(resources, ns + "object", id=str(index), name=item["part"], type="model")
        mesh = ET.SubElement(obj, ns + "mesh")
        vertices = ET.SubElement(mesh, ns + "vertices")
        triangles = ET.SubElement(mesh, ns + "triangles")
        point_ids = {}
        for facet in facets_by_name[item["part"]]:
            ids = []
            for point in facet:
                if point not in point_ids:
                    point_ids[point] = len(point_ids)
                    ET.SubElement(vertices, ns + "vertex", **{
                        axis: format(value, ".9g") for axis, value in zip("xyz", point, strict=True)
                    })
                ids.append(str(point_ids[point]))
            ET.SubElement(triangles, ns + "triangle", **{
                f"v{corner}": value for corner, value in enumerate(ids, 1)
            })
        transform = "1 0 0 0 1 0 0 0 1 " + " ".join(str(value) for value in item["translation_mm"])
        ET.SubElement(build, ns + "item", objectid=str(index), transform=transform)
    types = (
        f'<Types xmlns="{OPC_TYPES}">'
        '<Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/>'
        '<Default Extension="model" ContentType="application/vnd.ms-package.3dmanufacturing-3dmodel+xml"/>'
        '</Types>'
    )
    links = (
        f'<Relationships xmlns="{OPC_RELATIONSHIPS}">'
        f'<Relationship Target="/3D/3dmodel.model" Id="rel0" Type="{OPC_MODEL}"/>'
        '</Relationships>'
    )
    with ZipFile(path, "w") as package:
        contents = {
            "[Content_Types].xml": types.encode(),
            "_rels/.rels": links.encode(),
            "3D/3dmodel.model": ET.tostring(model, encoding="utf-8", xml_declaration=True),
        }
        for name, data in contents.items():
            member = ZipInfo(name)
            member.compress_type = ZIP_DEFLATED
            package.writestr(member, data)


def resolve_plan(doc, plan, bounds, require):
    definitions = {
        obj.Name: obj for obj in doc.Objects
        if obj.TypeId != "App::Link" and "ManufacturingProcess" in obj.PropertiesList
    }
    require(set(definitions) == set(plan),
            f"Manufacturing definition names differ. Missing {sorted(set(plan) - set(definitions))}, "
            f"unexpected {sorted(set(definitions) - set(plan))}")
    linked = defaultdict(list)
    for obj in doc.Objects:
        if obj.TypeId == "App::Link" and obj.LinkedObject is not None:
            linked[obj.LinkedObject.Name].append(obj.Name)
    rows = []
    for name, spec in plan.items():
        obj = definitions[name]
        require(obj.DesignGroup == spec["group"], f"{name}: manufacturing group differs")
        require(str(obj.ManufacturingProcess).lower() == spec["process"],
                f"{name}: fabrication disposition differs")
        shape = obj.Shape
        require(not shape.isNull() and shape.isValid(), f"{name}: invalid native geometry")
        if spec["process"] in PROCESSES:
            require(len(shape.Solids) == 1 and shape.Volume > 0, f"{name}: loss of printable solid")
        rows.append({
            "name": name, "label": obj.Label, **spec, "solids": len(shape.Solids),
            "bounds": bounds(shape.BoundBox), "volume": shape.Volume, "links": sorted(linked[name]),
        })
    return definitions, rows


def match_step_solid(native, candidates, bounds, maximum_delta):
    native_bounds = bounds(native.optimalBoundingBox(False, False))
    volume_limit = max(0.001, native.Volume * 1e-5)
    for candidate in candidates:
        bounds_delta = maximum_delta(bounds(candidate.optimalBoundingBox(False, False)), native_bounds)
        if bounds_delta > 0.01:
            continue
        volume_delta = abs(candidate.Volume - native.Volume)
        if volume_delta <= volume_limit:
            return candidate, bounds_delta, volume_delta, None
        # Trimmed analytic faces can differ in integrated volume after a STEP round trip.
        # Require a tight geometric comparison when numerical integration alone disagrees.
        missing = native.cut(candidate)
        excess = candidate.cut(native)
        if missing.Volume + excess.Volume <= volume_limit:
            return candidate, bounds_delta, volume_delta, {
                "native_minus_step_mm3": missing.Volume,
                "step_minus_native_mm3": excess.Volume,
            }
    return None


def export_step(doc, output, definitions, rows, label, bounds, maximum_delta, require):
    path = output / "Manufacture" / "STEP" / f"{PREFIX}_{label}.step"
    sources = [definitions[row["name"]] for row in rows if row["group"] not in ASSEMBLY_EXCLUSIONS]
    state = doc.getObject(label)
    require(state is not None and all(link.TypeId == "App::Link" for link in state.Group),
            f"{label}: no native linked configuration")
    members = {link.LinkedObject.Name: link for link in state.Group}
    eligible: set[str] = {row["name"] for row in rows if row["group"] != "coupon"}
    require(len(members) == len(state.Group) and set(members) <= eligible,
            f"{label}: duplicate or unexpected native instance")
    for definition in sources:
        require(definition.Name in members, f"{label}: missing native instance of {definition.Name}")
        expected = definition.Shape
        actual = members[definition.Name].Shape
        require(
            len(actual.Solids) == len(expected.Solids)
            and maximum_delta(bounds(actual.BoundBox), bounds(expected.BoundBox)) <= 1e-6
            and abs(actual.Volume - expected.Volume) <= 1e-5,
            f"{label}: native presentation geometry differs for {definition.Name}",
        )
    Part.export(sources, str(path))
    export = Part.Shape()
    export.read(str(path))
    unmatched = list(export.Solids)
    solid_count = sum(len(obj.Shape.Solids) for obj in sources)
    require(export.isValid() and len(unmatched) == solid_count, f"{label}: invalid STEP or wrong solid count")
    max_box = max_volume = 0.0
    comparisons = {}
    for obj in sources:
        for native_solid in obj.Shape.Solids:
            result = match_step_solid(native_solid, unmatched, bounds, maximum_delta)
            require(result is not None, f"{label}: no matching solid for {obj.Name}")
            match, bounds_delta, volume_delta, cuts = result
            unmatched.remove(match)
            max_box = max(max_box, bounds_delta)
            max_volume = max(max_volume, volume_delta)
            if cuts is not None:
                comparisons.setdefault(obj.Name, []).append(cuts)
    route = {"file": path.relative_to(output).as_posix(), "exclude_groups": sorted(ASSEMBLY_EXCLUSIONS)}
    check = {
        "status": "PASS", "solids": solid_count,
        "bought_reference_parts": [row["name"] for row in rows if row["process"] == "bought"],
        "max_solid_optimal_bounds_delta_mm": max_box, "max_solid_volume_delta_mm3": max_volume,
        "symmetric_cut_comparisons": comparisons,
    }
    return [route], {label: check}


def main():
    args = parse_args()
    sys.path.insert(0, str(args.repo.resolve()))
    from engineering.adapters import manufacturing, native
    from engineering.adapters.common import maximum_delta, require, sha256
    from engineering.adapters.meshes import read_stl

    plan = json.loads(args.plan.read_text(encoding="utf-8"))
    master = args.master.resolve()
    output = args.output.resolve()
    output.mkdir(parents=True, exist_ok=False)
    for relative in ("Manufacture/STEP", "Manufacture/3MF", "Manufacture/FDM", "Manufacture/Resin",
                     "Manufacture/Fit_Trials/FDM", "Manufacture/Fit_Trials/Resin", "Verification"):
        (output / relative).mkdir(parents=True, exist_ok=True)
    native_sha = sha256(master)
    doc = App.openDocument(str(master))
    try:
        native.recompute(doc)
        require(doc.Label == plan["document_label"], "Wrong native document label for this route plan")
        definitions, rows = resolve_plan(doc, plan["parts"], native.bounds, require)
        step_configs, constituents = export_step(
            doc, output, definitions, rows, plan["assembly"], native.bounds, maximum_delta, require,
        )
        stl = []
        plates = []
        entries = defaultdict(list)
        facets = {}
        for row in rows:
            process = row["process"]
            if process not in PROCESSES:
                continue
            name = row["name"]
            coupon = row["group"] == "coupon"
            route = "Fit_Trials/" + PROCESSES[process] if coupon else PROCESSES[process]
            path = output / "Manufacture" / route / f"{name}.stl"
            oriented, _, _ = manufacturing.geometry_transform(definitions[name].Shape, row["orientation"])
            linear, angular = MESH_LINEAR_MM, MESH_ANGLE_DEG
            mesh = MeshPart.meshFromShape(
                Shape=oriented, LinearDeflection=linear,
                AngularDeflection=math.radians(angular), Relative=False,
            )
            mesh.write(str(path))
            facets[name] = read_stl(path)
            route = {
                "part": name, "label": row["label"], "process": process, "rotation": row["orientation"],
                "file": path.relative_to(output).as_posix(), "sha256": sha256(path),
                "triangles": len(facets[name]), "linear_deflection_mm": linear,
                "angular_deflection_deg": angular,
            }
            stl.append(route)
            entries[("Coupons_" if coupon else "Wagon_") + PROCESSES[process]].append(route)

        for plate_type, routes in sorted(entries.items()):
            for index, items in enumerate(layouts(routes, facets), 1):
                path = output / "Manufacture" / "3MF" / f"{PREFIX}_{plate_type}_{index:02d}_geometry_only.3mf"
                write_plate(path, items, facets)
                plates.append({"file": path.relative_to(output).as_posix(), "sha256": sha256(path), "parts": items})

        manifest = {
            "native_sha256": native_sha, "print_parts_expected": len(stl), "stl": stl, "three_mf": plates,
            "step": [{"file": config["file"], "sha256": sha256(output / config["file"])}
                     for config in step_configs],
        }
        policy = {
            "export_paths": {"Manufacture/": "Manufacture/"},
            "print_envelope_mm": PLATE_ENVELOPE_MM, "step_configurations": step_configs,
            "step_bounds_tolerance_mm": 0.01, "step_relative_volume_tolerance": 0.001,
            "mesh_bounds_tolerance_mm": 0.025, "mesh_relative_volume_tolerance": 0.01,
            "mesh_vertex_tolerance_mm": 0.00003,
        }
        report = {"native_sha256": native_sha, "geometry": {}}
        report["geometry"]["step"] = manufacturing.verify_step(doc, output, policy, rows, manifest)
        meshes, report["geometry"]["stl"] = manufacturing.verify_stl(doc, output, policy, rows, manifest)
        report["geometry"]["3mf"] = manufacturing.verify_plates(output, policy, manifest, meshes)
        report["step_components"] = constituents
        report["slicing"] = report["physical_trials"] = "NOT RUN"
        require(sha256(master) == native_sha, "Saved native source bytes changed")
        report["status"] = "PASS"
        write_json(output / "Verification" / "export_manifest.json", manifest)
        write_json(output / "Verification" / "native_census.json", rows)
        write_json(output / "Verification" / "manufacturing-readback.json", report)
        print(f"PASS. {len(stl)} STL files, {len(plates)} geometry-only 3MFs and {len(step_configs)} STEP assemblies.")
    finally:
        App.closeDocument(doc.Name)


if __name__ == "__main__":
    main()
