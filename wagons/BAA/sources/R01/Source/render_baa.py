#!/usr/bin/env python3
"""Render actual BR BAA R01 saved native geometry.

Run extraction in a FreeCAD-compatible Python interpreter.
Run render with Blender in background mode, then finish in Python with Pillow.
See --help. Camera, colour and light affect appearance only.
"""

import argparse
import gzip
import hashlib
import json
import math
from pathlib import Path
import sys


ROOT = Path(__file__).resolve().parents[1]
MODEL = "native/BR_BAA_R01.FCStd"
MANIFEST = "records/native_manifest.json"
VIEWS = [
    ("assembled", "assembled", (1.75,-4.5,1.85), (2250,1000), "Assembled empty wagon"),
    ("loaded", "loaded", (-1.50,-4.20,1.45), (2250,1020), "1988 loaded interpretation"),
    ("low_three_quarter", "assembled", (1.7,-4.5,.6), (1950,780), "Low three-quarter view"),
    ("exploded", "exploded", (1.2,-3.75,1.95), (2050,1350), "Exploded assembly"),
    ("side_left", "assembled", (0,-1,0), (2100,640), "Side −Y"),
    ("side_right", "assembled", (0,1,0), (2100,640), "Side +Y"),
    ("end_a", "assembled", (-1,0,0), (1120,990), "End A · −X"),
    ("end_b", "assembled", (1,0,0), (1120,990), "End B · +X"),
    ("top", "assembled", (0,0,1), (2100,680), "Deck plan"),
    ("underframe", "assembled", (0,0,-1), (2100,790), "Underframe plan"),
    ("underframe_detail", "assembled", (1.2,-3.7,-1.65), (1950,1000), "Underframe and service access"),
    ("bogie_detail", "bogie_detail", (1.5,-2.9,1.65), (1540,1060), "Assembled FBT6 bogie"),
    ("bogie_exploded", "bogie_exploded", (1.35,-3.2,1.95), (1600,1250), "Exploded FBT6 bogie"),
]


def hash_file(path):
    with Path(path).open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def save_json(path, data):
    path.write_text(json.dumps(data, indent=2) + "\n")


def topology(path, shape):
    import MeshPart
    mesh = MeshPart.meshFromShape(
        Shape=shape.cleaned(), LinearDeflection=.0125,
        AngularDeflection=math.radians(7.5), Relative=False,
    )
    vertices, faces = mesh.Topology
    with gzip.open(path, "wt", compresslevel=4, encoding="utf-8") as stream:
        json.dump(
            {"vertices": [[round(v.x, 7), round(v.y, 7), round(v.z, 7)] for v in vertices],
             "faces": faces},
            stream, separators=(",", ":"),
        )
    return len(vertices), len(faces)


def box(shape):
    b = shape.optimalBoundingBox(False, False)
    return [b.XMin, b.YMin, b.ZMin, b.XMax, b.YMax, b.ZMax]


def extract(root, cache):
    import FreeCAD as App

    model = root / MODEL
    manifest_file = root / MANIFEST
    original_hash = hash_file(model)
    manifest = json.loads(manifest_file.read_text())
    definitions, views = {}, {}
    doc = App.openDocument(str(model))
    model_parts = {row["id"]: row for row in manifest["components"]}
    geometry = cache / "geometry"
    geometry.mkdir(exist_ok=True)
    try:
        for role, links in manifest["arrangements"].items():
            if role not in {"assembled", "loaded", "exploded", "bogie_exploded", "bogie_assembled"}:
                continue
            instances = []
            for row in links:
                guide = model_parts[row["id"]]
                source = doc.getObject(guide["object"])
                link = doc.getObject(row["object"])
                if source is None or link is None or link.Shape.isNull():
                    raise ValueError(f"Missing sourced render geometry {row}")
                shape = source.Shape.copy()
                matrix = link.LinkPlacement.toMatrix()
                shifted = shape.copy()
                shifted.transformShape(matrix)
                error = max(abs(a-b) for a, b in zip(box(shifted), box(link.Shape)))
                transformed = error < 1e-5
                key = row["id"] if transformed else f"{row['id']}_{link.Name}"
                if key not in definitions:
                    path = geometry / f"{key}.json.gz"
                    vertices, triangles = topology(path, shape if transformed else link.Shape)
                    definitions[key] = {
                        "native_id": row["id"], "file": str(path.relative_to(cache)), "file_sha256": hash_file(path),
                        "vertices": vertices, "triangles": triangles,
                        "material": guide["material"], "label": guide.get("label", row["id"]),
                    }
                instances.append({
                    "id": row["id"], "object": link.Name, "geometry": key,
                    "matrix": list((matrix if transformed else App.Matrix()).A),
                    "bounds_mm": box(link.Shape),
                    "placement_source": "saved link matrix" if transformed else "evaluated link BRep",
                    "native_shape_transform_error_mm": error,
                })
            views[role] = instances
        if "bogie_assembled" in views:
            views["bogie_detail"] = views.pop("bogie_assembled")
        else:
            bogie_ids = {row["id"] for row in views["bogie_exploded"]}
            bogie_parts = [row for row in views["assembled"] if row["id"] in bogie_ids]
            views["bogie_detail"] = [row for row in bogie_parts if row["bounds_mm"][0] > 0]
            if not views["bogie_detail"]:
                views["bogie_detail"] = [row for row in bogie_parts if row["bounds_mm"][3] < 0]
        for name, role, _, _, _ in VIEWS:
            if not views.get(role) and role != "loaded":
                raise ValueError(f"No saved geometry for {name}")
    finally:
        App.closeDocument(doc.Name)
    if hash_file(model) != original_hash:
        raise RuntimeError("Saved model changed during render extraction")
    save_json(cache / "scene.json", {
        "native_sha256": original_hash, "manifest_sha256": hash_file(manifest_file),
        "FreeCAD": App.Version(), "definitions": definitions, "instances": views,
        "mesh_settings": {"linear_deflection_mm": .0125, "angular_deflection_deg": 7.5, "relative": False},
    })
    print(f"Extracted {len(definitions)} native definitions")


