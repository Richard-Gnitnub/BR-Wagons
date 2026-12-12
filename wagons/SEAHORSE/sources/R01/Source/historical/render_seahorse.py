#!/usr/bin/env python3
"""Render supplied Seahorse STL geometry without changing the mesh.

Invocation:
  blender -b --threads 4 --python render_seahorse.py -- \
    --scene-json /absolute/path/render_scene.json \
    --output-dir /absolute/path/renders --width 1500 --height 900 --samples 64

The input is a JSON list, or {"objects": [...]}, of:
  {"name": "BodySideLeft", "mesh_file": "/absolute/path/object.stl",
   "color": [0.40, 0.36, 0.29], "exploded_offset": [0, -12, 18],
   "kind": "body"}
STL coordinates are model millimetres in their assembled world positions.
The STL triangles are unchanged: no remesh, smoothing, subdivision or bevel.
The result is an illustration of the digital meshes, not a physical print.
"""
import argparse
import hashlib
import json
import math
import sys
import time
from pathlib import Path
import bpy
from mathutils import Vector, Matrix


def arguments():
    argv = sys.argv[sys.argv.index('--') + 1:] if '--' in sys.argv else []
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument('--scene-json', required=True, type=Path)
    ap.add_argument('--output-dir', type=Path)
    ap.add_argument('--width', type=int, default=1500)
    ap.add_argument('--height', type=int, default=900)
    ap.add_argument('--samples', type=int, default=64)
    ap.add_argument('--views', default='isometric,side,end,interior,underside,exploded')
    ap.add_argument('--tight-crops', action='store_true', help='Use tighter native camera aspect ratios for side/end/underside views.')
    ap.add_argument('--skip-blend', action='store_true')
    return ap.parse_args(argv)


def linear(c):
    c = max(0.0, min(1.0, float(c)))
    return c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4


def material(name, color, kind):
    mat = bpy.data.materials.new(name)
    mat.use_nodes = True
    bsdf = mat.node_tree.nodes.get('Principled BSDF')
    rgba = tuple(linear(c) for c in color) + (1.0,)
    bsdf.inputs['Base Color'].default_value = rgba
    bsdf.inputs['Metallic'].default_value = 0.15 if kind == 'metal' else 0.0
    bsdf.inputs['Roughness'].default_value = 0.42 if kind == 'metal' else 0.58
    mat.diffuse_color = rgba
    return mat


def orient_camera(camera, target, back):
    back = Vector(back).normalized()
    nominal_up = Vector((0.0, 0.0, 1.0))
    if abs(back.dot(nominal_up)) > 0.995:
        nominal_up = Vector((0.0, 1.0, 0.0))
    right = nominal_up.cross(back).normalized()
    up = back.cross(right).normalized()
    camera.rotation_euler = Matrix((right, up, back)).transposed().to_euler()
    return right, up, back


def world_corners(objects):
    bpy.context.view_layer.update()
    return [obj.matrix_world @ Vector(corner) for obj in objects for corner in obj.bound_box]


def place_camera(camera, objects, back, aspect, margin=1.12):
    right, up, back = orient_camera(camera, Vector(), back)
    points = world_corners(objects)
    spans = [(min(v.dot(a) for v in points), max(v.dot(a) for v in points)) for a in (right, up, back)]
    target = sum((a * ((lo + hi) / 2.0) for a, (lo, hi) in zip((right, up, back), spans)), Vector())
    horizontal = spans[0][1] - spans[0][0]
    vertical = spans[1][1] - spans[1][0]
    depth = spans[2][1] - spans[2][0]
    camera.data.type = 'ORTHO'
    # Blender's AUTO sensor fit changes the meaning of ortho_scale with aspect.
    # Measure its real unit view frame instead of assuming a vertical scale.
    camera.data.ortho_scale = 1.0
    unit_frame = camera.data.view_frame(scene=bpy.context.scene)
    frame_width = max(v.x for v in unit_frame) - min(v.x for v in unit_frame)
    frame_height = max(v.y for v in unit_frame) - min(v.y for v in unit_frame)
    camera.data.ortho_scale = max(horizontal / frame_width, vertical / frame_height) * margin
    camera.data.lens = 60
    camera.data.clip_start = 0.1
    camera.data.clip_end = 100000.0
    camera.location = target + back * (max(horizontal, vertical, depth, 10.0) * 4.0 + 100.0)
    return {'target_mm': list(target), 'camera_mm': list(camera.location), 'back_direction': list(back),
            'ortho_scale_mm': camera.data.ortho_scale, 'projected_span_mm': [horizontal, vertical, depth],
            'frame_span_mm': [frame_width * camera.data.ortho_scale, frame_height * camera.data.ortho_scale],
            'projection_contains_geometry': horizontal < frame_width * camera.data.ortho_scale and vertical < frame_height * camera.data.ortho_scale}


def area_light(name, position, target, energy, size, color):
    data = bpy.data.lights.new(name, type='AREA')
    data.energy = energy
    data.shape = 'DISK'
    data.size = size
    data.color = color
    obj = bpy.data.objects.new(name, data)
    bpy.context.scene.collection.objects.link(obj)
    obj.location = position
    orient_camera(obj, Vector(target), Vector(position) - Vector(target))
    return obj


