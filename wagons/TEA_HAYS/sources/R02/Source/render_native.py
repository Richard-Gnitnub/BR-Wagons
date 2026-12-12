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
from PIL import Image, ImageDraw, ImageFont, ImageOps

CAMERAS = (
    ("assembled.png", "Fitted", 243, 24, (1280, 600), "neutral"),
    ("side-profile.png", "Fitted", 270, 4, (1280, 470), "neutral"),
    ("upper-access.png", "Fitted", 245, 63, (1280, 680), "neutral"),
    ("hays-colour-study.png", "Fitted", 63, 14, (1280, 550), "hays"),
    ("exploded.png", "Exploded", 241, 27, (1280, 880), "neutral"),
    ("fit-coupons.png", "Fit_Coupons", 63, 36, (925, 560), "neutral"),
)
TANK_PREFIXES = ("TankShell", "DishedHead", "TankBand", "EndHead")
ACCESS_PREFIXES = ("Walkway", "TopWalkway", "RoofGear", "EndAccess", "Ladder", "Manway", "Guardrail")
GEOMETRY_EXCLUSIONS = ("ClearanceGauge", "CouplerGauge", "BogieYawEnvelope")
DEFLECTION_MM = 0.019
ANGLE_DEG = 5.0
BACKGROUND = (244, 246, 247)
SUPERSAMPLE = 2
DECAL_PARTS = {"TankShellA": 1, "TankShellB": 1, "DishedHeadB": 2}


def part_colour(name: str, palette: str) -> np.ndarray:
    if palette == "hays":
        if name.startswith(TANK_PREFIXES):
            return np.array((0.20, 0.39, 0.58))
        if name.startswith("AxleboxAccents"):
            return np.array((0.78, 0.63, 0.28))
        if name.startswith(("Handwheel", "SideDisc", "ControlDisc")):
            return np.array((0.68, 0.68, 0.61))
        if name.startswith("Wheelset"):
            return np.array((0.195, 0.20, 0.20))
        if name.startswith(("Bogie", "Chassis", "Buffer")):
            return np.array((0.25, 0.25, 0.24))
        if name.startswith(ACCESS_PREFIXES):
            return np.array((0.30, 0.39, 0.46))
        return np.array((0.25, 0.27, 0.28))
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


def tessellate(link: Any) -> tuple[str, np.ndarray, np.ndarray]:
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
    facets = np.array(indices)
    triangles = vertices[facets]
    normals = np.cross(triangles[:, 1] - triangles[:, 0], triangles[:, 2] - triangles[:, 0])
    normals /= np.maximum(np.linalg.norm(normals, axis=1), 1e-12)[:, None]
    vertex_normals = np.zeros_like(vertices)
    for corner in range(3):
        np.add.at(vertex_normals, facets[:, corner], normals)
    vertex_normals /= np.maximum(np.linalg.norm(vertex_normals, axis=1), 1e-12)[:, None]
    smooth = vertex_normals[facets]
    near_normal = np.sum(smooth * normals[:, None, :], axis=2) > 0.915
    corner_normals = np.where(near_normal[:, :, None], smooth, normals[:, None, :])
    return link.LinkedObject.Name, triangles, corner_normals


def label_image(text: str, colour: tuple[int, int, int], *, italic: bool = False) -> Image.Image:
    font = ImageFont.load_default(size=104)
    left, top, right, bottom = font.getbbox(text, stroke_width=3)
    mask = Image.new("L", (right - left + 22, bottom - top + 4))
    ImageDraw.Draw(mask).text((2 - left, 2 - top), text, font=font, stroke_width=3, fill=255)
    if italic:
        skew = 0.16
        mask = mask.transform(mask.size, Image.Transform.AFFINE,
                              (1, skew, -skew * mask.height, 0, 1, 0), Image.Resampling.BICUBIC)
    mask = mask.crop(mask.getbbox())
    label = Image.new("RGBA", mask.size, colour)
    label.putalpha(mask)
    return label