def colour(definition):
    key = definition["native_id"].lower()
    mat = definition["material"].lower().replace(" ", "_")
    if any(word in mat for word in ("wood", "timber")) or "packing" in key:
        return (.19, .107, .055), .05, .74
    if any(word in key for word in ("load_coil", "steel_coil", "coil_load")) or "coil_steel" in mat:
        return (.18, .20, .19), .55, .52
    if any(word in mat for word in ("red", "vermillion", "maroon")) or "end_screen" in key:
        return (.237, .044, .035), .10, .59
    if any(word in mat for word in ("brass", "bronze")) or "bearing_cup" in key:
        return (.44, .28, .095), .65, .37
    if "wheel" in mat or "wheelset" in key:
        return (.22, .26, .29), .68, .31
    if "mesh" in mat or "mesh" in key:
        return (.092, .102, .101), .34, .58
    if "white" in mat or "handwheel" in key:
        return (.51, .54, .52), .15, .47
    if "deck" in mat or any(word in key for word in ("deck", "grate")):
        return (.066, .065, .062), .33, .55
    if any(word in mat for word in ("steel", "metal", "screw", "wire")):
        return (.083, .098, .113), .40, .45
    if "buffer" in key:
        return (.10, .113, .125), .38, .44
    return (.050, .049, .047), .14, .58


def display_mesh(bpy, cache, name, entry):
    path = cache / entry["file"]
    if hash_file(path) != entry["file_sha256"]:
        raise ValueError(f"Bad extracted geometry hash for {name}")
    with gzip.open(path, "rt", encoding="utf-8") as stream:
        mesh_data = json.load(stream)
    mesh = bpy.data.meshes.new(name)
    mesh.from_pydata(mesh_data["vertices"], [], mesh_data["faces"])
    mesh.update()
    mesh.polygons.foreach_set("use_smooth", [True]*len(mesh.polygons))
    mesh.set_sharp_from_angle(angle=math.radians(32))
    material = bpy.data.materials.new(name)
    material.use_nodes = True
    shader = material.node_tree.nodes.get("Principled BSDF")
    rgb, metallic, roughness = colour(entry)
    shader.inputs["Base Color"].default_value = (*rgb, 1)
    shader.inputs["Metallic"].default_value = metallic
    shader.inputs["Roughness"].default_value = roughness
    mesh.materials.append(material)
    return mesh


