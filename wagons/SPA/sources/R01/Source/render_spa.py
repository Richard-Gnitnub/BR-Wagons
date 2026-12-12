"""Render actual FreeCAD tessellation using Blender 4.x in background mode.

Usage:
    blender -b -t 6 -P render_spa.py -- render_scene.json previews/
"""

import argparse
import hashlib
import json
import math
from pathlib import Path
import sys

import bpy
from mathutils import Vector


VIEWS = {
    "empty": dict(filename="BR_SPA_R01_Empty.png", direction=(0.52, -1.0, 0.75),
                  size=(1900, 1040), floor=True, scale=1.17),
    "loaded": dict(filename="BR_SPA_R01_Loaded.png", direction=(0.52, -1.0, 0.75),
                   size=(1900, 1040), floor=True, scale=1.17),
    "underframe": dict(filename="BR_SPA_R01_Underframe.png",
                       direction=(-0.40, -0.91, -0.93),
                       size=(1900, 1020), floor=False, scale=1.16),
    "side": dict(filename="BR_SPA_R01_Side.png", direction=(0, -1, 0),
                 size=(1900, 700), floor=False, scale=1.10),
    "exploded": dict(filename="BR_SPA_R01_Exploded.png",
                     direction=(0.46, -1.07, 0.68),
                     size=(1900, 1200), floor=False, scale=1.19),
}

GROUP_OFFSETS = {
    "load": (0, 0, 32),
    "deck": (0, 0, 14),
    "body": (0, 0, 14),
    "details": (0, 0, 14),
    "markings": (0, 0, 14),
    "ends": (0, 0, 14),
    "chassis": (0, 0, 0),
    "solebars": (0, 0, 0),
    "running": (0, 0, -15),
    "wheelsets": (0, 0, -21),
    "axleboxes": (0, 0, -12),
    "brakes": (0, 0, -8),
    "coupler": (0, 0, -12),
}

METAL_GROUPS = {"load", "wheelsets", "steel"}
SCALE = 0.1  # Keep lighting and camera units well conditioned. Scene file uses mm.


def srgb_to_linear(value):
    return value / 12.92 if value <= 0.04045 else ((value + 0.055) / 1.055) ** 2.4


def material(name, colour, metallic=0.0, roughness=0.53):
    shader = bpy.data.materials.new(name)
    shader.use_nodes = True
    rgba = tuple(srgb_to_linear(max(0.0, min(1.0, channel))) for channel in colour[:3])
    diffuse = (*rgba, 1.0)
    shader.diffuse_color = diffuse
    bsdf = shader.node_tree.nodes.get("Principled BSDF")
    bsdf.inputs["Base Color"].default_value = diffuse
    bsdf.inputs["Metallic"].default_value = metallic
    bsdf.inputs["Roughness"].default_value = roughness
    return shader


def mesh_object(name, vertices, triangles, colour, group, materials):
    mesh = bpy.data.meshes.new(name)
    mesh.from_pydata(vertices, [], triangles)
    mesh.update()
    obj = bpy.data.objects.new(name, mesh)
    bpy.context.scene.collection.objects.link(obj)
    paint = (tuple(colour[:3]), group in METAL_GROUPS)
    if paint not in materials:
        materials[paint] = material(name, colour, metallic=0.32 if paint[1] else 0.0)
    obj.data.materials.append(materials[paint])
    for face in mesh.polygons:
        face.use_smooth = True
    if hasattr(mesh, "set_sharp_from_angle"):
        mesh.set_sharp_from_angle(angle=math.radians(34))
    return obj


def area_light(name, position, target, energy, diameter, colour):
    data = bpy.data.lights.new(name, type="AREA")
    data.shape = "DISK"
    data.energy = energy
    data.size = diameter
    data.color = colour
    obj = bpy.data.objects.new(name, data)
    bpy.context.scene.collection.objects.link(obj)
    obj.location = position
    obj.rotation_euler = (target - obj.location).to_track_quat("-Z", "Y").to_euler()


