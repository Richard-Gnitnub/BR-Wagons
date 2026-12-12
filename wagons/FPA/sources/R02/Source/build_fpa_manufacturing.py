"""Export FPA R02's native solids and write source-bound verification contracts."""

import argparse
import hashlib
import json
import math
import shutil
import sys
import xml.etree.ElementTree as ET
from pathlib import Path
from zipfile import ZIP_DEFLATED, ZipFile, ZipInfo

import FreeCAD as App
import MeshPart
import Part

from spec import CONFIGS

parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument("--repo", type=Path, required=True, help="BR-Wagons trusted checker checkout")
parser.add_argument("--master", type=Path, required=True)
parser.add_argument("--output", type=Path, required=True)
args = parser.parse_args()
args.output = args.output.resolve()
sys.path.insert(0, str(args.repo.resolve()))

from engineering.adapters.common import require, sha256  # noqa: E402
from engineering.adapters.manufacturing import geometry_transform  # noqa: E402
from engineering.adapters.meshes import read_stl  # noqa: E402
from engineering.adapters.native import bounds, recompute  # noqa: E402

PARTS = {
    "SAA_FPA_frame": ("frame", "fdm", [0, 0, 1, 0], [5, 5, 0], [0, 0, 0]),
    "Suspension_A": ("frame", "resin", [1, 0, 0, -90], [3, 3, 0], [0, -17, 0]),
    "Suspension_B": ("frame", "resin", [1, 0, 0, 90], [3, 18, 0], [0, 17, 0]),
    "Buffer_LA": ("frame", "resin", [0, 1, 0, 90], [108, 18, 0], [-10, 0, 0]),
    "Buffer_LB": ("frame", "resin", [0, 1, 0, 90], [118, 18, 0], [-10, 0, 0]),
    "Buffer_RA": ("frame", "resin", [0, 1, 0, -90], [128, 18, 0], [10, 0, 0]),
    "Buffer_RB": ("frame", "resin", [0, 1, 0, -90], [138, 18, 0], [10, 0, 0]),
    "Air_brake_module": ("frame", "resin", [1, 0, 0, 180], [3, 34, 0], [0, 0, -15]),
    "Russell_container_shell_regular_rib_candidate": (
        "container", "resin", [0, 0, 1, 0], [28, 34, 0], [0, 0, 17]
    ),
    "Coal_load_carrier": ("load", "fdm", [1, 0, 0, 180], [5, 50, 0], [0, 0, 40]),
    "Wheelset_1": ("hardware", "reference", [0, 0, 1, 0], None, [0, 0, -10]),
    "Wheelset_2": ("hardware", "reference", [0, 0, 1, 0], None, [0, 0, -10]),
}
VIEWS = {
    "Empty_wagon": {"container", "load"},
    "Empty_container": {"load"},
    "Loaded_carrier": set(),
    "Exploded": set(),
}
MESH_LINEAR = 0.01
MESH_ANGLE = 5.0
THREEMF_CORE = "http://schemas.microsoft.com/3dmanufacturing/core/2015/02"
OPC_TYPES = "http://schemas.openxmlformats.org/package/2006/content-types"
OPC_RELATIONSHIPS = "http://schemas.openxmlformats.org/package/2006/relationships"
OPC_MODEL = "http://schemas.microsoft.com/3dmanufacturing/2013/01/3dmodel"


def output_json(path, data):
    path.write_text(json.dumps(data, indent=2) + "\n", encoding="utf-8")
    return {"path": str(path.relative_to(args.output)), "sha256": sha256(path)}


