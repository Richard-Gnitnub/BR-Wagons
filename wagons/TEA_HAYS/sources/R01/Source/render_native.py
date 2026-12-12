"""Render Hays bogie acid tanker STL 85706 from its saved FreeCAD links."""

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

CAMERAS = (
    ("assembled.png", "Fitted", 243, 24, (1280, 600), "neutral"),
    ("side-profile.png", "Fitted", 270, 4, (1280, 470), "neutral"),
    ("upper-access.png", "Fitted", 245, 63, (1280, 680), "neutral"),
    ("hays-colour-study.png", "Fitted", 243, 24, (1280, 600), "hays"),
    ("exploded.png", "Exploded", 241, 27, (1280, 880), "neutral"),
    ("fit-coupons.png", "Fit_Coupons", 63, 36, (925, 560), "neutral"),
)
TANK_PREFIXES = ("TankShell", "DishedHead", "TankBand", "EndHead")
ACCESS_PREFIXES = ("Walkway", "TopWalkway", "RoofGear", "EndAccess", "Ladder", "Manway", "Guardrail")
GEOMETRY_EXCLUSIONS = ("ClearanceGauge", "CouplerGauge", "BogieYawEnvelope")
DEFLECTION_MM = 0.025
ANGLE_DEG = 6.0
BACKGROUND = (244, 246, 247)


def part_colour(name: str, palette: str) -> np.ndarray:
    if palette == "hays":
        if name.startswith(TANK_PREFIXES):
            return np.array((0.19, 0.32, 0.50))
        if name.startswith("AxleboxAccents"):
            return np.array((0.71, 0.59, 0.20))
        if name.startswith(ACCESS_PREFIXES):
            return np.array((0.23, 0.33, 0.43))
        return np.array((0.27, 0.29, 0.30))
    if name.startswith(TANK_PREFIXES):
        return np.array((0.51, 0.60, 0.66))
    if name.startswith(ACCESS_PREFIXES):
        return np.array((0.41, 0.48, 0.54))
    if name.startswith("Wheelset"):
        return np.array((0.30, 0.35, 0.38))
    return np.array((0.38, 0.43, 0.47))


def view_links(doc: Any, group_name: str) -> tuple[list[Any], list[str]]:
    group = doc.getObject(group_name)
    if not group or group.TypeId != "App::Part":
        raise ValueError(f"Missing native configuration: {group_name}")
    if any(link.TypeId != "App::Link" or link.LinkedObject is None for link in group.Group):
        raise ValueError(f"Non-link member of native configuration: {group_name}")
    links = []
    excluded = []
    for link in group.Group:
        if link.LinkedObject.Name.startswith(GEOMETRY_EXCLUSIONS):
            excluded.append(link.LinkedObject.Name)
        else:
            links.append(link)
    names = [link.LinkedObject.Name for link in links]
    if group_name == "Fit_Coupons":
        if not names or any("Coupon" not in name for name in names):
            raise ValueError(f"Unexpected hardware fit view membership: {names}")
    else:
        for prefixes in (TANK_PREFIXES, ("Bogie",), ("Wheelset",), ACCESS_PREFIXES):
            if not any(name.startswith(prefixes) for name in names):
                raise ValueError(f"Missing {prefixes[0]} geometry in {group_name}")
        if any("Coupon" in name for name in names):
            raise ValueError(f"Fit coupon in wagon arrangement: {group_name}")
    return links, excluded


def tessellate(link: Any) -> tuple[str, np.ndarray]:
    mesh = MeshPart.meshFromShape(
        Shape=link.Shape,
        LinearDeflection=DEFLECTION_MM,
        AngularDeflection=radians(ANGLE_DEG),
        Relative=False,
    )
    points, indices = mesh.Topology
    if not points or not indices:
        raise ValueError(f"Empty native tessellation: {link.Name}")
    vertices = np.array([(float(point.x), float(point.y), float(point.z)) for point in points])
    return link.LinkedObject.Name, vertices[np.array(indices)]


