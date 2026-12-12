"""Build the empty OTA-C 112380 T02 from original native construction."""

import argparse
import hashlib
import json
import uuid
from pathlib import Path

import FreeCAD as App
from ota_body import build_upper, register_body_parameters
from underframe import build_underframe

LABEL = "OTA_112380_T02"


def classify(name):
    if name.startswith(("OTAEnd", "OTASideFurniture", "OTAStake", "TimberFloor")):
        return "superstructure"
    if "Carrier" in name:
        return "running-gear"
    if name.startswith(("HydraulicBuffer", "ScrewCoupling", "OTAHandbrake")):
        return "end-detail"
    return "underframe"


def explosion(name):
    sign = 1 if "Right" in name else -1
    if name.startswith("OTAStake"):
        return (0, sign * 14, 27)
    if name.startswith("OTASideFurniture"):
        return (0, sign * 25, 10)
    if name.startswith("TimberFloor"):
        return (0, 0, 58)
    if name.startswith(("OTAEnd", "HydraulicBuffer", "ScrewCoupling")):
        end = name.removeprefix("OTAEnd").removeprefix("HydraulicBuffer").removeprefix("ScrewCoupling")
        return (-22 if end.startswith("A") else 22, 0, 11)
    if name.startswith("Solebar"):
        return (0, sign * 25, -2)
    if name == "OTAHandbrakeObservedLeft":
        return (0, -31, -6)
    if "Carrier" in name:
        return (0, 0, -12)
    if name.startswith("WheelsetReference"):
        return (0, 0, -25)
    if name == "RockerPinReference":
        return (14, 0, -15)
    return (0, 0, 0)


def views(doc, parts, references):
    printed = doc.addObject("App::DocumentObjectGroup", "PrintedParts")
    printed.Label = "Printable definitions"
    bought = doc.addObject("App::DocumentObjectGroup", "BoughtReference")
    bought.Label = "Bought wheelsets and centre pin"
    fitted = doc.addObject("App::Part", "FittedView")
    fitted.Label = "Fitted · empty OTA-C"
    exploded = doc.addObject("App::Part", "ExplodedView")
    exploded.Label = "Exploded · empty OTA-C"

    for collection, definitions in ((printed, parts), (bought, references)):
        for name, part in definitions.items():
            collection.addObject(part)
            use = "reference" if collection == bought else "fdm"
            part.addProperty("App::PropertyString", "ManufacturingProcess", "OTA T02")
            part.ManufacturingProcess = use
            part.addProperty("App::PropertyString", "DesignGroup", "OTA T02")
            part.DesignGroup = classify(name) if collection == printed else "bought-in"
            for group, offset in ((fitted, (0, 0, 0)), (exploded, explosion(name))):
                prefix = "Fitted" if group == fitted else "Exploded"
                link = doc.addObject("App::Link", f"{prefix}_{name}")
                link.setLink(part)
                link.LinkTransform = True
                link.LinkPlacement = App.Placement(App.Vector(*offset), App.Rotation())
                group.addObject(link)
                if App.GuiUp:
                    link.Visibility = group == fitted

    if App.GuiUp:
        for obj in doc.Objects:
            if obj not in fitted.Group and hasattr(obj, "Visibility"):
                obj.Visibility = obj == fitted
        fitted.Visibility = True


def verify(doc, parts, references):
    doc.recompute()
    problems = [obj.Name for obj in doc.Objects if {"Invalid", "Error", "Recompute"} & set(obj.State)]
    if problems:
        raise ValueError(f"Native recompute reported invalid objects: {problems}")
    for name in (*parts, *references):
        shape = doc.getObject(name).Shape
        if shape.isNull() or len(shape.Solids) != 1 or not shape.isValid():
            raise ValueError(f"{name}: expected one valid native solid")
    setups = {name: doc.getObject(name).Group for name in ("FittedView", "ExplodedView")}
    definitions = {*parts, *references}
    for label, links in setups.items():
        if {instance.LinkedObject.Name for instance in links} != definitions or len(links) != len(definitions):
            raise ValueError(f"{label}: incomplete or duplicate link membership")
    return {name: len(links) for name, links in setups.items()}


def build(output):
    output.mkdir(parents=True, exist_ok=False)
    destination = output / (LABEL + ".FCStd")
    doc = App.newDocument(LABEL)
    try:
        doc.Label = LABEL
        doc.Id = "OTA_C"
        doc.Uid = str(uuid.uuid5(uuid.NAMESPACE_URL, "BR-Wagons/OTA-C/112380/T02"))
        doc.Comment = "Thames Board OTA-C 112380. Original T02 for the empty service configuration."
        parameters = register_body_parameters(doc)
        frame, references = build_underframe(doc, parameters)
        parts = dict(frame, **build_upper(doc, parameters))
        views(doc, parts, references)
        verify(doc, parts, references)
        doc.saveAs(str(destination))
    finally:
        App.closeDocument(doc.Name)

    doc = App.openDocument(str(destination))
    try:
        counts = verify(doc, parts, references)
        geometry = {
            name: {"volume_mm3": doc.getObject(name).Shape.Volume, "solids": 1}
            for name in (*parts, *references)
        }
        receipt = {
            "status": "PASS", "model": "OTA_C", "revision": "T02", "runtime": list(App.Version()),
            "master_sha256": hashlib.sha256(destination.read_bytes()).hexdigest(),
            "objects": len(doc.Objects), "printed_parts": list(parts), "bought_references": list(references),
            "native_views": counts, "geometry": geometry, "physical_trials": "NOT RUN",
            "source": "Fresh native model from OT001C and photographs. No source CAD was imported.",
        }
        (output / "native-build.json").write_text(json.dumps(receipt, indent=2) + "\n")
    finally:
        App.closeDocument(doc.Name)
    print(f"Verified native {destination}")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path)
    build(parser.parse_args().output)


if __name__ == "__main__":
    main()
