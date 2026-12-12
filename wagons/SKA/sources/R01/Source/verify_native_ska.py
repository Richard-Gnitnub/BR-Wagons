"""Verify the saved SKA master, fit interfaces and independent regeneration."""

import argparse
import json
import math
import os
import re
import subprocess
import tempfile
import traceback
from hashlib import sha256
from pathlib import Path
from xml.etree import ElementTree
from zipfile import ZipFile

import FreeCAD as App

SCALE = 76.2
DATUM_TOL = 2e-5
VOLUME_TOL = 1e-5
PRINTABLE = {"Resin", "FDM"}
MASTER = Path("cad/BR_SKA_R01.FCStd")
MANIFEST = Path("source/export_inputs.json")
DONOR_HASH = "c8ccf385ea514bd70ee6b80444c250650df4e2b2186fd5860524b512d660f95d"


def digest(path):
    return sha256(path.read_bytes()).hexdigest()


def require(condition, label):
    if not condition:
        raise AssertionError(label)


def close(actual, expected, label, tolerance=DATUM_TOL):
    require(math.isclose(actual, expected, rel_tol=0, abs_tol=tolerance),
            f"{label}: measured {actual:.9g}, expected {expected:.9g}")
    return actual


def bounds(shape):
    box = shape.optimalBoundingBox(False, False)
    return [box.XMin, box.YMin, box.ZMin, box.XMax, box.YMax, box.ZMax]


def shape(document, name):
    obj = document.getObject(name)
    require(obj is not None and hasattr(obj, "Shape"), f"Missing native shape {name}")
    return obj.Shape


def component_signature(solid):
    return {
        "solids_faces_edges": [len(solid.Solids), len(solid.Faces), len(solid.Edges)],
        "bounds_mm": bounds(solid),
        "volume_mm3": solid.Volume,
        "area_mm2": solid.Area,
    }


def same_geometry(original, new, label):
    require(original["solids_faces_edges"] == new["solids_faces_edges"], f"{label}: topology changed")
    for old, present in zip(original["bounds_mm"], new["bounds_mm"], strict=True):
        close(present, old, label + " bound")
    close(new["volume_mm3"], original["volume_mm3"], label + " volume", VOLUME_TOL)
    close(new["area_mm2"], original["area_mm2"], label + " area", 5e-5)


def check_component(document, row):
    name = row["object"]
    obj = document.getObject(name)
    solid = shape(document, name)
    require(not solid.isNull() and solid.isValid(), f"Invalid native component {name}")
    if row["material"] in PRINTABLE:
        require(len(solid.Solids) == 1 and solid.Volume > VOLUME_TOL,
                f"Printable component {name} lacks one connected positive-volume solid")
        if name.startswith("SKA"):
            require(obj.TypeId not in {"Part::Feature", "Part::FeaturePython", "PartDesign::FeaturePython"},
                    f"SKA printable component {name} must retain native construction history")
    if row["group"] == "coupon":
        require(obj in document.Coupons.Group, f"Coupon {name} missing from coupon group")
    else:
        installed = document.Loaded if row["load"] else document.Assembled
        for suffix, arrangement, shift in (("_InPlace", installed, [0, 0, 0]),
                                           ("_Separated", document.Exploded, row["explode_mm"])):
            link = document.getObject(name + suffix)
            require(link is not None and link.TypeId == "App::Link" and link.LinkedObject == obj
                    and link in arrangement.Group, f"Incorrect assembly link for {name}{suffix}")
            linked = link.Shape
            close(linked.Volume, solid.Volume, link.Name + " propagated volume", VOLUME_TOL)
            for index, (linked_bound, base_bound) in enumerate(zip(bounds(linked), bounds(solid), strict=True)):
                close(linked_bound, base_bound + shift[index % 3], link.Name + " propagated bound")
    return component_signature(solid)


def check_components(document, rows):
    records = {row["object"]: check_component(document, row) for row in rows}
    require(len(records) == len(rows), "Repeated component in export manifest")
    for obj in document.Objects:
        require(not set(obj.State).intersection({"Error", "Invalid"}), f"{obj.Name}: {obj.getStatusString()}")
        if obj.TypeId == "App::Link":
            require(obj.LinkedObject and obj.LinkedObject.Document == document, f"External or broken link {obj.Name}")
    return records


