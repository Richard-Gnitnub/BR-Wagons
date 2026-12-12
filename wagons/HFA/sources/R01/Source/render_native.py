"""Render HFA 358764 directly from the saved FreeCAD configurations."""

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
from PIL import Image, ImageOps

CAMERA = (
    ("assembled.png", "Installed", 67, 24, (1280, 600)),
    ("loading-aperture.png", "Installed", 71, 62, (1280, 640)),
    ("bare-hopper.png", "Bare", 71, 48, (1280, 640)),
    ("exploded.png", "Exploded", 67, 25, (1280, 880)),
    ("fit-coupons.png", "Fit_Coupons", 62, 37, (925, 560)),
)
CANOPY_NAME = "Canopy"
COUPON_NAME = "Canopy_End_Fit_Coupon"
WAGON_DATUM_PARTS = ("Hopper_and_Cradle", "Wheelset_Reference__1", "Wheelset_Reference_1")
DEFLECTION_MM = 0.045
ANGLE_DEG = 9.0
BACKGROUND = (244, 246, 247)


def part_colour(name: str) -> np.ndarray:
    if name in {CANOPY_NAME, COUPON_NAME}:
        colour = (.48, .55, .60)
    elif name == "Hopper_and_Cradle":
        colour = (.35, .40, .46)
    elif name.startswith("Wheelset_Reference"):
        colour = (.32, .35, .37)
    elif name.startswith(("Buffer", "Operating_Gear", "Handbrake", "Air_Unit", "Discharge_Door")):
        colour = (.38, .43, .48)
    else:
        colour = (.29, .34, .39)
    return np.array(colour)


def view_links(doc: Any, group_name: str) -> list[Any]:
    group = doc.getObject(group_name)
    if not group or group.TypeId != "App::Part":
        raise ValueError(f"Missing native configuration: {group_name}")
    if any(link.TypeId != "App::Link" or link.LinkedObject is None for link in group.Group):
        raise ValueError(f"Non-link member of native configuration: {group_name}")
    links = list(group.Group)
    part_names = [link.LinkedObject.Name for link in links]
    if group_name == "Fit_Coupons":
        if part_names != [COUPON_NAME]:
            raise ValueError(f"Unexpected fitting configuration: {part_names}")
        return links
    if group_name == "Bare":
        expected_parts = WAGON_DATUM_PARTS
        excluded_parts = (CANOPY_NAME, COUPON_NAME)
    else:
        expected_parts = (*WAGON_DATUM_PARTS, CANOPY_NAME)
        excluded_parts = (COUPON_NAME,)
    for expected in expected_parts:
        if part_names.count(expected) != 1:
            raise ValueError(f"Expected exactly one {expected} link in {group_name}")
    if set(excluded_parts) & set(part_names):
        raise ValueError(f"Mixed wagon and fitting parts in {group_name}: {part_names}")
    return links


def tessellate(link: Any) -> tuple[np.ndarray, np.ndarray]:
    mesh = MeshPart.meshFromShape(
        Shape=link.Shape, LinearDeflection=DEFLECTION_MM,
        AngularDeflection=radians(ANGLE_DEG), Relative=False,
    )
    points, indices = mesh.Topology
    if not points or not indices:
        raise ValueError(f"Empty native tessellation: {link.Name}")
    vertices = np.array([(float(point.x), float(point.y), float(point.z)) for point in points])
    return vertices[np.array(indices)], part_colour(link.LinkedObject.Name)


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
    image = np.full((height, width, 3), BACKGROUND, dtype=np.uint8)
    zbuffer = np.full((height, width), -np.inf)
    light = np.array([-.38, .4, .85])
    light /= np.linalg.norm(light)

    for vertices, base_colour in triangles:
        normal = np.cross(vertices[:, 1] - vertices[:, 0], vertices[:, 2] - vertices[:, 0])
        normal /= np.maximum(np.linalg.norm(normal, axis=1), 1e-12)[:, None]
        front_faces = normal @ camera > 1e-9
        lighting = .55 + .7 * np.maximum(normal[front_faces] @ light, 0)
        colours = np.uint8(255 * np.minimum(base_colour * lighting[:, None], 1))
        projected = vertices[front_faces] @ basis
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
    mask = (u >= -1e-8) & (v >= -1e-8) & (t >= -1e-8) & (depth > zbuffer[region] + 1e-8)
    zbuffer[region][mask] = depth[mask]
    image[region][mask] = colour


def sha256(path: Path) -> str:
    with path.open("rb") as source:
        return hashlib.file_digest(source, "sha256").hexdigest()


def write_thumbnail(image: Image.Image, path: Path) -> None:
    foreground = np.any(np.array(image) != BACKGROUND, axis=2)
    rows, cols = np.where(foreground)
    crop = image.crop((int(cols.min()), int(rows.min()), int(cols.max() + 1), int(rows.max() + 1)))
    fitted = ImageOps.contain(crop, (219, 108), Image.Resampling.LANCZOS)
    tile = Image.new("RGB", (240, 124), BACKGROUND)
    tile.paste(fitted, ((240 - fitted.width) // 2, (124 - fitted.height) // 2))
    path.parent.mkdir(parents=True, exist_ok=True)
    tile.save(path, format="WEBP", quality=86)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("master", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("--thumbnail", type=Path)
    args = parser.parse_args()
    args.output.mkdir(parents=True, exist_ok=False)
    before = sha256(args.master)
    doc = App.openDocument(str(args.master.resolve()))
    records = {}
    try:
        doc.recompute()
        invalid = [obj.Name for obj in doc.Objects if {"Invalid", "Error", "Recompute"} & set(obj.State)]
        if invalid:
            raise ValueError(f"Native recompute failed for {invalid}")
        meshes = {}
        for filename, group_name, azimuth, elevation, size in CAMERA:
            if group_name not in meshes:
                meshes[group_name] = [tessellate(link) for link in view_links(doc, group_name)]
            image = rasterize(meshes[group_name], azimuth, elevation, size)
            path = args.output / filename
            image.save(path)
            if args.thumbnail and filename == CAMERA[0][0]:
                write_thumbnail(image, args.thumbnail)
            records[filename] = {
                "sha256": sha256(path),
                "configuration": group_name,
                "linked_parts": len(meshes[group_name]),
                "azimuth_deg": azimuth,
                "elevation_deg": elevation,
                "pixels": list(size),
            }
    finally:
        App.closeDocument(doc.Name)
    if sha256(args.master) != before:
        raise ValueError("View rendering changed the native document")
    record = {
        "master_sha256": before,
        "renderer": "orthographic native tessellation",
        "palette": "Neutral CAD colours distinguish the canopy, wagon and bought-in wheelset reference envelopes.",
        "linear_deflection_mm": DEFLECTION_MM,
        "angular_deflection_deg": ANGLE_DEG,
        "views": records,
    }
    if args.thumbnail:
        record["thumbnail"] = {
            "source_view": CAMERA[0][0],
            "sha256": sha256(args.thumbnail),
            "pixels": [240, 124],
        }
    (args.output / "views.json").write_text(json.dumps(record, indent=2) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
