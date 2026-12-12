#!/usr/bin/env python3
"""Render sourced BFA geometry in Blender. Finalise studio PNGs with Pillow.

blender -b --python-exit-code 1 --python render_bfa.py -- render scenes.json raw
python3 render_bfa.py finish scenes.json raw views --root /path/to/BR_BFA_R01
"""
from __future__ import annotations

import argparse
import hashlib
import json
import math
from pathlib import Path
import struct
import sys


# name, orientation, resolution. Direction points from the object to the camera.
VIEWS = (
    ("assembled", (1.35, -4.4, 1.85), (1920, 840)),
    ("loaded", (1.45, 4.4, 1.85), (1920, 840)),
    ("exploded", (1.30, -4.5, 2.00), (1920, 1100)),
    ("underside", (1.45, -4.4, -2.65), (1920, 890)),
    ("side", (0.0, -1.0, 0.0), (1920, 560)),
    ("bogie", (1.9, -4.05, 2.3), (1360, 920)),
    ("side_right", (0.0, 1.0, 0.0), (1720, 480)),
    ("end_a", (-1.0, 0.0, 0.0), (900, 680)),
    ("end_b", (1.0, 0.0, 0.0), (900, 680)),
    ("top", (0.0, 0.0, 1.0), (1720, 470)),
    ("underframe", (0.0, 0.0, -1.0), (1720, 500)),
    ("bolster_detail", (1.5, -4.4, 2.9), (1900, 700)),
)

SURFACES = {
    "steel": (0.48, 0.45),
    "paint": (0.10, 0.63),
    "wood": (0.0, 0.85),
    "rubber": (0.0, 0.89),
    "marking": (0.0, 0.56),
    "brass": (0.50, 0.46),
    "wheel": (0.60, 0.41),
}


def sha256(path: Path) -> str:
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def json_write(path: Path, contents: dict) -> None:
    path.write_text(json.dumps(contents, indent=2) + "\n", encoding="utf-8")


def stl_path(scene_path: Path, row: dict) -> Path:
    return (scene_path.parent / row["file"]).resolve(strict=True)


def mesh_arrays(path: Path) -> tuple[list, list]:
    """Read binary STL from the exact FreeCAD export, preserving vertex positions."""
    data = path.read_bytes()
    if len(data) < 84:
        raise ValueError(f"Incomplete STL header in {path}")
    triangles, = struct.unpack_from("<I", data, 80)
    if triangles == 0 or len(data) != 84 + 50 * triangles:
        raise ValueError(f"Expected a non-empty binary STL at {path}")
    vertices, faces, vertex_index = [], [], {}
    for nx, ny, nz, *coordinates, attribute in struct.iter_unpack("<12fH", data[84:]):
        points = [tuple(coordinates[i:i + 3]) for i in (0, 3, 6)]
        face = []
        for point in points:
            if point not in vertex_index:
                vertex_index[point] = len(vertices)
                vertices.append(point)
            face.append(vertex_index[point])
        if len(set(face)) != 3:
            raise ValueError(f"Degenerate STL facet in {path}")
        faces.append(tuple(face))
    return vertices, faces


def to_linear(channel: float) -> float:
    """Convert user / FreeCAD-display sRGB to Blender linear-light RGB."""
    if not 0.0 <= channel <= 1.0:
        raise ValueError(f"Invalid sRGB channel {channel}")
    if channel <= 0.04045:
        return channel / 12.92
    return ((channel + 0.055) / 1.055) ** 2.4


def build_material(bpy, category: str, colour: tuple):
    material = bpy.data.materials.new(f"{category.title()} {colour}")
    material.use_nodes = True
    node = material.node_tree.nodes.get("Principled BSDF")
    rgb = tuple(to_linear(c) for c in colour)
    node.inputs["Base Color"].default_value = (*rgb, 1.0)
    metal, roughness = SURFACES[category]
    node.inputs["Metallic"].default_value = metal
    node.inputs["Roughness"].default_value = roughness
    return material


