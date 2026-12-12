#!/usr/bin/env python3
"""Build manufacturing records using the actual packaged component and export manifest."""
import argparse
import csv
import json
from pathlib import Path

D_METAL = "https://www.dapol.co.uk/products/4a-003-002-wagon-3-hole-disc-12-5mm-wheels-pack-20-wheels-on-10-axles"
D_CUP = "https://www.3smr.co.uk/wheelstock.html"
D_NEM = "https://www.morop.org/images/NEM_register/NEM_E/nem362_en_2004.pdf"
D_KADEE = "https://www.kadee.com/media/documents/nem.pdf"
D_FORMLABS = "https://formlabs.com/uk/products/form-studio-1-complete-founders-edition/"
D_TANK = "https://formlabs.com/support/resin-tank-types-form-studio-1/"
D_RESIN = "https://formlabs.com/blog/announcing-form-studio-1/"
D_BAMBU = "https://public-cdn.bambulab.com/store/bambulab-X1-carbon-tech-specs.pdf"

SCHEDULE_HEADER = ("component_id", "description", "quantity", "process", "material",
                   "trial_orientation_and_finishing", "candidate_fit_or_stock", "print_stl", "physical")
BOM_HEADER = ("item", "quantity_per_wagon", "unit", "material_or_part_number", "supplier_basis",
              "measure_before_final_assembly", "physical")
BOUGHT = [
    ["Wheelset", 4, "axles", "Dapol 4A-003-002 metal disc wheelset", D_METAL,
     "12.50 mm tread, 26.00 mm over pinpoints and 14.40 ±0.10 mm back-to-back are maker values. Measure actual pin, flange and axial wheel width."],
    ["Pinpoint bearing cups", 8, "each", "3SMR MU23 brass top-hat cups", D_CUP,
     "Maker gives Ø2.00 mm body, Ø3.00 mm rim and nominal 2.50 mm length. Measure cone depth and flange thickness."],
    ["Bogie shoulder", 2, "each", "Ø3 mm flanged shoulder bush or trial FDM geometric counterpart", "",
     "3.20 mm native bore is nominal. Confirm radial play and unobstructed bogie swing in the actual stack."],
    ["Bogie retainer", 2, "sets", "M2 machine screw and captive nut/insert as applicable", "",
     "Measure fastener lengths and head clearance against the actual assembly. Leave the joint accessible."],
    ["Bearing carrier fasteners", 8, "sets", "M1.6 machine screws and matching nuts", "",
     "Confirm carrier slot fit and nut clearance. Select length using the cured/printed stack."],
    ["Coupler arm fasteners", 2, "sets", "M1.6 class screw and washer candidate", "",
     "Trial the 1.60 mm hanger pilot against the actual shank and check capture independently of arm rotation."],
    ["Centre support shims", 2, "sets", "Thin brass or engineering-polymer washers", "",
     "Measure installed end play, the body roll support and height."],
    ["Brake handwheel shaft stock", 2, "lengths", "Ø0.8 mm brass rod", "",
     "Cut to match the assembled transom. Check coil/axlebox clearance before curing adhesive."],
    ["Wire details", "As needed", "stock", "Brass or nickel silver wire", "",
     "Trial against the actual holes and finish stack. Bend from the model or component export."],
    ["Deck mesh", "To bay count", "panels", "Etched brass or nickel-silver mesh to measured coupon", "",
     "Check sheet thickness, flatness and pitch. Cut against installed geometry. Keep openings clear."],
    ["Coupler heads", 2, "heads", "NEM 362 compatible tension lock or selected Kadee reach", D_NEM,
     "Choose measured head reach and pocket fit. Confirm coupler height and full swing on the installed vehicle."],
    ["Primer and livery", "As needed", "stock", "Thin compatible primer, dark frame colour and red ends candidate", "",
     "Test on the selected resin and metal mesh. Confirm dated colour and markings separately."],
    ["Transfer artwork", 2, "sides", "Opaque white transfer from supplied candidate vector paths", "",
     "Compare against the actual photo. Verify 100 per cent scale and real legibility on a painted scrap."],
]

def write_csv(path, header, rows):
    with path.open("w", newline="", encoding="utf-8") as out:
        writer = csv.writer(out)
        writer.writerow(header)
        writer.writerows(rows)

def assembly_rows(manifest):
    if isinstance(manifest, list):
        return manifest
    for key in ("components", "parts", "definitions", "items"):
        if key in manifest:
            rows = manifest[key]
            if isinstance(rows, list):
                return rows
            return [dict(value, id=key) for key, value in rows.items()]
    raise ValueError("Component list missing from manifest")