def overlap_volume(left, right):
    if not left.BoundBox.intersect(right.BoundBox):
        return 0.0
    return abs(left.common(right).Volume)


def clear(left, right, label):
    return close(overlap_volume(left, right), 0.0, label, VOLUME_TOL)


def contact(left, right, label):
    clearance = left.distToShape(right)[0]
    close(clearance, 0.0, label)
    clear(left, right, label + " interference")
    return clearance


def check_base_datums(document):
    deck = shape(document, "DeckSolebarAssembly")
    buffers = {}
    for end, direction in (("A", -1), ("B", 1)):
        fixed_end = shape(document, f"FixedEnd{end}")
        clear(deck, fixed_end, f"Fixed end {end} deck interface")
        for side in "LR":
            name = f"Buffer{end}{side}"
            b = shape(document, name).optimalBoundingBox(False, False)
            buffers[name] = {
                "face_x_mm": close(b.XMin if direction < 0 else b.XMax, direction * 11490 / SCALE / 2, name + " face"),
                "axis_height_mm": close(b.Center.z, 1060 / SCALE, name + " axis height"),
                "head_diameter_mm": close(b.YLength, 457 / SCALE, name + " head width"),
            }
        y_left = shape(document, f"Buffer{end}L").optimalBoundingBox(False, False).Center.y
        y_right = shape(document, f"Buffer{end}R").optimalBoundingBox(False, False).Center.y
        buffers[end] = {"centre_spacing_mm": close(y_right - y_left, 1714 / SCALE, end + " buffer centre spacing")}
    wheelbase = shape(document, "WheelsetB").BoundBox.Center.x - shape(document, "WheelsetA").BoundBox.Center.x
    headstocks = shape(document, "HeadstockWebB").BoundBox.XMax - shape(document, "HeadstockWebA").BoundBox.XMin
    measured = {
        "length_over_buffers_mm": buffers["BufferBL"]["face_x_mm"] - buffers["BufferAL"]["face_x_mm"],
        "wheelbase_mm": close(wheelbase, 6320 / SCALE, "axle centres"),
        "length_over_headstocks_mm": close(headstocks, 10450 / SCALE, "headstocks"),
        "floor_height_mm": close(shape(document, "DeckBlank").BoundBox.ZMax, 1283 / SCALE, "floor height"),
    }
    sheet_a, sheet_b = [shape(document, f"EndSheet{end}").optimalBoundingBox(False, False) for end in "AB"]
    channel_a, channel_b = [shape(document, f"EndTopChannel{end}").optimalBoundingBox(False, False) for end in "AB"]
    inner_face_span = sheet_b.XMin - sheet_a.XMax
    inside = {
        "drawing_scaled_mm": 10438 / SCALE,
        "end_sheet_inner_faces_mm": inner_face_span,
        "top_channel_inner_faces_mm": channel_b.XMin - channel_a.XMax,
        "model_minus_drawing_mm": inner_face_span - 10438 / SCALE,
        "end_sheet_thickness_mm": [sheet_a.XLength, sheet_b.XLength],
        "basis": "Retained SPA print-thickness end sheets. Primary chassis dimensions follow SK003A.",
    }
    return {"scaled_SK003A_primary_datums": measured, "inside_length_comparison": inside, "buffers": buffers}


