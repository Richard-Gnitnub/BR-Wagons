"""Render the empty OTA configurations from exact native tessellation."""

import argparse
import hashlib
import json
import sys
from pathlib import Path

import bpy
from mathutils import Vector


def material(name, rgb, roughness=0.55, metallic=0):
    mat = bpy.data.materials.new(name)
    mat.use_nodes = True
    shader = mat.node_tree.nodes.get("Principled BSDF")
    shader.inputs["Base Color"].default_value = (*rgb, 1)
    shader.inputs["Roughness"].default_value = roughness
    shader.inputs["Metallic"].default_value = metallic
    return mat


def surface_for(name, palette):
    if name.startswith(("OTAEnd", "OTASideFurniture")):
        return palette["Thames Board blue"]
    if name.startswith("OTAStake"):
        return palette["Pale stake"]
    if name.startswith("TimberFloor"):
        return palette["Timber deck"]
    if name.startswith(("Wheelset", "Buffer", "DisplayScrew")):
        return palette["Steel"]
    return palette["Underframe"]


def import_wagon(mesh_root, configuration, data, palette):
    collection = bpy.data.collections.new(configuration)
    bpy.context.scene.collection.children.link(collection)
    for record in data:
        bpy.ops.wm.stl_import(filepath=str(mesh_root / record["file"]))
        part = bpy.context.object
        part.name = record["name"]
        for existing in list(part.users_collection):
            existing.objects.unlink(part)
        collection.objects.link(part)
        part.data.materials.append(surface_for(record["name"], palette))
        if record["name"] in {"FixedCarrier", "OTAHandbrakeObservedLeft"}:
            grip = record["name"] == "OTAHandbrakeObservedLeft"
            part.data.materials.append(palette["Lever tip" if grip else "Pale axlebox cap"])
            for face in part.data.polygons:
                x, y, z = face.center
                if (grip and x > 12.27 and 11.32 < z < 12.13) or (
                    not grip and y < -13.99 and 4.74 < z < 7.38
                ):
                    face.material_index = 1
    return collection


def point_at(obj, target):
    obj.rotation_euler = (Vector(target) - obj.location).to_track_quat("-Z", "Y").to_euler()


def set_scene():
    bpy.ops.object.select_all(action="SELECT")
    bpy.ops.object.delete(use_global=False)
    scene = bpy.context.scene
    scene.render.engine = "CYCLES"
    scene.cycles.samples = 20
    scene.cycles.use_denoising = True
    scene.render.threads_mode = "FIXED"
    scene.render.threads = 6
    scene.render.image_settings.file_format = "PNG"
    scene.render.image_settings.color_mode = "RGB"
    scene.view_settings.view_transform = "AgX"
    scene.world.use_nodes = True
    sky = scene.world.node_tree.nodes.get("Background")
    sky.inputs["Color"].default_value = (0.83, 0.90, 1.0, 1)
    sky.inputs["Strength"].default_value = 0.38
    for name, pos, power, size in (
        ("Key", (-75, -115, 146), 440000, 140),
        ("Fill", (72, 105, 102), 250000, 125),
        ("Rim", (38, 70, 165), 210000, 100),
    ):
        data = bpy.data.lights.new(name, "AREA")
        data.energy, data.shape, data.size = power, "DISK", size
        obj = bpy.data.objects.new(name, data)
        scene.collection.objects.link(obj)
        obj.location = pos
        point_at(obj, (0, 0, 20))
    camera_data = bpy.data.cameras.new("Orthographic camera")
    camera_data.type = "ORTHO"
    camera_data.clip_end = 2000
    camera_data.clip_start = 0.1
    scene.camera = bpy.data.objects.new("Camera", camera_data)
    scene.collection.objects.link(scene.camera)
    return scene


def paint_end(scene, x, panel_x):
    paint = bpy.data.collections.new("Photographic colour study")
    scene.collection.children.link(paint)
    text = bpy.data.curves.new("Thames Board end lettering", "FONT")
    text.body = "THAMES\nBOARD LTD"
    text.align_x = "CENTER"
    text.align_y = "CENTER"
    text.size = 1.33
    text.space_line = 1.17
    obj = bpy.data.objects.new("Thames Board render lettering", text)
    paint.objects.link(obj)
    obj.location = (x - 0.012, -0.36, 26.35)
    # Text +X reads across the wagon and text +Y reads upwards.
    obj.rotation_euler = (1.5707963267948966, 0.0, -1.5707963267948966)
    text.materials.append(material("Off-white lettering", (0.74, 0.72, 0.60)))
    panel_x -= 0.013
    mesh = bpy.data.meshes.new("Unresolved upper panel")
    mesh.from_pydata(
        [(panel_x, y, z) for y, z in ((-3.48, 35.8), (-3.48, 42.1), (3.48, 42.1), (3.48, 35.8))],
        [], [(0, 1, 2, 3)],
    )
    mesh.update()
    panel = bpy.data.objects.new("Light upper end panel", mesh)
    paint.objects.link(panel)
    mesh.materials.append(material("Pale panel", (0.67, 0.64, 0.51)))
    return paint