def material_note(process, row_id):
    if process in {"FDM", "PETG"}:
        return ("FDM", "Unfilled PETG candidate, 0.2 mm nozzle and 0.08 mm layers",
                "Use broad reference face or orient bearing cups with bore axis vertical. Keep moving surfaces support-free.")
    if process in {"RESIN", "SLA"}:
        return ("RESIN", "Formlabs Alpha Model Resin candidate, 50 µm on supported standard tank",
                "Tilt visible parts from the build plane. Place supports on hidden pads. Clear fine holes and inspect after cure.")
    if process in {"METAL", "WIRE", "BOUGHT", "BRASS", "HARDWARE", "MESH", "STOCK", "REFERENCE", "BOUGHT OR FABRICATED"}:
        return ("STOCK / REFERENCE", "Bought or formed metal, polymer or a selected coupling head",
                "Measure purchased stock and form or trim to fit. Source representation in CAD is a reference envelope.")
    if process == "COUPON" or "coupon" in row_id.lower():
        return ("COUPON", "Use the intended production material for the fitted part",
                "Match the orientation and finish of the production part. Keep measured results and physical samples.")
    raise ValueError(f"Unmapped manufacturing process {process!r} on {row_id}")

def manufacture(root, manifest_path, extras_path):
    records = root / "records"
    records.mkdir(parents=True, exist_ok=True)
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    extras = json.loads(extras_path.read_text(encoding="utf-8")) if extras_path else {}
    rows = []
    identifiers = set()
    readback = root / "records" / "export_verification.json"
    export_rows = {r["id"]: r for r in json.loads(readback.read_text())["components"]} if readback.is_file() else {}
    asset_lookup = {path.stem.lower(): path.relative_to(root).as_posix()
                    for path in root.rglob("*") if path.suffix.lower() == ".stl"}
    for item in assembly_rows(manifest):
        row_id = next((item.get(key) for key in ("id", "name", "component_id", "object", "object_name", "key")
                       if item.get(key)), None)
        if not row_id or row_id in identifiers:
            raise ValueError(f"Missing or duplicate component ID: {item}")
        identifiers.add(row_id)
        supplemental = extras.get(row_id, {})
        export_row = export_rows.get(row_id, {})
        export_process = export_row.get("process") or item.get("process")
        if not export_process:
            if not item.get("export", True):
                export_process = "BOUGHT"
            else:
                keywords = row_id.lower() + " " + item.get("material", "").lower()
                export_process = "FDM" if any(word in keywords for word in ("fdm", "core", "carrier", "swing", "pivot", "coupler")) else "RESIN"
        process_id = (supplemental.get("process") or export_process).upper()
        process, material, orientation = material_note(process_id, row_id)
        if "rotation_axis_angle_steps" in export_row:
            rotation = export_row["rotation_axis_angle_steps"]
            orientation += f" STL axis-angle operations (X Y Z degrees) {rotation or 'identity'}."
        quantity = item.get("quantity", item.get("qty", item.get("count")))
        description = item.get("label", item.get("description", row_id))
        export = item.get("stl") or asset_lookup.get(row_id.lower(), "")
        rows.append([row_id, description, quantity, process, supplemental.get("material", material),
                     supplemental.get("orientation", orientation),
                     supplemental.get("fit", "See the native part and interface verification for baseline geometry."),
                     export, "NOT RUN"])
    write_csv(records / "manufacturing_schedule.csv", SCHEDULE_HEADER, rows)
    adjusted_bom = {row[0]: list(row) for row in BOUGHT}
    for name, updates in extras.get("_bom", {}).items():
        values = adjusted_bom[name]
        for column, value in updates.items():
            values[BOM_HEADER.index(column)] = value
    material_rows = [[*row, "NOT RUN"] for row in adjusted_bom.values()]
    write_csv(records / "materials_list.csv", BOM_HEADER, material_rows)
    sources = [
        ["Formlabs Form Studio 1 specifications", D_FORMLABS, "200 x 125 x 235 mm nominal"],
        ["Formlabs resin tanks", D_TANK, "Standard tank compatibility and notes on Pro"],
        ["Formlabs Alpha resin comparison", D_RESIN, "50 µm Alpha Model Resin primary layer height"],
        ["Bambu Lab X1 Carbon specifications", D_BAMBU, "256 mm cubed nominal, optional 0.2 mm nozzle"],
        ["Dapol wheelset data", D_METAL, "Tread diameter, pinpoint span and back-to-back"],
        ["3SMR MU23 bearing dimensions", D_CUP, "Body, rim and nominal length"],
        ["MOROP NEM 362 English edition", D_NEM, "HO receptacle and rail datum, used as OO model interface basis"],
        ["Kadee NEM coupling data", D_KADEE, "Head reach variants. Fit test remains physical"],
    ]
    write_csv(records / "manufacturing_sources.csv", ("title", "url", "scope"), sources)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("root", type=Path)
    parser.add_argument("manifest", type=Path)
    parser.add_argument("--notes", type=Path)
    args = parser.parse_args()
    manufacture(args.root, args.manifest, args.notes)

if __name__ == "__main__":
    main()