def check_donor(root, document, rows, records):
    donor = root / "source/SPA_R01_Donor.FCStd"
    donor_manifest = root / "source/spa_donor_manifest.json"
    conversion = json.loads((root / "verification/donor_conversion.json").read_text())
    require(digest(donor) == DONOR_HASH == conversion["donor_sha256"], "Wrong SPA R01 donor bytes")
    originals = {row["name"]: row for row in json.loads(donor_manifest.read_text())}
    retained = set(originals) & {row["object"] for row in rows}
    require(retained == set(conversion["retained_donor_definitions"]), "Donor inventory mismatch")
    removed = set(originals) - retained
    require(removed == set(conversion["removed_final_definitions"]), "Untracked SPA removal")
    absent = removed | set(conversion["removed_interface_tools"])
    require(all(document.getObject(name) is None for name in absent), "A removed SPA component remains in SKA")
    exceptions = set(conversion["modified_donor_parts"])
    require(exceptions == {"DeckSolebarAssembly"}, "Unexpected donor geometry changes")
    original = App.openDocument(str(donor))
    try:
        original.recompute()
        for name in sorted(retained - exceptions):
            original_solid = shape(original, name)
            require(original.getObject(name).TypeId == document.getObject(name).TypeId,
                    f"Native donor type changed for {name}")
            same_geometry(component_signature(original_solid), records[name], f"Retained SPA {name}")
        for name in ("DeckBlank", "HeadstockWebA", "HeadstockWebB", "EndTabSocket00", "EndTabSocket01",
                     "EndTabSocket20", "EndTabSocket21"):
            same_geometry(component_signature(shape(original, name)), component_signature(shape(document, name)),
                          "Retained SPA deck datum " + name)
        deck = "DeckSolebarAssembly"
        original_deck = component_signature(shape(original, deck))
        current = records[deck]
        for left, right in zip(original_deck["bounds_mm"], current["bounds_mm"], strict=True):
            close(right, left, "Deck machining retained external bounds")
        removed_space = original_deck["volume_mm3"] - current["volume_mm3"]
        require(abs(removed_space) > VOLUME_TOL, "New deck seats did not change the donor geometry")
    finally:
        App.closeDocument(original.Name)
    require(digest(donor) == DONOR_HASH, "Donor changed during readback")
    return {"sha256": DONOR_HASH, "unchanged_definitions": sorted(retained - exceptions),
            "modified_definitions": sorted(exceptions), "removed_definitions": sorted(removed),
            "removed_interface_tools": sorted(conversion["removed_interface_tools"]),
            "deck_delta_mm3_new_minus_spa": -removed_space}


def camera_state(text):
    settings = {}
    for key, size in (("position", 3), ("orientation", 4), ("height", 1), ("focalDistance", 1)):
        match = re.search(rf"\b{key}\s+(.*)", text)
        require(match is not None, f"Missing saved camera {key}")
        values = [float(number) for number in match[1].split()]
        require(len(values) == size and all(math.isfinite(value) for value in values), f"Invalid camera {key}")
        settings[key] = values
    require("OrthographicCamera" in text and settings["height"][0] > 0 and settings["focalDistance"][0] > 0,
            "Opening camera lacks a useful orthographic view")
    return settings


def check_presentation(master, document, rows, gui):
    with ZipFile(master) as archive:
        require(archive.testzip() is None, "Native container integrity")
        xml = ElementTree.fromstring(archive.read("GuiDocument.xml"))
    nodes = {node.get("name"): node for node in xml.iter("ViewProvider")}
    camera = xml.find("./Camera")
    require(camera is not None, "Missing saved FreeCAD camera")
    settings = camera_state(camera.get("settings", ""))
    expected = {name: False for name in ("Features", "Components", "Coupons", "Hardware", "Loaded", "Exploded")}
    for row in rows:
        part = row["object"]
        expected[part] = False
        if row["group"] != "coupon":
            expected[part + "_InPlace"] = bool(row["assembly"] and row.get("scene", True))
            expected[part + "_Separated"] = False
    for name, visible in expected.items():
        node = nodes[name].find("./Properties/Property[@name='Visibility']/Bool")
        require(node is not None and node.get("value") == str(visible).lower(), f"Saved FreeCAD visibility {name}")
        if gui:
            require(bool(document.getObject(name).Visibility) == visible, f"Reopened FreeCAD visibility {name}")
    if gui:
        import FreeCADGui as Gui
        live = camera_state(Gui.activeDocument().activeView().getCamera())
        for name in settings:
            for actual, saved in zip(live[name], settings[name], strict=True):
                close(actual, saved, f"Reopened camera {name}", 2e-4)
    return {"status": "PASS", "checked_visibility_flags": len(expected), "camera": settings,
            "live_gui_reopen": "PASS" if gui else "NOT RUN"}


