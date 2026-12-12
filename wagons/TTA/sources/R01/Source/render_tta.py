#!/usr/bin/env python3
"""Render the delivered native model's exported assembly occurrences.

Run: blender -b -t 6 --python source/render_tta.py
No modelling, deformations, bevels, remeshing or generated imagery are used.
Material, lighting, camera and smooth split normals affect presentation only.
The .blend embeds the imported occurrence meshes, including bought-wheelset
reference geometry. Exploded placements use the same documented offsets.
"""
import bpy
import json
import hashlib
import math
import os
import sys
from pathlib import Path
from mathutils import Vector

ROOT = Path(__file__).resolve().parents[1]
MANIFEST = ROOT / 'evidence' / 'render_manifest.json'
OUT = ROOT / 'images'
OUT.mkdir(exist_ok=True)
records = json.loads(MANIFEST.read_text())
parameters = json.loads((ROOT / 'evidence' / 'parameters.json').read_text())
explode_gap = next(float(p['value']) for p in parameters if p['name'] == 'ExplodeGap')

bpy.ops.object.select_all(action='SELECT')
bpy.ops.object.delete(use_global=False)
scene = bpy.context.scene
scene.unit_settings.system = 'METRIC'
scene.unit_settings.scale_length = 0.001
scene.unit_settings.length_unit = 'MILLIMETERS'
scene.render.engine = os.environ.get('TTA_RENDER_ENGINE', 'BLENDER_EEVEE_NEXT')
scene.cycles.device = 'CPU'
scene.cycles.samples = int(os.environ.get('TTA_RENDER_SAMPLES', '40'))
# This packaged Blender does not include OpenImageDenoise.
scene.cycles.use_denoising = False
if scene.render.engine == 'BLENDER_EEVEE_NEXT':
    scene.eevee.taa_render_samples = int(os.environ.get('TTA_RENDER_SAMPLES', '24'))
scene.cycles.max_bounces = 6
scene.cycles.diffuse_bounces = 3
scene.cycles.glossy_bounces = 3
scene.render.threads_mode = 'FIXED'
scene.render.threads = 6
scene.render.image_settings.file_format = 'PNG'
scene.render.film_transparent = False
scene.render.resolution_percentage = 100
scene.view_settings.view_transform = 'AgX'
scene.view_settings.look = 'AgX - Medium High Contrast'
scene.view_settings.exposure = 0.7
scene.world.use_nodes = True
scene.world.node_tree.nodes['Background'].inputs['Color'].default_value = (0.86, 0.89, 0.93, 1)
scene.world.node_tree.nodes['Background'].inputs['Strength'].default_value = 0.4

def linear_channel(v):
    return v / 12.92 if v <= 0.04045 else ((v + 0.055) / 1.055) ** 2.4

materials = {}
objects = []
input_hashes = {}
for rec in records:
    name = rec['name']
    path = Path(rec['path'])
    if not path.is_file():
        # Keep the script relocatable after delivery of the complete archive.
        path = ROOT / 'evidence' / path.name
    input_hashes[path.name] = hashlib.sha256(path.read_bytes()).hexdigest()
    bpy.ops.wm.stl_import(filepath=str(path))
    obj = bpy.context.object
    obj.name = name
    colour = tuple(rec['colour'])
    key = tuple(round(c, 5) for c in colour)
    if key not in materials:
        mat = bpy.data.materials.new('CAD_colour_' + str(len(materials)))
        linear_colour = tuple(linear_channel(c) for c in colour)
        mat.diffuse_color = linear_colour + (1,)
        mat.use_nodes = True
        bsdf = mat.node_tree.nodes.get('Principled BSDF')
        bsdf.inputs['Base Color'].default_value = linear_colour + (1,)
        bsdf.inputs['Roughness'].default_value = 0.52
        bsdf.inputs['Metallic'].default_value = 0.0
        materials[key] = mat
    obj.data.materials.append(materials[key])
    # Split shading at real edges; vertex positions and topology stay unchanged.
    for face in obj.data.polygons:
        face.use_smooth = True
    obj.data.set_sharp_from_angle(angle=math.radians(32))
    obj['source_definition'] = rec['source']
    obj['source_occurrence_STL'] = path.name
    obj['explode_vector'] = rec['explode']
    obj['initial_location'] = list(obj.location)
    objects.append(obj)

bpy.ops.mesh.primitive_plane_add(size=2000, location=(0, 0, -0.9))
ground = bpy.context.object
ground.name = 'Studio_ground_presentation_only'
mat = bpy.data.materials.new('Studio_white')
mat.use_nodes = True
bsdf = mat.node_tree.nodes.get('Principled BSDF')
bsdf.inputs['Base Color'].default_value = (0.92, 0.935, 0.95, 1)
bsdf.inputs['Roughness'].default_value = 0.8
ground.data.materials.append(mat)

def area(name, location, energy, size):
    bpy.ops.object.light_add(type='AREA', location=location)
    lamp = bpy.context.object
    lamp.name = name
    lamp.data.energy = energy
    lamp.data.shape = 'DISK'
    lamp.data.size = size
    lamp.rotation_euler = (Vector((0, 0, 20)) - lamp.location).to_track_quat('-Z', 'Y').to_euler()
    return lamp

# STL dimensions are millimetres; Blender world units intentionally match them.
area('Key_softbox', (-110, -150, 200), 120000, 160)
area('Fill_softbox', (120, 60, 100), 65000, 130)
area('Rim_softbox', (-40, 120, 180), 100000, 100)
area('Underfill', (0, -60, -110), 22000, 110)
bpy.ops.object.camera_add()
cam = bpy.context.object
cam.name = 'Presentation_camera'
cam.data.type = 'ORTHO'
cam.data.sensor_fit = 'HORIZONTAL'
cam.data.lens = 50
cam.data.clip_end = 10000
scene.camera = cam

