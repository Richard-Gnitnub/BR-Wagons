"""Tessellate persisted OTA fitted and exploded links for review views."""

import argparse
import hashlib
import json
import math
from pathlib import Path

import FreeCAD as App
import MeshPart
import Part


def end_face(shape, y, z):
    line = Part.makeLine(App.Vector(-80, y, z), App.Vector(-60, y, z))
    intersections = [vertex.Point.x for vertex in shape.common(line).Vertexes]
    if not intersections:
        raise ValueError(f"Missing a front surface at y={y}, z={z}")
    return min(intersections)


def export(doc, output):
    arrangements = {}
    printed = {member.Name for member in doc.PrintedParts.Group}
    for configuration in ("FittedView", "ExplodedView"):
        target = output / configuration
        target.mkdir()
        view = doc.getObject(configuration)
        if view is None and configuration == "FittedView":
            fitted = doc.PrintedParts.Group + doc.BoughtReference.Group
        elif view is not None:
            fitted = view.Group
        else:
            raise ValueError(f"Missing {configuration}")
        arrangements[configuration] = parts = []
        for item in fitted:
            definition = item.LinkedObject if item.Name.startswith(("Fitted_", "Exploded_")) else item
            name = definition.Name
            if name not in printed and not name.startswith("Wheelset"):
                continue
            mesh = MeshPart.meshFromShape(
                Shape=item.Shape, LinearDeflection=0.025,
                AngularDeflection=math.radians(6), Relative=False,
            )
            if mesh.CountFacets < 1:
                raise ValueError(f"Empty view mesh {configuration}/{name}")
            path = target / f"{name}.stl"
            mesh.write(str(path))
            parts.append({"name": name, "file": path.relative_to(output).as_posix(),
                          "facets": mesh.CountFacets})
        names = [item["name"] for item in parts]
        if "TimberFloorInsertBody" not in names or sum(n.startswith("OTAStake") for n in names) != 18:
            raise ValueError(f"{configuration}: expected the empty deck and eighteen stakes")
    return arrangements


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("master", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    digest = hashlib.sha256(args.master.read_bytes()).hexdigest()
    args.output.mkdir()
    doc = App.openDocument(str(args.master.resolve(strict=True)))
    try:
        doc.recompute()
        bad = [obj.Name for obj in doc.Objects if {"Invalid", "Error", "Recompute"} & set(obj.State)]
        if bad:
            raise ValueError(f"Invalid model after open: {bad}")
        scene = {
            "master_sha256": digest, "arrangements": export(doc, args.output),
            "paint_face_x_mm": end_face(doc.OTAEndA.Shape, 0, 28.0),
            "placard_face_x_mm": end_face(doc.OTAEndA.Shape, 0, 39.0),
            "photo_markings": "Approximate end lettering and casting legend in the colour views.",
        }
    finally:
        App.closeDocument(doc.Name)
    if hashlib.sha256(args.master.read_bytes()).hexdigest() != digest:
        raise ValueError("View export changed the native master")
    (args.output / "scene.json").write_text(json.dumps(scene, indent=2) + "\n")


if __name__ == "__main__":
    main()