def try_edit(document, rows, alias, change, metric, affected):
    sheet = document.SKA
    cell = sheet.getCellFromAlias(alias)
    require(bool(cell), f"Missing SKA parameter {alias}")
    original = sheet.getContents(cell)
    before = metric()
    try:
        sheet.set(cell, change)
        document.recompute()
        for row in rows:
            if row["object"] in affected:
                check_component(document, row)
        after = metric()
    finally:
        sheet.set(cell, original)
        document.recompute()
    for key in before:
        close(metric()[key], before[key], f"{alias} restores {key}")
    require(before != after, f"{alias} did not change measured geometry")
    return {"parameter": alias, "test_value": change, "baseline": before, "edited": after,
            "linked_components_checked": list(affected)}


def value(sheet, alias):
    attr = getattr(sheet, alias)
    return getattr(attr, "Value", attr)


def checked_fit(document, seat_name, key_name, clearance, extra_depth, *, diametral=False):
    seat = shape(document, seat_name).optimalBoundingBox(False, False)
    key = shape(document, key_name).optimalBoundingBox(False, False)
    close(seat.Center.x, key.Center.x, seat_name + " centre X")
    close(seat.Center.y, key.Center.y, seat_name + " centre Y")
    compared = {
        "extra_bottom_mm": close(key.ZMin - seat.ZMin, extra_depth, seat_name + " bottom clearance"),
    }
    if diametral:
        compared["pin_diameter_mm"] = key.XLength
        compared["diametral_mm"] = close(seat.XLength - key.XLength, clearance, seat_name + " diameter clearance")
    else:
        compared["x_total_mm"] = close(seat.XLength - key.XLength, clearance, seat_name + " X clearance")
        compared["y_total_mm"] = close(seat.YLength - key.YLength, clearance, seat_name + " Y clearance")
    return compared


def check_bay_geometry(document, deck, sheet, floor):
    depth = value(document.Dims, "DeckThick")
    pitch = value(sheet, "BayPitch")
    open_bays, bearer_centres = 0, 0
    for strip in "LMR":
        expected_width = value(sheet, "BayInnerWidth" if strip == "M" else "BayOuterWidth")
        for i in range(13):
            name = f"SKABay{strip}{i:02}"
            b = shape(document, name).optimalBoundingBox(False, False)
            close(b.XLength, value(sheet, "BayLength"), name + " clear length")
            close(b.YLength, expected_width, name + " clear width")
            x, y = b.Center.x, b.Center.y
            close(x, (i - 6) * pitch, name + " station")
            for depth_fraction in (0.1, 0.5, 0.9):
                point = App.Vector(x, y, floor - depth_fraction * depth)
                require(not deck.isInside(point, 1e-6, True), name + " must clear each sampled deck depth")
            open_bays += 1
            if i < 12:
                witness = App.Vector(x + pitch / 2, y, floor - depth / 2)
                require(deck.isInside(witness, 1e-6, True), name + " must retain bearer between bays")
                bearer_centres += 1
    return {"open_bays": open_bays, "bearer_centres": bearer_centres,
            "model_deck_depth_mm": depth, "bearer_pitch_mm": pitch}


