#!/usr/bin/env python3
"""Render SKA studio views from the released FreeCAD assembly tessellation.

blender -b -t 6 --python-exit-code 1 -P source/render_ska.py -- \
    /tmp/BR_SKA_R01_scene.json renders --native cad/BR_SKA_R01.FCStd
"""

from argparse import ArgumentParser
from hashlib import file_digest, sha256
import json
import math
from pathlib import Path
import sys

import bpy
from mathutils import Matrix, Vector


# Direction points from the assembly to the camera.
VIEWS = {
    "empty": ((0.55, -1.0, 0.72), (1720, 940), 1.13),
    "loaded": ((-0.67, -1.0, 0.46), (1720, 940), 1.13),
    "deck": ((-0.10, -0.36, 1.0), (1800, 720), 1.11),
    "exploded": ((-0.45, -1.0, 0.68), (1690, 1210), 1.13),
    "underframe": ((0.48, -1.0, -0.90), (1720, 940), 1.14),
}

SCOPES = {
    "empty": "Empty rod-coil wagon with fixed ends, curb rails and longitudinal timber cradles.",
    "loaded": "Wagon with the lift-out representative rod-coil load fitted.",
    "deck": "High view of the open deck, curb rails and longitudinal cradles.",
    "exploded": "Assembly layers separated vertically to show the removal sequence.",
    "underframe": "Empty wagon viewed from below, with installed running gear and hardware proxies.",
}

EXPLODE_Z = {
    "load": 43, "saddles": 24, "curbs": 18, "deck": 7,
    "body": 7, "ends": 7, "details": 7, "markings": 7,
    "running": -8, "wheelsets": -19, "brakes": -8,
    "axleboxes": -8, "coupler": -8,
}

SURFACES = {
    "load": (0.30, 0.53), "wheelsets": (0.48, 0.45),
    "steel": (0.36, 0.46), "markings": (0.0, 0.60),
}

SCALE = 0.1  # Studio units. The source records assembly coordinates in millimetres.


def digest(path):
    with path.open("rb") as stream:
        return file_digest(stream, "sha256").hexdigest()


def to_linear(value):
    if not 0.0 <= value <= 1.0:
        raise ValueError(f"Invalid sRGB channel {value}")
    return value / 12.92 if value <= 0.04045 else ((value + 0.055) / 1.055) ** 2.4


def material(name, colour, metallic, roughness):
    paint = bpy.data.materials.new(name)
    paint.use_nodes = True
    rgba = (*map(to_linear, colour), 1.0)
    paint.diffuse_color = rgba
    shader = paint.node_tree.nodes.get("Principled BSDF")
    shader.inputs["Base Color"].default_value = rgba
    shader.inputs["Metallic"].default_value = metallic
    shader.inputs["Roughness"].default_value = roughness
    return paint


def build_mesh(part, paints):
    group = part["group"]
    metallic, roughness = SURFACES.get(group, (0.025, 0.56))
    metallic = part.get("metallic", metallic)
    colour = tuple(part["colour"][:3])
    key = (colour, metallic, roughness)
    if key not in paints:
        paints[key] = material(part["name"], colour, metallic, roughness)

    mesh = bpy.data.meshes.new(part["name"])
    vertices = [tuple(coordinate * SCALE for coordinate in point) for point in part["vertices"]]
    triangles = part["triangles"]
    if not vertices or not triangles:
        raise ValueError(f"Empty CAD view part {part['name']}")
    mesh.from_pydata(vertices, [], triangles)
    mesh.update()
    mesh.polygons.foreach_set("use_smooth", [True] * len(mesh.polygons))
    mesh.set_sharp_from_angle(angle=math.radians(34))
    mesh.materials.append(paints[key])
    return mesh


def link_object(name, data, scene):
    obj = bpy.data.objects.new(name, data)
    scene.collection.objects.link(obj)
    return obj


