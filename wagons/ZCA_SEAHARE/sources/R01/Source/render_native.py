"""Render Seahare 460165 directly from the saved FreeCAD links."""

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
    ("assembled.png", "Fitted", 68, 25, (1280, 600), "neutral"),
    ("inner-deck.png", "Fitted", 72, 57, (1280, 670), "neutral"),
    ("fixed-sides.png", "Fitted", 79, 11, (1280, 480), "neutral"),
    ("side-joint-detail.png", "Fitted", 77, 19, (1080, 500), "neutral"),
    ("loadhaul-colour-study.png", "Fitted", 68, 32, (1280, 620), "loadhaul"),
    ("exploded.png", "Exploded", 69, 25, (1280, 880), "neutral"),
    ("fit-coupons.png", "Fit_Coupons", 62, 37, (925, 560), "neutral"),
)
SIDES = {"FixedSideL", "FixedSideR"}
ENDS = {"FixedEndA", "FixedEndB"}
DECK = "DeckSolebarAssembly"
ASSEMBLY_REQUIRED = SIDES | ENDS | {DECK, "WheelsetA", "WheelsetB"}
DETAIL_OBJECT = "SeamCheekR1"
DETAIL_WIDTH_MM = 43.0
DEFLECTION_MM = 0.045
ANGLE_DEG = 9.0
BACKGROUND = (244, 246, 247)
DISPLAY_PREFIXES = ("badge", "marking", "paintedhandle", "decals", "livery", "couplergauge", "chequerplate")


def part_colour(name: str, palette: str) -> np.ndarray:
    if palette == "loadhaul":
        if name in ENDS:
            return np.array((0.64, 0.34, 0.22))
        if name in SIDES:
            return np.array((0.39, 0.35, 0.32))
        if name == DECK:
            return np.array((0.33, 0.30, 0.26))
        if name.startswith("HandLever"):
            return np.array((0.58, 0.57, 0.52))
        return np.array((0.31, 0.32, 0.32))
    if name in SIDES:
        return np.array((0.47, 0.57, 0.64))
    if name in ENDS:
        return np.array((0.47, 0.52, 0.57))
    if name == DECK or name.startswith("Coupon"):
        return np.array((0.43, 0.49, 0.55))
    return np.array((0.31, 0.35, 0.39))


def view_links(doc: Any, group_name: str) -> list[Any]:
    group = doc.getObject(group_name)
    if not group or group.TypeId != "App::Part":
        raise ValueError(f"Missing native configuration: {group_name}")
    if any(link.TypeId != "App::Link" or link.LinkedObject is None for link in group.Group):
        raise ValueError(f"Non-link member of native configuration: {group_name}")
    links = [link for link in group.Group if not link.LinkedObject.Name.lower().startswith(DISPLAY_PREFIXES)]
    names = [link.LinkedObject.Name for link in links]
    if group_name == "Fit_Coupons":
        if not names or any(not name.startswith("Coupon") for name in names):
            raise ValueError(f"Unexpected hardware fit view membership: {names}")
    else:
        for expected in ASSEMBLY_REQUIRED:
            if names.count(expected) != 1:
                raise ValueError(f"Expected exactly one {expected} link in {group_name}")
        if any(name.startswith(("Dropside", "Coupon")) for name in names):
            raise ValueError(f"Mixed fixed side and donor configurations in {group_name}")
    return links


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
    detail_centre: np.ndarray | None = None,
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
    if detail_centre is not None:
        center = (detail_centre @ basis)[:2]
        scale = (width - 20) / DETAIL_WIDTH_MM
    image = np.full((height, width, 3), BACKGROUND, dtype=np.uint8)
    zbuffer = np.full((height, width), -np.inf)
    light = np.array([-0.38, 0.4, 0.85])
    light /= np.linalg.norm(light)

    for name, vertices in triangles:
        normal = np.cross(vertices[:, 1] - vertices[:, 0], vertices[:, 2] - vertices[:, 0])
        normal /= np.maximum(np.linalg.norm(normal, axis=1), 1e-12)[:, None]
        front_faces = normal @ camera > 1e-9
        shown = vertices[front_faces]
        lighting = 0.55 + 0.7 * np.maximum(normal[front_faces] @ light, 0)
        materials = np.tile(part_colour(name, palette), (len(shown), 1))
        if palette == "loadhaul" and name in SIDES | ENDS:
            is_level_rim = (normal[front_faces, 2] > 0.9) & (
                shown[:, :, 2].min(axis=1) > vertices[:, :, 2].max() - 0.25
            )
            materials[is_level_rim] = (0.70, 0.65, 0.56)
        colours = np.uint8(255 * np.minimum(materials * lighting[:, None], 1))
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
        for filename, group_name, azimuth, elevation, size, palette in CAMERAS:
            if group_name not in meshes:
                meshes[group_name] = [tessellate(link) for link in view_links(doc, group_name)]
            detail_centre = None
            if filename == "side-joint-detail.png":
                detail = doc.getObject(DETAIL_OBJECT)
                if detail is None or detail.Shape.isNull():
                    raise ValueError(f"Missing native detail feature {DETAIL_OBJECT}")
                point = detail.Shape.BoundBox.Center
                detail_centre = np.array([point.x, point.y, point.z])
            image = rasterize(meshes[group_name], azimuth, elevation, size, palette, detail_centre)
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
            if detail_centre is not None:
                records[filename]["focus_object"] = DETAIL_OBJECT
    finally:
        App.closeDocument(doc.Name)
    if sha256(args.master) != before:
        raise ValueError("View rendering changed the native document")
    record = {
        "master_sha256": before,
        "renderer": "orthographic native tessellation",
        "palette": {
            "neutral": "Neutral CAD colours distinguish the fixed sides, end walls, deck and running equipment.",
            "loadhaul": "Approximate colour placement for the photographed Loadhaul condition. Paint matching and lettering remain open.",
        },
        "display_exclusions": ["Inherited livery graphics", "Coupling reach gauges"],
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