def check_conversion(document, rows):
    sheet = document.SKA
    deck = shape(document, "DeckSolebarAssembly")
    load = shape(document, "SKALoadUnit")
    floor = value(document.Dims, "FloorTop")
    saddles = {f"SKASaddle{side}": shape(document, f"SKASaddle{side}") for side in "LR"}
    curbs = {f"SKACurbRail{side}": shape(document, f"SKACurbRail{side}") for side in "LR"}
    ends = {f"FixedEnd{end}": shape(document, f"FixedEnd{end}") for end in "AB"}
    fittings = saddles | curbs
    for name, fitting in fittings.items():
        contact(deck, fitting, name + " deck seating")
        for end_name, fixed_end in ends.items():
            clear(fixed_end, fitting, name + " clears " + end_name)
    for name, curb in curbs.items():
        for saddle_name, saddle in saddles.items():
            clear(curb, saddle, f"{name} clears {saddle_name}")

    curb_checks = {}
    for name, curb in curbs.items():
        box = curb.optimalBoundingBox(False, False)
        curb_checks[name] = {
            "length_mm": close(box.XLength, value(sheet, "CurbLength"), name + " length"),
            "width_mm": close(box.YLength, value(sheet, "CurbWidth"), name + " width"),
            "above_deck_mm": close(box.ZMax - floor, value(sheet, "CurbHeight"), name + " height"),
        }

    saddle_checks = {}
    for side, direction in (("L", -1), ("R", 1)):
        name = f"SKASaddle{side}"
        saddle = saddles[name]
        b = saddle.optimalBoundingBox(False, False)
        length = close(b.XLength, value(sheet, "SaddleLength"), name + " timber length")
        close(b.Center.x, 0.0, name + " longitudinal centring")
        close(b.ZMin, floor - value(sheet, "KeyDepth"), name + " key bottom")
        contact(load, saddle, name + " supports installed load")
        seats = []
        for i in range(3):
            seat_name = f"SKASaddleSeat{side}{i}"
            key_name = f"SKASaddleKey{side}{i}"
            seats.append(checked_fit(document, seat_name, key_name, value(sheet, "KeyClear"), value(sheet, "KeyBottom")))
            x, y, _ = shape(document, key_name).optimalBoundingBox(False, False).Center
            seats[-1]["station_x_mm"] = close(x, (i - 1) * 0.38 * length, key_name + " longitudinal position")
            seats[-1]["station_y_mm"] = close(y, direction * value(sheet, "KeyOffset"), key_name + " transverse position")
        saddle_checks[side] = {"length_mm": length, "seats": seats, "load_contact_mm": 0.0}

    locators = {}
    for side in "LR":
        locators[side] = checked_fit(document, f"SKALocatorSeat{side}", f"SKALoadPin{side}",
                                     value(sheet, "LocatorClear"), value(sheet, "LocatorBottom"), diametral=True)
        close(locators[side]["pin_diameter_mm"], value(sheet, "LocatorDia"), "Load pin diameter")

    for title in ("Saddle", "Locator"):
        seat = shape(document, f"SKA{title}CouponSeat")
        key = shape(document, f"SKA{title}CouponKey")
        contact(seat, key, title + " fit coupon seats against mating reference face")
    offsets = [0, 0.12, 0.36, 0.72, 1, 2, 5, 10, 20]
    interference = {}
    for delta in offsets:
        lifted = load.copy()
        lifted.translate(App.Vector(0, 0, delta))
        blockers = {"DeckSolebarAssembly": deck} | fittings | ends
        interference[str(delta)] = max(clear(lifted, obstacle, f"Load lift +{delta} mm clears {name}")
                                        for name, obstacle in blockers.items())

    def span(name, axis):
        return getattr(shape(document, name).optimalBoundingBox(False, False), axis + "Length")

    def centre_x(name):
        return shape(document, name).optimalBoundingBox(False, False).Center.x

    test_curb = value(sheet, "CurbHeight") + 0.14
    test_key = value(sheet, "KeyClear") + 0.08
    test_locator = value(sheet, "LocatorClear") + 0.06
    test_saddle_length = value(sheet, "SaddleLength") + 0.50
    test_eye = value(sheet, "CoilEye") + 0.30
    edits = [
        try_edit(document, rows, "CurbHeight", f"{test_curb:.3f} mm",
                 lambda: {name: span(name, "Z") for name in curbs}, tuple(curbs)),
        try_edit(document, rows, "KeyClear", f"{test_key:.3f} mm",
                 lambda: {"socket_x_mm": span("SKASaddleSeatL0", "X"),
                          "deck_volume_mm3": shape(document, "DeckSolebarAssembly").Volume,
                          "coupon_sock_x_mm": span("SKASaddleCouponTool", "X"),
                          "saddle_volume_mm3": shape(document, "SKASaddleL").Volume},
                 ("DeckSolebarAssembly", "SKASaddleCouponSeat", "SKASaddleL")),
        try_edit(document, rows, "LocatorClear", f"{test_locator:.3f} mm",
                 lambda: {"socket_d_mm": span("SKALocatorSeatL", "X"),
                          "coupon_sock_d_mm": span("SKALocatorCouponTool", "X"),
                          "saddle_volume_mm3": shape(document, "SKASaddleL").Volume,
                          "load_volume_mm3": shape(document, "SKALoadUnit").Volume},
                 ("SKASaddleL", "SKASaddleR", "SKALoadUnit", "SKALocatorCouponSeat")),
        try_edit(document, rows, "SaddleLength", f"{test_saddle_length:.3f} mm",
                 lambda: {**{name: span(name, "X") for name in saddles},
                          "left_key_x_mm": centre_x("SKASaddleKeyL0"), "left_seat_x_mm": centre_x("SKASaddleSeatL0"),
                          "right_key_x_mm": centre_x("SKASaddleKeyR2"), "right_seat_x_mm": centre_x("SKASaddleSeatR2")},
                 ("DeckSolebarAssembly", *saddles)),
        try_edit(document, rows, "CoilEye", f"{test_eye:.3f} mm",
                 lambda: {"bore_y_mm": span("SKACoilBoreL0", "Y"),
                          "load_volume_mm3": shape(document, "SKALoadUnit").Volume},
                 ("SKALoadUnit",)),
    ]
    for edit in edits[:3]:
        old, new = edit["baseline"], edit["edited"]
        if edit["parameter"] == "CurbHeight":
            for name in curbs:
                close(new[name], test_curb, name + " edited height")
        elif edit["parameter"] == "KeyClear":
            for key in ("socket_x_mm", "coupon_sock_x_mm"):
                close(new[key], value(sheet, "KeyX") + test_key, key + " edit")
            require(new["deck_volume_mm3"] < old["deck_volume_mm3"], "Wider sockets should remove deck material")
            close(new["saddle_volume_mm3"], old["saddle_volume_mm3"], "Seat clearance leaves keys unchanged")
        else:
            for key in ("socket_d_mm", "coupon_sock_d_mm"):
                close(new[key], value(sheet, "LocatorDia") + test_locator, key + " edit")
            require(new["saddle_volume_mm3"] < old["saddle_volume_mm3"], "Wider socket should remove saddle material")
            close(new["load_volume_mm3"], old["load_volume_mm3"], "Socket clearance leaves pins unchanged")
    for name in saddles:
        close(edits[3]["edited"][name], test_saddle_length, name + " length edit")
    for side, direction in (("left", -1), ("right", 1)):
        for mate in ("key", "seat"):
            name = f"{side}_{mate}_x_mm"
            close(edits[3]["edited"][name], direction * 0.38 * test_saddle_length, name + " follows saddle length")
    eye = edits[4]
    close(eye["edited"]["bore_y_mm"], test_eye, "Coil bore edit")
    require(eye["edited"]["load_volume_mm3"] < eye["baseline"]["load_volume_mm3"],
            "Wider eyes should remove material from the complete load")

    end_boxes = [end.optimalBoundingBox(False, False) for end in ends.values()]
    secondary_datums = {}
    for name, actual, prototype in (("maximum_body_width_mm", max(box.YLength for box in end_boxes), 2555),
                                    ("fixed_end_top_height_mm", max(box.ZMax for box in end_boxes), 1912)):
        expected = prototype / SCALE
        close(actual, expected, name, 0.03)
        secondary_datums[name] = {"actual_mm": actual, "drawing_scaled_mm": expected,
                                  "retained_spa_delta_mm": actual - expected}
    return {"retained_end_drawing_comparison": secondary_datums,
            "curb_rails": curb_checks, "saddles": saddle_checks, "load_locators": locators,
            "deck_apertures": check_bay_geometry(document, deck, sheet, floor),
            "fit_coupons": "PASS", "lift_sample_max_overlap_mm3": interference}, edits