def points(items=None):
    return [obj.matrix_world @ Vector(p) for obj in (items or objects) for p in obj.bound_box]

def bounds(items=None):
    pp = points(items)
    lo = Vector(tuple(min(p[i] for p in pp) for i in range(3)))
    hi = Vector(tuple(max(p[i] for p in pp) for i in range(3)))
    return lo, hi

render_log = []
selected_views = set(filter(None, os.environ.get('TTA_VIEWS', '').split(',')))

def render(name, direction, width=1700, height=1050, margin=1.12, exploded=False,
           target=None, ortho=None, ground_visible=True):
    if selected_views and name not in selected_views:
        return
    for obj in objects:
        obj.location = Vector(obj['initial_location'])
        if exploded:
            obj.location += Vector(obj['explode_vector']) * explode_gap
    bpy.context.view_layer.update()
    low, high = bounds()
    target = Vector(target) if target is not None else (low + high) / 2
    if not ground_visible:
        ground.hide_render = True
    else:
        ground.hide_render = False
        ground.location.z = low.z - 0.35
    cam.location = target + Vector(direction).normalized() * 400
    cam.rotation_euler = (target - cam.location).to_track_quat('-Z', 'Y').to_euler()
    scene.render.resolution_x = width
    scene.render.resolution_y = height
    aspect = width / height
    q = cam.rotation_euler.to_quaternion().inverted()
    projected = [q @ (p - target) for p in points()]
    xspan = max(p.x for p in projected) - min(p.x for p in projected)
    yspan = max(p.y for p in projected) - min(p.y for p in projected)
    cam.data.ortho_scale = ortho if ortho is not None else max(xspan, yspan * aspect) * margin
    scene.render.filepath = str(OUT / (name + '.png'))
    print('RENDER_START', name, flush=True)
    bpy.ops.render.render(write_still=True)
    render_log.append({'name': name, 'file': str(Path('images') / (name + '.png')),
                       'camera': list(cam.location), 'target': list(target),
                       'ortho_scale': cam.data.ortho_scale, 'exploded': exploded,
                       'size': [width, height]})
    print('RENDER_DONE', name, flush=True)

render('TTA_R01_Hero', (-1.20, -1.65, 0.92), 1800, 1100, 1.13)
render('TTA_R01_Side_L', (0, -1, 0), 1800, 850, 1.12)
render('TTA_R01_Side_R', (0, 1, 0), 1800, 850, 1.12)
render('TTA_R01_End_A_Access', (-1, 0, 0), 1200, 1400, 1.12)
render('TTA_R01_End_B_Plain', (1, 0, 0), 1200, 1400, 1.12)
render('TTA_R01_Top', (0, 0, 1), 1800, 800, 1.10, ground_visible=False)
render('TTA_R01_Underside', (-0.45, -0.8, -1.0), 1800, 1050, 1.12, ground_visible=False)
render('TTA_R01_Exploded', (-1.20, -1.65, 0.95), 1800, 1400, 1.12, exploded=True, ground_visible=False)
render('TTA_R01_Access_Detail', (-1.2, -1.0, 0.75), 1500, 1200, target=(-34, 0, 28), ortho=61)
render('TTA_R01_Roof_Detail', (-0.25, -1.0, 1.7), 1500, 1000, target=(-8, 0, 47), ortho=66, ground_visible=False)

for obj in objects:
    obj.location = Vector(obj['initial_location'])
ground.hide_render = False
ground.location.z = -0.9
bpy.context.view_layer.update()
low, high = bounds()
target = (low + high) / 2
cam.location = target + Vector((-1.2, -1.65, 0.92)).normalized() * 400
cam.rotation_euler = (target - cam.location).to_track_quat('-Z', 'Y').to_euler()
cam.data.ortho_scale = 150
scene.render.resolution_x = 1800
scene.render.resolution_y = 1100
bpy.ops.wm.save_as_mainfile(filepath=str(OUT / 'TTA_R01_Presentation.blend'))
record_path = ROOT / 'evidence' / 'render_record.json'
try:
    import gpu
    graphics_renderer = gpu.platform.renderer_get()
except Exception:
    graphics_renderer = 'Not independently identified'
if record_path.is_file():
    previous = json.loads(record_path.read_text())
    if previous.get('input_mesh_sha256') == input_hashes:
        merged = {r['name']: r for r in previous.get('renders', [])}
        merged.update({r['name']: r for r in render_log})
        render_log = list(merged.values())
record_path.write_text(json.dumps({
    'blender_version': bpy.app.version_string,
    'engine': scene.render.engine,
    'device': scene.cycles.device if scene.render.engine == 'CYCLES' else graphics_renderer,
    'samples': scene.eevee.taa_render_samples if scene.render.engine == 'BLENDER_EEVEE_NEXT' else scene.cycles.samples,
    'normal_shading': 'smooth with edges split at 32 degrees; mesh vertices unchanged',
    'inputs': 'evidence/render_manifest.json assembly occurrence STLs',
    'parts': len(objects), 'explode_gap_mm': explode_gap, 'renders': render_log,
    'input_mesh_sha256': input_hashes,
    'scope': 'Exact imported geometry with presentation materials and lighting. Bought wheelsets are reference geometry. No physical print claim.'
}, indent=2))
print('RENDER_FINISHED', flush=True)
