"""Tessellate the FreeCAD BREP objects for the SPA render pipeline."""

from pathlib import Path
import json


def scene_part(name, shape, colour, group, explode=None, deflection=0.055):
    """Convert one final assembly shape in global millimetres to render geometry."""
    if shape.isNull():
        raise ValueError(f"Cannot tessellate null assembly shape: {name}")
    vertices, triangles = shape.tessellate(deflection)
    if not vertices or not triangles:
        raise ValueError(f"Assembly shape has no render mesh: {name}")
    item = {
        "name": name,
        "group": group,
        "colour": list(colour),
        "vertices": [[round(point.x, 6), round(point.y, 6), round(point.z, 6)]
                     for point in vertices],
        "triangles": triangles,
    }
    if explode is not None:
        item["explode"] = list(explode)
    return item


def write_scene(path, parts, wagon_number, title="BR SPA R01"):
    """Store the exact triangle and colour input for independent render runs."""
    parts = list(parts)
    if not parts:
        raise ValueError("No assembly parts passed to renderer")
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(
        json.dumps({"title": title, "wagon_number": wagon_number, "parts": parts},
                   separators=(",", ":")) + "\n",
        encoding="utf-8",
    )