def plate_legend(scene, paint):
    legend = bpy.data.collections.new("Photographic plate legend")
    scene.collection.children.link(legend)
    for index, (words, height, z) in enumerate((
        ("112380", 0.34, 13.73), ("46 TON", 0.22, 13.25), ("GLW", 0.19, 13.01),
        ("SHILDON 1982", 0.17, 12.80), ("LOT No 4014", 0.17, 12.59),
    ), 1):
        text = bpy.data.curves.new(f"Plate line {index}", "FONT")
        text.body, text.size = words, height
        text.align_x = "CENTER"
        text.align_y = "CENTER"
        item = bpy.data.objects.new(f"Rendered casting line {index}", text)
        legend.objects.link(item)
        item.rotation_euler = (1.5707963267948966, 0.0, 0.0)
        item.location = (59.2, -14.426, z)
        text.materials.append(paint)
    return legend


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


VIEWS = {
    "assembled": ("FittedView", (-120, -205, 112), (0, 0, 24), 167, (1550, 930)),
    "empty-deck": ("FittedView", (85, -112, 205), (0, 0, 23), 163, (1450, 900)),
    "solebar-detail": ("FittedView", (78, -140, 48), (54, -11, 16), 48, (1100, 790)),
    "exploded": ("ExplodedView", (168, -245, 146), (0, 0, 49), 226, (1450, 975)),
}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("mesh_directory", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("--views", nargs="+", choices=VIEWS, default=list(VIEWS))
    args = parser.parse_args(sys.argv[sys.argv.index("--") + 1:])
    args.output.mkdir()
    setup = json.loads((args.mesh_directory / "scene.json").read_text())
    scene = set_scene()
    palette = {
        "Thames Board blue": material("Thames Board blue", (0.050, 0.263, 0.333)),
        "Pale stake": material("Pale stake", (0.56, 0.61, 0.54)),
        "Timber deck": material("Timber deck", (0.28, 0.245, 0.19), 0.80),
        "Steel": material("Steel", (0.14, 0.15, 0.15), 0.40, 0.30),
        "Underframe": material("Underframe", (0.074, 0.078, 0.072), 0.55),
        "Lever tip": material("Worn white lever tip", (0.59, 0.57, 0.49)),
        "Pale axlebox cap": material("Faded yellow axlebox cap", (0.46, 0.31, 0.105)),
    }
    model_collections = {
        key: import_wagon(args.mesh_directory, key, parts, palette)
        for key, parts in setup["arrangements"].items() if key in {VIEWS[name][0] for name in args.views}
    }
    paint = paint_end(scene, setup["paint_face_x_mm"], setup["placard_face_x_mm"])
    plate = plate_legend(scene, material("Casting relief finish", (0.36, 0.34, 0.28)))
    bpy.ops.mesh.primitive_plane_add(size=1800, location=(0, 0, -0.63))
    bpy.context.object.data.materials.append(material("Warm neutral backdrop", (0.53, 0.55, 0.55), 0.95))
    outputs = {}
    for name in args.views:
        key, position, target, scale, resolution = VIEWS[name]
        for configuration, group in model_collections.items():
            group.hide_render = configuration != key
        paint.hide_render = name != "assembled"
        plate.hide_render = name != "solebar-detail"
        scene.camera.location = position
        point_at(scene.camera, target)
        scene.camera.data.ortho_scale = scale
        scene.render.resolution_x, scene.render.resolution_y = resolution
        path = args.output / f"{name}.png"
        scene.render.filepath = str(path)
        bpy.ops.render.render(write_still=True)
        outputs[path.name] = {"sha256": digest(path), "pixels": resolution,
                              "configuration": key, "render_markings": name in {"assembled", "solebar-detail"}}
    result = {"master_sha256": setup["master_sha256"], "blender": bpy.app.version_string,
              "photo_markings": setup["photo_markings"], "views": outputs}
    (args.output / "views.json").write_text(json.dumps(result, indent=2) + "\n")


if __name__ == "__main__":
    main()
