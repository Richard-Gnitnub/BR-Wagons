"""Generate and verify the FPA 400193 R02 native engineering candidate.

Run using the pinned BR-Wagons FreeCAD Python runtime and a new output directory.
The archived R01 geometry specification is carried forward byte-for-byte.
"""

import argparse
import json
from math import radians
from pathlib import Path
import re

import FreeCAD as App
import Mesh
import MeshPart
import Part

from spec import CONFIGS, PARAMS, PARTS, expanded, val

V = App.Vector
AX = {"z": (0, 0, 1), "-z": (0, 0, -1), "y": (0, 1, 0), "-y": (0, -1, 0), "x": (1, 0, 0), "-x": (-1, 0, 0)}
parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument("output", type=Path, help="New directory for the native build and exports.")
out = parser.parse_args().output.resolve()
out.mkdir(parents=True, exist_ok=False)
doc = App.newDocument("BR_FPA_R02_candidate")
doc.Label = "BR FPA 400193 — R02 engineering candidate"
params = doc.addObject("Spreadsheet::Sheet", "Parameters")
params.Label = "Parameters - candidate, model mm"
params.set("A1", "Name")
params.set("B1", "Numeric model mm")
params.set("C1", "Status / note")
for i, (key, v) in enumerate(PARAMS.items(), 2):
    params.set("A" + str(i), key)
    params.set("B" + str(i), str(v))
    params.setAlias("B" + str(i), key)
    params.set(
        "C" + str(i),
        "Build-time rib count; rebuild macro to change"
        if key == "RibCount"
        else (
            "Scaled published family dimension"
            if key in ("LOB", "WB")
            else (
                "Provisional family envelope"
                if key in ("ContainerLength", "ContainerHeight")
                else "Candidate assumption / model allowance"
            )
        ),
    )
params.setColumnWidth("A", 160)
params.setColumnWidth("B", 130)
params.setColumnWidth("C", 300)


def expression(e):
    s = expanded(e)
    return re.sub(
        r"\b[A-Za-z][A-Za-z0-9_]*\b",
        lambda m: "Parameters." + m.group() if m.group() in PARAMS else m.group(),
        s,
    )


def setp(obj, key, expr):
    # Parameters are dimensionless numerical mm values; FreeCAD length properties interpret them in internal mm.
    if isinstance(expr, str):
        obj.setExpression(key, expression(expr))
    else:
        setattr(obj, key, float(expr))


def primitive(p, group):
    box = p["kind"] == "box"
    o = doc.addObject("Part::Box" if box else "Part::Cylinder", "Box" if box else "Cylinder")
    o.Label = p["label"]
    group.addObject(o)
    for k, v in zip(("Length", "Width", "Height") if box else ("Radius", "Height"), p["dim"]):
        setp(o, k, v)
    at = [val(s) for s in p["at"]]
    rotation = (
        App.Rotation(V(0, 1, 0), float(p.get("rot", 0)))
        if box
        else App.Rotation(V(0, 0, 1), V(*AX[p["axis"]]))
    )
    o.Placement = App.Placement(V(*at), rotation)
    for k, e in zip("xyz", p["at"]):
        if isinstance(e, str):
            o.setExpression("Placement.Base." + k, expression(e))
    return o


src = doc.addObject("App::DocumentObjectGroup", "Source_Definitions")
objects = {}
for p in PARTS:
    g = doc.addObject("App::DocumentObjectGroup", "Features_" + p["name"])
    g.Label = p["name"] + " / " + p["process"]
    src.addObject(g)
    adds = [primitive(a, g) for a in p["add"]]
    if len(adds) > 1:
        shape = doc.addObject("Part::MultiFuse", "Fuse")
        shape.Shapes = adds
        shape.Refine = True
        g.addObject(shape)
    else:
        shape = adds[0]
    cutters = [primitive(a, g) for a in p["cut"]]
    for cutter in cutters:
        cut = doc.addObject("Part::Cut", "Cut")
        cut.Base = shape
        cut.Tool = cutter
        cut.Refine = True
        g.addObject(cut)
        shape = cut
    shape.Label = p["name"]
    shape.addProperty("App::PropertyString", "ManufacturingProcess", "Candidate")
    shape.ManufacturingProcess = p["process"]
    shape.addProperty("App::PropertyBool", "HardwareReference", "Candidate")
    shape.HardwareReference = p["reference"]
    objects[p["name"]] = shape
    if App.GuiUp:
        shape.ViewObject.ShapeColor = p["colour"]
        shape.ViewObject.Deviation = 0.01
        shape.ViewObject.AngularDeflection = 5.0
        for obj in g.Group:
            obj.Visibility = False
    doc.recompute()