def place(obj, row: dict, Matrix, Euler) -> None:
    if "matrix" in row:
        values = row["matrix"]
        if len(values) == 16:
            values = [values[i:i + 4] for i in range(0, 16, 4)]
        if len(values) != 4 or any(len(r) != 4 for r in values):
            raise ValueError(f"Invalid 4 x 4 placement for {row['name']}")
        obj.matrix_world = Matrix(values)
    else:
        obj.location = row.get("offset", (0, 0, 0))
        angles = (math.radians(value) for value in row.get("rotation", (0, 0, 0)))
        obj.rotation_euler = Euler(tuple(angles), "XYZ")


def studio_camera(camera, lamps, corners, direction, size, Matrix, Vector) -> float:
    view = Vector(direction).normalized()
    vertical = Vector((0, 0, 1)) if abs(view.z) < .99 else Vector((0, 1, 0))
    right = vertical.cross(view).normalized()
    up = view.cross(right).normalized()
    extents = []
    for axis in (right, up, view):
        coordinates = [p.dot(axis) for p in corners]
        extents.append((min(coordinates), max(coordinates)))
    focus = sum((axis * ((first + last) / 2)
                 for axis, (first, last) in zip((right, up, view), extents)), Vector())
    width, height, depth = (last - first for first, last in extents)
    span = max(width, height, depth)
    camera.location = focus + view * (span * 2.5)
    camera.rotation_euler = Matrix((right, up, view)).transposed().to_euler()
    camera.data.ortho_scale = max(width, height * size[0] / size[1]) * 1.14
    for lamp, offset, power, area in (
        (lamps[0], -right * .37 + up * .62 + view * .94, 17.0, .94),
        (lamps[1], right * .56 + up * .08 + view * .74, 10.0, .90),
        (lamps[2], right * .19 + up * .77 - view * .61, 22.0, .78),
    ):
        lamp.location = focus + offset * span * 1.4
        lamp.rotation_euler = (focus - lamp.location).to_track_quat("-Z", "Y").to_euler()
        lamp.data.energy = power * span * span
        lamp.data.size = area * span
    return camera.data.ortho_scale