def plate(path, entries):
    ET.register_namespace("", THREEMF_CORE)
    prefix = f"{{{THREEMF_CORE}}}"
    model = ET.Element(prefix + "model", unit="millimeter")
    resources = ET.SubElement(model, prefix + "resources")
    build = ET.SubElement(model, prefix + "build")
    for index, (route, placement, facets) in enumerate(entries, start=1):
        item = ET.SubElement(resources, prefix + "object", id=str(index), type="model", name=route["part"])
        mesh = ET.SubElement(item, prefix + "mesh")
        vertices = ET.SubElement(mesh, prefix + "vertices")
        triangles = ET.SubElement(mesh, prefix + "triangles")
        vertex_ids = {}
        for facet in facets:
            ids = {}
            for corner, point in enumerate(facet, 1):
                if point not in vertex_ids:
                    vertex_ids[point] = len(vertex_ids)
                    ET.SubElement(vertices, prefix + "vertex", **{
                        axis: format(value, ".9g") for axis, value in zip("xyz", point, strict=True)
                    })
                ids[f"v{corner}"] = str(vertex_ids[point])
            ET.SubElement(triangles, prefix + "triangle", **ids)
        transform = "1 0 0 0 1 0 0 0 1 " + " ".join(str(value) for value in placement)
        ET.SubElement(build, prefix + "item", objectid=str(index), transform=transform)
    members = {
        "[Content_Types].xml": (
            f'<Types xmlns="{OPC_TYPES}">'
            '<Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/>'
            '<Default Extension="model" ContentType="application/vnd.ms-package.3dmanufacturing-3dmodel+xml"/>'
            '</Types>'
        ).encode(),
        "_rels/.rels": (
            f'<Relationships xmlns="{OPC_RELATIONSHIPS}">'
            f'<Relationship Target="/3D/3dmodel.model" Id="rel0" Type="{OPC_MODEL}"/>'
            '</Relationships>'
        ).encode(),
        "3D/3dmodel.model": ET.tostring(model, encoding="utf-8", xml_declaration=True),
    }
    with ZipFile(path, "w", compression=ZIP_DEFLATED) as archive:
        for name, content in members.items():
            member = ZipInfo(name)
            member.compress_type = ZIP_DEFLATED
            archive.writestr(member, content)
    return {
        "file": path.relative_to(args.output).as_posix(),
        "sha256": sha256(path),
        "parts": [
            {"part": route["part"], "label": route["label"], "stl": route["file"],
             "translation_mm": placement, "process": route["process"]}
            for route, placement, _ in entries
        ],
    }


def write_stl(part, orientation, path):
    oriented, _, _ = geometry_transform(part.Shape, orientation)
    mesh = MeshPart.meshFromShape(
        Shape=oriented, LinearDeflection=MESH_LINEAR, AngularDeflection=math.radians(MESH_ANGLE), Relative=False,
    )
    mesh.write(str(path))
    facets = read_stl(path)
    require(len(facets) == mesh.CountFacets and mesh.isSolid(), f"{part.Label}: disconnected/non-solid mesh")
    return facets


def feature(name, part, void, material):
    return {"id": name, "part": part, "void_points_mm": void, "material_points_mm": material}


def measurement(name, expected, *terms):
    return {"id": name, "expected_mm": expected, "tolerance_mm": .00002,
            "terms": [[obj.Name, measure] for obj, measure in terms]}


def edit(sheet, alias, value, expected, target, field, dependent, *, volume_changed):
    return {"alias": alias, "original": sheet.getContents(sheet.getCellFromAlias(alias)), "edited": value,
            "measure": [target.Name, field], "component": dependent.Name,
            "expected_delta": expected, "change_volume": volume_changed}