def markings() -> tuple[Image.Image, Image.Image, Image.Image, Image.Image]:
    ivory = (236, 233, 215)
    hays = Image.new("RGBA", (280, 121))
    word = label_image("Hays", ivory, italic=True).resize((247, 89), Image.Resampling.LANCZOS)
    hays.alpha_composite(word, (15, 13))
    draw = ImageDraw.Draw(hays)
    draw.polygon(((13, 2), (277, 2), (276, 10), (12, 10)), fill=ivory)
    draw.polygon(((3, 105), (275, 105), (273, 115), (1, 115)), fill=ivory)

    placard = Image.new("RGBA", (156, 101), (218, 206, 172))
    draw = ImageDraw.Draw(placard)
    draw.rounded_rectangle((2, 2, 153, 98), 3, outline=(44, 41, 32), width=3)
    draw.line((100, 2, 100, 98), (44, 41, 32), 3)
    draw.line((2, 49, 100, 49), (44, 41, 32), 3)
    dark = (40, 38, 30)
    for text, width, y in (("2P", 38, 10), ("1830", 76, 59)):
        row = label_image(text, dark).resize((width, 30), Image.Resampling.LANCZOS)
        placard.alpha_composite(row, ((100 - width) // 2, y))
    draw.polygon(((126, 26), (146, 50), (126, 75), (107, 50)), fill=ivory, outline=dark, width=3)
    return hays, label_image("STL 85706", ivory), placard, label_image("8006", ivory)


def blend_label(
    image: np.ndarray,
    ys: np.ndarray,
    xs: np.ndarray,
    u: np.ndarray,
    v: np.ndarray,
    label: Image.Image,
) -> None:
    active = (u >= 0) & (u < 1) & (v >= 0) & (v < 1)
    if not active.any():
        return
    glyph = np.asarray(label)[(v[active] * label.height).astype(int), (u[active] * label.width).astype(int)]
    target = np.s_[ys[active], xs[active]]
    source = image[target].astype(float)
    alpha = glyph[:, 3, None] / 255
    shade = np.clip(source[:, 2, None] / 148, 0.68, 1.08)
    image[target] = np.uint8(np.clip(source * (1 - alpha) + glyph[:, :3] * shade * alpha, 0, 255))


def apply_markings(
    image: np.ndarray,
    owners: np.ndarray,
    zbuffer: np.ndarray,
    basis: np.ndarray,
    centre: np.ndarray,
    scale: float,
    tank: tuple[float, float, float],
) -> None:
    tank_length, tank_radius, tank_cz = tank
    y_pixels, x_pixels = np.where(owners > 0)
    height, width = owners.shape
    projected = np.column_stack((
        (x_pixels + 0.5 - width / 2) / scale + centre[0],
        (height / 2 - y_pixels - 0.5) / scale + centre[1],
        zbuffer[y_pixels, x_pixels],
    ))
    x, y, z = (projected @ basis.T).T
    hays, identity, placard, head_number = markings()

    flank = (owners[y_pixels, x_pixels] == 1) & (y > 0)
    side_z = tank_radius * np.arctan2((z[flank] - tank_cz), y[flank])
    # In the photographed +Y flank, increasing X is left on screen.
    for label, station, mark_cz, mark_width, mark_height in (
        (hays, -0.295 * tank_length, 1.20, 23.0, 7.7),
        (identity, 0.230 * tank_length, -2.90, 16.3, 2.25),
        (placard, 0.255 * tank_length, 1.05, 5.55, 3.65),
    ):
        u = (station - x[flank]) / mark_width + 0.5
        v = (mark_cz - side_z) / mark_height + 0.5
        blend_label(image, y_pixels[flank], x_pixels[flank], u, v, label)

    end = (owners[y_pixels, x_pixels] == 2) & (x > 0.45 * tank_length)
    blend_label(image, y_pixels[end], x_pixels[end], y[end] / 7.0 + 0.50,
                (tank_cz + 0.45 * tank_radius - z[end]) / 2.45 + 0.5, head_number)


def rasterize(
    triangles: list[tuple[str, np.ndarray, np.ndarray]],
    azimuth_deg: float,
    elevation_deg: float,
    size: tuple[int, int],
    palette: str,
    tank: tuple[float, float, float],
) -> Image.Image:
    width, height = (extent * SUPERSAMPLE for extent in size)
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
    coordinates = np.concatenate([vertices.reshape(-1, 3) for _, vertices, _ in triangles]) @ basis
    bottom, top = coordinates[:, :2].min(0), coordinates[:, :2].max(0)
    margin = 98 * SUPERSAMPLE
    scale = min((width - margin) / (top[0] - bottom[0]), (height - margin) / (top[1] - bottom[1]))
    center = (bottom + top) / 2
    image = np.full((height, width, 3), BACKGROUND, dtype=np.uint8)
    zbuffer = np.full((height, width), -np.inf)
    owners = np.zeros((height, width), dtype=np.uint8) if palette == "hays" else None
    light = -0.28 * right + 0.42 * camera + np.array([0, 0, 0.86])
    light /= np.linalg.norm(light)
    fill = 0.38 * right + 0.65 * camera + np.array([0, 0, 0.20])
    fill /= np.linalg.norm(fill)
    half = (light + camera) / np.linalg.norm(light + camera)

    for name, vertices, normals in triangles:
        normal = np.cross(vertices[:, 1] - vertices[:, 0], vertices[:, 2] - vertices[:, 0])
        front_faces = normal @ camera > 1e-12
        shown = vertices[front_faces]
        shown_normals = normals[front_faces]
        lighting = 0.58 + 0.50 * np.maximum(shown_normals @ light, 0) + 0.16 * np.maximum(shown_normals @ fill, 0)
        specular = 0.055 * np.maximum(shown_normals @ half, 0) ** 14
        colours = 255 * np.clip(part_colour(name, palette) * lighting[:, :, None] + specular[:, :, None], 0, 1)
        projected = shown @ basis
        projected[:, :, 0] = (projected[:, :, 0] - center[0]) * scale + width / 2
        projected[:, :, 1] = height / 2 - (projected[:, :, 1] - center[1]) * scale
        part_id = DECAL_PARTS.get(name, 0)
        for face, colour in zip(projected, colours, strict=True):
            draw_face(face, colour, image, zbuffer, owners, part_id)
    if owners is not None:
        apply_markings(image, owners, zbuffer, basis, center, scale, tank)
    return Image.fromarray(image).resize(size, Image.Resampling.LANCZOS)


def draw_face(
    face: np.ndarray,
    colour: np.ndarray,
    image: np.ndarray,
    zbuffer: np.ndarray,
    owners: np.ndarray | None,
    part_id: int,
) -> None:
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
    if not mask.any():
        return
    zbuffer[region][mask] = depth[mask]
    image[region][mask] = np.uint8(
        u[mask, None] * colour[0] + v[mask, None] * colour[1] + t[mask, None] * colour[2]
    )
    if owners is not None:
        owners[region][mask] = part_id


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
        tank = tuple(float(getattr(doc.Dims, dim)) for dim in ("TankLength", "TankR", "TankCz"))
        for filename, group_name, azimuth, elevation, size, palette in CAMERAS:
            if group_name not in meshes:
                links, excluded[group_name] = view_links(doc, group_name)
                meshes[group_name] = [tessellate(link) for link in links]
            image = rasterize(meshes[group_name], azimuth, elevation, size, palette, tank)
            path = args.output / filename
            image.save(path)
            if args.thumbnail and filename == "hays-colour-study.png":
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
        "renderer": "orthographic native tessellation with interpolated normals and supersampling",
        "palette": {
            "neutral": "Neutral CAD colours distinguish the tank, access equipment and running gear.",
            "hays": (
                "Approximate colours from published views of STL 85706. Hays, 8006, STL 85706 "
                "and the small placard are render-only approximations on their photographed faces."
            ),
        },
        "display_exclusions": excluded,
        "linear_deflection_mm": DEFLECTION_MM,
        "angular_deflection_deg": ANGLE_DEG,
        "supersampling": SUPERSAMPLE,
        "views": records,
    }
    if args.thumbnail:
        record["thumbnail"] = {
            "source_view": "hays-colour-study.png",
            "sha256": sha256(args.thumbnail),
            "pixels": [240, 124],
        }
    (args.output / "views.json").write_text(json.dumps(record, indent=2) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