def render(scene_path: Path, raw: Path, selected: set, samples: int, threads: int,
           scale: int) -> None:
    import bpy
    from mathutils import Euler, Matrix, Vector

    config = json.loads(scene_path.read_text())
    scene_digest = sha256(scene_path)
    raw.mkdir(parents=True, exist_ok=True)
    bpy.ops.wm.read_factory_settings(use_empty=True)
    scene = bpy.context.scene
    scene.render.engine = "CYCLES"
    scene.cycles.device = "CPU"
    scene.cycles.samples = samples
    scene.cycles.use_adaptive_sampling = True
    scene.cycles.adaptive_threshold = 0.06
    scene.cycles.use_denoising = True
    scene.cycles.denoiser = "OPENIMAGEDENOISE"
    scene.cycles.max_bounces = 5
    scene.render.threads_mode = "FIXED"
    scene.render.threads = threads
    scene.render.image_settings.file_format = "PNG"
    scene.render.image_settings.color_mode = "RGBA"
    scene.render.film_transparent = True
    scene.view_settings.view_transform = "AgX"
    scene.view_settings.exposure = .30
    world = bpy.data.worlds.new("Neutral studio fill")
    world.use_nodes = True
    background = world.node_tree.nodes.get("Background")
    background.inputs["Color"].default_value = (.63, .68, .74, 1.0)
    background.inputs["Strength"].default_value = .45
    scene.world = world

    camera_data = bpy.data.cameras.new("Orthographic camera")
    camera_data.type = "ORTHO"
    camera_data.sensor_fit = "HORIZONTAL"
    camera_data.clip_end = 3000.0
    camera = bpy.data.objects.new(camera_data.name, camera_data)
    scene.collection.objects.link(camera)
    scene.camera = camera
    lamps = []
    for name in ("Soft key", "Fill", "Rim"):
        lamp_data = bpy.data.lights.new(name, "AREA")
        lamp_data.shape = "DISK"
        lamp = bpy.data.objects.new(lamp_data.name, lamp_data)
        scene.collection.objects.link(lamp)
        lamps.append(lamp)

    meshes, arrays, materials, source_hashes = {}, {}, {}, {}
    for name, direction, size in VIEWS:
        if name not in selected:
            continue
        rows = config.get(name)
        if not rows:
            raise ValueError(f"No render occurrences for {name}")
        objects, sources = [], []
        for row in rows:
            label = row["name"]
            path = stl_path(scene_path, row)
            category = row.get("material", "paint")
            colour = tuple(row["color"])
            material_key = (category, colour)
            if path not in arrays:
                arrays[path] = mesh_arrays(path)
                source_hashes[path] = sha256(path)
            source_hash = source_hashes[path]
            if row.get("sha256", source_hash) != source_hash:
                raise ValueError(f"STL hash mismatch for {label}")
            mesh_key = (path, material_key)
            if mesh_key not in meshes:
                if material_key not in materials:
                    materials[material_key] = build_material(bpy, category, colour)
                mesh = bpy.data.meshes.new(path.stem)
                points, faces = arrays[path]
                mesh.from_pydata(points, [], faces)
                mesh.update()
                mesh.polygons.foreach_set("use_smooth", [True] * len(mesh.polygons))
                mesh.set_sharp_from_angle(angle=math.radians(32))
                mesh.materials.append(materials[material_key])
                meshes[mesh_key] = mesh
            obj = bpy.data.objects.new(label, meshes[mesh_key])
            scene.collection.objects.link(obj)
            place(obj, row, Matrix, Euler)
            objects.append(obj)
            sources.append({"name": label, "file": path.name, "sha256": source_hash,
                            "triangles": len(arrays[path][1])})

        bpy.context.view_layer.update()
        corners = [obj.matrix_world @ Vector(corner) for obj in objects for corner in obj.bound_box]
        screen_width = studio_camera(camera, lamps, corners, direction, size, Matrix, Vector)
        scene.render.resolution_x, scene.render.resolution_y = size
        scene.render.resolution_percentage = scale
        output = raw / f"{name}.png"
        scene.render.filepath = str(output)
        bpy.ops.render.render(write_still=True)
        json_write(raw / f"{name}.json", {
            "view": name,
            "scene_sha256": scene_digest,
            "raw_png_sha256": sha256(output),
            "renderer_sha256": sha256(Path(__file__)),
            "projection": "orthographic",
            "camera_direction": direction,
            "view_width_mm": screen_width,
            "resolution_percent": scale,
            "samples": samples,
            "scope": "Bolsters, end stanchions, centre stanchions and tensioning winches isolated" if name == "bolster_detail" else "Saved assembly arrangement",
            "blender": bpy.app.version_string,
            "sources": sources,
        })
        for obj in objects:
            bpy.data.objects.remove(obj, do_unlink=True)
        print(f"Rendered {name} from {len(sources)} native occurrences", flush=True)


