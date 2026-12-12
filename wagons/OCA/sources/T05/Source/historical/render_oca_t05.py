"""Render exact final T05 CAD meshes in Blender; no added model geometry.

Run only after the final build and validate_oca_t04.py have written the meshes.
Optional OCA_RENDER_VIEWS is a comma-separated list of output stems; it allows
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
scene_data = json.loads(Path(os.environ.get('OCA_RENDER_SCENE', str(ROOT / 'render_scene.json'))).read_text())
printed = [i for i in scene_data if not i.get('reference') and not i.get('coupon')]
references = [i for i in scene_data if i.get('reference')]
manifest = json.loads((ROOT / 'build_manifest.json').read_text())

def side_sign(name):
    """Outboard direction from final CAD names, including compact hardware tags."""
    if 'Left' in name:
        return -1
    if 'Right' in name:
        return 1
    match = re.search(r'(?:Holder|Sideframe)(?:Bolt|Nut)Reference[AB]([LR])', name)
    if match:
        return -1 if match.group(1) == 'L' else 1
    raise ValueError('Cannot identify left/right side of ' + name)


def exploded_offset(name):
    if name == manifest['floor_part']:
        return (0, 0, 40)
    if name in manifest['door_parts']:
        return (0, 14 * side_sign(name), 14)
    if name in manifest['stanchion_parts']:
        return (0, 10 * side_sign(name), 28)
    if name in manifest['end_parts']:
        return (-20 if name.endswith('A') else 20, 0, 10)
    return (0, 0, 0)


def material_key(name, reference=False, coupon=False):
    if reference: return 'metal'
    if coupon: return 'coupon'
    if name == manifest['floor_part']: return 'floor'
    if name in manifest['door_parts']+manifest['stanchion_parts']+manifest['end_parts']: return 'body'
    if name == 'MainFrame': return 'frame'
    if name.startswith('Solebar'): return 'sideframe'
    if name in ('FixedCarrier','RockingCarrier'): return 'carrier'
    return 'holder'

PALETTE = {
    'frame': (0.20,0.24,0.25), 'sideframe': (0.22,0.25,0.26),
    'carrier': (0.26,0.29,0.30), 'holder': (0.25,0.28,0.29),
    'body': (0.38,0.12,0.075), 'floor': (0.38,0.33,0.25),
    'metal': (0.30,0.33,0.35), 'coupon': (0.76,0.55,0.23),
}

bpy.ops.object.select_all(action='SELECT')
bpy.ops.object.delete(use_global=False)
scene = bpy.context.scene
scene.render.engine = 'CYCLES'
scene.cycles.samples = int(os.environ.get('OCA_RENDER_SAMPLES', '32'))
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
    key: make_material('T05 ' + key, colour, 0.65 if key == 'metal' else 0.3 if key == 'key' else 0)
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
requested = {s.strip() for s in os.environ.get('OCA_RENDER_VIEWS', '').split(',') if s.strip()}


def render(stem, location, target, scale, size):
    if requested and stem not in requested:
        return
    scene.render.resolution_x, scene.render.resolution_y = size
    camera.location = location
    aim(camera, target)
    camera_data.ortho_scale = scale
    scene.render.filepath = str(ROOT / (stem + '.png'))
    bpy.ops.render.render(write_still=True)
    print('T05_VIEW_COMPLETE ' + stem, flush=True)


# The wheel mesh provides the current parametric axle X; default is -41.469816 mm.
wheel_a = objects.get('WheelsetReferenceA')
if wheel_a:
    corners = [wheel_a.matrix_world @ Vector(v) for v in wheel_a.bound_box]
    axle_x = (min(v.x for v in corners) + max(v.x for v in corners)) / 2
else:
    axle_x = -41.469816

# Exact CAD views: no extra geometric detail is added in Blender.
render('render_assembled', (145, -245, 135), (0, 0, 15), 170, (1800, 1100))
render('render_side', (0, -240, 14.8), (0, 0, 14.8), 151, (1800, 500))
render('render_end', (250, 0, 15), (0, 0, 15), 44, (1100, 1100))
render('render_door_detail', (2, -100, 41), (19.6, -12, 22), 56, (1600, 1000))
render('render_catch_detail', (10, -90, 39), (19.6, -16, 26), 16, (1400, 1000))
render('render_interior', (115, -165, 210), (0, 0, 17), 165, (1800, 1200))
for name, obj in objects.items():
    obj.location += Vector(exploded_offset(name))
render('render_exploded', (155, -215, 107), (0, 0, 36), 220, (1800, 1400))
print('RENDERS_COMPLETE', flush=True)