def setup_scene(samples):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    scene = bpy.context.scene
    world = bpy.data.worlds.new("Neutral studio")
    world.use_nodes = True
    background = world.node_tree.nodes.get("Background")
    background.inputs["Color"].default_value = (0.79, 0.85, 0.92, 1.0)
    background.inputs["Strength"].default_value = 0.47
    scene.world = world

    scene.render.engine = "CYCLES"
    scene.cycles.device = "CPU"
    scene.cycles.samples = samples
    scene.cycles.use_adaptive_sampling = True
    scene.cycles.adaptive_threshold = 0.06
    scene.cycles.use_denoising = True
    scene.cycles.denoiser = "OPENIMAGEDENOISE"
    scene.cycles.max_bounces = 5
    scene.render.image_settings.file_format = "PNG"
    scene.render.image_settings.color_mode = "RGB"
    scene.render.image_settings.compression = 30
    scene.view_settings.view_transform = "AgX"

    camera_data = bpy.data.cameras.new("Orthographic camera")
    camera_data.type = "ORTHO"
    camera_data.sensor_fit = "HORIZONTAL"
    scene.camera = link_object(camera_data.name, camera_data, scene)
    light_spec = (
        ("Soft key", (-0.34, 0.54, 0.92), 14.0, 0.74, (1.0, 0.95, 0.87)),
        ("Camera fill", (0.52, 0.04, 0.83), 8.5, 0.90, (0.89, 0.95, 1.0)),
        ("Rear rim", (0.23, 0.52, -0.68), 20.0, 0.72, (0.90, 0.96, 1.0)),
    )
    lamps = []
    for name, offset, power, area, colour in light_spec:
        light = bpy.data.lights.new(name, "AREA")
        light.shape = "DISK"
        light.color = colour
        lamps.append((link_object(name, light, scene), Vector(offset), power, area))

    # A camera-visible neutral background gives underside views an even studio backdrop.
    node_tree = world.node_tree
    camera_background = node_tree.nodes.new("ShaderNodeBackground")
    camera_background.inputs["Color"].default_value = (0.73, 0.80, 0.90, 1.0)
    camera_background.inputs["Strength"].default_value = 0.78
    switch = node_tree.nodes.new("ShaderNodeMixShader")
    light_path = node_tree.nodes.new("ShaderNodeLightPath")
    node_tree.links.new(light_path.outputs["Is Camera Ray"], switch.inputs[0])
    node_tree.links.new(background.outputs[0], switch.inputs[1])
    node_tree.links.new(camera_background.outputs[0], switch.inputs[2])
    node_tree.links.new(switch.outputs[0], node_tree.nodes.get("World Output").inputs[0])
    return scene, lamps


def aim_camera(camera, lamps, corners, name):
    direction, (width, height), padding = VIEWS[name]
    view = Vector(direction).normalized()
    right = Vector((0, 0, 1)).cross(view).normalized()
    up = view.cross(right).normalized()
    basis = Matrix((right, up, view)).transposed()
    projections = [[p.dot(axis) for p in corners] for axis in (right, up, view)]
    intervals = [(min(points), max(points)) for points in projections]
    focus = basis @ Vector([(left + right) / 2 for left, right in intervals])
    horizontal, vertical, depth = [right - left for left, right in intervals]
    span = max(horizontal, vertical, depth)
    camera.location = focus + view * (span * 2.5)
    camera.rotation_euler = basis.to_euler()
    camera.data.ortho_scale = max(horizontal, vertical * width / height) * padding
    for lamp, offset, power, area in lamps:
        lamp.location = focus + basis @ offset * (span * 1.35)
        lamp.rotation_euler = (focus - lamp.location).to_track_quat("-Z", "Y").to_euler()
        lamp.data.energy = power * span * span
        lamp.data.size = area * span


def studio_floor(z):
    bpy.ops.mesh.primitive_plane_add(size=155, location=(0, 0, z - 0.012))
    plane = bpy.context.object
    plane.name = "Studio floor"
    paint = material("Matte floor", (0.79, 0.81, 0.84), 0.0, 1.0)
    paint.node_tree.nodes.get("Principled BSDF").inputs["Specular IOR Level"].default_value = 0.0
    plane.data.materials.append(paint)
    return plane