def readback(root, rebuilt, presentation):
    master = root / MASTER
    manifest = root / MANIFEST
    master_hash = digest(master)
    manifest_hash = digest(manifest)
    rows = json.loads(manifest.read_text())["parts"]
    require(json.loads((rebuilt / MANIFEST).read_text())["parts"] == rows,
            "Independent rebuild component and export definitions differ")
    require((rebuilt / MASTER).resolve() != master.resolve(), "Independent rebuild must use a distinct master path")
    with tempfile.TemporaryDirectory(prefix="br-ska-restored-readback-") as temporary:
        restored_master = Path(temporary) / "Restored.FCStd"
        document = App.openDocument(str(master))
        try:
            document.recompute()
            records = check_components(document, rows)
            base_datums = check_base_datums(document)
            donor = check_donor(root, document, rows, records)
            interfaces, edits = check_conversion(document, rows)
            document.saveCopy(str(restored_master))
        finally:
            App.closeDocument(document.Name)
        restored = App.openDocument(str(restored_master))
        try:
            restored.recompute()
            for name, data in check_components(restored, rows).items():
                same_geometry(records[name], data, name + " restored geometry after save and reopen")
        finally:
            App.closeDocument(restored.Name)
    regenerated = App.openDocument(str(rebuilt / MASTER))
    try:
        regenerated.recompute()
        for name, data in check_components(regenerated, rows).items():
            same_geometry(records[name], data, name + " regenerated geometry")
    finally:
        App.closeDocument(regenerated.Name)
    require(digest(master) == master_hash and digest(manifest) == manifest_hash,
            "Verification changed released source bytes")
    return {"status": "PASS", "freecad": ".".join(App.Version()[:3]), "master_sha256": master_hash,
            "manifest_sha256": manifest_hash, "independent_rebuild_sha256": digest(rebuilt / MASTER),
            "verifier_sha256": digest(Path(__file__)),
            "donor_conversion_audit_sha256": digest(root / "verification/donor_conversion.json"),
            "same_geometry_after_save_and_reopen": True, "same_geometry_after_independent_rebuild": True,
            "checked_components": len(rows), "checked_geometry": records, "controlled_edits": edits,
            "native_presentation": presentation, "donor_reuse": donor,
            "static_checks": {**base_datums, **interfaces}, "physical_trials": "NOT RUN"}


