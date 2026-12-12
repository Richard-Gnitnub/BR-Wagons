"""Compare two Seahare manufacturing exports and check inherited Pike routes."""

import argparse
import hashlib
import json
import re
from pathlib import Path


def step_without_save_time(data):
    stamp = rb"(^FILE_NAME\('[^']*',)'\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}'"
    normalized, changes = re.subn(stamp, rb"\1'<timestamp>'", data, flags=re.M)
    if changes != 1:
        raise ValueError("Expected one OCC FILE_NAME timestamp")
    return normalized


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("master", type=Path)
    parser.add_argument("reference", type=Path)
    parser.add_argument("fresh", type=Path)
    parser.add_argument("donor_source", type=Path, help="Retained ZAA Pike R02 source root")
    parser.add_argument("report", type=Path)
    args = parser.parse_args()
    master_sha = hashlib.sha256(args.master.read_bytes()).hexdigest()
    artifacts = {file.relative_to(args.reference) for file in (args.reference / "Manufacture").rglob("*") if file.is_file()}
    fresh = {file.relative_to(args.fresh) for file in (args.fresh / "Manufacture").rglob("*") if file.is_file()}
    if artifacts != fresh:
        raise ValueError(f"Changed export inventory: {sorted(artifacts ^ fresh)}")
    for relative in sorted(artifacts):
        before = (args.reference / relative).read_bytes()
        after = (args.fresh / relative).read_bytes()
        if relative.suffix == ".step":
            before, after = step_without_save_time(before), step_without_save_time(after)
        if before != after:
            raise ValueError(f"Manufacturing export differs: {relative}")

    census = Path("Verification/native_census.json")
    census_bytes = (args.reference / census).read_bytes()
    if census_bytes != (args.fresh / census).read_bytes():
        raise ValueError("Manufacturing census differs")
    export_manifests = []
    for folder in (args.reference, args.fresh):
        export_record = json.loads((folder / "Verification" / "export_manifest.json").read_bytes())
        export_manifests.append(export_record)
        if export_record["native_sha256"] != master_sha:
            raise ValueError("Manufacturing manifest points to a different native master")
        routes = [*export_record["stl"], *export_record["step"], *export_record["three_mf"]]
        if len(routes) != len(artifacts) or {Path(route["file"]) for route in routes} != artifacts:
            raise ValueError(f"Manufacturing manifest inventory differs: {folder}")
        for route in routes:
            path = folder / route["file"]
            if hashlib.sha256(path.read_bytes()).hexdigest() != route["sha256"]:
                raise ValueError(f"Recorded manufacturing hash differs: {path.name}")

    donor_census = args.donor_source / census
    donor_manifest = args.donor_source / "Verification/export_manifest.json"
    donor_routes = {row["part"]: row for row in json.loads(donor_manifest.read_bytes())["stl"]}
    candidate_routes = {row["part"]: row for row in export_manifests[0]["stl"]}
    donor = {row["name"]: row for row in json.loads(donor_census.read_bytes())}
    new = {row["name"]: row for row in json.loads(census_bytes)}
    retained = sorted(donor.keys() & new.keys())
    for name in retained:
        original, candidate = donor[name], new[name]
        if any(candidate[key] != original[key] for key in ("group", "process", "orientation", "solids")):
            raise ValueError(f"Changed donor fabrication route or solid count for {name}")
        deltas = (abs(before - after) for before, after in zip(original["bounds"], candidate["bounds"], strict=True))
        if max(deltas) > 0.000001 or abs(original["volume"] - candidate["volume"]) > 0.00001:
            raise ValueError(f"Changed geometry measures for retained definition {name}")
        if original["process"] in {"resin", "fdm"}:
            inherited = donor_routes[name]
            carried = candidate_routes[name]
            matching = ("sha256", "rotation", "triangles", "linear_deflection_mm", "angular_deflection_deg")
            if any(inherited[key] != carried[key] for key in matching):
                raise ValueError(f"Retained print geometry differs from the Pike archive for {name}")

    report = {
        "status": "PASS",
        "native_sha256": master_sha,
        "model": "ZCA_SEAHARE",
        "revision": "R01",
        "repeatable_same_master_exports": {
            "file_count": len(artifacts),
            "stl": sum(relative.suffix == ".stl" for relative in artifacts),
            "3mf": sum(relative.suffix == ".3mf" for relative in artifacts),
            "step": sum(relative.suffix == ".step" for relative in artifacts),
            "comparison": "All bytes identical apart from timestamps in STEP FILE_NAME headers",
            "native_census_identical": True,
        },
        "donor_component_manufacturing_routes": {
            "donor_census_sha256": hashlib.sha256(donor_census.read_bytes()).hexdigest(),
            "donor_export_manifest_sha256": hashlib.sha256(donor_manifest.read_bytes()).hexdigest(),
            "retained_definition_count": len(retained),
            "retained_printable_resin": sum(donor[name]["process"] == "resin" for name in retained),
            "retained_printable_fdm": sum(donor[name]["process"] == "fdm" for name in retained),
            "retained_bought_references": sum(donor[name]["process"] == "bought" for name in retained),
            "retained_display_only": sum(donor[name]["process"] == "display" for name in retained),
            "omitted_or_replaced": sorted(donor.keys() - new.keys()),
            "introduced": sorted(new.keys() - donor.keys()),
            "all_processes_and_rotations_preserved": True,
            "all_retained_stls_byte_identical": True,
        },
        "fresh_slicing": "NOT RUN",
        "physical_trials": "NOT RUN",
    }
    args.report.parent.mkdir(parents=True, exist_ok=True)
    with args.report.open("x", encoding="utf-8") as stream:
        stream.write(json.dumps(report, indent=2, sort_keys=True) + "\n")
    print(json.dumps(report, indent=2))


if __name__ == "__main__":
    main()
