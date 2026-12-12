"""Verify the saved SDA native model, editable interfaces and reproducibility."""
import argparse
from hashlib import sha256
import json
from pathlib import Path

import FreeCAD as App

V = App.Vector
TOL = 1e-5


def number(value):
    return value.Value if hasattr(value, "Value") else value


def close(actual, expected, message):
    if abs(actual - expected) > TOL:
        raise AssertionError(f"{message}: measured {actual}; expected {expected}")
    return actual


def box(shape):
    b = shape.BoundBox
    return [b.XMin, b.YMin, b.ZMin, b.XMax, b.YMax, b.ZMax]


def component_record(doc, rows):
    result = {}
    for r in rows:
        obj = doc.getObject(r["object"])
        shape = obj.Shape
        if shape.isNull() or not shape.isValid():
            raise AssertionError(f"Invalid final part: {obj.Name}")
        if r["material"] in ("Resin", "FDM") and (len(shape.Solids) != 1 or shape.Volume <= 0):
            raise AssertionError(f"Printable part is not one positive solid: {obj.Name}")
        result[obj.Name] = [len(shape.Solids), len(shape.Faces), shape.Volume, *box(shape)]
    for obj in doc.Objects:
        if set(obj.State).intersection(("Error", "Invalid")):
            raise AssertionError(f"{obj.Name}: {obj.getStatusString()}")
        if obj.TypeId == "App::Link":
            if not obj.LinkedObject or obj.LinkedObject.Document != doc:
                raise AssertionError(f"Unexpected external/broken link in {obj.Name}")
    return result


def intersect(left, right):
    if left.BoundBox.intersect(right.BoundBox):
        return abs(left.common(right).Volume)
    return 0.0


def assert_clear(left, right, message):
    return close(intersect(left, right), 0.0, message)