def render(cache, selected, samples, threads):
    import bpy
    from mathutils import Matrix, Vector

    config = json.loads((cache / "scene.json").read_text())
    bpy.ops.object.select_all(action="SELECT")
    bpy.ops.object.delete(use_global=False)
    scene = bpy.context.scene
    scene.render.engine = "CYCLES"
    scene.cycles.device = "CPU"
    scene.cycles.samples = samples
    scene.cycles.use_denoising = True
    scene.cycles.denoiser = "OPENIMAGEDENOISE"
    scene.cycles.use_adaptive_sampling = True
    scene.cycles.adaptive_threshold = .075
    scene.render.threads_mode = "FIXED"
    scene.render.threads = threads
    scene.render.image_settings.file_format = "PNG"
    scene.render.image_settings.color_mode = "RGBA"
    scene.render.film_transparent = True
    scene.view_settings.view_transform = "AgX"
    scene.view_settings.exposure = .2
    world = bpy.data.worlds.new("Neutral studio fill")
    world.use_nodes = True
    world.node_tree.nodes.get("Background").inputs["Color"].default_value = (.58,.64,.70,1)
    world.node_tree.nodes.get("Background").inputs["Strength"].default_value = .56
    scene.world = world
    camera = bpy.data.cameras.new("Orthographic camera")
    camera.type = "ORTHO"
    camera.sensor_fit = "HORIZONTAL"
    camera.clip_end = 2500
    camera_object = bpy.data.objects.new("Camera", camera)
    scene.collection.objects.link(camera_object)
    scene.camera = camera_object
    lamps = []
    for name in ("Soft key", "Fill", "Rim"):
        data = bpy.data.lights.new(name, "AREA")
        data.shape = "DISK"
        lamp = bpy.data.objects.new(name, data)
        scene.collection.objects.link(lamp)
        lamps.append(lamp)
    raw = cache / "raw"
    raw.mkdir(exist_ok=True)
    meshes = {}
    for name, role, ray, image_size, label in VIEWS:
        if name not in selected or role not in config["instances"]:
            continue
        current = config["instances"][role]
        objects = []
        for link in current:
            key = link["geometry"]
            if key not in meshes:
                meshes[key] = display_mesh(bpy, cache, key, config["definitions"][key])
            obj = bpy.data.objects.new(link["object"], meshes[key])
            scene.collection.objects.link(obj)
            m = link["matrix"]
            obj.matrix_world = Matrix(tuple(tuple(m[4*i+j] for j in range(4)) for i in range(4)))
            objects.append(obj)
        bpy.context.view_layer.update()
        corners = [obj.matrix_world @ Vector(corner) for obj in objects for corner in obj.bound_box]
        view = Vector(ray).normalized()
        vertical = Vector((0,0,1)) if abs(view.z) < .99 else Vector((0,1,0))
        right = vertical.cross(view).normalized()
        up = view.cross(right).normalized()
        projected = [[p.dot(v) for p in corners] for v in (right,up,view)]
        left, bottom, back = (min(q) for q in projected)
        right_edge, top, front = (max(q) for q in projected)
        focus = right*((left+right_edge)/2) + up*((bottom+top)/2) + view*((back+front)/2)
        span = max(right_edge-left, top-bottom, front-back)
        camera_object.location = focus + view * max(160, span*3)
        camera_object.rotation_euler = Matrix((right, up, view)).transposed().to_euler()
        w, h = image_size
        scene.render.resolution_x = w
        scene.render.resolution_y = h
        scene.render.resolution_percentage = 100
        camera.ortho_scale = max(right_edge-left, (top-bottom)*w/h)*1.10
        for lamp, (offset, energy, scale) in zip(lamps, [
            (-right*.40+up*.62+view*.80, 18.0, .92),
            (right*.65+up*.10+view*.60, 9.0, .78),
            (right*.28+up*.62-view*.46, 22.0, .67),
        ]):
            lamp.location = focus + offset*span*1.45
            lamp.rotation_euler = (focus-lamp.location).to_track_quat("-Z","Y").to_euler()
            lamp.data.energy = energy*span*span
            lamp.data.size = scale*span
        output = raw / f"{name}.png"
        scene.render.filepath = str(output)
        bpy.ops.render.render(write_still=True)
        save_json(raw / f"{name}.json", {
            "name": name, "label": label, "role": role, "projection": "orthographic",
            "camera_direction": ray, "view_width_mm": camera.ortho_scale, "output_size_px": image_size,
            "native_occurrences": len(current), "native_sha256": config["native_sha256"],
            "raw_png_sha256": hash_file(output), "script_sha256": hash_file(__file__),
            "samples": samples, "Blender_version": bpy.app.version_string, "denoiser": "OpenImageDenoise",
        })
        for obj in objects:
            bpy.data.objects.remove(obj, do_unlink=True)
        print(f"Rendered {name}", flush=True)