def main():
    root = args.output
    root.mkdir(parents=True, exist_ok=False)
    for name in ("Native", "Manufacture/FDM", "Manufacture/Resin", "Manufacture/3MF", "Manufacture/STEP", "Verification"):
        (root / name).mkdir(parents=True, exist_ok=True)
    master = root / "Native" / args.master.name
    shutil.copyfile(args.master, master)
    source_sha = sha256(master)
    with ZipFile(master) as native:
        xml = ET.fromstring(native.read("Document.xml"))
    doc = App.openDocument(str(master))
    try:
        recompute(doc)
        definitions = [obj for obj in doc.Objects if "ManufacturingProcess" in obj.PropertiesList]
        parts = {obj.Label: obj for obj in definitions}
        require(len(definitions) == len(parts) == len(PARTS) and set(parts) == set(PARTS),
                "Manufacturing definitions differ from nominal R01 candidate")
        native_inventory = {row.get("name"): row.get("type") for row in xml.findall("./Objects/Object")}
        require(native_inventory == {obj.Name: obj.TypeId for obj in doc.Objects},
                "Persisted and reopened inventories differ")
        certificate = xml.find("./Properties/Property[@name='Uid']/Uuid")
        require(certificate is not None, "Native master lacks UUID")
        properties = sorted({row.get("type") for row in xml.findall(".//Property")})
        inventory = sorted(native_inventory.items())
        inventory_sha = hashlib.sha256(json.dumps(inventory, separators=(",", ":")).encode()).hexdigest()
        references = {"Wheelset_1", "Wheelset_2"}
        census = []
        stl_routes = []
        plate_entries = {"fdm": [], "resin": []}
        step_configs = []
        link_configurations = {}
        for label, obj in parts.items():
            role, process, orientation, placement, explosion = PARTS[label]
            actual_process = str(obj.ManufacturingProcess).lower() if label not in references else "reference"
            require(process == actual_process and bool(obj.HardwareReference) == (label in references),
                    f"{label}: manufacturing or purchase reference disposition differs")
            shape = obj.Shape
            require(shape.isValid() and len(shape.Solids) == 1 and shape.Volume > 0, f"Invalid part: {label}")
            links = [f"Exploded_{label}" if view == "Exploded" else f"Link_{view}_{label}"
                     for view, exclusions in VIEWS.items() if role not in exclusions]
            census.append({"name": obj.Name, "label": label, "group": role, "process": process,
                           "orientation": orientation, "links": links, "solids": len(shape.Solids),
                           "volume": round(shape.Volume, 9), "bounds": [round(v, 9) for v in bounds(shape.BoundBox)]})
            if placement is None:
                continue
            process_dir = "FDM" if process == "fdm" else "Resin"
            printable = root / "Manufacture" / process_dir / f"{label}.stl"
            facets = write_stl(obj, orientation, printable)
            route = {"file": printable.relative_to(root).as_posix(), "sha256": sha256(printable),
                     "part": obj.Name, "label": label, "process": process, "triangles": len(facets),
                     "rotation": orientation, "linear_deflection_mm": MESH_LINEAR,
                     "angular_deflection_deg": MESH_ANGLE}
            stl_routes.append(route)
            plate_entries[process].append((route, placement, facets))
        for view, exclusions in VIEWS.items():
            link_configurations[view] = {
                (f"Exploded_{label}" if view == "Exploded" else f"Link_{view}_{label}"): {
                    "part": obj.Name, "translate_mm": PARTS[label][4] if view == "Exploded" else [0, 0, 0],
                }
                for label, obj in parts.items() if PARTS[label][0] not in exclusions
            }
            if view != "Exploded":
                delivered = root / "Manufacture" / "STEP" / f"{view}.step"
                Part.export([parts[label] for label in CONFIGS[view]], str(delivered))
                step_configs.append({"file": delivered.relative_to(root).as_posix(), "exclude_groups": sorted(exclusions)})
        plate_paths = [root / "Manufacture/3MF/BR_FPA_R02_FDM_geometry_only.3mf",
                       root / "Manufacture/3MF/BR_FPA_R02_Resin_geometry_only.3mf"]
        plates = [plate(path, plate_entries[process]) for path, process in zip(plate_paths, plate_entries, strict=True)]
        census_witness = output_json(root / "Verification/native_census.json", census)
        export_witness = output_json(root / "Verification/export_manifest.json", {
            "native_sha256": source_sha, "print_parts_expected": len(stl_routes), "stl": stl_routes,
            "step": [{"file": config["file"], "sha256": sha256(root / config["file"])} for config in step_configs],
            "three_mf": plates,
        })
        sheet = doc.getObject("Parameters")
        wheelbase = 6325 / 76.2
        left_wheel, right_wheel = parts["Wheelset_1"], parts["Wheelset_2"]
        shell = parts["Russell_container_shell_regular_rib_candidate"]
        carrier = parts["Coal_load_carrier"]
        frame = parts["SAA_FPA_frame"]
        left_buffer, right_buffer = parts["Buffer_LA"], parts["Buffer_RA"]
        no_collision = {"minimum_mm": 0, "maximum_mm": .001}
        policy = {
            "basis": "FPA 400193 R02 provisional native candidate. Fixed design datums from verified R01 source.",
            "contract_revision": "R02",
            "master": master.relative_to(root).as_posix(),
            "census": census_witness, "exports": export_witness,
            "document_label": doc.Label, "document_uuid": certificate.get("value"),
            "object_count": len(inventory), "object_inventory_sha256": inventory_sha,
            "native_property_types": properties, "component_count": len(census),
            "allow_headless_native": True, "link_configurations": link_configurations,
            "spreadsheet": "Parameters",
            "expressions": {
                "Box": {"Length": "Parameters.LOB - 2 * Parameters.BufferProjection"},
                "Cylinder006": {"Radius": "Parameters.BearingDiameter / 2"},
                "Box142": {"Width": "Parameters.ContainerWidth - 2 * Parameters.RibDepth - 2 * Parameters.Wall"},
                "Box143": {"Length": "Parameters.ContainerLength - 2 * Parameters.RibDepth - 2 * Parameters.Wall - 2 * Parameters.LoadClearance"},
                "Cylinder038": {".Placement.Base.x": "-1 * Parameters.WB / 2"},
            },
            "dimensions": [
                measurement("wheelbase", wheelbase, (right_wheel, "Center.x"), (left_wheel, "Center.x")),
                measurement("buffer-span", 11251 / 76.2, (right_buffer, "XMax"), (left_buffer, "XMin")),
                measurement("container-length", 120, (shell, "XLength")),
                measurement("container-width", 32, (shell, "YLength")),
                measurement("container-height", 26, (shell, "ZLength")),
                measurement("container-seat", 17, (shell, "ZMin")),
                measurement("carrier-length", 116.4, (carrier, "XLength")),
            ],
            "parameter_edits": [
                edit(sheet, "WB", str(wheelbase + 2), 1, right_wheel, "Center.x", right_wheel, volume_changed=False),
                edit(sheet, "Wall", "1", -.3, carrier, "XLength", carrier, volume_changed=True),
                edit(sheet, "ContainerLength", "122", 2, shell, "XLength", shell, volume_changed=True),
            ],
            "features": [
                feature("open-container-and-floor", shell.Name, [[0, 0, 30], [0, 0, 18.1]],
                        [[0, 0, 17.4], [0, 15.0, 30], [0, -15.0, 30]]),
                feature("open-ballast-pocket", frame.Name, [[0, 0, 16]], [[0, 0, 14]]),
                feature("blind-bearing-seats-a", parts["Suspension_A"].Name,
                        [[-wheelbase / 2, -12, 6.3], [wheelbase / 2, -12, 6.3]],
                        [[-wheelbase / 2, -13.45, 6.3], [wheelbase / 2, -13.45, 6.3]]),
                feature("blind-bearing-seats-b", parts["Suspension_B"].Name,
                        [[-wheelbase / 2, 12, 6.3], [wheelbase / 2, 12, 6.3]],
                        [[-wheelbase / 2, 13.45, 6.3], [wheelbase / 2, 13.45, 6.3]]),
            ],
            "clearances": [
                {"id": "container-on-runners", "part": shell.Name, "against": frame.Name, **no_collision},
                {"id": "carrier-to-container", "part": carrier.Name, "against": shell.Name,
                 "minimum_mm": .1499, "maximum_mm": .1501},
            ],
            "sweeps": [],
            "sweeps_not_applicable": "No mobile coupler hardware is defined. Curves require separate running verification.",
            "overlap_mm3": .00001,
            "step_configurations": step_configs,
            "export_paths": {key: key for key in ("Manufacture/FDM/", "Manufacture/Resin/", "Manufacture/3MF/", "Manufacture/STEP/")},
            "print_envelope_mm": [150, 120, 100],
            "step_bounds_tolerance_mm": .01, "step_relative_volume_tolerance": .001,
            "mesh_bounds_tolerance_mm": .025, "mesh_relative_volume_tolerance": .01, "mesh_vertex_tolerance_mm": .00003,
            "archived_slice_not_applicable": "R02 native exports are newly generated. R01 neutral geometry is a separate delivery.",
        }
        (root.parent / "FPA.json").write_text(json.dumps(policy, indent=2) + "\n", encoding="utf-8")
    finally:
        App.closeDocument(doc.Name)
    require(sha256(master) == source_sha, "Export changed the saved native source")


main()