def rasterize(
    triangles: list[tuple[str, np.ndarray]],
    azimuth_deg: float,
    elevation_deg: float,
    size: tuple[int, int],
    palette: str,
) -> Image.Image:
    width, height = size
    azimuth, elevation = np.radians([azimuth_deg, elevation_deg])
    camera = np.array(
        [
            np.cos(azimuth) * np.cos(elevation),
            np.sin(azimuth) * np.cos(elevation),
            np.sin(elevation),
        ]
    )
    right = np.cross([0, 0, 1], camera)
    right /= np.linalg.norm(right)
    basis = np.array([right, np.cross(camera, right), camera]).T
    coordinates = np.concatenate([vertices.reshape(-1, 3) for _, vertices in triangles]) @ basis
    bottom, top = coordinates[:, :2].min(0), coordinates[:, :2].max(0)
    scale = min((width - 98) / (top[0] - bottom[0]), (height - 98) / (top[1] - bottom[1]))
    center = (bottom + top) / 2
    image = np.full((height, width, 3), BACKGROUND, dtype=np.uint8)
    zbuffer = np.full((height, width), -np.inf)
    light = np.array([-0.28, -0.37, 0.88])
    light /= np.linalg.norm(light)

    for name, vertices in triangles:
        normal = np.cross(vertices[:, 1] - vertices[:, 0], vertices[:, 2] - vertices[:, 0])
        normal /= np.maximum(np.linalg.norm(normal, axis=1), 1e-12)[:, None]
        front_faces = normal @ camera > 1e-9
        shown = vertices[front_faces]
        lighting = 0.55 + 0.7 * np.maximum(normal[front_faces] @ light, 0)
        colours = np.uint8(255 * np.minimum(part_colour(name, palette) * lighting[:, None], 1))
        projected = shown @ basis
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
    xx, yy = np.meshgrid(np.arange(low[0], high[0] + 1) + 0.5, np.arange(low[1], high[1] + 1) + 0.5)
    u = ((b[1] - c[1]) * (xx - c[0]) + (c[0] - b[0]) * (yy - c[1])) / denominator
    v = ((c[1] - a[1]) * (xx - c[0]) + (a[0] - c[0]) * (yy - c[1])) / denominator
    t = 1 - u - v
    depth = u * a[2] + v * b[2] + t * c[2]
    region = np.s_[low[1] : high[1] + 1, low[0] : high[0] + 1]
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
    if args.thumbnail and args.thumbnail.exists():
        raise FileExistsError(args.thumbnail)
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
        excluded = {}
        for filename, group_name, azimuth, elevation, size, palette in CAMERAS:
            if group_name not in meshes:
                links, excluded[group_name] = view_links(doc, group_name)
                meshes[group_name] = [tessellate(link) for link in links]
            image = rasterize(meshes[group_name], azimuth, elevation, size, palette)
            path = args.output / filename
            image.save(path)
            if args.thumbnail and filename == "assembled.png":
                write_thumbnail(image, args.thumbnail)
            records[filename] = {
                "sha256": sha256(path),
                "configuration": group_name,
                "linked_parts": len(meshes[group_name]),
                "palette": palette,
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
        "palette": {
            "neutral": "Neutral CAD colours distinguish the tank, access equipment and running gear.",
            "hays": "Approximate blue tanker and dark underframe. Paint matching and lettering remain open.",
        },
        "display_exclusions": excluded,
        "linear_deflection_mm": DEFLECTION_MM,
        "angular_deflection_deg": ANGLE_DEG,
        "views": records,
    }
    if args.thumbnail:
        record["thumbnail"] = {
            "source_view": "assembled.png",
            "sha256": sha256(args.thumbnail),
            "pixels": [240, 124],
        }
    (args.output / "views.json").write_text(json.dumps(record, indent=2) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