def world_lighting():
    world = bpy.data.worlds.new("Neutral studio")
    world.use_nodes = True
    nodes = world.node_tree.nodes
    link = world.node_tree.links.new
    lighting = nodes.get("Background")
    lighting.inputs["Color"].default_value = (0.72, 0.78, 0.85, 1.0)
    lighting.inputs["Strength"].default_value = 0.53
    studio = nodes.new("ShaderNodeBackground")
    studio.inputs["Color"].default_value = (0.86, 0.90, 0.94, 1.0)
    studio.inputs["Strength"].default_value = 1.0
    path = nodes.new("ShaderNodeLightPath")
    switch = nodes.new("ShaderNodeMixShader")
    link(path.outputs["Is Camera Ray"], switch.inputs[0])
    link(lighting.outputs[0], switch.inputs[1])
    link(studio.outputs[0], switch.inputs[2])
    link(switch.outputs[0], nodes.get("World Output").inputs["Surface"])
    bpy.context.scene.world = world


def scene_objects(parts, view_name):
    points = []
    mats = {}
    for part in parts:
        name = part["name"]
        group = part["group"]
        if (group == "load" and view_name not in {"loaded", "exploded"}) or (
                group == "plug" and view_name == "loaded"):
            continue
        if name.startswith("Coupling reach gauge") and view_name in {"empty", "loaded", "side"}:
            continue
        location = (0, 0, 0)
        if view_name == "exploded":
            location = part.get("explode", GROUP_OFFSETS.get(group, (0, 0, 0)))
            if group == "load":
                location = (*location[:2], location[2] + 10)
        offset = [value * SCALE for value in location]
        vertices = [tuple(coordinate * SCALE + shift
                          for coordinate, shift in zip(point, offset))
                    for point in part["vertices"]]
        mesh_object(name, vertices, part["triangles"], part["colour"], group, mats)
        points.extend(vertices)
    if not points:
        raise ValueError(f"No parts enabled for {view_name}")
    return points


def build_camera(points, view):
    orientation = (-Vector(view["direction"])).to_track_quat("-Z", "Y")
    world_to_view = orientation.inverted()
    # Exact projected bounding box, including the translated explosion geometry.
    transformed = [world_to_view @ Vector(point) for point in points]
    bounds = [(min(point[i] for point in transformed), max(point[i] for point in transformed))
              for i in range(3)]
    centre = orientation @ Vector(((low + high) * 0.5 for low, high in bounds))
    aspect = view["size"][0] / view["size"][1]
    horizontal = bounds[0][1] - bounds[0][0]
    vertical = bounds[1][1] - bounds[1][0]
    data = bpy.data.cameras.new("Orthographic")
    data.type = "ORTHO"
    data.ortho_scale = max(horizontal, vertical * aspect) * view["scale"]
    obj = bpy.data.objects.new("Camera", data)
    bpy.context.scene.collection.objects.link(obj)
    obj.rotation_euler = orientation.to_euler()
    obj.location = centre + orientation @ Vector((0, 0, 34))
    bpy.context.scene.camera = obj
    return centre, orientation


def add_floor(z):
    bpy.ops.mesh.primitive_plane_add(size=160, location=(0, 0, z - 0.015))
    plane = bpy.context.object
    plane.name = "Studio floor"
    floor_paint = material("Matte studio grey", (0.79, 0.81, 0.84), roughness=1.0)
    bsdf = floor_paint.node_tree.nodes.get("Principled BSDF")
    bsdf.inputs["Specular IOR Level"].default_value = 0.0
    plane.data.materials.append(floor_paint)


def reduce_render_noise(scene):
    # This Blender build does not expose OpenImageDenoise. Filter along surfaces
    # using the rendered normal pass so tiny fittings retain their boundaries.
    bpy.context.view_layer.use_pass_normal = True
    bpy.context.view_layer.use_pass_diffuse_color = True
    scene.use_nodes = True
    nodes = scene.node_tree.nodes
    links = scene.node_tree.links
    source = next(node for node in nodes if node.type == "R_LAYERS")
    composite = next(node for node in nodes if node.type == "COMPOSITE")
    bilateral = nodes.new("CompositorNodeBilateralblur")
    bilateral.iterations = 2
    bilateral.sigma_color = 0.065
    bilateral.sigma_space = 1.8
    guide = nodes.new("CompositorNodeMixRGB")
    guide.blend_type = "ADD"
    guide.inputs[0].default_value = 1.0
    links.new(source.outputs["Normal"], guide.inputs[1])
    links.new(source.outputs["DiffCol"], guide.inputs[2])
    links.new(source.outputs["Image"], bilateral.inputs["Image"])
    links.new(guide.outputs[0], bilateral.inputs["Determinator"])
    links.new(bilateral.outputs[0], composite.inputs["Image"])