views = {}
links = []
for key, names in CONFIGS.items():
    group = doc.addObject("App::Part", key)
    views[key] = group
    for n in names:
        lk = doc.addObject("App::Link", "Link_" + key + "_" + n)
        lk.setLink(objects[n])
        group.addObject(lk)
        links.append((lk.Name, objects[n].Name))
expl = doc.addObject("App::Part", "Exploded")
views["Exploded"] = expl
for p in PARTS:
    n = p["name"]
    lk = doc.addObject("App::Link", "Exploded_" + n)
    lk.setLink(objects[n])
    expl.addObject(lk)
    links.append((lk.Name, objects[n].Name))
    shift = (0, 0, 0)
    if n.startswith("Suspension_"):
        shift = (0, -17 if n.endswith("A") else 17, 0)
    if n.startswith("Buffer_"):
        shift = (-10 if "_L" in n else 10, 0, 0)
    if n.startswith("Air_"):
        shift = (0, 0, -15)
    if n.startswith("Wheelset_"):
        shift = (0, 0, -10)
    if n.startswith("Russell"):
        shift = (0, 0, 17)
    if n.startswith("Coal"):
        shift = (0, 0, 40)
    lk.LinkPlacement = App.Placement(V(*shift), App.Rotation())

for group in src.Group:
    group.Visibility = False
    for obj in group.Group:
        obj.Visibility = False
src.Visibility = False
for key, group in views.items():
    group.Visibility = key == "Empty_container"
if App.GuiUp:
    import FreeCADGui as Gui

    Gui.activeDocument().activeView().viewAxonometric()
    Gui.activeDocument().activeView().fitAll()
doc.recompute()
objnames = {k: o.Name for k, o in objects.items()}
viewnames = {k: v.Name for k, v in views.items()}


def metrics(d):
    result = {}
    for k, n in objnames.items():
        obj = d.getObject(n)
        sh = obj.Shape
        assert not sh.isNull() and sh.isValid() and len(sh.Solids) == 1 and sh.Volume > 0, (
            "invalid source",
            k,
        )
        b = sh.BoundBox
        result[k] = {"volume_mm3": sh.Volume, "bounds_mm": [b.XMin, b.YMin, b.ZMin, b.XMax, b.YMax, b.ZMax]}
    for obj in d.Objects:
        assert not any(x in obj.State for x in ("Invalid", "Error")), (obj.Name, obj.State)
    for lk, original in links:
        a, b = d.getObject(lk), d.getObject(original)
        assert a.LinkedObject == b and a.Shape.isValid() and abs(a.Shape.Volume - b.Shape.Volume) < 1e-5, lk
    return result


baseline = metrics(doc)
edits = []
for key, delta, targets in [
    ("WB", 2.0, ["Suspension_A", "Wheelset_1"]),
    ("Wall", 0.15, ["Russell_container_shell_regular_rib_candidate", "Coal_load_carrier"]),
    (
        "ContainerLength",
        2.0,
        ["SAA_FPA_frame", "Russell_container_shell_regular_rib_candidate", "Coal_load_carrier"],
    ),
]:
    params.set(key, str(PARAMS[key] + delta))
    doc.recompute()
    m = metrics(doc)
    for n in targets:
        assert (
            any(abs(a - b) > 1e-5 for a, b in zip(m[n]["bounds_mm"], baseline[n]["bounds_mm"]))
            or abs(m[n]["volume_mm3"] - baseline[n]["volume_mm3"]) > 1e-5
        ), (key, n, "unchanged")
    edits.append({"parameter": key, "delta": delta, "changed": {n: m[n] for n in targets}})
    params.set(key, str(PARAMS[key]))
    doc.recompute()
    restored = metrics(doc)
    for n in baseline:
        assert abs(restored[n]["volume_mm3"] - baseline[n]["volume_mm3"]) < 1e-5, (key, n, "restore")
