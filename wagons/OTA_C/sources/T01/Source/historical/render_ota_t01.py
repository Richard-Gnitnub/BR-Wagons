"""Render exact final OTA T01 CAD meshes in Blender; no added model geometry.

Run only after the final build and validate_oca_t04.py have written the meshes.
Optional OTA_RENDER_VIEWS is a comma-separated list of output stems; it allows
one camera to be refined without rendering the whole set again.
"""
import bpy
import json
import math
import os
import re
from pathlib import Path
from mathutils import Vector

ROOT = Path(__file__).resolve().parent
scene_data = json.loads(Path(os.environ.get('OTA_RENDER_SCENE', str(ROOT / 'render_scene.json'))).read_text())
printed = [i for i in scene_data if not i.get('reference') and not i.get('coupon')]
references = [i for i in scene_data if i.get('reference')]
manifest = json.loads((ROOT / 'build_manifest.json').read_text())

exec((ROOT / 'presentation_common.py').read_text(), globals())

bpy.ops.object.select_all(action='SELECT')
bpy.ops.object.delete(use_global=False)
scene = bpy.context.scene
scene.render.engine = 'CYCLES'
scene.cycles.samples = int(os.environ.get('OTA_RENDER_SAMPLES', '32'))
# This Blender build has no optional OpenImageDenoise library.
scene.cycles.use_denoising = False
scene.render.resolution_percentage = 100
scene.render.image_settings.file_format = 'PNG'
scene.render.image_settings.color_mode = 'RGBA'
scene.render.film_transparent = True
scene.render.threads_mode = 'FIXED'
scene.render.threads = 6
scene.world.use_nodes = True
background = scene.world.node_tree.nodes['Background']
background.inputs['Color'].default_value = (0.88, 0.90, 0.92, 1)
background.inputs['Strength'].default_value = 0.45
try:
    scene.view_settings.view_transform = 'AgX'
except Exception:
    scene.view_settings.view_transform = 'Standard'


def make_material(name, colour, metallic=0.0):
    material = bpy.data.materials.new(name)
    material.diffuse_color = (*colour, 1)
    material.use_nodes = True
    node = material.node_tree.nodes.get('Principled BSDF')
    node.inputs['Base Color'].default_value = (*colour, 1)
    node.inputs['Metallic'].default_value = metallic
    node.inputs['Roughness'].default_value = 0.34 if metallic else 0.46
    return material


materials = {
    key: make_material('OTA T01 ' + key, colour, 0.65 if key == 'metal' else 0.3 if key == 'key' else 0)
    for key, colour in PALETTE.items()
}
objects = {}
for item in scene_data:
    path = Path(item['path'])
    if not path.exists():
        path = ROOT / 'render_meshes' / path.name
    if not path.exists():
        raise FileNotFoundError(path)
    if hasattr(bpy.ops.wm, 'stl_import'):
        bpy.ops.wm.stl_import(filepath=str(path))
    else:
        bpy.ops.import_mesh.stl(filepath=str(path))
    obj = bpy.context.selected_objects[0]
    obj.name = item['name']
    objects[obj.name] = obj
    key = material_key(obj.name, item.get('reference', False), item.get('coupon', False))
    obj.data.materials.clear()
    obj.data.materials.append(materials[key])
    # Keep the exported topology and manufactured edges unchanged.
    for polygon in obj.data.polygons:
        polygon.use_smooth = False
    obj.hide_render = bool(item.get('coupon'))


def aim(obj, target):
    obj.rotation_euler = (Vector(target) - obj.location).to_track_quat('-Z', 'Y').to_euler()


for name, location, energy, size in [
    ('Key', (0, -110, 170), 500000, 140),
    ('Fill', (65, 100, 105), 310000, 120),
    ('Rim', (-125, 30, 80), 180000, 100),
    ('Relief', (-65, -105, 35), 60000, 45),
]:
    data = bpy.data.lights.new(name, 'AREA')
    data.energy = energy
    data.shape = 'DISK'
    data.size = size
    obj = bpy.data.objects.new(name, data)
    scene.collection.objects.link(obj)
    obj.location = location
    aim(obj, (0, 0, 7))

camera_data = bpy.data.cameras.new('Camera')
camera = bpy.data.objects.new('Camera', camera_data)
scene.collection.objects.link(camera)
scene.camera = camera
camera_data.type = 'ORTHO'
camera_data.lens = 50
camera_data.clip_end = 2000
camera_data.clip_start = 0.1
requested = {s.strip() for s in os.environ.get('OTA_RENDER_VIEWS', '').split(',') if s.strip()}


def render(stem, location, target, scale, size):
    if requested and stem not in requested:
        return
    scene.render.resolution_x, scene.render.resolution_y = size
    camera.location = location
    aim(camera, target)
    camera_data.ortho_scale = scale
    scene.render.filepath = str(ROOT / (stem + '.png'))
    bpy.ops.render.render(write_still=True)
    print('OTA T01_VIEW_COMPLETE ' + stem, flush=True)


# The wheel mesh provides the current parametric axle X; default is -41.469816 mm.
wheel_a = objects.get('WheelsetReferenceA')
if wheel_a:
    corners = [wheel_a.matrix_world @ Vector(v) for v in wheel_a.bound_box]
    axle_x = (min(v.x for v in corners) + max(v.x for v in corners)) / 2
else:
    axle_x = -41.469816

# Exact CAD views. No fittings, smoothing or texture geometry are invented.
render('render_assembled', (-145, -255, 135), (0, 0, 25), 173, (1900, 1200))
render('render_side', (0, -260, 24), (0, 0, 24), 157, (1900, 670))
render('render_end', (250, 0, 24), (0, 0, 24), 54, (1100, 1400))
render('render_socket_detail', (-65, -120, 65), (-47, -13, 24), 46, (1500, 1100))
render('render_handbrake', (20, -125, 29), (4, -16.8, 12), 22, (1400, 1000))
render('render_interior', (120, -175, 215), (0, 0, 24), 170, (1900, 1250))
for name, obj in objects.items():
    obj.location += Vector(exploded_offset(name))
render('render_exploded', (165, -245, 150), (0, 0, 43), 220, (1900, 1400))
print('RENDERS_COMPLETE', flush=True)
