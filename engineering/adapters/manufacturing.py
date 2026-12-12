"""Compare actual manufacturing files to native geometry and build contracts."""

import math
from collections import Counter, defaultdict
from collections.abc import Iterable
from itertools import product
from pathlib import Path
from typing import Any

import FreeCAD as App
import Mesh
import MeshPart
import Part

from engineering.adapters.common import Record, maximum_delta, require, sha256, source_path
from engineering.adapters.meshes import Facet, Point, contains, read_plate, read_stl
from engineering.adapters.native import bounds, section_samples, shape


def mapped_export(source: Path, policy: Record, original_path: str) -> Path:
    for prefix, directory in policy["export_paths"].items():
        if original_path.startswith(prefix):
            return source_path(source, directory + original_path.removeprefix(prefix))
    raise ValueError(f"No manufacturing route for {original_path}")


def geometry_transform(native: Any, orientation: list[float]) -> tuple[Any, Any, Any]:
    rotation = App.Rotation(App.Vector(*orientation[:3]), orientation[3])
    result = native.copy()
    if orientation[3]:
        result.rotate(App.Vector(), App.Vector(*orientation[:3]), orientation[3])
    box = result.optimalBoundingBox(False, False)
    translation = App.Vector(-box.XMin, -box.YMin, -box.ZMin)
    result.translate(translation)
    return result, rotation, translation


def _vertex_match(reference: Iterable[Point], target: Iterable[Point], tolerance: float) -> dict[Point, Point]:
    def key(point: Point) -> tuple[int, ...]:
        return tuple(math.floor(value / tolerance) for value in point)

    grid: dict[tuple[int, ...], list[Point]] = defaultdict(list)
    for point in set(reference):
        grid[key(point)].append(point)
    matched: dict[Point, Point] = {}
    for point in set(target):
        if point in grid.get(key(point), ()):
            matched[point] = point
            continue
        candidates = [
            candidate for cell in product(*(range(i-1, i+2) for i in key(point)))
            for candidate in grid.get(cell, ()) if maximum_delta(candidate, point) <= tolerance
        ]
        require(candidates, f"No fresh native-mesh vertex near exported point {point}")
        matched[point] = min(candidates, key=lambda candidate: math.dist(candidate, point))
    return matched


def compare_tessellation(native: Any, actual: list[Facet], tolerance: float) -> dict[str, int]:
    """Match both sets of surface vertices despite different valid face diagonals."""
    points, faces = native.Topology
    reference = {(point.x, point.y, point.z) for point in points}
    exported = {point for facet in actual for point in facet}
    _vertex_match(reference, exported, tolerance)
    _vertex_match(exported, reference, tolerance)
    return {"reference_facets": len(faces), "actual_facets": len(actual)}

def inspected_stl(path: Path, actual_facets: int) -> Any:
    mesh = Mesh.Mesh(str(path))
    require(mesh.CountFacets == actual_facets, f"{path.name}: faceting reader count differs")
    require(mesh.isSolid() and not mesh.hasNonManifolds() and not mesh.hasNonUniformOrientedFacets()
            and not mesh.hasCorruptedFacets(), f"{path.name}: STL watertightness or orientation failed")
    require(mesh.countComponents() == 1, f"{path.name}: STL has disconnected printable regions")
    return mesh


def verify_stl(
    doc: Any, source: Path, policy: Record, rows: list[Record], contract: Record,
) -> tuple[dict[str, list[Facet]], list[Record]]:
    expected = {row["name"]: row for row in rows if row["process"] in {"resin", "fdm"}}
    listed = [row["part"] for row in contract["stl"]]
    require(len(listed) == len(expected) == contract["print_parts_expected"] and set(listed) == set(expected),
            "STL routes differ from printable native census")
    meshes: dict[str, list[Facet]] = {}
    reports: list[Record] = []
    for route in contract["stl"]:
        part = route["part"]
        definition = expected[part]
        require(route["process"] == definition["process"] and route["rotation"] == definition["orientation"],
                f"{part}: incorrect production process or print orientation")
        path = mapped_export(source, policy, route["file"])
        facets = read_stl(path)
        mesh = inspected_stl(path, len(facets))
        require(len(facets) == route["triangles"], f"{part}: STL facet count differs")
        oriented, _, _ = geometry_transform(shape(doc, part), route["rotation"])
        bbox = maximum_delta(bounds(oriented.optimalBoundingBox(False, False)), bounds(mesh.BoundBox))
        require(bbox <= policy["mesh_bounds_tolerance_mm"], f"{part}: STL bounds differ by {bbox:.8g} mm")
        require(mesh.Volume > 0, f"{part}: mesh lacks positive volume")
        relative_volume = abs(oriented.Volume - mesh.Volume) / oriented.Volume
        require(relative_volume <= policy["mesh_relative_volume_tolerance"],
                f"{part}: STL-relative volume error {relative_volume:.8g}")
        fresh = MeshPart.meshFromShape(
            Shape=oriented, LinearDeflection=route["linear_deflection_mm"],
            AngularDeflection=math.radians(route["angular_deflection_deg"]), Relative=False,
        )
        try:
            compare_tessellation(fresh, facets, policy["mesh_vertex_tolerance_mm"])
        except ValueError as error:
            raise ValueError(f"{part}: {error}") from error
        meshes[part] = facets
        reports.append({"part": part, "route": route["process"], "file": route["file"],
                        "sha256": sha256(path), "facets": len(facets),
                        "bounds_delta_mm": bbox, "relative_volume_error": relative_volume})
    return meshes, reports