def render(parts, name, output, samples, percent):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    view = VIEWS[name]
    scene = bpy.context.scene
    points = scene_objects(parts, name)
    centre, orientation = build_camera(points, view)
    if view["floor"]:
        add_floor(min(point[2] for point in points))
    # Camera-relative fill also illuminates the underside consistently.
    area_light("Large softbox", centre + orientation @ Vector((-4.0, 7.0, 12.5)),
               centre, 2250, 12.0, (1.0, 0.95, 0.89))
    area_light("Front fill", centre + orientation @ Vector((8.0, 0.0, 9.0)),
               centre, 1050, 11.0, (0.88, 0.94, 1.0))
    area_light("Rear strip", centre + orientation @ Vector((0.5, 5.0, -8.0)),
               centre, 1650, 10.0, (0.92, 0.96, 1.0))
    world_lighting()

    scene.render.engine = "CYCLES"
    scene.cycles.device = "CPU"
    scene.cycles.samples = samples
    scene.cycles.use_denoising = False
    scene.cycles.adaptive_threshold = 0.025
    scene.cycles.max_bounces = 5
    reduce_render_noise(scene)
    scene.view_settings.view_transform = "AgX"
    scene.view_settings.look = (
        "AgX - Medium Low Contrast" if name in {"underframe", "exploded"}
        else "AgX - Medium High Contrast"
    )
    scene.render.image_settings.file_format = "PNG"
    scene.render.image_settings.color_mode = "RGB"
    scene.render.image_settings.compression = 32
    scene.render.resolution_x, scene.render.resolution_y = view["size"]
    scene.render.resolution_percentage = percent
    path = output / view["filename"]
    scene.render.filepath = str(path)
    bpy.ops.render.render(write_still=True)
    return path


def read_args():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("scene", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("--views", nargs="+", choices=VIEWS, default=list(VIEWS))
    parser.add_argument("--native", type=Path, help="Record the source FreeCAD master checksum")
    parser.add_argument("--samples", type=int, default=40)
    parser.add_argument("--percent", type=int, default=100)
    return parser.parse_args(sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else [])


def main():
    args = read_args()
    raw = args.scene.read_bytes()
    native_digest = hashlib.sha256(args.native.read_bytes()).hexdigest() if args.native else None
    model = json.loads(raw)
    if not model.get("parts"):
        raise ValueError("Scene contains no CAD parts")
    output = args.output.resolve()
    output.mkdir(parents=True, exist_ok=True)

    written = [render(model["parts"], name, output, args.samples, args.percent)
               for name in args.views]
    manifest = {
        "source": args.scene.name,
        "source_sha256": hashlib.sha256(raw).hexdigest(),
        "blender": bpy.app.version_string,
        "triangles": sum(len(part["triangles"]) for part in model["parts"]),
        "parts": len(model["parts"]),
        "exterior_views": "Coupling reach reference gauge hidden",
        "loaded_view": "Flush deck plugs hidden",
        "files": {path.name: hashlib.sha256(path.read_bytes()).hexdigest() for path in written},
    }
    if args.native:
        manifest["native_source"] = args.native.name
        if hashlib.sha256(args.native.read_bytes()).hexdigest() != native_digest:
            raise RuntimeError("Source FreeCAD master changed during rendering")
        manifest["native_source_sha256"] = native_digest
    (output / "render_manifest.json").write_text(json.dumps(manifest, indent=2) + "\n",
                                                 encoding="utf-8")


if __name__ == "__main__":
    main()