def main():
    args = arguments()
    scene_file = args.scene_json.resolve()
    output = (args.output_dir or scene_file.parent / 'renders').resolve()
    output.mkdir(parents=True, exist_ok=True)
    raw = json.loads(scene_file.read_text())
    specs = raw['objects'] if isinstance(raw, dict) else raw
    if not isinstance(specs, list) or not specs:
        raise ValueError('Input must contain a non-empty object list.')
    views = [v.strip() for v in args.views.split(',') if v.strip()]
    definitions = {
        'isometric': {'back': (0.38, -1.0, 0.48), 'floor': True, 'exploded': False},
        'side': {'back': (0.0, -1.0, 0.0), 'floor': True, 'exploded': False},
        'end': {'back': (1.0, 0.0, 0.0), 'floor': True, 'exploded': False},
        'interior': {'back': (0.20, -0.48, 1.0), 'floor': True, 'exploded': False},
        'underside': {'back': (0.32, -0.62, -1.0), 'floor': False, 'exploded': False},
        'exploded': {'back': (0.40, -1.0, 0.72), 'floor': True, 'exploded': True},
    }
    if any(v not in definitions for v in views):
        raise ValueError('Unknown view: ' + ', '.join(v for v in views if v not in definitions))
    if args.width < 100 or args.height < 100 or args.samples < 1:
        raise ValueError('Invalid render size/sample count.')

    bpy.ops.object.select_all(action='SELECT')
    bpy.ops.object.delete(use_global=False)
    scene = bpy.context.scene
    scene.unit_settings.system = 'METRIC'
    scene.unit_settings.scale_length = 0.001
    scene.render.engine = 'CYCLES'
    scene.cycles.device = 'CPU'
    scene.cycles.samples = args.samples
    scene.cycles.use_denoising = False  # This Blender build lacks OpenImageDenoise.
    scene.cycles.use_adaptive_sampling = True
    scene.cycles.adaptive_threshold = 0.025
    scene.cycles.max_bounces = 6
    scene.cycles.diffuse_bounces = 3
    scene.cycles.glossy_bounces = 3
    scene.render.resolution_percentage = 100
    scene.render.image_settings.file_format = 'PNG'
    scene.render.image_settings.color_mode = 'RGB'
    scene.render.image_settings.color_depth = '8'
    scene.render.film_transparent = False
    scene.view_settings.view_transform = 'AgX'
    scene.view_settings.look = 'AgX - Medium High Contrast'
    scene.view_settings.exposure = 0.35
    scene.view_settings.gamma = 1.0
    scene.render.use_file_extension = True
    scene.world.use_nodes = True
    background = scene.world.node_tree.nodes.get('Background')
    background.inputs['Color'].default_value = (0.78, 0.80, 0.83, 1.0)
    background.inputs['Strength'].default_value = 0.65

    parts_collection = bpy.data.collections.new('EXACT_EXPORTED_GEOMETRY')
    scene.collection.children.link(parts_collection)
    parts, records, names = [], [], set()
    for spec in specs:
        name = str(spec['name'])
        if name in names:
            raise ValueError('Duplicate part name: ' + name)
        names.add(name)
        mesh_path = Path(spec['mesh_file'])
        if not mesh_path.is_absolute():
            mesh_path = scene_file.parent / mesh_path
        mesh_path = mesh_path.resolve()
        if not mesh_path.is_file():
            # Relocated deliverable packs retain meshes beside this manifest.
            mesh_path = scene_file.parent / 'render_meshes' / mesh_path.name
        if not mesh_path.is_file():
            raise FileNotFoundError(mesh_path)
        color = spec.get('color', [0.46, 0.48, 0.49])
        offset = spec.get('exploded_offset', [0.0, 0.0, 0.0])
        if len(color) != 3 or len(offset) != 3 or not all(math.isfinite(float(x)) for x in color + offset):
            raise ValueError('Invalid colour/offset for ' + name)
        bpy.ops.wm.stl_import(filepath=str(mesh_path), use_scene_unit=False)
        obj = bpy.context.object
        obj.name = name
        for coll in list(obj.users_collection):
            coll.objects.unlink(obj)
        parts_collection.objects.link(obj)
        obj.data.name = name + '_DELIVERED_STL'
        obj.data.materials.clear()
        obj.data.materials.append(material(name + '_material', color, spec.get('kind', 'frame')))
        for polygon in obj.data.polygons:
            polygon.use_smooth = False
        obj['source_stl'] = str(mesh_path)
        obj['source_sha256'] = hashlib.sha256(mesh_path.read_bytes()).hexdigest()
        obj['part_kind'] = spec.get('kind', 'frame')
        obj['assembled_location_mm'] = tuple(obj.location)
        obj['exploded_offset_mm'] = tuple(float(v) for v in offset)
        obj['mesh_handling'] = 'Unmodified imported STL triangles; flat face normals; no geometry modifiers.'
        parts.append(obj)
        records.append({'name': name, 'mesh_file': str(mesh_path), 'sha256': obj['source_sha256'],
                        'triangle_count': len(obj.data.polygons), 'vertex_count': len(obj.data.vertices),
                        'color_srgb': list(color), 'kind': obj['part_kind'], 'exploded_offset_mm': list(offset)})
    corners = world_corners(parts)
    mins = [min(v[i] for v in corners) for i in range(3)]
    maxs = [max(v[i] for v in corners) for i in range(3)]
    centre = Vector([(lo + hi) / 2 for lo, hi in zip(mins, maxs)])
    length = max(maxs[i] - mins[i] for i in range(3))
    floor_z = mins[2] - 0.18
    bpy.ops.mesh.primitive_plane_add(size=max(1000.0, length * 8), location=(centre.x, centre.y, floor_z))
    floor = bpy.context.object
    floor.name = 'DISPLAY_BACKDROP_NOT_MODEL_GEOMETRY'
    floor.data.materials.append(material('Neutral_warm_light_backdrop', [0.86, 0.87, 0.875], 'backdrop'))
    floor['display_only'] = True
    key_scale = (length / 150.0) ** 2
    area_light('Key_softbox', centre + Vector((-length * 0.35, -length * 0.65, length * 1.25)), centre,
               350000.0 * key_scale, length * 1.0, (1.0, 0.96, 0.90))
    area_light('Fill_softbox', centre + Vector((length * 0.55, length * 0.75, length * 0.65)), centre,
               230000.0 * key_scale, length * 0.9, (0.88, 0.94, 1.0))
    area_light('End_fill', centre + Vector((length * 1.25, -length * 0.35, length * 0.5)), centre,
               130000.0 * key_scale, length * 0.7, (1.0, 0.97, 0.92))
    underside_light = area_light('Underside_fill', centre + Vector((-length * 0.2, -length * 0.3, -length * 1.0)), centre,
                                230000.0 * key_scale, length * 0.9, (0.94, 0.97, 1.0))
    underside_light.hide_render = True
    cameras = {}
    metadata = {'blender_version': bpy.app.version_string, 'source_manifest': str(scene_file),
                'source_manifest_sha256': hashlib.sha256(scene_file.read_bytes()).hexdigest(),
                'source_coordinates': 'Model millimetres in assembled global coordinates',
                'renderer': 'Cycles CPU', 'samples': args.samples, 'denoising': False,
                'mesh_policy': 'Unmodified STL triangles with flat face normals; no remesh, smoothing, bevel or subdivision.',
                'display_only': ['Neutral backdrop plane', 'Cameras', 'Lighting'],
                'assembled_bounds_mm': {'min': mins, 'max': maxs}, 'objects': records, 'views': {}}
    for view_name in views:
        view = definitions[view_name]
        for obj in parts:
            obj.location = Vector(obj['assembled_location_mm']) + (Vector(obj['exploded_offset_mm']) if view['exploded'] else Vector())
        floor.hide_render = not view['floor']
        underside_light.hide_render = view_name != 'underside'
        width, height = args.width, args.height
        if args.tight_crops:
            if view_name == 'side': height = max(360, round(width / 3.25))
            elif view_name == 'end': width = min(args.width, args.height); height = width
            elif view_name == 'underside': height = max(480, round(width / 2.0))
        scene.render.resolution_x, scene.render.resolution_y = width, height
        data = bpy.data.cameras.new('Camera_' + view_name)
        camera = bpy.data.objects.new('Camera_' + view_name, data)
        scene.collection.objects.link(camera)
        cameras[view_name] = camera
        camera_record = place_camera(camera, parts, view['back'], width / height, margin=1.13 if view['exploded'] else 1.10)
        scene.camera = camera
        scene.render.filepath = str(output / ('render_' + view_name + '.png'))
        started = time.time()
        print('RENDER_START ' + view_name, flush=True)
        bpy.ops.render.render(write_still=True)
        camera_record.update({'file': scene.render.filepath, 'width_px': width, 'height_px': height,
                              'exploded': view['exploded'], 'floor_visible': view['floor'],
                              'render_seconds': round(time.time() - started, 3), 'status': 'PASS'})
        metadata['views'][view_name] = camera_record
        (output / 'render_metadata.json').write_text(json.dumps(metadata, indent=2))
        print('RENDER_DONE ' + view_name + ' ' + str(output / ('render_' + view_name + '.png')), flush=True)
    for obj in parts:
        obj.location = Vector(obj['assembled_location_mm'])
    floor.hide_render = False
    underside_light.hide_render = True
    scene.camera = cameras.get('isometric') or cameras[views[0]]
    scene.render.resolution_x, scene.render.resolution_y = args.width, args.height
    if not args.skip_blend:
        blend_path = output / 'Seahorse_DC112040_R01_Presentation.blend'
        bpy.ops.wm.save_as_mainfile(filepath=str(blend_path))
        metadata['blend_file'] = str(blend_path)
    (output / 'render_metadata.json').write_text(json.dumps(metadata, indent=2))
    print('RENDER_COMPLETE ' + str(output), flush=True)


if __name__ == '__main__':
    main()