# Native shape interference check includes purchased envelopes, but no actual hardware fit is claimed.
collisions = []
keys = list(objnames)
for i, a in enumerate(keys):
    for b in keys[i + 1 :]:
        va, vb = doc.getObject(objnames[a]).Shape, doc.getObject(objnames[b]).Shape
        vol = va.common(vb).Volume
        if vol > 1e-5:
            collisions.append([a, b, vol])
assert not collisions, collisions
master = out / "BR_FPA_R02.FCStd"
doc.recompute()
doc.saveAs(str(master))
App.closeDocument(doc.Name)
doc = App.openDocument(str(master))
doc.recompute()
reopened = metrics(doc)
for name, before in baseline.items():
    values_after = [reopened[name]["volume_mm3"], *reopened[name]["bounds_mm"]]
    values_before = [before["volume_mm3"], *before["bounds_mm"]]
    if any(abs(a - b) >= 1e-5 for a, b in zip(values_after, values_before, strict=True)):
        raise ValueError(f"Geometry changed across reopen for {name}")
for key, name in viewnames.items():
    if doc.getObject(name).Visibility != (key == "Empty_container"):
        raise ValueError(f"Saved visibility changed for {key}")
if doc.getObject("Source_Definitions").Visibility or any(
    doc.getObject(name).Visibility for name in objnames.values()
):
    raise ValueError("Saved construction geometry is visible")
# Actual native output (not the separately delivered CadQuery exports).
mesh_dir = out / "STL_assembly_coordinates"
mesh_dir.mkdir()
mesh_checks = []
for p in PARTS:
    if p["reference"]:
        continue
    obj = doc.getObject(objnames[p["name"]])
    mesh = MeshPart.meshFromShape(
        Shape=obj.Shape, LinearDeflection=0.01, AngularDeflection=radians(5), Relative=False
    )
    file = mesh_dir / (p["name"] + ".stl")
    mesh.write(str(file))
    m = Mesh.Mesh(str(file))
    assert m.isSolid(), p["name"]
    mesh_checks.append({"part": p["name"], "triangles": m.CountFacets, "solid": m.isSolid()})
for key, names in CONFIGS.items():
    Part.export([doc.getObject(objnames[name]) for name in names], str(out / f"{key}.step"))

record = {
    "model": "FPA",
    "vehicle": "400193",
    "revision": "R02",
    "runtime": {"freecad": list(App.Version()), "occt": Part.OCC_VERSION},
    "native_geometry": "PASS",
    "parameter_edits": edits,
    "baseline": baseline,
    "reopen_recompute": "PASS",
    "overlaps": collisions,
    "native_mesh_checks": mesh_checks,
    "part_objects": {
        part["name"]: {
            "object": objnames[part["name"]],
            "manufacturing_process": part["process"],
            "reference": part["reference"],
            "orientation": part["orient"],
            "rgb": part["colour"],
        }
        for part in PARTS
    },
    "view_objects": viewnames,
    "saved_display": "Empty_container",
    "links": dict(links),
    "prototype_fidelity": "NOT RUN",
    "physical_trials": "NOT RUN",
    "slicer": "NOT RUN",
    "release": "NOT APPROVED",
}
(out / "native_validation.json").write_text(json.dumps(record, indent=2) + "\n", encoding="utf-8")
App.closeDocument(doc.Name)
print(f"Native build, edit/restore and reopen passed. Evidence: {out}")