def finish(root, cache, selected):
    from PIL import Image, ImageDraw, ImageFont

    metadata = json.loads((cache / "scene.json").read_text())
    if metadata["native_sha256"] != hash_file(root / MODEL) or metadata["manifest_sha256"] != hash_file(root / MANIFEST):
        raise RuntimeError("Native model or manifest changed after extraction")
    results = []
    paths = {}
    output = root / "views"
    output.mkdir(exist_ok=True)
    bg = (232, 235, 235)
    for name, role, _, _, _ in VIEWS:
        if name not in selected or role not in metadata["instances"]:
            continue
        raw = cache / "raw" / f"{name}.png"
        record = json.loads(raw.with_suffix(".json").read_text())
        if record["native_sha256"] != metadata["native_sha256"] or record["raw_png_sha256"] != hash_file(raw):
            raise RuntimeError(f"Stale rendered view {name}")
        with Image.open(raw) as checked:
            checked.verify()
        with Image.open(raw) as source:
            im = source.convert("RGBA")
        left, top, right, bottom = im.getchannel("A").getbbox()
        margin = [left, top, im.width-right, im.height-bottom]
        if min(margin) < 2:
            raise RuntimeError(f"Model clipped at an image edge in {name}: {margin}")
        canvas = Image.new("RGB", im.size, bg)
        canvas.paste(im, (0, 0), im)
        path = output / f"{name}.png"
        canvas.save(path, optimize=True)
        paths[name] = path
        results.append({**record, "file": str(path.relative_to(root)), "sha256": hash_file(path),
                        "silhouette_margins_px": margin, "status": "PASS"})
    orthos = ["side_left","side_right","end_a","end_b","top","underframe"]
    sheet_record = {}
    if all(name in paths for name in orthos):
        font_path = "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf"
        font = ImageFont.truetype(font_path, 30)
        main_font = ImageFont.truetype(font_path, 43)
        sheet = Image.new("RGB", (2350, 1390), bg)
        draw = ImageDraw.Draw(sheet)
        draw.text((45, 25), "BR BAA R01 • Orthographic inspection", font=main_font, fill=(34,43,47))
        draw.line((45, 96, 2305, 96), fill=(145,53,46), width=3)
        labels = {name: label for name, _, _, _, label in VIEWS}
        for i, name in enumerate(orthos):
            x = 40 + i%2*1140
            y = 112 + i//2*410
            draw.text((x+20, y), labels[name], font=font, fill=(48,58,64))
            with Image.open(paths[name]) as image:
                tile = image.copy()
            tile.thumbnail((1110, 355), Image.Resampling.LANCZOS)
            sheet.paste(tile, (x+(1110-tile.width)//2, y+42+(355-tile.height)//2))
        draw.text((55, 1350), "Equivalent native model. Panels framed independently.", font=font, fill=(48,58,64))
        combined = output / "orthographic_views.png"
        sheet.save(combined, optimize=True)
        sheet_record = {"file": str(combined.relative_to(root)), "sha256": hash_file(combined)}
    save_json(root / "records" / "render_provenance.json", {
        "status": "PASS", "completed_views": len(results),
        "requested_views": sum(role in metadata["instances"] for _, role, _, _, _ in VIEWS),
        "native_sha256": metadata["native_sha256"], "manifest_sha256": metadata["manifest_sha256"],
        "FreeCAD": metadata["FreeCAD"], "mesh_settings": metadata["mesh_settings"],
        "method": "Tessellated saved native shapes and saved App::Link arrangements. Cycles CPU lighting with OpenImageDenoise and angle-limited normal smoothing. No cosmetic mesh generation or remodelling.",
        "appearance_scope": "Indicative weathered paint and load materials. No lettering or weathering artwork added to the raster.",
        "orthographic_sheet": sheet_record, "views": results,
    })


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("phase", choices=("extract", "render", "finish"))
    cli.add_argument("--root", type=Path, default=ROOT)
    cli.add_argument("--cache", type=Path, default=Path("/tmp/baa_native_render"))
    cli.add_argument("--views", default="all", help="all or comma-separated view names")
    cli.add_argument("--samples", type=int, default=24)
    cli.add_argument("--threads", type=int, default=6)
    arguments = sys.argv[sys.argv.index("--")+1:] if "--" in sys.argv else sys.argv[1:]
    args = cli.parse_args(arguments)
    cache = args.cache.resolve()
    cache.mkdir(parents=True, exist_ok=True)
    values = {row[0] for row in VIEWS}
    selected = values if args.views == "all" else set(args.views.split(","))
    if selected - values:
        cli.error("unknown views " + ", ".join(sorted(selected - values)))
    if args.phase == "extract":
        extract(args.root.resolve(), cache)
    elif args.phase == "render":
        render(cache, selected, args.samples, args.threads)
    else:
        finish(args.root.resolve(), cache, selected)


if __name__ == "__main__":
    main()
