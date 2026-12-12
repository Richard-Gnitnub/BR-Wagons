"""Generate a per-definition donor classification from the native manifest."""
import argparse
import csv
import json
from pathlib import Path


def donor_comparison(name):
    candidates = [
        ("dapol_wheelset", "source/fbt6a.py bought Dapol wheelset reference"),
        ("mu23_cup", "source/fbt6a.py bought MU23 reference"),
        ("bearing_carrier", "source/fbt6a.py removable adjustable bearing carrier"),
        ("carrier_screw", "source/fbt6a.py adjustable carrier screw and nut fits"),
        ("bolster", "FBT6_Bolster and UF04 replaceable pivot bush"),
        ("disc_and_caliper", "source/fbt6a.py stationary disc and caliper"),
        ("sideframe", "source/fbt6a.py FBT6A sideframe and axlebox assemblies, comparator only"),
        ("handwheel", "source/fbt6a.py FBT6A brake handwheel, comparator only"),
        ("brake_transom", "source/fbt6a.py FBT6A outboard brake transom, comparator only"),
        ("handbrake_cross_shaft", "source/fbt6a.py separate brass shaft method"),
        ("ladder", "UF01 open structural core and UF04 body-support method"),
        ("buffer", "BC01 removable Oleo buffer method and curve reports"),
        ("swing_arm", "CP01 NEM swing arm engineering interface"),
        ("pivot", "UF04 pivot bush and HW01/HW02 retention; engineering comparator only"),
        ("mesh", "BBA mesh templates, deck records and edge-fit and clearance review"),
        ("coupon", "BBA fit matrices and manufacturing qualification methods"),
        ("stake_socket", "SF01 removable stake socket approach; body sites differ"),
    ]
    return next((basis for fragment, basis in candidates if fragment in name), "BAA prototype and model requirements")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--manifest", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    opts = parser.parse_args()
    index = json.loads(opts.manifest.read_text())
    with opts.output.open("w", newline="") as stream:
        writer = csv.writer(stream)
        writer.writerow(["component_id", "native_definition", "quantity", "classification", "donor_comparison", "basis_and_scope"])
        for definition in index["components"]:
            name = definition["id"]
            notes = definition["provenance"]
            classification = "Reused unchanged" if notes.startswith("Reused unchanged") else "Modified" if notes.startswith("Modified") else "New"
            writer.writerow([name, definition["object"], definition["quantity"], classification, donor_comparison(name), notes])


if __name__ == "__main__":
    main()