def verify_step(doc: Any, source: Path, policy: Record, rows: list[Record], contract: Record) -> Record:
    outputs = []
    routes = {entry["file"]: entry for entry in contract["step"]}
    for config in policy["step_configurations"]:
        route = routes.pop(config["file"])
        path = mapped_export(source, policy, route["file"])
        constituents = [shape(doc, row["name"]) for row in rows if row["group"] not in config["exclude_groups"]]
        reference = Part.Compound(constituents)
        actual = Part.Shape()
        actual.read(str(path))
        expected_box = bounds(reference.BoundBox)
        box_error = maximum_delta(expected_box, bounds(actual.BoundBox))
        volume_error = abs(reference.Volume - actual.Volume)
        require(actual.isValid() and len(actual.Solids) == len(reference.Solids)
                and box_error <= policy["step_bounds_tolerance_mm"]
                and volume_error <= max(0.015, reference.Volume * policy["step_relative_volume_tolerance"]),
                f"{path.name}: assembly STEP differs from native solids")
        outputs.append({"file": route["file"], "solids": len(actual.Solids), "sha256": sha256(path),
                        "bounds_delta_mm": box_error, "volume_delta_mm3": volume_error})
    require(not routes, "STEP file has no configured assembly")
    return {"files": outputs}


def verify_plates(source: Path, policy: Record, contract: Record, meshes: dict[str, list[Facet]]) -> Record:
    plates = []
    covered: Counter[str] = Counter()
    for route in contract["three_mf"]:
        path = mapped_export(source, policy, route["file"])
        items = read_plate(path, route["parts"], meshes, policy["print_envelope_mm"], 0.0001)
        covered.update(item["part"] for item in items)
        plates.append({"file": route["file"], "sha256": sha256(path), "items": items})
    require(covered == Counter(meshes.keys()), "3MF printable instances do not cover STL inventory exactly")
    return {"plates": plates, "printable_instances": sum(covered.values())}


def verify_features(
    doc: Any, source: Path, policy: Record, contract: Record, meshes: dict[str, list[Facet]],
) -> Record:
    stls = {row["part"]: row for row in contract["stl"]}
    plates = {item["part"]: route["file"] for route in contract["three_mf"] for item in route["parts"]}
    evidence = {}
    for spec in policy["features"]:
        void, solid = section_samples(doc, spec)
        part = spec["part"]
        orient = stls[part]["rotation"]
        _, rotation, translation = geometry_transform(shape(doc, part), orient)

        def in_mesh(point: Any) -> bool:
            transformed = rotation.multVec(point) + translation
            coordinate = (transformed.x, transformed.y, transformed.z)
            return contains(meshes[part], coordinate)

        fail_void = [list(point) for point in void if in_mesh(point)]
        fail_solid = [list(point) for point in solid if not in_mesh(point)]
        require(not (fail_void or fail_solid),
                f"{spec['id']}: STL obstructed void samples {fail_void}, missing material {fail_solid}")
        evidence[spec["id"]] = {
            "native": part,
            "stl": stls[part]["file"],
            "stl_sha256": sha256(mapped_export(source, policy, stls[part]["file"])),
            "printable_3mf": plates[part],
            "void_samples": len(void),
            "material_samples": len(solid),
        }
    return {"features": evidence, "3mf_basis": "Verify actual printable 3MF item facets match inspected STL"}


def archived_slice(source: Path, policy: Record, record: Record, contract: Record) -> Record:
    """Verify the archived import and coupon slice evidence for the exact delivered files."""
    require(record["status"] == "PASS" and record["native_sha256"] == contract["native_sha256"],
            "Historical slicing evidence uses different native source or failed")
    evidence = {row["file"]: row for row in record["package_info"]}
    expected = {row["file"]: len(row["parts"]) for row in contract["three_mf"]}
    require(evidence.keys() == expected.keys(), "Historical package readback census differs")
    for filename, row in evidence.items():
        require(row["status"] == "PASS" and row["readback_objects"] == expected[filename]
                and row["sha256"] == sha256(mapped_export(source, policy, filename)),
                f"Historical package readback fails or refers to a different file: {filename}")
    coupon = record["fdm_trial"]
    require(coupon["status"] == "PASS" and coupon["layer_count"] > 0 and not coupon["warnings"]
            and coupon["sha256"] == sha256(mapped_export(source, policy, coupon["file"])),
            "Historical FDM coupon slice is missing, unsuccessful or bound to a different STL")
    return {"evidence": "archived", "runtime": record["engine"], "coupon": coupon,
            "fresh_slice": "NOT RUN", "physical_trials": "NOT RUN"}
