"""Read binary STL and geometry-only 3MF build items without loading model code."""

import math
import struct
import xml.etree.ElementTree as ET
from collections import Counter
from collections.abc import Iterable
from pathlib import Path
from zipfile import ZipFile

from engineering.adapters.common import Record, maximum_delta, require

Point = tuple[float, float, float]
Facet = tuple[Point, Point, Point]
_STL = struct.Struct("<12fH")
_FLOAT3 = struct.Struct("<3f")
_CORE = "{http://schemas.microsoft.com/3dmanufacturing/core/2015/02}"
_REL = "{http://schemas.openxmlformats.org/package/2006/relationships}"
_REL_TYPE = "http://schemas.microsoft.com/3dmanufacturing/2013/01/3dmodel"
_MEMBERS = {"[Content_Types].xml", "_rels/.rels", "3D/3dmodel.model"}
_IDENTITY = [1.0, 0.0, 0.0, 0.0, 1.0, 0.0, 0.0, 0.0, 1.0]


def read_stl(path: Path) -> list[Facet]:
    data = path.read_bytes()
    require(len(data) >= 84, f"{path.name}: incomplete STL header")
    count, = struct.unpack_from("<I", data, 80)
    require(count > 0 and len(data) == 84 + count * _STL.size, f"{path.name}: invalid STL facet count")
    facets = [(row[3:6], row[6:9], row[9:12]) for row in _STL.iter_unpack(memoryview(data)[84:])]
    require(all(math.isfinite(value) for facet in facets for point in facet for value in point),
            f"{path.name}: non-finite STL vertex")
    return facets


def oriented_triangles(facets: Iterable[Facet]) -> Counter[Facet]:
    """Match reordered faces and cyclic corners while preserving winding."""
    return Counter(min((a, b, c), (b, c, a), (c, a, b)) for a, b, c in facets)


def _finite_vector(values: Iterable[str], size: int, label: str) -> list[float]:
    data = [float(value) for value in values]
    require(len(data) == size and all(map(math.isfinite, data)), f"Invalid {label}")
    return data


def _read_item(facet_mesh: ET.Element, label: str) -> list[Facet]:
    vertices = [
        _FLOAT3.unpack(_FLOAT3.pack(*_finite_vector(
            (vertex.attrib[axis] for axis in "xyz"), 3, f"{label} vertex"
        )))
        for vertex in facet_mesh.findall(f"{_CORE}vertices/{_CORE}vertex")
    ]
    faces = [tuple(int(node.attrib[f"v{i}"]) for i in range(1, 4))
             for node in facet_mesh.findall(f"{_CORE}triangles/{_CORE}triangle")]
    require(vertices and faces, f"{label}: missing mesh geometry")
    require(
        all(len(set(face)) == 3 and all(0 <= i < len(vertices) for i in face) for face in faces),
        f"{label}: invalid facet indices",
    )
    return [(vertices[a], vertices[b], vertices[c]) for a, b, c in faces]