def readback(root, rebuilt):
    master = root / "cad/BR_SDA_R01.FCStd"
    manifest = root / "source/export_inputs.json"
    rows = json.loads(manifest.read_text())["parts"]
    master_hash = sha256(master.read_bytes()).hexdigest()
    doc = App.openDocument(str(master))
    doc.recompute()
    records = component_record(doc, rows)
    edits = {}
    stations = [("A", -3335 / 76.2), ("M", 0.0), ("B", 3335 / 76.2)]
    stanchions = [doc.getObject(f"SDAStanchion{s}{i}").Shape for s, _ in stations for i in (1, 2)]
    blockers = [doc.DeckSolebarAssembly.Shape, doc.FixedEndA.Shape, doc.FixedEndB.Shape, *stanchions]
    interface = {"bolsters": {}, "sizes_mm": {}, "maximum_lift_interference_mm3": 0.0}
    deck = doc.DeckSolebarAssembly.Shape
    dim = doc.SDA

    for station, expected_x in stations:
        name = f"SDABolster{station}"
        part = doc.getObject(name).Shape
        near, far = [doc.getObject(f"SDAStanchion{station}{i}").Shape for i in (1, 2)]
        b = part.BoundBox
        close((b.XMax + b.XMin)/2, expected_x, name + " station")
        close(b.YLength, 2380 / 76.2, name + " overall width")
        close(near.BoundBox.ZMax, 2464 / 76.2, name + " near post height")
        close(far.BoundBox.ZMax, 2464 / 76.2, name + " far post height")
        close(doc.getObject(f"SDAPostStem{station}2").Shape.BoundBox.YMin -
              doc.getObject(f"SDAPostStem{station}1").Shape.BoundBox.YMax, 30, name + " clear stake spread")
        seat = assert_clear(deck, part, name + " seating")
        for post in (near, far):
            assert_clear(part, post, name + " socket")
            moved = post.copy()
            moved.translate(V(0, 0, 3))
            assert_clear(part, moved, name + " stanchion lift")
        interface["bolsters"][station] = {
            "station_x_mm": expected_x, "width_mm": b.YLength, "post_top_mm": near.BoundBox.ZMax,
            "deck_interference_mm3": seat,
        }
        blockers.append(part)

    for end, b, span in (("A", doc.FixedEndA.Shape, -1), ("B", doc.FixedEndB.Shape, 1)):
        assert_clear(deck, b, f"Fixed end {end} deck interface")
        for side in ("L", "R"):
            buffer = doc.getObject(f"Buffer{end}{side}").Shape.BoundBox
            close(buffer.XMax if span == 1 else -buffer.XMin, 11490 / 76.2 / 2, "Buffer plane")
            close((buffer.ZMin + buffer.ZMax)/2, 1060 / 76.2, "Buffer height")
    close((doc.WheelsetB.Shape.BoundBox.Center - doc.WheelsetA.Shape.BoundBox.Center).x,
          6320 / 76.2, "Axle centres")
    close(deck.BoundBox.ZMin, 12.1472703412, "Inherited chassis lower datum")
    close(doc.DeckBlank.Shape.BoundBox.ZMax, 1283 / 76.2, "Floor height")
    close(max(x.BoundBox.YMax for x in (doc.FixedEndA.Shape, doc.FixedEndB.Shape)) * 2,
          33.52, "Inherited fixed-end spacing")
    interface["sizes_mm"] = {
        title: number(getattr(dim, title))
        for title in ("KeyX", "KeyY", "KeyDepth", "KeyClear", "KeyBottom", "SocketDia", "SocketClear",
                      "PostDepth", "LocatorDia", "LocatorClear", "LocatorDepth", "LocatorBottom")
    }
    for seat, key in (("SDABolsterSeatCoupon", "SDAKeyCoupon"), ("SDASocketCoupon", "SDAPostCoupon"),
                      ("SDALocatorCoupon", "SDAPinCoupon")):
        assert_clear(doc.getObject(seat).Shape, doc.getObject(key).Shape, f"{seat} fit")

    load = doc.SDALoadUnit.Shape
    for station, _ in stations:
        timber = doc.getObject(f"SDATimberCap{station}").Shape
        packing = doc.getObject(f"SDAPacking{station}").Shape
        close(timber.BoundBox.ZMax, packing.BoundBox.ZMin, f"Packing {station} contact plane")
        if timber.distToShape(packing)[0] > TOL:
            raise AssertionError(f"Packing {station} cannot touch timber")
    for shift in (0, 0.10, 0.40, 0.86, 1.00, 2, 5, 10, 20):
        lifted = load.copy()
        lifted.translate(V(0, 0, shift))
        for blocker in blockers:
            assert_clear(lifted, blocker, f"Load lift path at +{shift} mm")
    interface["lift_offsets_mm"] = [0, 0.10, 0.40, 0.86, 1.00, 2, 5, 10, 20]

    def try_edits(changes, name, check):
        old = {alias: dim.getContents(dim.getCellFromAlias(alias)) for alias in changes}
        for alias, value in changes.items():
            dim.set(dim.getCellFromAlias(alias), value)
        doc.recompute()
        component_record(doc, rows)
        edits[name] = check()
        for alias, value in old.items():
            dim.set(dim.getCellFromAlias(alias), value)
        doc.recompute()

    try_edits({"StationB": "=B2 + 0.70 mm"}, "bolster deck seat and load pin follow station", lambda: [
        close(doc.getObject(name).Shape.BoundBox.Center.x, 3335 / 76.2 + .70, name)
        for name in ("SDABolsterB", "SDABolsterSeatB0", "SDALoadPinB")
    ])
    try_edits({"PostA1Y": "=-(Clear4 + PostThickness)/2", "PostA1Offset": "0 mm"},
              "stanchion fits alternative socket", lambda: [
                  close(doc.SDAPostPegA1.Placement.Base.y, -(1930 / 76.2 + .84)/2, "Alternative post position"),
                  assert_clear(doc.SDAStanchionA1.Shape, doc.SDABolsterA.Shape, "Alternative post fit"),
              ])
    try_edits({"SocketClear": "0.22 mm", "LocatorClear": "0.30 mm"}, "socket and load clearance edits", lambda: [
        close(doc.SDAPostCouponSocket.Radius.Value * 2, 1.17, "Post clearance edit"),
        close(doc.SDALocatorCouponSocket.Radius.Value * 2, 1.25, "Load locator clearance edit"),
    ])
    try_edits({"LoadLength": "108 mm"}, "load length edit", lambda: [
        close(doc.SDALoadUnit.Shape.BoundBox.XLength, 108, "Load length")
    ])
    restored = component_record(doc, rows)
    for name in records:
        for a, b in zip(records[name], restored[name]):
            close(a, b, f"{name} restored geometry")
    App.closeDocument(doc.Name)
    if sha256(master.read_bytes()).hexdigest() != master_hash:
        raise AssertionError("Verification changed source master")
    reference = App.openDocument(str(rebuilt))
    reference.recompute()
    again = component_record(reference, rows)
    for name in records:
        for a, b in zip(records[name], again[name]):
            close(a, b, f"{name} independent regeneration")
    App.closeDocument(reference.Name)
    return {
        "status": "PASS", "freecad": ".".join(App.Version()[:3]), "master_sha256": master_hash,
        "independent_rebuild_sha256": sha256(rebuilt.read_bytes()).hexdigest(),
        "same_geometry_after_independent_rebuild": True,
        "checked_components": len(rows), "checked_geometry": records, "controlled_edits": edits,
        "static_checks": interface, "physical_trials": "NOT RUN",
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("project", type=Path)
    parser.add_argument("rebuilt", type=Path)
    args = parser.parse_args()
    destination = args.project / "verification/native_sda.json"
    data = readback(args.project.resolve(), args.rebuilt.resolve())
    destination.write_text(json.dumps(data, indent=2) + "\n")
    print(f"PASS: {len(data['checked_geometry'])} native components, four edits and independent regeneration")