def finish(scene_path: Path, raw: Path, output: Path, root: Path, selected: set) -> None:
    from PIL import Image, ImageDraw, ImageFont

    scene_digest = sha256(scene_path)
    metadata = json.loads(scene_path.read_text())
    native = metadata["_meta"]
    if (sha256(root / "native" / "BR_BFA_R01.FCStd") != native["native_sha256"]
            or sha256(root / "records" / "native-manifest.json") != native["native_manifest_sha256"]):
        raise ValueError("Native master or manifest has changed since CAD render extraction")
    renderer_digest = sha256(Path(__file__))
    results = []
    output.mkdir(parents=True, exist_ok=True)
    for name, _, _ in VIEWS:
        if name not in selected:
            continue
        record = json.loads((raw / f"{name}.json").read_text())
        raw_png = raw / f"{name}.png"
        if (scene_digest != record["scene_sha256"] or sha256(raw_png) != record["raw_png_sha256"]
                or renderer_digest != record["renderer_sha256"]):
            raise RuntimeError(f"Raw image and exact scene record differ for {name}")
        for row, source in zip(metadata[name], record["sources"], strict=True):
            if sha256(stl_path(scene_path, row)) != source["sha256"]:
                raise RuntimeError(f"Native render-source geometry changed after rendering {name}")
        with Image.open(raw_png) as file:
            image = file.convert("RGBA")
            bbox = image.getchannel("A").getbbox()
            if bbox is None:
                raise ValueError(f"Blank render: {name}")
            if bbox[0] < 8 or bbox[1] < 8 or bbox[2] > image.width - 8 or bbox[3] > image.height - 8:
                raise ValueError(f"Geometry touches image edge: {name}, {bbox}, {image.size}")
            background = Image.new("RGBA", image.size, (232, 235, 235, 255))
            background.alpha_composite(image)
            path = output / f"{name}.png"
            background.convert("RGB").save(path, optimize=True)
            record["image_size_px"] = list(image.size)
            record["subject_bounds_px"] = list(bbox)
            record["png_sha256"] = sha256(path)
        results.append(record)
    orthographic_views = (
        ("side", "Side, near"), ("side_right", "Side, far"),
        ("end_a", "End A"), ("end_b", "End B"),
        ("top", "Plan, deck"), ("underframe", "Plan, below"),
    )
    sheet_record = {}
    if all(name in selected for name, _ in orthographic_views):
        sheet = Image.new("RGB", (2350, 1390), (232, 235, 235))
        draw = ImageDraw.Draw(sheet)
        font_path = "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf"
        title = ImageFont.truetype(font_path, 45)
        label = ImageFont.truetype(font_path, 30)
        draw.text((50, 29), "BR BFA R01 | Orthographic inspection", font=title, fill=(27, 36, 43))
        draw.line((50, 100, 2300, 100), fill=(137, 51, 47), width=3)
        for i, (name, caption) in enumerate(orthographic_views):
            x = 50 + (i % 2) * 1130
            y = 114 + (i // 2) * 405
            draw.text((x + 10, y), caption, font=label, fill=(42, 53, 58))
            with Image.open(output / f"{name}.png") as file:
                tile = file.copy()
            tile.thumbnail((1090, 345), Image.Resampling.LANCZOS)
            sheet.paste(tile, (x + (1090 - tile.width) // 2, y + 43 + (345 - tile.height) // 2))
        draw.text((50, 1325), "Native FreeCAD geometry. Each view is framed independently.", font=label, fill=(42, 53, 58))
        sheet_path = output / "orthographic_views.png"
        sheet.save(sheet_path, optimize=True)
        sheet_record = {"file": sheet_path.name, "sha256": sha256(sheet_path), "size_px": list(sheet.size)}
    json_write(output / "render_manifest.json", {
        "status": "PASS" if len(results) == len(VIEWS) else "PARTIAL",
        "orthographic_sheet": sheet_record,
        "native": metadata.get("_meta", {}),
        "scene_sha256": scene_digest,
        "background_srgb": [232, 235, 235],
        "method": "Actual saved FreeCAD component tessellation and occurrence placements, with Blender Cycles lighting and OpenImageDenoise.",
        "appearance_scope": "Paint and material colours represent the recorded model interpretation. Lighting does not supply missing prototype evidence.",
        "views": results,
    })


def main(argv: list[str]) -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="action", required=True)
    choices = [name for name, _, _ in VIEWS]
    for action in ("render", "finish"):
        command = commands.add_parser(action)
        command.add_argument("scenes", type=Path)
        command.add_argument("raw", type=Path)
        command.add_argument("--views", nargs="+", choices=choices, default=choices)
        if action == "render":
            command.add_argument("--samples", type=int, default=26)
            command.add_argument("--threads", type=int, default=8)
            command.add_argument("--scale", type=int, default=100)
        else:
            command.add_argument("output", type=Path)
            command.add_argument("--root", type=Path, default=Path(__file__).resolve().parents[1])
    args = parser.parse_args(argv)
    selected = set(args.views)
    if args.action == "render":
        render(args.scenes, args.raw, selected, args.samples, args.threads, args.scale)
    else:
        finish(args.scenes, args.raw, args.output, args.root, selected)


if __name__ == "__main__":
    arguments = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else sys.argv[1:]
    main(arguments)