def read_plate(
    path: Path, expected: list[Record], meshes: dict[str, list[Facet]], envelope: list[float],
    tolerance: float,
) -> list[Record]:
    """Check resolved printable instances, mesh geometry and placement."""
    with ZipFile(path) as package:
        require(len(package.namelist()) == len(_MEMBERS) and set(package.namelist()) == _MEMBERS,
                f"{path.name}: unexpected 3MF members")
        require(package.testzip() is None, f"{path.name}: damaged 3MF member")
        rels = ET.fromstring(package.read("_rels/.rels"))
        model_links = [
            row.get("Target") for row in rels.findall(f"{_REL}Relationship")
            if row.get("Type") == _REL_TYPE and row.get("TargetMode") != "External"
        ]
        require(model_links == ["/3D/3dmodel.model"], f"{path.name}: wrong or missing 3MF model link")
        model = ET.fromstring(package.read("3D/3dmodel.model"))
    require(model.tag == _CORE + "model" and model.get("unit") == "millimeter",
            f"{path.name}: wrong 3MF unit or model type")
    objects = model.findall(f"{_CORE}resources/{_CORE}object")
    resources = {item.attrib["id"]: item for item in objects}
    require(len(objects) == len(resources), f"{path.name}: duplicate 3MF resource identity")
    expected_by_name = {row["part"]: row for row in expected}
    items = model.findall(f"{_CORE}build/{_CORE}item")
    require(all(item.get("printable", "1") in {"true", "1"} for item in items),
            f"{path.name}: non-printable build item")
    names = [resources[item.attrib["objectid"]].attrib["name"] for item in items]
    require(Counter(names) == Counter(row["part"] for row in expected),
            f"{path.name}: printable build items differ, missing "
            f"{sorted(set(expected_by_name) - set(names))}, unexpected {sorted(set(names) - set(expected_by_name))}")
    require(len(objects) == len(items) == len(expected_by_name),
            f"{path.name}: duplicate or unbuilt 3MF resources")
    results: list[Record] = []
    for item, name in zip(items, names, strict=True):
        row = expected_by_name[name]
        detail = f"{path.name}/{name}"
        transform = _finite_vector(item.attrib["transform"].split(), 12, detail)
        require(maximum_delta(transform, _IDENTITY + row["translation_mm"]) <= tolerance,
                f"{detail}: print placement or orientation differs")
        resource = resources[item.attrib["objectid"]]
        mesh = resource.find(_CORE + "mesh")
        require(mesh is not None and resource.get("type", "model") == "model",
                f"{detail}: printable item does not reference a direct model mesh")
        if mesh is None:
            raise ValueError(f"{detail}: missing mesh")
        actual = _read_item(mesh, detail)
        require(oriented_triangles(actual) == oriented_triangles(meshes[name]),
                f"{detail}: actual 3MF mesh differs from STL")
        columns = list(zip(*(point for face in actual for point in face), strict=True))
        lower = [min(col) + transform[9+i] for i, col in enumerate(columns)]
        upper = [max(col) + transform[9+i] for i, col in enumerate(columns)]
        require(min(lower) >= -tolerance and abs(lower[2]) <= tolerance
                and all(value <= limit + tolerance for value, limit in zip(upper, envelope, strict=True)),
                f"{detail}: print outside layout or above bed")
        for previous in results:
            old_lower, old_upper = previous["bounds_mm"]
            overlap = all(min(upper[i], old_upper[i]) - max(lower[i], old_lower[i]) > tolerance
                          for i in (0, 1))
            require(not overlap, f"{detail}: layout overlaps {previous['part']}")
        results.append({"part": name, "facets": len(actual), "bounds_mm": [lower, upper]})
    return results


def _subtract(a: Point, b: Point) -> Point:
    return (a[0] - b[0], a[1] - b[1], a[2] - b[2])


def _cross(a: Point, b: Point) -> Point:
    return (a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0])


def _dot(a: Point, b: Point) -> float:
    return sum(x * y for x, y in zip(a, b, strict=True))


def contains(facets: Iterable[Facet], point: Point) -> bool:
    """Classify a point away from faces with oriented-mesh ray crossings."""
    hits: list[float] = []
    direction = (1.0, 0.397629, 0.231571)
    for corner, second, third in facets:
        edge_a, edge_b = _subtract(second, corner), _subtract(third, corner)
        cross = _cross(direction, edge_b)
        determinant = _dot(edge_a, cross)
        if abs(determinant) < 1e-12:
            continue
        offset = _subtract(point, corner)
        u = _dot(offset, cross) / determinant
        cross = _cross(offset, edge_a)
        v = _dot(direction, cross) / determinant
        distance = _dot(edge_b, cross) / determinant
        if u >= -1e-9 and v >= -1e-9 and u + v <= 1.0 + 1e-9 and distance > 1e-6:
            hits.append(distance)
    crossings = sum(a - b > 1e-6 for a, b in zip(sorted(hits), [0.0, *sorted(hits)], strict=False))
    return bool(crossings % 2)