def show_part(part, name):
    return part["group"] != "load" or name in {"loaded", "exploded"}


def render(scene, lamps, model, name, folder, percent):
    objects, corners, deck_corners = [], [], []
    for part, mesh in model:
        if not show_part(part, name):
            continue
        obj = link_object(part["name"], mesh, scene)
        group = part["group"]
        if name == "exploded":
            obj.location = Vector(part.get("explode", (0, 0, EXPLODE_Z.get(group, 0)))) * SCALE
        box = [Vector(corner) + obj.location for corner in obj.bound_box]
        corners.extend(box)
        if group in {"deck", "chassis", "curbs", "saddles", "body", "ends", "details"}:
            deck_corners.extend(box)
        objects.append((obj, len(part["triangles"])))
    if not corners or (name == "deck" and not deck_corners):
        raise ValueError(f"No CAD objects define the {name} camera")

    aim_camera(scene.camera, lamps, deck_corners if name == "deck" else corners, name)
    if name in {"empty", "loaded"}:
        floor = studio_floor(min(corner.z for corner in corners))
    else:
        floor = None
    light_studio = name in {"underframe", "exploded"}
    scene.view_settings.look = "AgX - Medium Low Contrast" if light_studio else "AgX - Medium High Contrast"
    scene.view_settings.exposure = 0.74 if light_studio else 0.45
    width, height = VIEWS[name][1]
    scene.render.resolution_x, scene.render.resolution_y = width, height
    scene.render.resolution_percentage = percent
    path = folder / f"BR_SKA_R01_{name.title()}.png"
    scene.render.filepath = str(path)
    bpy.ops.render.render(write_still=True)
    info = {
        "sha256": digest(path), "scope": SCOPES[name], "projection": "orthographic",
        "camera_direction": VIEWS[name][0],
        "pixel_size": [width * percent // 100, height * percent // 100],
        "objects": len(objects), "triangles": sum(n for _, n in objects),
    }
    for obj, _ in objects:
        bpy.data.objects.remove(obj, do_unlink=True)
    if floor:
        bpy.data.objects.remove(floor, do_unlink=True)
    return path.name, info


def main():
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("scene", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("--native", required=True, type=Path)
    parser.add_argument("--views", nargs="+", choices=VIEWS, default=list(VIEWS))
    parser.add_argument("--samples", type=int, default=31)
    parser.add_argument("--percent", type=int, default=100)
    args = parser.parse_args(sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else [])
    native_digest = digest(args.native)
    scene_bytes = args.scene.read_bytes()
    source = json.loads(scene_bytes)
    declared_native = source.get("native_sha256", source.get("native_source_sha256"))
    if declared_native and declared_native != native_digest:
        raise ValueError("CAD scene was extracted from a different FreeCAD master")
    if not source.get("parts"):
        raise ValueError("Missing FreeCAD tessellation")

    output = args.output.resolve()
    output.mkdir(parents=True, exist_ok=True)
    scene, lamps = setup_scene(args.samples)
    paints = {}
    model = [(part, build_mesh(part, paints)) for part in source["parts"]]
    files = dict(render(scene, lamps, model, name, output, args.percent) for name in args.views)
    if digest(args.native) != native_digest:
        raise RuntimeError("Source FreeCAD master changed during rendering")
    manifest = {
        "native_source": args.native.name, "native_source_sha256": native_digest,
        "source": args.scene.name, "source_sha256": sha256(scene_bytes).hexdigest(),
        "renderer_sha256": digest(Path(__file__)), "blender": bpy.app.version_string,
        "engine": "Cycles CPU", "samples": args.samples,
        "files": {name: record["sha256"] for name, record in files.items()},
        "views": files,
    }
    (output / "render_manifest.json").write_text(json.dumps(manifest, indent=2) + "\n",
                                                  encoding="utf-8")


if __name__ == "__main__":
    main()
