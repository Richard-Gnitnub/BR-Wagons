"""Read the exact BDA release and audit the native donor without saving it."""

import argparse
import hashlib
import json
import math
from pathlib import Path
import zipfile

import FreeCAD as App
import Part


def sha256(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def read_json(path):
    return json.loads(path.read_text())


def shape_record(shape):
    bounds = shape.optimalBoundingBox()
    return {
        "valid": shape.isValid(),
        "solids": len(shape.Solids),
        "volume_mm3": shape.Volume,
        "bounds_mm": [bounds.XMin, bounds.YMin, bounds.ZMin, bounds.XMax,
                      bounds.YMax, bounds.ZMax],
    }


def quantity(parameters, field):
    return getattr(parameters, field).Value


def expect(actual, required):
    if not math.isclose(actual, required, abs_tol=1e-6, rel_tol=0):
        raise ValueError(f"Expected {required}; measured {actual}")


def inspect_native(master, manifest):
    document = App.openDocument(str(master))
    try:
        document.recompute()
        parameters = document.getObject("Parameters")
        values = {name: quantity(parameters, name) for name in (
            "HeadstockLength", "BogieCentres", "BodyWidth", "DeckWidth",
            "DeckTop", "DeckThickness", "BolsterRise", "StakePitch",
            "BufferProjection", "BufferPitch", "BufferHeight", "FaceWidth",
            "BogieWheelbase", "PivotSpigot", "BogiePivotBore",
            "BogieSupportHeight", "WheelTreadDiameter", "AxlePointSpan",
            "WheelBackToBack", "BearingBodyDiam", "BearingFlangeDiam",
            "BearingSeatAllowance", "CouplerMouthOffset", "CouplerPivotOffset",
            "CouplerSocketTop", "CouplerSocketWidth", "CouplerSocketHeight",
        )}
        components = {}
        for row in manifest["components"]:
            obj = document.getObject(row["name"])
            check = shape_record(obj.Shape)
            if not check["valid"] or not check["solids"] or check["volume_mm3"] <= 0:
                raise ValueError(f"Invalid donor definition {row['id']}")
            components[row["id"]] = {
                "native_name": obj.Name, "native_type": obj.TypeId,
                "process": row["process"], **check,
            }
        assembled = manifest["arrangements"]["assembled"]
        occurrences = {}
        for row in assembled:
            obj = document.getObject(row["name"])
            if obj.TypeId != "App::Link" or obj.Shape.isNull():
                raise ValueError(f"Invalid assembled occurrence {obj.Name}")
            occurrences.setdefault(row["id"], []).append(obj)

        headstock_plate = document.getObject("HeadstockPlate").Shape.optimalBoundingBox()
        buffers = occurrences["buffer"]
        bogies = occurrences["y25_bolster"]
        axles = {
            row["end"]: [
                document.getObject(other["name"]).Shape.optimalBoundingBox().Center.x
                for other in assembled
                if other["end"] == row["end"] and other["id"].startswith("y25_wheelset")
            ]
            for row in assembled if row["id"] == "y25_bolster"
        }
        measured = {
            "headstock_length_mm": 2 * headstock_plate.XMax,
            "bogie_centres_mm": abs(bogies[0].LinkPlacement.Base.x - bogies[1].LinkPlacement.Base.x),
            "buffer_face_length_mm": max(o.Shape.optimalBoundingBox().XMax for o in buffers)
            - min(o.Shape.optimalBoundingBox().XMin for o in buffers),
            "buffer_diameter_mm": buffers[0].Shape.optimalBoundingBox().YLength,
            "buffer_transverse_pitch_mm": abs(buffers[0].LinkPlacement.Base.y
                                               - buffers[1].LinkPlacement.Base.y),
            "buffer_centre_above_rail_mm": buffers[0].Shape.optimalBoundingBox().Center.z,
            "deck_top_mm": max(occurrences[key][0].Shape.optimalBoundingBox().ZMax
                               for key in ("deck_left", "deck_centre", "deck_right")),
            "wheelbase_end_a_mm": abs(axles["A"][0] - axles["A"][1]),
            "wheelbase_end_b_mm": abs(axles["B"][0] - axles["B"][1]),
        }
        expected = {
            "headstock_length_mm": 208, "bogie_centres_mm": 160,
            "buffer_face_length_mm": 208 + 2 * 520 / 76.2,
            "buffer_diameter_mm": 457 / 76.2,
            "buffer_transverse_pitch_mm": 1714 / 76.2,
            "buffer_centre_above_rail_mm": 1060 / 76.2,
            "deck_top_mm": 1258 / 76.2,
            "wheelbase_end_a_mm": 1800 / 76.2, "wheelbase_end_b_mm": 1800 / 76.2,
        }
        for name, value in expected.items():
            expect(measured[name], value)
        deck = document.getObject(components["deck_centre"]["native_name"])
        original_volume = deck.Shape.Volume
        groove = parameters.getCellFromAlias("DeckGrooveDepth")
        parameters.set(groove, "0.26 mm")
        document.recompute()
        changed_volume = deck.Shape.Volume
        if math.isclose(original_volume, changed_volume, abs_tol=0.1, rel_tol=0):
            raise ValueError("Donor deck parameter failed to move native geometry")
        parameters.set(groove, "0.21 mm")
        document.recompute()
        expect(deck.Shape.Volume, original_volume)
        return {
            "document_objects": len(document.Objects),
            "component_definitions": len(components),
            "assembled_counts": {key: len(value) for key, value in occurrences.items()},
            "assembled_links": len(assembled),
            "stock_native_types": sorted({obj.TypeId for obj in document.Objects}),
            "measured": measured,
            "parameters_mm": values,
            "deck_groove_edit": {"baseline_volume_mm3": original_volume,
                                 "edited_volume_mm3": changed_volume,
                                 "restored_volume_mm3": deck.Shape.Volume},
            "components": components,
        }
    finally:
        App.closeDocument(document.Name)


def audit(release, archive, archive_checksum, baa, bba):
    master = release / "native/BR_BDA_R01.FCStd"
    manifest_path = release / "records/native-manifest.json"
    gate = read_json(release / "records/release-gate.json")
    native_sha = sha256(master)
    archive_sha = sha256(archive)
    if archive_sha != archive_checksum.read_text().split()[0]:
        raise ValueError("Pack checksum differs from published sidecar")
    if native_sha != gate["native_sha256"] or gate["status"] != "PASS":
        raise ValueError("Native donor differs from published gate")
    tracked = (
        "native/BR_BDA_R01.FCStd", "source/build_bda.py", "source/body.py",
        "source/bogie.py", "source/native.py", "source/winch.py",
        "records/native-manifest.json", "records/native-verification.json",
        "records/fixed-fit-verification.json", "records/native-swing.json",
        "records/running_inputs.json", "records/regeneration-verification.json",
        "records/BR_BD006C_Drawing_Comparison.csv", "records/release-gate.json",
        "reference/BR_3D_Modelling_Standard_R01.txt",
        "reference/BR_3D_Modelling_Reference_Guide_R01.pdf",
    )
    fingerprints = {name: sha256(release / name) for name in tracked}
    with zipfile.ZipFile(archive) as pack:
        for name, expected in fingerprints.items():
            actual = hashlib.sha256(pack.read(f"BR_BDA_R01/{name}")).hexdigest()
            if actual != expected:
                raise ValueError(f"Extracted donor differs from archive for {name}")

    native = inspect_native(master, read_json(manifest_path))
    peers = {"BAA": sha256(baa), "BBA": sha256(bba)}
    for name, fingerprint in peers.items():
        if fingerprint not in (release / "records/Donor_Compatibility.md").read_text():
            raise ValueError(f"{name} differs from native master named in BDA records")
    if sha256(master) != native_sha:
        raise ValueError("Native donor bytes changed during audit")
    return {
        "status": "PASS",
        "scope": "Read-only audit of BDA R01 donor and BAA/BBA native peer identity.",
        "runtime": {"FreeCAD": ".".join(App.Version()[:3]), "OCCT": Part.OCC_VERSION},
        "donor_identity": "BR BDA R01, BD006C, 950423",
        "archive_sha256": archive_sha,
        "release_native_sha256": native_sha,
        "archived_input_fingerprints": fingerprints,
        "mixed_running_reference_native_sha256": peers,
        **native,
        "physical_trials": "NOT RUN",
    }


def compare_conversion(donor_release, bfa_release, audit_report):
    """Check that reused stock features and linked running placements agree."""
    donor_manifest = read_json(donor_release / "records/native-manifest.json")
    bfa_manifest = read_json(bfa_release / "records/native-manifest.json")
    master = bfa_release / "native/BR_BFA_R01.FCStd"
    document = App.openDocument(str(master))
    try:
        document.recompute()
        donor = audit_report["components"]
        preserved, modified, new = [], [], []
        for row in bfa_manifest["components"]:
            key = row["id"]
            obj = document.getObject(row["name"])
            check = shape_record(obj.Shape)
            if key not in donor:
                new.append(key)
                continue
            baseline = donor[key]
            same_geometry = (
                check["valid"] and check["solids"] == baseline["solids"]
                and math.isclose(check["volume_mm3"], baseline["volume_mm3"], abs_tol=1e-5, rel_tol=0)
                and all(math.isclose(old, new, abs_tol=1e-5, rel_tol=0)
                        for old, new in zip(baseline["bounds_mm"], check["bounds_mm"]))
            )
            (preserved if same_geometry else modified).append(key)

        def running_rows(manifest):
            return [row for row in manifest["arrangements"]["assembled"]
                    if row["id"] == "buffer" or row["group"].startswith(("bogie_", "coupler_"))]

        donor_master = donor_release / "native/BR_BDA_R01.FCStd"
        donor_doc = App.openDocument(str(donor_master))
        try:
            if running_rows(donor_manifest) != running_rows(bfa_manifest):
                raise ValueError("Running occurrence names or groups changed")
            for row in running_rows(bfa_manifest):
                before = donor_doc.getObject(row["name"]).LinkPlacement
                after = document.getObject(row["name"]).LinkPlacement
                if not before.isSame(after, 1e-6):
                    raise ValueError(f"Running placement changed for {row['name']}")
        finally:
            App.closeDocument(donor_doc.Name)

        drawing = check_bfa_drawing(document, bfa_manifest)
        return {
            "bfa_native_sha256": sha256(master),
            "scope": "Definition solid count, volume and bounding datums at 0.00001 mm or mm³. "
                     "Running occurrence groups and baseline link placements at 0.000001.",
            "retained_geometry_signatures": preserved,
            "modified_geometry_signatures": modified,
            "new_definitions": new,
            "unused_donor_definitions": sorted(set(donor) - {r["id"] for r in bfa_manifest["components"]}),
            "matched_running_occurrence_placements": len(running_rows(bfa_manifest)),
            "bf002a_drawing_check": drawing,
        }
    finally:
        App.closeDocument(document.Name)


def check_bfa_drawing(document, manifest):
    """Measure the conversion features keyed to BF002A Issue 2."""
    def occurrences(key):
        return [document.getObject(row["name"]) for row in manifest["arrangements"]["assembled"]
                if row["id"] == key]

    bolsters = occurrences("billet_bolster")
    centre_stakes = occurrences("billet_centre_stake")
    end_stakes = occurrences("billet_end_stake")
    winches = occurrences("load_winch")
    for objects, count in ((bolsters, 4), (centre_stakes, 4), (end_stakes, 4), (winches, 12)):
        expect(len(objects), count)

    stations = sorted(link.LinkPlacement.Base.x for link in bolsters)
    gaps = [right - left for left, right in zip(stations, stations[1:])]
    bolster_tops = [link.Shape.optimalBoundingBox().ZMax for link in bolsters]
    stake_tops = [link.Shape.optimalBoundingBox().ZMax for link in centre_stakes + end_stakes]
    negative = [link for link in centre_stakes if link.LinkPlacement.Base.y < 0]
    positive = [link for link in centre_stakes if link.LinkPlacement.Base.y > 0]
    stake_pitch = positive[0].LinkPlacement.Base.y - negative[0].LinkPlacement.Base.y
    stub_clearance = min(link.Shape.optimalBoundingBox().YMin for link in positive) - max(
        link.Shape.optimalBoundingBox().YMax for link in negative)
    for values, full_size in ((gaps, 4250), (bolster_tops, 1626), (stake_tops, 2438),
                              ([stake_pitch], 1650), ([stub_clearance], 1422)):
        for value in values:
            expect(value, full_size / 76.2)
    # The longitudinal baseline uses exactly 52 ft, 0.4 mm below the sheet's
    # rounded 15,850 mm. Each model end offset therefore differs by 0.2 mm / 76.2.
    end_offsets = [104 + stations[0], 104 - stations[-1]]
    for value in end_offsets:
        expect(value, 1549.8 / 76.2)
    return {
        "status": "PASS",
        "source": "BR Book 320 Part 1 BF002A Issue 2, Dugdale scan page 35, design sheet W1545",
        "reference_url": ("http://www.barrowmoremrg.co.uk/BRBDocuments/"
                          "Book320Part01Dugdale01_Issue.pdf#page=35"),
        "reference_pdf_sha256": "f31e2f688c16fb81ddb97695e879a2e0c28fb1d3a3609f874fcf882a4438c592",
        "bogie_and_brake": "Y25CS primary coil, air tread block and hand lever",
        "bolster_stations_mm": stations,
        "bolster_spacing_mm": gaps,
        "bolster_end_offsets_mm": end_offsets,
        "bolster_tops_mm": bolster_tops,
        "stanchion_tops_mm": stake_tops,
        "stanchion_pitch_mm": stake_pitch,
        "stub_inside_mm": stub_clearance,
        "stub_stanchions": len(centre_stakes),
        "tensioning_winches": len(winches),
        "winch_centres_mm": [[link.LinkPlacement.Base.x, link.LinkPlacement.Base.y]
                             for link in winches],
        "winch_placement_basis": "Transcribed visually from one side of the elevation. Opposite side inferred.",
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("release", type=Path)
    parser.add_argument("archive", type=Path)
    parser.add_argument("archive_checksum", type=Path)
    parser.add_argument("baa", type=Path)
    parser.add_argument("bba", type=Path)
    parser.add_argument("report", type=Path)
    parser.add_argument("--bfa-release", type=Path)
    arguments = parser.parse_args()
    report = audit(arguments.release, arguments.archive, arguments.archive_checksum,
                   arguments.baa, arguments.bba)
    if arguments.bfa_release:
        report["conversion_comparison"] = compare_conversion(
            arguments.release, arguments.bfa_release, report)
    arguments.report.write_text(json.dumps(report, indent=2) + "\n")
    print(f"{report['component_definitions']} donor definitions, "
          f"{report['assembled_links']} assembled links checked.")
