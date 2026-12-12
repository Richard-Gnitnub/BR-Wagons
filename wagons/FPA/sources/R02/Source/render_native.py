"""Render the saved FPA linked views directly from native FreeCAD geometry."""

from __future__ import annotations

import argparse
import hashlib
import json
from math import radians
from pathlib import Path
from typing import Any

import FreeCAD as App
import MeshPart
import numpy as np
from PIL import Image

from spec import PARTS

# Position and zoom are fitted from the geometry. Colors identify candidate parts.
CAMERA = {
    "Empty_wagon": ("empty-wagon.png", 125, 29, (1280, 600)),
    "Empty_container": ("empty-container.png", 125, 29, (1280, 600)),
    "Loaded_carrier": ("loaded-carrier.png", 125, 29, (1280, 600)),
    "Exploded": ("exploded.png", 125, 20, (1280, 880)),
}
DEFLECTION_MM = 0.035
ANGLE_DEG = 8.0
PALETTE = {part["name"]: np.array(part["colour"]) for part in PARTS}


def tessellate(link: Any) -> tuple[np.ndarray, np.ndarray]:
    mesh = MeshPart.meshFromShape(
        Shape=link.Shape, LinearDeflection=DEFLECTION_MM,
        AngularDeflection=radians(ANGLE_DEG), Relative=False,
    )
    points, indices = mesh.Topology
    vertices = np.array([(float(point.x), float(point.y), float(point.z)) for point in points])
    return vertices[np.array(indices)], PALETTE[link.LinkedObject.Label]


def rasterize(
    triangles: list[tuple[np.ndarray, np.ndarray]], azimuth_deg: float, elevation_deg: float,
    size: tuple[int, int],
) -> Image.Image:
    width, height = size
    azimuth, elevation = np.radians([azimuth_deg, elevation_deg])
    camera = np.array([
        np.cos(azimuth) * np.cos(elevation),
        np.sin(azimuth) * np.cos(elevation),
        np.sin(elevation),
    ])
    right = np.cross([0, 0, 1], camera)
    right /= np.linalg.norm(right)
    basis = np.array([right, np.cross(camera, right), camera]).T
    coordinates = np.concatenate([vertices.reshape(-1, 3) for vertices, _ in triangles]) @ basis
    bottom, top = coordinates[:, :2].min(0), coordinates[:, :2].max(0)
    scale = min((width - 98) / (top[0] - bottom[0]), (height - 98) / (top[1] - bottom[1]))
    center = (bottom + top) / 2
    image = np.full((height, width, 3), [244, 246, 247], dtype=np.uint8)
    zbuffer = np.full((height, width), -np.inf)
    light = np.array([-.38, .4, .85])
    light /= np.linalg.norm(light)

    for vertices, base_colour in triangles:
        normal = np.cross(vertices[:, 1] - vertices[:, 0], vertices[:, 2] - vertices[:, 0])
        normal /= np.maximum(np.linalg.norm(normal, axis=1), 1e-12)[:, None]
        colours = np.uint8(255 * np.minimum(base_colour * (.55 + .7 * np.maximum(normal @ light, 0))[:, None], 1))
        projected = vertices @ basis
        projected[:, :, 0] = (projected[:, :, 0] - center[0]) * scale + width / 2
        projected[:, :, 1] = height / 2 - (projected[:, :, 1] - center[1]) * scale
        for face, colour in zip(projected, colours, strict=True):
            draw_face(face, colour, image, zbuffer)
    return Image.fromarray(image)


def draw_face(face: np.ndarray, colour: np.ndarray, image: np.ndarray, zbuffer: np.ndarray) -> None:
    low = np.maximum(np.floor(face[:, :2].min(0)).astype(int), 0)
    high = np.minimum(np.ceil(face[:, :2].max(0)).astype(int), [image.shape[1] - 1, image.shape[0] - 1])
    if np.any(high < low):
        return
    a, b, c = face
    denominator = (b[1] - c[1]) * (a[0] - c[0]) + (c[0] - b[0]) * (a[1] - c[1])
    if abs(denominator) < 1e-10:
        return
    xx, yy = np.meshgrid(np.arange(low[0], high[0] + 1) + .5, np.arange(low[1], high[1] + 1) + .5)
    u = ((b[1] - c[1]) * (xx - c[0]) + (c[0] - b[0]) * (yy - c[1])) / denominator
    v = ((c[1] - a[1]) * (xx - c[0]) + (a[0] - c[0]) * (yy - c[1])) / denominator
    t = 1 - u - v
    depth = u * a[2] + v * b[2] + t * c[2]
    region = np.s_[low[1]:high[1] + 1, low[0]:high[0] + 1]
    mask = (u >= -1e-8) & (v >= -1e-8) & (t >= -1e-8) & (depth > zbuffer[region])
    zbuffer[region][mask] = depth[mask]
    image[region][mask] = colour


def sha256(path: Path) -> str:
    with path.open("rb") as source:
        return hashlib.file_digest(source, "sha256").hexdigest()


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("master", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    args.output.mkdir(parents=True, exist_ok=False)
    before = sha256(args.master)
    doc = App.openDocument(str(args.master.resolve()))
    records = {}
    try:
        doc.recompute()
        for group_id, (filename, azimuth, elevation, size) in CAMERA.items():
            group = doc.getObject(group_id)
            if group is None or any(link.TypeId != "App::Link" for link in group.Group):
                raise ValueError(f"Saved linked assembly missing: {group_id}")
            meshes = [tessellate(link) for link in group.Group]
            image = rasterize(meshes, azimuth, elevation, size)
            path = args.output / filename
            image.save(path)
            records[filename] = {
                "sha256": sha256(path), "configuration": group_id, "linked_parts": len(meshes),
                "azimuth_deg": azimuth, "elevation_deg": elevation, "pixels": list(size),
            }
    finally:
        App.closeDocument(doc.Name)
    if sha256(args.master) != before:
        raise ValueError("View rendering changed the native document")
    record = {"master_sha256": before, "renderer": "orthographic native tessellation",
              "linear_deflection_mm": DEFLECTION_MM, "angular_deflection_deg": ANGLE_DEG,
              "views": records}
    (args.output / "views.json").write_text(json.dumps(record, indent=2) + "\n")


if __name__ == "__main__":
    main()