def reopen_in_gui(master, rows):
    import FreeCADGui as Gui

    Gui.showMainWindow()
    Gui.getMainWindow().hide()
    document = App.openDocument(str(master))
    try:
        return check_presentation(master, document, rows, True)
    finally:
        App.closeDocument(document.Name)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("project", type=Path, help="Release project root")
    parser.add_argument("rebuilt", type=Path, help="Independent build root")
    parser.add_argument("--gui", action="store_true", help="Also instantiate the installed FreeCAD GUI document")
    parser.add_argument("--presentation-output", type=Path, help=argparse.SUPPRESS)
    args = parser.parse_args()
    project, rebuilt = args.project.resolve(), args.rebuilt.resolve()
    master = project / MASTER
    rows = json.loads((project / MANIFEST).read_text())["parts"]
    presentation = check_presentation(master, None, rows, False)
    if args.presentation_output:
        offscreen = os.environ.get("QT_QPA_PLATFORM") == "offscreen"
        try:
            live = reopen_in_gui(master, rows)
            args.presentation_output.write_text(json.dumps(live) + "\n")
        except Exception:
            if offscreen:
                traceback.print_exc()
                os._exit(1)
            raise
        if offscreen:
            os._exit(0)
        return
    if args.gui:
        # Keep editable geometry checks headless. Updating the presentation for
        # every transient shape edit forces unnecessary viewport tessellation.
        source = Path(__file__).resolve()
        with tempfile.TemporaryDirectory(prefix="br-ska-live-gui-") as temporary:
            receipt = Path(temporary) / "GUI.json"
            subprocess.run(["bash", str(source.with_name("run_freecad.sh")), str(source),
                            str(project), str(rebuilt), "--presentation-output", str(receipt)], check=True)
            presentation = json.loads(receipt.read_text())
    result = readback(project, rebuilt, presentation)
    target = project / "verification/native_ska.json"
    target.write_text(json.dumps(result, indent=2) + "\n")
    print(f"PASS: {result['checked_components']} native components, {len(result['controlled_edits'])} controlled edits, "
          "donor readback, static fit and independent regeneration", flush=True)


if __name__ == "__main__":
    main()
